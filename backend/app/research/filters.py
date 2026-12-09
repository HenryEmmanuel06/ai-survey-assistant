"""Configurable survey filtering engine.

Decisions are deterministic: a survey is eligible only if every configured
filter passes. Unknown requirements route to 'review' rather than allowing
the run (fail closed).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FilterDecision:
    allowed: bool
    needs_review: bool
    reasons: list[str] = field(default_factory=list)


def evaluate_survey(discovery: dict, filters: dict) -> FilterDecision:
    """Evaluate a survey_discoveries row against a survey_filters row."""
    reasons: list[str] = []

    if filters.get("skip_camera") and discovery.get("requires_camera"):
        reasons.append("requires camera")
    if filters.get("skip_microphone") and discovery.get("requires_microphone"):
        reasons.append("requires microphone")
    if filters.get("skip_audio_recording") and discovery.get("requires_audio_recording"):
        reasons.append("requires audio recording")
    if filters.get("skip_video_recording") and discovery.get("requires_video_recording"):
        reasons.append("requires video recording")
    if filters.get("skip_file_uploads") and discovery.get("requires_file_upload"):
        reasons.append("requires file uploads")
    if filters.get("skip_external_software") and discovery.get("requires_external_software"):
        reasons.append("requires external software")
    if filters.get("skip_identity_verification") and discovery.get("requires_identity"):
        reasons.append("requires personal identification")

    max_minutes = filters.get("max_survey_duration_minutes")
    est = discovery.get("estimated_duration_minutes")
    if max_minutes is not None and est is not None and est > max_minutes:
        reasons.append(f"estimated duration {est}m exceeds limit {max_minutes}m")

    supported = set(filters.get("supported_question_types") or [])
    categories = set(discovery.get("question_categories") or [])
    if supported and categories and not categories.issubset(supported):
        reasons.append(
            f"unsupported question types: {', '.join(sorted(categories - supported))}")

    if reasons:
        return FilterDecision(allowed=False, needs_review=False, reasons=reasons)

    # Fail closed on uncertain eligibility or low-confidence metadata.
    eligibility = discovery.get("eligibility")
    confidence = discovery.get("eligibility_confidence") or 0
    if eligibility == "ineligible":
        return FilterDecision(False, False, ["marked ineligible in environment"])
    if eligibility in ("unknown", "review") or confidence < 0.5:
        return FilterDecision(
            False, True, ["requirements could not be determined confidently — admin review required"])

    return FilterDecision(allowed=True, needs_review=False, reasons=[])
