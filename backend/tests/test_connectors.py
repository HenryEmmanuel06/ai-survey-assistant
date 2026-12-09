"""Connector registry: dispatch, environment contract, participant refusal."""
import io
import json

import pytest
from fastapi import HTTPException

from app.core.config import Settings
from app.research import connectors
from app.research.connectors import (
    ConnectorError,
    EnvironmentConnector,
    ParticipantPlatformConnector,
    SimulatorConnector,
    get_connector,
)
from app.research.discovery import discover_surveys


def _settings(**kw) -> Settings:
    base = dict(
        app_env="test",
        supabase_url="https://x.supabase.co",
        supabase_anon_key="x",
        supabase_service_role_key="x",
        research_environment="sandbox",
        research_base_url="",
        frontend_url="http://localhost:3000",
    )
    base.update(kw)
    return Settings(**base)


class TestRegistry:
    def test_environment_connector_when_base_url(self):
        c = get_connector(settings=_settings(research_base_url="http://localhost:9000"))
        assert isinstance(c, EnvironmentConnector)
        assert c.base_url == "http://localhost:9000"

    def test_simulator_when_no_base_url(self):
        c = get_connector(client=object(), user_id="u1",
                          settings=_settings(research_base_url=""))
        assert isinstance(c, SimulatorConnector)

    @pytest.mark.parametrize("env", ["prolific", "mturk", "participant", "production", "live"])
    def test_participant_environments_raise(self, env):
        with pytest.raises(ConnectorError) as e:
            get_connector(settings=_settings(research_environment=env))
        assert "participant platform" in str(e.value)

    def test_participant_connector_never_constructible(self):
        with pytest.raises(ConnectorError) as e:
            ParticipantPlatformConnector("https://prolific.com")
        assert "permanently blocked" in str(e.value)


class _FakeResp:
    def __init__(self, payload):
        self._b = io.BytesIO(json.dumps(payload).encode())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self._b.getvalue()


class TestEnvironmentConnector:
    def test_list_studies_contract(self, monkeypatch):
        payload = [{"external_id": "s-1", "title": "T", "url": "http://localhost:9/s"}]
        monkeypatch.setattr(connectors, "urlopen", lambda *a, **k: _FakeResp(payload))
        c = EnvironmentConnector("http://localhost:9000")
        assert c.list_studies() == payload

    def test_list_studies_failure_returns_none(self, monkeypatch):
        def boom(*a, **k):
            raise OSError("refused")
        monkeypatch.setattr(connectors, "urlopen", boom)
        c = EnvironmentConnector("http://localhost:9000")
        assert c.list_studies() is None


class TestDiscoveryIntegration:
    def test_participant_env_returns_403(self):
        """discover_surveys surfaces ConnectorError as HTTP 403."""
        s = _settings(research_environment="prolific")
        import app.research.discovery as disc
        disc.get_settings = lambda: s  # type: ignore[attr-defined]
        try:
            with pytest.raises(HTTPException) as e:
                discover_surveys(object(), "u1")
            assert e.value.status_code == 403
        finally:
            from app.core.config import get_settings
            disc.get_settings = get_settings  # type: ignore[attr-defined]
