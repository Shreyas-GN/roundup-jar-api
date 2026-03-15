import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient


@pytest.fixture
def client() -> APIClient:
    return APIClient()


@pytest.fixture
def registered_user(db) -> dict:
    User.objects.create_user(
        username="shreyas",
        email="shreyas@test.com",
        password="securepass123",
    )
    return {"username": "shreyas", "password": "securepass123"}


@pytest.mark.django_db
class TestRegisterView:
    def test_successful_registration(self, client):
        payload = {
            "username": "newuser",
            "email": "newuser@test.com",
            "password": "securepass123",
        }
        response = client.post("/api/auth/register/", payload, format="json")

        assert response.status_code == 201
        assert response.data["username"] == "newuser"
        assert "message" in response.data
        assert "password" not in response.data

    def test_duplicate_username_rejected(self, client, registered_user):
        payload = {"username": "shreyas", "email": "other@test.com", "password": "securepass123"}
        assert client.post("/api/auth/register/", payload, format="json").status_code == 400

    def test_duplicate_email_rejected(self, client, registered_user):
        payload = {"username": "different", "email": "shreyas@test.com", "password": "securepass123"}
        assert client.post("/api/auth/register/", payload, format="json").status_code == 400

    def test_missing_fields_rejected(self, client):
        assert client.post("/api/auth/register/", {}, format="json").status_code == 400

    def test_short_password_rejected(self, client):
        payload = {"username": "newuser", "email": "newuser@test.com", "password": "short"}
        assert client.post("/api/auth/register/", payload, format="json").status_code == 400


@pytest.mark.django_db
class TestLoginView:
    def test_successful_login_returns_token(self, client, registered_user):
        response = client.post("/api/auth/login/", registered_user, format="json")

        assert response.status_code == 200
        assert "access" in response.data
        assert response.data["token_type"] == "Bearer"

    def test_wrong_password_rejected(self, client, registered_user):
        assert client.post(
            "/api/auth/login/",
            {"username": "shreyas", "password": "wrong"},
            format="json",
        ).status_code == 400

    def test_nonexistent_user_rejected(self, client):
        assert client.post(
            "/api/auth/login/",
            {"username": "ghost", "password": "whatever"},
            format="json",
        ).status_code == 400

    def test_missing_credentials_rejected(self, client):
        assert client.post("/api/auth/login/", {}, format="json").status_code == 400

    def test_protected_endpoint_requires_token(self, client):
        assert client.get("/api/jars/").status_code == 401
