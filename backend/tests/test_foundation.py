"""Phase A health and authorisation tests."""

from fastapi.testclient import TestClient


def test_health_and_readiness(client: TestClient) -> None:
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.get("/api/v1/ready").json()["status"] == "ready"


def test_private_route_requires_identity(client: TestClient) -> None:
    response = client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_required"
    assert response.headers["X-Request-ID"]


def test_demo_identity_is_safe_projection(client: TestClient) -> None:
    response = client.get("/api/v1/me", headers={"X-Demo-User": "parent"})
    assert response.status_code == 200
    assert response.json()["role"] == "parent"
    assert "auth_subject" not in response.json()


def test_role_check_rejects_parent_and_accepts_admin(client: TestClient) -> None:
    denied = client.get("/api/v1/admin/ping", headers={"X-Demo-User": "parent"})
    accepted = client.get("/api/v1/admin/ping", headers={"X-Demo-User": "admin"})
    assert denied.status_code == 403
    assert denied.json()["code"] == "forbidden"
    assert accepted.status_code == 200
