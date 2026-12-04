from django.urls import reverse

PROFILE_URL = reverse("profile")


def test_user_gets_own_profile(user_client, user):
    response = user_client.get(PROFILE_URL)

    assert response.status_code == 200
    assert response.data == {
        "username": "marta",
        "email": "marta@example.com",
        "first_name": "",
        "last_name": "",
    }


def test_guest_cannot_get_profile(api_client):
    response = api_client.get(PROFILE_URL)

    assert response.status_code == 401


def test_guest_cannot_change_profile(api_client):
    response = api_client.patch(PROFILE_URL, {"first_name": "X"}, format="json")

    assert response.status_code == 401



def test_user_changes_name(user_client, user):
    payload = {"first_name": "Марта", "last_name": "Прокоп'юк"}

    response = user_client.patch(PROFILE_URL, payload, format="json")

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.first_name == "Марта"
    assert user.last_name == "Прокоп'юк"


def test_user_changes_email(user_client, user):
    response = user_client.patch(
        PROFILE_URL, {"email": "new@example.com"}, format="json"
    )

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.email == "new@example.com"


def test_own_email_in_other_case_is_not_taken(user_client, user):
    response = user_client.patch(
        PROFILE_URL, {"email": "MARTA@example.com"}, format="json"
    )

    assert response.status_code == 200


def test_taken_email_in_other_case_returns_400(user_client, user, other_user):
    response = user_client.patch(
        PROFILE_URL, {"email": "SOFIA@EXAMPLE.COM"}, format="json"
    )

    assert response.status_code == 400
    assert "email" in response.data["error"]["details"]
    user.refresh_from_db()
    assert user.email == "marta@example.com"


def test_invalid_email_returns_400(user_client):
    response = user_client.patch(PROFILE_URL, {"email": "not-an-email"}, format="json")

    assert response.status_code == 400
    assert "email" in response.data["error"]["details"]


def test_username_cannot_be_changed(user_client, user):
    response = user_client.patch(PROFILE_URL, {"username": "hacker"}, format="json")

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.username == "marta"
