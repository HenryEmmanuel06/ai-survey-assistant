"""Health endpoint tests."""

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["environment"] == "test"


def test_health_v1(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200


def test_ready(client):
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 200
    assert "redis" in r.json()


def test_protected_route_requires_auth(client):
    r = client.get("/api/v1/profiles/me")
    assert r.status_code == 401


def test_docs_available(client):
    r = client.get("/docs")
    assert r.status_code == 200
