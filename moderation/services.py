from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from clubs.models import Club, ClubPost
from events.models import Event
from notifications.models import Notification
from notifications.services import create_notification
from organizations.models import OrganizationProfile, SponsorshipOpportunity

from .models import AdministrativeAuditLog, ContentReport, ModerationAction


REPORTABLE_MODELS = {
    "club": Club,
    "event": Event,
    "organization": OrganizationProfile,
    "opportunity": SponsorshipOpportunity,
    "post": ClubPost,
}


def reportable_object(target_type, object_id):
    model = REPORTABLE_MODELS.get(target_type)
    if model is None:
        raise ValidationError("This content type cannot be reported.")
    return model.objects.get(pk=object_id)


def target_owner(target):
    if isinstance(target, (Club,)):
        return target.account
    if isinstance(target, Event):
        return target.club.account
    if isinstance(target, OrganizationProfile):
        return target.owner
    if isinstance(target, SponsorshipOpportunity):
        return target.organization.owner
    if isinstance(target, ClubPost):
        return target.club.account
    return None


def record_audit(actor, action, target=None, reason="", metadata=None):
    content_type = ContentType.objects.get_for_model(target) if target else None
    return AdministrativeAuditLog.objects.create(
        actor=actor,
        action=action,
        reason=reason,
        content_type=content_type,
        object_id=target.pk if target else None,
        metadata=metadata or {},
    )


def notify_content_owner(target, hidden):
    owner = target_owner(target)
    if owner is None:
        return None
    state = "hidden" if hidden else "restored"
    return create_notification(
        owner,
        Notification.Type.CONTENT_MODERATION,
        f"Your content was {state}",
        f"Your {target.__class__._meta.verbose_name} was {state} by a moderator.",
        reverse("analytics:dashboard"),
    )


def set_content_hidden(report, moderator, hidden, reason):
    target = report.content_object
    if target is None or not hasattr(target, "is_hidden"):
        raise ValidationError("This content cannot be hidden or restored.")
    if target.is_hidden == hidden:
        return None
    target.is_hidden = hidden
    target.save(update_fields=["is_hidden"])
    action = ModerationAction.Action.HIDE if hidden else ModerationAction.Action.RESTORE
    ModerationAction.objects.create(
        report=report,
        moderator=moderator,
        action=action,
        reason=reason,
    )
    record_audit(
        moderator,
        action,
        target,
        reason,
        {"report_id": report.pk},
    )
    notify_content_owner(target, hidden)
    return target


def submit_report(reporter, target, reason, explanation):
    content_type = ContentType.objects.get_for_model(target)
    report = ContentReport.objects.create(
        reporter=reporter,
        content_type=content_type,
        object_id=target.pk,
        reason=reason,
        explanation=explanation,
    )
    record_audit(
        reporter,
        "REPORT_SUBMITTED",
        target,
        reason,
        {"report_id": report.pk},
    )
    return report
