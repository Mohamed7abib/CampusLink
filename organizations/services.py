from django.urls import reverse

from notifications.models import Notification
from notifications.services import create_notification


def _notify(user, notification_type, title, message, url_name, **kwargs):
    return create_notification(
        user,
        notification_type,
        title,
        message,
        reverse(url_name, kwargs=kwargs),
    )


def notify_application_submitted(application):
    return _notify(
        application.opportunity.organization.owner,
        Notification.Type.SPONSORSHIP_APPLICATION_SUBMITTED,
        "New sponsorship application",
        f"{application.club.name} applied for {application.opportunity.title}.",
        "organizations:application_detail",
        application_id=application.pk,
    )


def notify_application_status(application):
    return _notify(
        application.club.account,
        Notification.Type.SPONSORSHIP_APPLICATION_STATUS,
        f"Application {application.get_status_display().lower()}",
        f"Your application for {application.opportunity.title} is now {application.get_status_display().lower()}.",
        "organizations:my_applications",
    )


def notify_partnership_received(request):
    return _notify(
        request.receiving_organization.owner,
        Notification.Type.PARTNERSHIP_REQUEST_RECEIVED,
        "New partnership request",
        f"{request.requester_name} sent you a partnership proposal.",
        "organizations:partnership_detail",
        request_id=request.pk,
    )


def notify_partnership_decision(request):
    recipient = request.requesting_organization.owner if request.requesting_organization_id else request.requesting_club.account
    return _notify(
        recipient,
        Notification.Type.PARTNERSHIP_REQUEST_DECISION,
        f"Partnership request {request.get_status_display().lower()}",
        f"Your partnership request '{request.subject}' was {request.get_status_display().lower()}.",
        "organizations:partnership_detail",
        request_id=request.pk,
    )
