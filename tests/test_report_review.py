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
    payload = {"group": "3.1", "status": "approved"}

    response = user_client.post(LIST_URL, payload, format="json")

    assert response.status_code == 201
    assert PowerReport.objects.get().status == "pending"


@pytest.mark.parametrize("new_status", ["approved", "rejected"])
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
        detail_url(report.id), {"status": "approved"}, format="json"
    )

    assert response.status_code == 401
    report.refresh_from_db()
    assert report.status == "pending"


def test_user_cannot_review_own_report(user_client, report):
    response = user_client.patch(
        detail_url(report.id), {"status": "approved"}, format="json"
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
        detail_url(99999), {"status": "approved"}, format="json"
    )

    assert response.status_code == 404




def test_review_changes_only_status(staff_client, report):
    payload = {"status": "approved", "group": "6.2", "comment": "Змінено"}

    response = staff_client.patch(detail_url(report.id), payload, format="json")

    assert response.status_code == 200
    report.refresh_from_db()
    assert report.status == "approved"
    assert report.group == "2.1"
    assert report.comment == "З 18:00"


def test_admin_filters_reports_by_status(staff_client, user, other_user):
    PowerReport.objects.create(user=user, group="1.1")
    PowerReport.objects.create(user=other_user, group="2.2", status="approved")
    PowerReport.objects.create(user=user, group="3.1", status="rejected")

    response = staff_client.get(LIST_URL, {"status": "pending"})

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"][0]["status"] == "pending"


def test_user_filter_by_status_shows_only_own_reports(user_client, user, other_user):
    PowerReport.objects.create(user=user, group="1.1", status="approved")
    PowerReport.objects.create(user=other_user, group="2.2", status="approved")

    response = user_client.get(LIST_URL, {"status": "approved"})

    assert response.data["count"] == 1
    assert response.data["results"][0]["user"] == user.username


def test_unknown_status_filter_returns_400(staff_client):
    response = staff_client.get(LIST_URL, {"status": "maybe"})

    assert response.status_code == 400
    assert "status" in response.data["error"]["details"]

def test_new_report_is_not_reviewed(user_client):
    response = user_client.post(LIST_URL, {"group": "3.1"}, format="json")

    assert response.status_code == 201
    assert response.data["reviewed_at"] is None


def test_admin_review_sets_reviewed_at(staff_client, report):
    response = staff_client.patch(
        detail_url(report.id), {"status": "approved"}, format="json"
    )

    assert response.status_code == 200
    assert response.data["reviewed_at"] is not None
    report.refresh_from_db()
    assert report.reviewed_at is not None


def test_back_to_pending_clears_reviewed_at(staff_client, report):
    staff_client.patch(detail_url(report.id), {"status": "approved"}, format="json")

    response = staff_client.patch(
        detail_url(report.id), {"status": "pending"}, format="json"
    )

    assert response.status_code == 200
    assert response.data["reviewed_at"] is None


def test_user_cannot_set_reviewed_at_when_creating(user_client):
    payload = {"group": "3.1", "reviewed_at": "2026-12-01T10:00:00Z"}

    response = user_client.post(LIST_URL, payload, format="json")

    assert response.status_code == 201
    assert PowerReport.objects.get().reviewed_at is None



@pytest.mark.parametrize("new_status", ["approved", "rejected"])
def test_user_cannot_delete_reviewed_report(user_client, report, new_status):
    report.status = new_status
    report.save()

    response = user_client.delete(detail_url(report.id))

    assert response.status_code == 409
    assert PowerReport.objects.filter(id=report.id).exists()


def test_staff_deletes_reviewed_report(staff_client, report):
    report.status = "approved"
    report.save()

    response = staff_client.delete(detail_url(report.id))

    assert response.status_code == 204
    assert not PowerReport.objects.filter(id=report.id).exists()

