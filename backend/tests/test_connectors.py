"""Connector registry: dispatch + environment contract."""
import io
import json

from app.core.config import Settings
from app.research import connectors
from app.research.connectors import (
    EnvironmentConnector,
    SimulatorConnector,
    get_connector,
)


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
