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
