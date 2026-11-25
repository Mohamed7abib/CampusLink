from datetime import timedelta

from django.urls import reverse
from django.utils.formats import date_format
from django.utils import timezone

from notifications.models import Notification
from notifications.services import create_notification

from .models import EventRegistration


def _event_url(event):
    return reverse("events:detail", kwargs={"event_id": event.pk})


def notify_registration(registration):
    waitlisted = registration.status == EventRegistration.Status.WAITLISTED
    title = (
        "Added to event waitlist"
        if waitlisted
        else "Event registration confirmed"
    )
    message = (
        f"You are on the waitlist for {registration.event.title}."
        if waitlisted
        else f"Your registration for {registration.event.title} is confirmed."
    )
    return create_notification(
        registration.student,
        Notification.Type.EVENT_REGISTRATION,
        title,
        message,
        _event_url(registration.event),
    )


def notify_registration_cancelled(registration):
    return create_notification(
        registration.student,
        Notification.Type.EVENT_REGISTRATION_CANCELLED,
        "Event registration cancelled",
        f"Your registration for {registration.event.title} was cancelled.",
        _event_url(registration.event),
    )


def notify_waitlist_promoted(registration):
    return create_notification(
        registration.student,
        Notification.Type.EVENT_WAITLIST_PROMOTED,
        "You have been promoted from the waitlist",
        f"A place is now available for {registration.event.title}.",
        _event_url(registration.event),
    )


def notify_event_cancelled(event):
    registrations = event.registrations.filter(
        status__in=[
            EventRegistration.Status.REGISTERED,
            EventRegistration.Status.WAITLISTED,
        ]
    ).select_related("student")
    return [
        create_notification(
            registration.student,
            Notification.Type.EVENT_CANCELLED,
            f"Event cancelled: {event.title}",
            f"{event.title} has been cancelled by the organizer.",
            _event_url(event),
        )
        for registration in registrations
    ]


def notify_event_updated(event, changes):
    change_text = ", ".join(changes)
    registrations = event.registrations.filter(
        status__in=[
            EventRegistration.Status.REGISTERED,
            EventRegistration.Status.WAITLISTED,
        ]
    ).select_related("student")
    return [
        create_notification(
            registration.student,
            Notification.Type.EVENT_UPDATED,
            f"Event updated: {event.title}",
            f"{event.title} changed: {change_text}.",
            _event_url(event),
        )
        for registration in registrations
    ]


def notify_upcoming_event_reminders(now=None):
    from .models import Event

    now = now or timezone.now()
    events = Event.objects.filter(
        status=Event.Status.PUBLISHED,
        start_at__gt=now,
        start_at__lte=now + timedelta(hours=24),
    ).prefetch_related("registrations__student")
    sent_count = 0
    for event in events:
        related_url = _event_url(event)
        for registration in event.registrations.all():
            if registration.status != EventRegistration.Status.REGISTERED:
                continue
            start_text = date_format(event.start_at, "N j, Y \\a\\t P")
            _, created = Notification.objects.get_or_create(
                recipient=registration.student,
                notification_type=Notification.Type.EVENT_REMINDER,
                title=f"Upcoming event: {event.title}",
                message=(
                    f"{event.title} starts on "
                    f"{start_text}."
                ),
                related_url=related_url,
            )
            sent_count += int(created)
    return sent_count
