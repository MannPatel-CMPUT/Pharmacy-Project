"""Demo sign-in, removed password reset, and a health check that notices a dead database."""

import uuid

import main
from fastapi.testclient import TestClient
from services import auth_service

client = TestClient(main.app)


def test_demo_button_signs_in_without_a_password():
    visitor = TestClient(main.app)
    response = visitor.post("/api/auth/demo")
    assert response.status_code == 200
    me = visitor.get("/api/auth/me").json()["user"]
    assert me["username"] == response.json()["username"]
    assert me["email"] == auth_service.DEMO_EMAIL


def test_demo_button_reuses_one_account():
    names = {TestClient(main.app).post("/api/auth/demo").json()["username"] for _ in range(3)}
    assert len(names) == 1


def test_nobody_can_register_the_demo_email():
    response = client.post(
        "/api/auth/signup",
        json={"username": f"x_{uuid.uuid4().hex[:8]}", "email": auth_service.DEMO_EMAIL,
              "phone": "5551234567", "password": "password1234"},
    )
    assert response.status_code in (409, 422)


def test_password_reset_is_gone():
    email = f"{uuid.uuid4().hex[:10]}@example.com"
    client.post(
        "/api/auth/signup",
        json={"username": f"r_{uuid.uuid4().hex[:8]}", "email": email, "phone": "5551234567",
              "password": "password1234"},
    )
    for path, body in (
        ("/api/auth/forgot-password", {"email": email}),
        ("/api/auth/reset-password", {"token": "x" * 20, "new_password": "password1234"}),
    ):
        response = client.post(path, json=body)
        assert response.status_code in (404, 405)
        assert "reset_url" not in response.text


def test_public_secrets_are_never_used():
    assert auth_service.JWT_SECRET not in auth_service._PUBLIC_SECRETS
    assert len(auth_service.JWT_SECRET) >= 32


def test_health_reports_a_working_database():
    assert client.get("/health").json()["database"] == "ok"


def test_health_reports_a_dead_database(monkeypatch):
    def unreachable():
        raise ConnectionError("no database")

    monkeypatch.setattr(main, "SessionLocal", unreachable)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["database"] == "unavailable"
