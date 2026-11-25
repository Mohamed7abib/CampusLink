from datetime import timedelta

from django.contrib import messages
from django.contrib.admin.models import LogEntry
from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from analytics.services import parse_period, platform_analytics
from clubs.models import Club, ClubApplication
from events.models import Event
from notifications.models import Notification
from organizations.models import OrganizationProfile

from .forms import AccountActionForm, ContentReportForm, ModerationDecisionForm, RoleChangeForm
from .models import AccountSuspension, AdministrativeAuditLog, ContentReport, ModerationAction
from .services import (
    REPORTABLE_MODELS,
    record_audit,
    reportable_object,
    set_content_hidden,
    submit_report,
    target_owner,
)


def _staff_required(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        raise PermissionDenied


def _notify_account_status(user, active):
    Notification.objects.create(
        recipient=user,
        notification_type=Notification.Type.ACCOUNT_STATUS_CHANGED,
        title="Account status updated",
        message=f"Your CampusLink account has been {'activated' if active else 'deactivated'}.",
        related_url="",
    )


@login_required
def admin_dashboard(request):
    _staff_required(request)
    period = parse_period(request.GET)
    data = platform_analytics(period)
    report_cts = [
        ContentType.objects.get_for_model(model)
        for model in REPORTABLE_MODELS.values()
    ]
    data["metrics"].extend([
        {
            "label": "Pending moderation reports",
            "value": ContentReport.objects.filter(status=ContentReport.Status.PENDING).count(),
            "description": "Current moderation queue",
        },
        {
            "label": "Reported events",
            "value": ContentReport.objects.filter(
                content_type__in=report_cts,
                content_type=ContentType.objects.get_for_model(Event),
            ).count(),
            "description": "All event reports",
        },
        {
            "label": "Unverified organizations",
            "value": OrganizationProfile.objects.filter(is_verified=False).count(),
            "description": "Organizations awaiting verification",
        },
    ])
    context = {
        **data,
        "period": period,
        "period_error": period.error,
        "selected_period": request.GET.get("period", period.key),
        "date_from": request.GET.get("date_from", ""),
        "date_to": request.GET.get("date_to", ""),
        "recent_audits": AdministrativeAuditLog.objects.select_related("actor")[:8],
        "recent_admin_actions": LogEntry.objects.select_related("user", "content_type")[:8],
        "pending_reports": ContentReport.objects.filter(
            status__in=[ContentReport.Status.PENDING, ContentReport.Status.UNDER_REVIEW]
        ).count(),
        "quick_links": [
            ("moderation:users", "Manage users"),
            ("moderation:reports", "Review reports"),
            ("moderation:audit", "View audit log"),
            ("admin:clubs_clubapplication_changelist", "Review club applications"),
        ],
    }
    return render(request, "moderation/dashboard.html", context)


@login_required
def user_list(request):
    _staff_required(request)
    users = User.objects.all().order_by("-date_joined")
    query = request.GET.get("q", "").strip()[:100]
    role = request.GET.get("role", "").strip()
    status = request.GET.get("status", "").strip()
    if query:
        users = users.filter(Q(username__icontains=query) | Q(email__icontains=query))
    if role in dict(User.Role.choices):
        users = users.filter(role=role)
    else:
        role = ""
    if status == "active":
        users = users.filter(is_active=True)
    elif status == "inactive":
        users = users.filter(is_active=False)
    else:
        status = ""
    page_obj = Paginator(users, 25).get_page(request.GET.get("page"))
    return render(request, "moderation/users.html", {
        "page_obj": page_obj,
        "users": page_obj.object_list,
        "query": query,
        "selected_role": role,
        "selected_status": status,
        "roles": User.Role.choices,
    })


@login_required
def user_detail(request, user_id):
    _staff_required(request)
    target = get_object_or_404(User, pk=user_id)
    activity = {
        "notifications": target.notifications.count(),
        "club_applications": target.club_applications.count(),
        "memberships": target.membership_requests.count(),
        "event_registrations": target.event_registrations.count(),
    }
    return render(request, "moderation/user_detail.html", {
        "target": target,
        "activity": activity,
        "suspensions": target.suspensions.select_related("actor", "restored_by")[:10],
        "status_form": AccountActionForm(),
        "role_form": RoleChangeForm(initial={"role": target.role}),
    })


def _protect_account(actor, target):
    if target.pk == actor.pk:
        raise PermissionDenied("Administrators cannot change their own account status.")
    if target.is_superuser and not actor.is_superuser:
        raise PermissionDenied("Only a superuser may manage another superuser.")


@login_required
@require_POST
def change_account_status(request, user_id):
    _staff_required(request)
    target = get_object_or_404(User, pk=user_id)
    _protect_account(request.user, target)
    form = AccountActionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Confirm the action and provide a valid reason.")
        return redirect("moderation:user_detail", user_id=target.pk)
    active = request.POST.get("status") == "active"
    target.is_active = active
    target.save(update_fields=["is_active", "updated_at"])
    record_audit(request.user, "ACCOUNT_ACTIVATED" if active else "ACCOUNT_DEACTIVATED", target, form.cleaned_data["reason"])
    _notify_account_status(target, active)
    messages.success(request, f"{target.username} was {'activated' if active else 'deactivated'}.")
    return redirect("moderation:user_detail", user_id=target.pk)


@login_required
@require_POST
def suspend_user(request, user_id):
    _staff_required(request)
    target = get_object_or_404(User, pk=user_id)
    _protect_account(request.user, target)
    form = AccountActionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Provide a reason, duration, and confirmation.")
        return redirect("moderation:user_detail", user_id=target.pk)
    days = form.cleaned_data["duration_days"]
    ends_at = timezone.now() + timedelta(days=days) if days else None
    target.is_active = False
    target.save(update_fields=["is_active", "updated_at"])
    AccountSuspension.objects.create(
        user=target,
        actor=request.user,
        reason=form.cleaned_data["reason"],
        ends_at=ends_at,
    )
    record_audit(
        request.user,
        "ACCOUNT_SUSPENDED",
        target,
        form.cleaned_data["reason"],
        {"duration_days": days},
    )
    _notify_account_status(target, False)
    messages.success(request, f"{target.username} was suspended.")
    return redirect("moderation:user_detail", user_id=target.pk)


@login_required
@require_POST
def restore_user(request, user_id):
    _staff_required(request)
    target = get_object_or_404(User, pk=user_id)
    _protect_account(request.user, target)
    if request.POST.get("confirm") != "on":
        messages.error(request, "Confirm the restoration before continuing.")
        return redirect("moderation:user_detail", user_id=target.pk)
    target.is_active = True
    target.save(update_fields=["is_active", "updated_at"])
    AccountSuspension.objects.filter(
        user=target,
        restored_at__isnull=True,
    ).update(restored_at=timezone.now(), restored_by=request.user)
    record_audit(request.user, "ACCOUNT_RESTORED", target, request.POST.get("reason", ""))
    _notify_account_status(target, True)
    messages.success(request, f"{target.username} was restored.")
    return redirect("moderation:user_detail", user_id=target.pk)


@login_required
@require_POST
def change_user_role(request, user_id):
    _staff_required(request)
    if not request.user.is_superuser:
        raise PermissionDenied("Only a superuser may change account roles.")
    target = get_object_or_404(User, pk=user_id)
    if target.is_superuser:
        raise PermissionDenied("Superuser roles are protected.")
    form = RoleChangeForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Confirm the role change and choose a valid role.")
        return redirect("moderation:user_detail", user_id=target.pk)
    previous = target.role
    target.role = form.cleaned_data["role"]
    target.save(update_fields=["role", "updated_at"])
    record_audit(
        request.user,
        "ROLE_CHANGED",
        target,
        f"{previous} to {target.role}",
        {"previous_role": previous, "new_role": target.role},
    )
    messages.success(request, f"{target.username}'s role was updated.")
    return redirect("moderation:user_detail", user_id=target.pk)


@login_required
def report_list(request):
    _staff_required(request)
    reports = ContentReport.objects.select_related(
        "reporter", "assigned_to", "content_type"
    ).order_by("status", "-created_at")
    status = request.GET.get("status", "").strip()
    if status in dict(ContentReport.Status.choices):
        reports = reports.filter(status=status)
    else:
        status = ""
    page_obj = Paginator(reports, 25).get_page(request.GET.get("page"))
    return render(request, "moderation/reports.html", {
        "page_obj": page_obj,
        "reports": page_obj.object_list,
        "statuses": ContentReport.Status.choices,
        "selected_status": status,
    })


@login_required
def report_detail(request, report_id):
    _staff_required(request)
    report = get_object_or_404(
        ContentReport.objects.select_related("reporter", "assigned_to", "content_type"),
        pk=report_id,
    )
    return render(request, "moderation/report_detail.html", {
        "report": report,
        "target": report.content_object,
        "form": ModerationDecisionForm(initial={"action": "start"}),
    })


@login_required
@require_POST
def report_decision(request, report_id):
    _staff_required(request)
    report = get_object_or_404(ContentReport, pk=report_id)
    form = ModerationDecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose a valid moderation action.")
        return redirect("moderation:report_detail", report_id=report.pk)
    action = form.cleaned_data["action"]
    reason = form.cleaned_data["reason"]
    if action in {"hide", "restore"} and not form.cleaned_data["confirm"]:
        messages.error(request, "Confirm the content state change before continuing.")
        return redirect("moderation:report_detail", report_id=report.pk)
    if action == "start":
        report.status = ContentReport.Status.UNDER_REVIEW
        report.assigned_to = request.user
        report.save(update_fields=["status", "assigned_to", "updated_at"])
        record_audit(request.user, "REPORT_ASSIGNED", report.content_object, reason, {"report_id": report.pk})
    elif action in {"hide", "restore"}:
        try:
            set_content_hidden(report, request.user, action == "hide", reason)
        except ValidationError as error:
            messages.error(request, error.message)
            return redirect("moderation:report_detail", report_id=report.pk)
        report.status = ContentReport.Status.RESOLVED
        report.resolution_note = reason
        report.resolved_at = timezone.now()
        report.assigned_to = request.user
        report.save(update_fields=["status", "resolution_note", "resolved_at", "assigned_to", "updated_at"])
    else:
        report.status = (
            ContentReport.Status.RESOLVED
            if action == "resolve"
            else ContentReport.Status.DISMISSED
        )
        report.resolution_note = reason
        report.resolved_at = timezone.now()
        report.assigned_to = request.user
        report.save(update_fields=["status", "resolution_note", "resolved_at", "assigned_to", "updated_at"])
        moderation_action = (
            ModerationAction.Action.RESOLVE
            if action == "resolve"
            else ModerationAction.Action.DISMISS
        )
        ModerationAction.objects.create(
            report=report,
            moderator=request.user,
            action=moderation_action,
            reason=reason,
        )
        record_audit(request.user, moderation_action, report.content_object, reason, {"report_id": report.pk})
    messages.success(request, "Moderation action recorded.")
    return redirect("moderation:report_detail", report_id=report.pk)


@login_required
def audit_log(request):
    _staff_required(request)
    entries = AdministrativeAuditLog.objects.select_related("actor", "content_type")
    page_obj = Paginator(entries, 40).get_page(request.GET.get("page"))
    return render(request, "moderation/audit.html", {
        "page_obj": page_obj,
        "entries": page_obj.object_list,
    })


@login_required
def report_content(request, target_type, object_id):
    target = reportable_object(target_type, object_id)
    if target_owner(target) == request.user:
        raise PermissionDenied("You cannot report your own content.")
    if request.method == "POST":
        form = ContentReportForm(request.POST)
        if form.is_valid():
            submit_report(
                request.user,
                target,
                form.cleaned_data["reason"],
                form.cleaned_data["explanation"],
            )
            messages.success(request, "Your report was submitted for review.")
            return redirect("home")
    else:
        form = ContentReportForm()
    return render(request, "moderation/report_form.html", {
        "target": target,
        "target_type": target_type,
        "form": form,
    })
