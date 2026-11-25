from django.urls import path

from . import views

app_name = "events"

urlpatterns = [
    path("", views.discover_events, name="discover"),
    path("my-registrations/", views.my_registrations, name="my_registrations"),
    path("manage/", views.manage_events, name="manage"),
    path("manage/create/", views.create_event, name="create"),
    path("manage/<int:event_id>/edit/", views.edit_event, name="edit"),
    path("manage/<int:event_id>/delete/", views.delete_event, name="delete"),
    path("manage/<int:event_id>/publish/", views.publish_event, name="publish"),
    path("manage/<int:event_id>/cancel/", views.cancel_event, name="cancel"),
    path(
        "manage/<int:event_id>/participants/",
        views.participants,
        name="participants",
    ),
    path(
        "manage/<int:event_id>/participants.csv",
        views.export_participants,
        name="export_participants",
    ),
    path(
        "manage/<int:event_id>/participants/attendance/",
        views.mark_attendance,
        name="mark_attendance",
    ),
    path(
        "manage/<int:event_id>/check-in/",
        views.check_in,
        name="check_in",
    ),
    path(
        "registrations/<int:registration_id>/token/",
        views.registration_token,
        name="registration_token",
    ),
    path("<int:event_id>/register/", views.register_for_event, name="register"),
    path("<int:event_id>/cancel-registration/", views.cancel_registration, name="cancel_registration"),
    path("<int:event_id>/", views.event_detail, name="detail"),
]
