from django.urls import reverse

from .models import Notification


def create_notification(
    recipient,
    notification_type,
    title,
    message,
    related_url="",
):
    if recipient is None:
        return None
    return Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=title,
        message=message,
        related_url=related_url,
    )


def notify_application_submitted(application):
    return create_notification(
        application.submitted_by,
        Notification.Type.CLUB_APPLICATION_SUBMITTED,
        "Club application submitted",
        f"Your application for {application.name} was submitted.",
        reverse("clubs:my_applications"),
    )


def notify_application_status(application, status):
    notification_types = {
        "APPROVED": Notification.Type.CLUB_APPLICATION_APPROVED,
        "REJECTED": Notification.Type.CLUB_APPLICATION_REJECTED,
        "CHANGES_REQUESTED": Notification.Type.CLUB_APPLICATION_CHANGES_REQUESTED,
    }
    labels = {
        "APPROVED": "approved",
        "REJECTED": "rejected",
        "CHANGES_REQUESTED": "returned with requested changes",
    }
    if status not in notification_types:
        return None
    return create_notification(
        application.submitted_by,
        notification_types[status],
        f"Club application {labels[status]}",
        f"Your application for {application.name} was {labels[status]}.",
        reverse("clubs:my_applications"),
    )


def notify_membership_submitted(membership):
    notifications = [
        create_notification(
            membership.student,
            Notification.Type.MEMBERSHIP_REQUEST_SUBMITTED,
            "Membership request submitted",
            f"Your membership request for {membership.club.name} was submitted.",
            reverse("memberships:my_memberships"),
        )
    ]
    manager_notification = _notify_membership_manager(membership)
    if manager_notification:
        notifications.append(manager_notification)
    return notifications


def _notify_membership_manager(membership):
    manager = membership.club.account
    if manager is None or manager.pk == membership.student_id:
        return None
    return create_notification(
        manager,
        Notification.Type.MEMBERSHIP_REQUEST_SUBMITTED,
        "New membership request",
        (
            f"{membership.student.get_full_name() or membership.student.username} "
            f"requested to join {membership.club.name}."
        ),
        reverse(
            "memberships:manage_membership_requests",
            kwargs={"slug": membership.club.slug},
        ),
    )


def notify_membership_reviewed(membership, status):
    label = status.lower()
    notification_type = {
        "APPROVED": Notification.Type.MEMBERSHIP_APPROVED,
        "REJECTED": Notification.Type.MEMBERSHIP_REJECTED,
    }[status]
    return create_notification(
        membership.student,
        notification_type,
        f"Membership request {label}",
        f"Your membership request for {membership.club.name} was {label}.",
        reverse("memberships:my_memberships"),
    )


def notify_department_assigned(membership):
    department_name = membership.department.name if membership.department else "the club"
    return create_notification(
        membership.student,
        Notification.Type.DEPARTMENT_ASSIGNED,
        "Department assignment updated",
        f"You have been assigned to {department_name} in {membership.club.name}.",
        reverse("memberships:my_memberships"),
    )


def notify_club_announcement(club, content):
    from clubs.models import ClubFollow

    return [
        create_notification(
            follow.user,
            Notification.Type.CLUB_ANNOUNCEMENT,
            f"New announcement from {club.name}",
            content,
            reverse("clubs:club_detail", kwargs={"slug": club.slug}),
        )
        for follow in ClubFollow.objects.filter(club=club).select_related("user")
    ]
