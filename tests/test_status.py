from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from monitoring.models import Alert, Check, Service

STATUS_URL = reverse("status")


def ago(minutes):
    return timezone.now() - timedelta(minutes=minutes)


def add_check(service, minutes_ago, is_up=True):
    return Check.objects.create(
        service=service,
        checked_at=ago(minutes_ago),
        is_up=is_up,
        status_code=200 if is_up else None,
        response_time_ms=300 if is_up else None,
    )


def test_status_is_public_and_empty_without_data(api_client):
    response = api_client.get(STATUS_URL)

    assert response.status_code == 200
    assert response.data == {
        "alert": None,
        "alert_since": None,
        "services_down": [],
        "last_check_at": None,
        "stale": True,
    }


def test_red_alert_is_more_important_than_yellow(api_client):
    Alert.objects.create(alert_level="yellow", started_at=ago(30))
    Alert.objects.create(alert_level="red", started_at=ago(10))

    response = api_client.get(STATUS_URL)

    assert response.data["alert"] == "red"
    assert (
        response.data["alert_since"]
        == Alert.objects.get(alert_level="yellow").started_at
    )


def test_finished_alert_is_not_shown(api_client):
    Alert.objects.create(alert_level="red", started_at=ago(120), finished_at=ago(60))

    response = api_client.get(STATUS_URL)

    assert response.data["alert"] is None
    assert response.data["alert_since"] is None


def test_service_is_down_only_if_its_last_check_failed(api_client, service):
    recovered = Service.objects.create(
        name="monobank", slug="mono", url="https://monobank.ua"
    )
    add_check(service, 10, is_up=True)
    add_check(service, 2, is_up=False)
    add_check(recovered, 10, is_up=False)
    add_check(recovered, 2, is_up=True)

    response = api_client.get(STATUS_URL)

    assert response.data["services_down"] == [service.slug]


def test_inactive_service_is_not_reported_as_down(api_client, service):
    service.is_active = False
    service.save()
    add_check(service, 2, is_up=False)

    response = api_client.get(STATUS_URL)

    assert response.data["services_down"] == []


def test_fresh_checks_are_not_stale(api_client, service):
    check = add_check(service, 2)

    response = api_client.get(STATUS_URL)

    assert response.data["stale"] is False
    assert response.data["last_check_at"] == check.checked_at


def test_old_checks_are_stale(api_client, service):
    add_check(service, 20)

    response = api_client.get(STATUS_URL)

    assert response.data["stale"] is True


def test_status_is_read_only(staff_client):
    response = staff_client.post(STATUS_URL, {"alert": "red"}, format="json")

    assert response.status_code == 405
