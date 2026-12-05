import pytest
from django.urls import reverse

from tests.conftest import PASSWORD

TOKEN_URL = reverse("token-obtain")
REFRESH_URL = reverse("token-refresh")
LOGOUT_URL = reverse("logout")
ME_URL = reverse("me")


@pytest.fixture
def tokens(api_client, user):
    response = api_client.post(
        TOKEN_URL, {"username": user.username, "password": PASSWORD}, format="json"
    )
    return response.data


def test_logout_revokes_refresh_token(api_client, tokens):
    response = api_client.post(
        LOGOUT_URL, {"refresh": tokens["refresh"]}, format="json"
    )

    assert response.status_code == 200
    refresh = api_client.post(
        REFRESH_URL, {"refresh": tokens["refresh"]}, format="json"
    )
    assert refresh.status_code == 401


def test_refresh_works_before_logout(api_client, tokens):
    response = api_client.post(
        REFRESH_URL, {"refresh": tokens["refresh"]}, format="json"
    )

    assert response.status_code == 200
    assert "access" in response.data


def test_logout_does_not_need_access_token(api_client, tokens):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer expired-or-broken")

    response = api_client.post(
        LOGOUT_URL, {"refresh": tokens["refresh"]}, format="json"
    )

    assert response.status_code == 200


def test_logout_twice_returns_401(api_client, tokens):
    api_client.post(LOGOUT_URL, {"refresh": tokens["refresh"]}, format="json")

    response = api_client.post(
        LOGOUT_URL, {"refresh": tokens["refresh"]}, format="json"
    )

    assert response.status_code == 401


def test_logout_with_access_instead_of_refresh_returns_401(api_client, tokens):
    response = api_client.post(LOGOUT_URL, {"refresh": tokens["access"]}, format="json")

    assert response.status_code == 401


def test_logout_with_broken_token_returns_401(api_client):
    response = api_client.post(LOGOUT_URL, {"refresh": "not-a-token"}, format="json")

    assert response.status_code == 401
    assert response.data["error"]["status"] == 401


def test_logout_without_refresh_returns_400(api_client):
    response = api_client.post(LOGOUT_URL, {}, format="json")

    assert response.status_code == 400
    assert "refresh" in response.data["error"]["details"]


def test_logout_logs_user_id_but_not_token(api_client, tokens, user, caplog):
    with caplog.at_level("INFO"):
        api_client.post(LOGOUT_URL, {"refresh": tokens["refresh"]}, format="json")

    assert f"користувача id {user.id} відкликано" in caplog.text
    assert tokens["refresh"] not in caplog.text
