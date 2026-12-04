from datetime import timedelta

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
