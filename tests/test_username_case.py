import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()

REGISTER_URL = reverse("register")
PASSWORD = "Svitlo2026!"


def registration(username):
    return {
        "username": username,
        "email": f"{username.lower()}-new@example.com",
        "password": PASSWORD,
        "password_confirm": PASSWORD,
    }


@pytest.mark.parametrize("username", ["MARTA", "Marta", "mArTa"])
def test_username_in_other_case_is_taken(api_client, user, username):
    response = api_client.post(REGISTER_URL, registration(username), format="json")

    assert response.status_code == 400
    assert response.data["error"]["details"]["username"] == [
        "Користувач з таким ім'ям уже існує."
    ]
    assert User.objects.filter(username__iexact="marta").count() == 1


def test_new_username_is_saved_as_typed(api_client):
    response = api_client.post(REGISTER_URL, registration("Sofia"), format="json")

    assert response.status_code == 201
    assert response.data["username"] == "Sofia"


@pytest.mark.parametrize("username", ["марта!", "a b", "x" * 151])
def test_invalid_username_returns_400(api_client, username):
    response = api_client.post(REGISTER_URL, registration(username), format="json")

    assert response.status_code == 400
    assert "username" in response.data["error"]["details"]
