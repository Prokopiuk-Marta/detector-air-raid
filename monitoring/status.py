from datetime import timedelta

from django.db.models import Max
from django.utils import timezone

from .models import Alert, Check, Service

STALE_AFTER = timedelta(minutes=15)


def current_alert():
    """Рівень активної тривоги і її початок."""
    active = Alert.objects.filter(finished_at__isnull=True)
    if not active.exists():
        return None, None
    level = "red" if active.filter(alert_level="red").exists() else "yellow"
    since = active.order_by("started_at").first().started_at
    return level, since


def services_down():
    """Слаги активних сервісів, у яких остання перевірка невдала."""
    down = []
    for service in Service.objects.filter(is_active=True):
        last_check = service.checks.first()
        if last_check is not None and not last_check.is_up:
            down.append(service.slug)
    return down


def current_status():
    level, since = current_alert()
    last_check_at = Check.objects.aggregate(last=Max("checked_at"))["last"]
    stale = last_check_at is None or timezone.now() - last_check_at > STALE_AFTER
    return {
        "alert": level,
        "alert_since": since,
        "services_down": services_down(),
        "last_check_at": last_check_at,
        "stale": stale,
    }
