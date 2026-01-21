from django.contrib import admin
from django.urls import path, include
from crm import views as crm_views

urlpatterns = [
    path("admin/", admin.site.urls),

    # Main pages
    path("", crm_views.dashboard, name="dashboard"),
    path("department/<int:department_id>/", crm_views.department_view, name="department_view"),
    path("calendar/", crm_views.calendar_view, name="calendar_view"),
    path("mining/", crm_views.mining_intel, name="mining_intel"),

    # Calendar API (FullCalendar)
    path("api/events/", crm_views.events_feed, name="events_feed"),
    path("api/events/create/", crm_views.event_create, name="event_create"),
    path("api/events/<int:event_id>/update/", crm_views.event_update, name="event_update"),
    path("api/events/<int:event_id>/delete/", crm_views.event_delete, name="event_delete"),

    # ✅ Django auth (login / logout / password reset)
    path("accounts/", include("django.contrib.auth.urls")),
]
