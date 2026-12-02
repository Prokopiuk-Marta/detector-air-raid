from django.urls import path

from . import views

urlpatterns = [
    path("status/", views.StatusView.as_view(), name="status"),
    path("status/", views.StatusView.as_view(), name="status"),
    path("services/", views.ServiceListView.as_view(), name="service-list"),
    path("services/", views.ServiceListView.as_view(), name="service-list"
    ),
    path(
        "services/<slug:slug>/",
        views.ServiceDetailView.as_view(),
        name="service-detail",
    ),
    path(
        "services/<slug:slug>/timeline/",
        views.ServiceTimelineView.as_view(),
        name="service-timeline",
    ),
    path(
        "services/<slug:slug>/stats/",
        views.ServiceStatsView.as_view(),
        name="service-stats",
    ),
    path("outages/", views.PowerOutageListView.as_view(), name="outage-list"),
    path(
        "outages/<int:pk>/",
        views.PowerOutageDetailView.as_view(),
        name="outage-detail",
    ),
    path("incidents/", views.IncidentListView.as_view(), name="incident-list"),
    path(
        "incidents/<int:pk>/",
        views.IncidentDetailView.as_view(),
        name="incident-detail",
    ),
    path("alerts/", views.AlertListView.as_view(), name="alert-list"),
    path(
        "power-reports/", views.PowerReportListView.as_view(), name="power-report-list"
    ),
    path(
        "power-reports/<int:pk>/",
        views.PowerReportDetailView.as_view(),
        name="power-report-detail",
    ),
]
