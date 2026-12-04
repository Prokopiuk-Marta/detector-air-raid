from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from monitoring.models import Check, Service


def checks_url(slug):
    return reverse("service-checks", args=[slug])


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


def test_checks_are_listed_newest_first(api_client, service):
    add_check(service, 30)
    add_check(service, 10, is_up=False)
    add_check(service, 20)

    response = api_client.get(checks_url(service.slug))

    assert response.status_code == 200
    results = response.data["results"]
    times = [parse_datetime(item["checked_at"]) for item in results]
    assert times == sorted(times, reverse=True)
    assert results[0]["is_up"] is False
    assert set(results[0]) == {"checked_at", "is_up", "status_code", "response_time_ms"}


def test_checks_are_paginated(api_client, service):
    for minutes in range(25):
        add_check(service, minutes)

    first = api_client.get(checks_url(service.slug))
    second = api_client.get(checks_url(service.slug), {"page": 2})

    assert first.data["count"] == 25
    assert len(first.data["results"]) == 20
    assert len(second.data["results"]) == 5


def test_checks_of_other_services_are_not_listed(api_client, service):
    other_service = Service.objects.create(
        name="Укрзалізниця", slug="uz", url="https://uz.gov.ua"
    )
    add_check(service, 10)
    add_check(other_service, 10)

    response = api_client.get(checks_url(service.slug))

    assert response.data["count"] == 1


def test_checks_for_unknown_service_return_404(api_client):
    response = api_client.get(checks_url("netflix"))

    assert response.status_code == 404
    assert response.data["error"]["message"] == "Сервіс 'netflix' не знайдено."


def test_is_up_filter_returns_only_matching_checks(api_client, service):
    add_check(service, 30)
    add_check(service, 20, is_up=False)
    add_check(service, 10)

    failed = api_client.get(checks_url(service.slug), {"is_up": "false"})
    passed = api_client.get(checks_url(service.slug), {"is_up": "true"})

    assert failed.data["count"] == 1
    assert failed.data["results"][0]["is_up"] is False
    assert passed.data["count"] == 2
    assert all(item["is_up"] for item in passed.data["results"])


def test_date_range_filter_returns_checks_in_range(api_client, service):
    add_check(service, 5 * 60)
    inside = add_check(service, 3 * 60)
    add_check(service, 60)
    params = {"from": ago(4 * 60).isoformat(), "to": ago(2 * 60).isoformat()}

    response = api_client.get(checks_url(service.slug), params)

    assert response.data["count"] == 1
    checked_at = parse_datetime(response.data["results"][0]["checked_at"])
    assert checked_at == inside.checked_at


def test_date_without_timezone_is_kyiv_time(api_client, service):
    add_check(service, 10)
    # Годину тому за Києвом. Якби дату прочитали як UTC, це було б
    # на годину вперед від зараз, і перевірка потрапила б у список.
    hour_ago = timezone.localtime(ago(60)).replace(tzinfo=None).isoformat()

    response = api_client.get(checks_url(service.slug), {"to": hour_ago})

    assert response.status_code == 200
    assert response.data["count"] == 0


@pytest.mark.parametrize(
    "params, field",
    [
        ({"from": "yesterday"}, "from"),
        ({"to": "2026-13-01T00:00:00"}, "to"),
        ({"is_up": "maybe"}, "is_up"),
    ],
    ids=["invalid-from", "invalid-to", "invalid-is-up"],
)
def test_invalid_params_return_400(api_client, service, params, field):
    response = api_client.get(checks_url(service.slug), params)

    assert response.status_code == 400
    assert field in response.data["error"]["details"]


def test_from_later_than_to_returns_400(api_client, service):
    params = {"from": ago(60).isoformat(), "to": ago(120).isoformat()}

    response = api_client.get(checks_url(service.slug), params)

    assert response.status_code == 400
    assert "from" in response.data["error"]["details"]
