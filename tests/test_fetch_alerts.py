import logging
from types import SimpleNamespace

import pytest
import requests
from django.core.management import call_command
from django.core.management.base import CommandError

from monitoring.management.commands import fetch_alerts
from monitoring.models import Alert, AlertLevelPeriod

TOKEN = "test-token-not-real"


def kyiv_alert(alert_id, level="red", started_at="2026-12-01T20:00:00+02:00"):
    return {
        "id": alert_id,
        "location_uid": fetch_alerts.KYIV_CITY_UID,
        "alert_type": "air_raid",
        "alert_level": level,
        "started_at": started_at,
    }


def fake_response(status_code=200, alerts=()):
    return SimpleNamespace(
        status_code=status_code,
        ok=status_code < 400,
        json=lambda: {"alerts": list(alerts)},
    )


@pytest.fixture
def api(monkeypatch, settings):
    settings.ALERTS_IN_UA_TOKEN = TOKEN
    fake = SimpleNamespace(answer=fake_response(), calls=[])

    def fake_get(url, headers=None, **kwargs):
        fake.calls.append(headers)
        if isinstance(fake.answer, Exception):
            raise fake.answer
        return fake.answer

    monkeypatch.setattr(fetch_alerts.requests, "get", fake_get)
    return fake


def test_new_kyiv_alert_is_saved(api):
    api.answer = fake_response(alerts=[kyiv_alert(101, level="yellow")])

    call_command("fetch_alerts")

    alert = Alert.objects.get(external_id="101")
    assert alert.alert_level == "yellow"
    assert alert.finished_at is None
    assert api.calls[0]["Authorization"] == f"Bearer {TOKEN}"
    period = alert.levels.get()
    assert period.level == "yellow"
    assert period.started_at == alert.started_at
    assert period.finished_at is None


def test_alerts_outside_kyiv_are_ignored(api):
    other_region = {**kyiv_alert(102), "location_uid": "14"}
    api.answer = fake_response(alerts=[other_region])

    call_command("fetch_alerts")

    assert Alert.objects.count() == 0


def test_repeated_run_does_not_duplicate_alerts(api):
    api.answer = fake_response(alerts=[kyiv_alert(103)])

    call_command("fetch_alerts")
    call_command("fetch_alerts")

    assert Alert.objects.filter(external_id="103").count() == 1


def test_level_change_is_saved(api):
    api.answer = fake_response(alerts=[kyiv_alert(104, level="yellow")])
    call_command("fetch_alerts")

    api.answer = fake_response(alerts=[kyiv_alert(104, level="red")])
    call_command("fetch_alerts")

    alert = Alert.objects.get(external_id="104")
    assert alert.alert_level == "red"
    yellow, red = alert.levels.all()
    assert yellow.level == "yellow"
    assert yellow.finished_at is not None
    assert red.level == "red"
    assert red.started_at == yellow.finished_at
    assert red.finished_at is None


def test_same_level_does_not_add_period(api):
    api.answer = fake_response(alerts=[kyiv_alert(108, level="yellow")])
    call_command("fetch_alerts")
    call_command("fetch_alerts")

    assert Alert.objects.get(external_id="108").levels.count() == 1


def test_unknown_level_is_treated_as_red(api):
    api.answer = fake_response(alerts=[kyiv_alert(105, level="purple")])

    call_command("fetch_alerts")

    assert Alert.objects.get(external_id="105").alert_level == "red"


def test_alert_missing_from_api_is_finished(api):
    api.answer = fake_response(alerts=[kyiv_alert(106)])
    call_command("fetch_alerts")

    api.answer = fake_response(alerts=[])
    call_command("fetch_alerts")

    alert = Alert.objects.get(external_id="106")
    assert alert.finished_at is not None
    assert not AlertLevelPeriod.objects.filter(
        alert=alert, finished_at__isnull=True
    ).exists()
    assert alert.levels.get().finished_at == alert.finished_at


def test_missing_token_stops_without_request(api, settings):
    settings.ALERTS_IN_UA_TOKEN = ""

    with pytest.raises(CommandError, match="ALERTS_IN_UA_TOKEN"):
        call_command("fetch_alerts")

    assert api.calls == []


@pytest.mark.parametrize(
    "answer, message",
    [
        (fake_response(401), "401"),
        (fake_response(429), "429"),
        (fake_response(500), "500"),
        (requests.ConnectionError("no route"), "Не вдалося звернутися"),
    ],
    ids=["bad-token", "rate-limit", "server-error", "network-error"],
)
def test_api_errors_stop_command_and_keep_data(api, answer, message):
    Alert.objects.create(
        external_id="107", alert_level="red", started_at="2026-12-01T20:00:00+02:00"
    )
    api.answer = answer

    with pytest.raises(CommandError, match=message):
        call_command("fetch_alerts")

    assert Alert.objects.get(external_id="107").finished_at is None


def test_token_is_never_logged(api, caplog):
    api.answer = fake_response(401)

    with caplog.at_level(logging.DEBUG), pytest.raises(CommandError):
        call_command("fetch_alerts")
    api.answer = fake_response(alerts=[kyiv_alert(108)])
    with caplog.at_level(logging.DEBUG):
        call_command("fetch_alerts")

    assert TOKEN not in caplog.text
