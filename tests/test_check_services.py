import logging
from datetime import timedelta
from types import SimpleNamespace

import pytest
import requests
from django.core.management import call_command

from monitoring.management.commands import check_services
from monitoring.models import Check, Service


def fake_response(status_code, ms=250):
    return SimpleNamespace(status_code=status_code, elapsed=timedelta(milliseconds=ms))


@pytest.fixture
def fake_web(monkeypatch):
    """Підміняє requests.get у команді.

    fake_web.answers[url] — що повернути для адреси (відповідь або помилку);
    за замовчуванням 200. fake_web.calls — адреси, до яких «зверталися».
    """
    web = SimpleNamespace(calls=[], answers={})

    def fake_get(url, **kwargs):
        web.calls.append(url)
        answer = web.answers.get(url, fake_response(200))
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(check_services.requests, "get", fake_get)
    return web


def test_working_service_is_saved_as_up(service, fake_web):
    fake_web.answers[service.url] = fake_response(200, ms=321)

    call_command("check_services")

    check = Check.objects.get(service=service)
    assert check.is_up is True
    assert check.status_code == 200
    assert check.response_time_ms == 321


def test_server_error_is_saved_as_down(service, fake_web, caplog):
    fake_web.answers[service.url] = fake_response(503)

    with caplog.at_level(logging.WARNING):
        call_command("check_services")

    check = Check.objects.get(service=service)
    assert check.is_up is False
    assert check.status_code == 503
    assert "повернув помилку сервера 503" in caplog.text


def test_client_error_means_site_responds(service, fake_web):
    fake_web.answers[service.url] = fake_response(404)

    call_command("check_services")

    assert Check.objects.get(service=service).is_up is True


def test_network_error_is_saved_as_down_and_other_services_are_checked(
    service, fake_web
):
    other = Service.objects.create(
        name="monobank", slug="mono", url="https://monobank.ua"
    )
    fake_web.answers[service.url] = requests.ConnectionError("no route")

    call_command("check_services")

    failed = Check.objects.get(service=service)
    assert failed.is_up is False
    assert failed.status_code is None
    assert failed.response_time_ms is None
    assert Check.objects.get(service=other).is_up is True


def test_inactive_services_are_not_checked(service, fake_web):
    service.is_active = False
    service.save()

    call_command("check_services")

    assert fake_web.calls == []
    assert Check.objects.count() == 0


def test_summary_is_logged(service, fake_web, caplog):
    fake_web.answers[service.url] = fake_response(500)

    with caplog.at_level(logging.INFO):
        call_command("check_services")

    assert "Перевірено сервісів: 1, не працює: 1" in caplog.text
