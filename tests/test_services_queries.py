from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from monitoring.models import Check, Service

SERVICES_URL = reverse("service-list")


def add_services_with_checks(count):
    now = timezone.now()
    for number in range(count):
        service = Service.objects.create(
            name=f"Сервіс {number}", slug=f"service-{number}", url="https://example.com"
        )
        for minutes in (5, 60, 3 * 24 * 60):
            Check.objects.create(
                service=service,
                checked_at=now - timedelta(minutes=minutes),
                is_up=minutes != 60,
                status_code=200,
                response_time_ms=300,
            )


def test_services_list_makes_two_queries_per_service(
    api_client, django_assert_num_queries
):
    add_services_with_checks(3)

    # 1 — список сервісів, далі на кожен: остання перевірка й uptime.
    with django_assert_num_queries(1 + 2 * 3):
        response = api_client.get(SERVICES_URL)

    assert response.status_code == 200
    assert len(response.data) == 3


def test_service_fields_come_from_one_last_check_and_uptime(api_client):
    add_services_with_checks(1)

    service = api_client.get(SERVICES_URL).data[0]

    assert service["status"] == "up"
    assert service["response_time_ms"] == 300
    assert service["uptime_7d"] == service["uptime"]["7d"] == 66.67
    assert service["uptime"]["24h"] == 50.0


def test_service_without_checks(api_client, service):
    data = api_client.get(SERVICES_URL).data[0]

    assert data["status"] == "unknown"
    assert data["response_time_ms"] is None
    assert data["last_checked_at"] is None
    assert data["uptime_7d"] is None
