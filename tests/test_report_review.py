import pytest
from django.urls import reverse

from monitoring.models import PowerReport

LIST_URL = reverse("power-report-list")


def detail_url(report_id):
    return reverse("power-report-detail", args=[report_id])


def test_new_report_is_pending(user_client):
    response = user_client.post(LIST_URL, {"group": "3.1"}, format="json")

    assert response.status_code == 201
    assert response.data["status"] == "pending"


def test_user_cannot_set_status_when_creating(user_client):
    payload = {"group": "3.1", "status": "confirmed"}

    response = user_client.post(LIST_URL, payload, format="json")

    assert response.status_code == 201
    assert PowerReport.objects.get().status == "pending"


@pytest.mark.parametrize("new_status", ["confirmed", "rejected"])
def test_admin_reviews_report(staff_client, report, new_status):
    response = staff_client.patch(
        detail_url(report.id), {"status": new_status}, format="json"
    )

    assert response.status_code == 200
    assert response.data["status"] == new_status
    report.refresh_from_db()
    assert report.status == new_status


def test_guest_cannot_review_report(api_client, report):
    response = api_client.patch(
        detail_url(report.id), {"status": "confirmed"}, format="json"
    )

    assert response.status_code == 401
    report.refresh_from_db()
    assert report.status == "pending"


def test_user_cannot_review_own_report(user_client, report):
    response = user_client.patch(
        detail_url(report.id), {"status": "confirmed"}, format="json"
    )

    assert response.status_code == 403
    report.refresh_from_db()
    assert report.status == "pending"


def test_unknown_status_returns_400(staff_client, report):
    response = staff_client.patch(
        detail_url(report.id), {"status": "maybe"}, format="json"
    )

    assert response.status_code == 400
    assert "status" in response.data["error"]["details"]
    report.refresh_from_db()
    assert report.status == "pending"


def test_missing_status_returns_400(staff_client, report):
    response = staff_client.patch(detail_url(report.id), {}, format="json")

    assert response.status_code == 400
    assert "status" in response.data["error"]["details"]


def test_review_of_missing_report_returns_404(staff_client):
    response = staff_client.patch(
        detail_url(99999), {"status": "confirmed"}, format="json"
    )

    assert response.status_code == 404
