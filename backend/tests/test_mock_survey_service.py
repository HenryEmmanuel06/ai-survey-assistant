"""Mock survey validation, conditionals and template tests."""
import uuid

from app.services.mock_survey_service import (
    evaluate_conditionals,
    render_survey_page,
    template_survey,
    validate_answers,
)

QID1 = str(uuid.uuid4())
QID2 = str(uuid.uuid4())
QID3 = str(uuid.uuid4())


def _questions():
    return [
        {"id": QID1, "type": "text", "text": "Name?", "required": True,
         "validation": {"min_length": 2}, "options": [], "rows": [], "page_index": 0},
        {"id": QID2, "type": "radio", "text": "Age?", "required": True,
         "options": [{"label": "18-24", "value": "18-24"}, {"label": "25+", "value": "25+"}],
         "validation": {}, "rows": [], "page_index": 0},
        {"id": QID3, "type": "text", "text": "Other?", "required": False,
         "validation": {}, "options": [], "rows": [], "page_index": 1,
         "conditional": {"depends_on_question_id": QID2, "expected_value": "25+"}},
    ]


class TestValidation:
    def test_required_missing(self):
        errors = validate_answers(_questions(), {QID2: "18-24"})
        assert any(e["question_id"] == QID1 for e in errors)

    def test_min_length(self):
        errors = validate_answers(_questions(), {QID1: "A", QID2: "18-24"})
        assert any("min length" in e["message"] for e in errors)

    def test_valid_submission(self):
        errors = validate_answers(_questions(), {QID1: "Jane Doe", QID2: "18-24"})
        assert errors == []

    def test_invalid_option(self):
        errors = validate_answers(_questions(), {QID1: "Jane", QID2: "bogus"})
        assert any("Invalid option" in e["message"] for e in errors)


class TestConditionals:
    def test_hidden_when_condition_unmet(self):
        visible = evaluate_conditionals(_questions(), {QID2: "18-24"})
        assert QID3 not in {str(q["id"]) for q in visible}

    def test_visible_when_condition_met(self):
        visible = evaluate_conditionals(_questions(), {QID2: "25+"})
        assert QID3 in {str(q["id"]) for q in visible}

    def test_conditional_required_not_validated_when_hidden(self):
        qs = _questions()
        qs[2]["required"] = True
        errors = validate_answers(qs, {QID1: "Jane", QID2: "18-24"})
        assert errors == []  # Q3 hidden → not required


class TestRendering:
    def test_renders_page_one_only(self):
        survey = {"id": "s1", "title": "T", "description": "d"}
        html = render_survey_page(survey, _questions(), 0, 2)
        assert "Name?" in html
        assert "Age?" in html
        assert "Other?" not in html
        assert 'data-action="next-page"' in html

    def test_last_page_submit(self):
        survey = {"id": "s1", "title": "T", "description": ""}
        html = render_survey_page(survey, _questions(), 1, 2)
        assert 'data-action="submit"' in html
        assert "Other?" in html

    def test_data_attributes_present(self):
        survey = {"id": "s1", "title": "T", "description": ""}
        html = render_survey_page(survey, _questions(), 0, 2)
        assert f'data-question-id="{QID1}"' in html
        assert 'data-question-type="radio"' in html


class TestTemplate:
    def test_template_covers_all_types(self):
        tpl = template_survey(uuid.uuid4())
        types = {q["type"] for q in tpl["questions"]}
        assert {"text", "radio", "dropdown", "rating", "likert",
                "multiple_choice", "matrix", "textarea"} <= types

    def test_template_multi_page(self):
        tpl = template_survey(uuid.uuid4())
        pages = {q["page_index"] for q in tpl["questions"]}
        assert len(pages) == 3
