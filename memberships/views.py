
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.views.decorators.http import require_POST
from clubs.models import Club, ClubNotification
from .models import MembershipHistory, MembershipNotification, MembershipRequest
from .forms import MembershipApplicationForm, MembershipReviewForm
from notifications.services import (
    notify_department_assigned,
    notify_membership_reviewed,
    notify_membership_submitted,
)
from notifications.models import Notification


@login_required
def join_club(request, slug):
    if request.user.role != "STUDENT":
        messages.error(request, "Only students can join clubs.")
        return redirect("clubs:club_detail", slug=slug)

    club = get_object_or_404(Club, slug=slug, is_active=True)

    membership = MembershipRequest.objects.filter(
        student=request.user,
        club=club,
    ).first()

    if membership:
        messages.info(request, "You have already submitted a request for this club.")
        return redirect("clubs:club_detail", slug=slug)

    form = MembershipApplicationForm(
        request.POST or None,
        club=club,
    )
    if request.method == "POST" and form.is_valid():
        membership = form.save(commit=False)
        membership.student = request.user
        membership.club = club
        membership.first_name = request.user.first_name
        membership.last_name = request.user.last_name
        membership.email = request.user.email
        membership.phone = request.user.phone
        membership.status = MembershipRequest.Status.PENDING
        membership.save()
        MembershipHistory.objects.create(
            membership_request=membership,
            status=MembershipRequest.Status.PENDING,
            changed_by=request.user,
            department=membership.department,
        )
        MembershipNotification.objects.create(
            recipient=request.user,
            club=club,
            membership_request=membership,
            kind="SUBMITTED",
            message=f"Your membership request for {club.name} was submitted.",
        )
        notify_membership_submitted(membership)
        ClubNotification.objects.create(
            club=club,
            title="New membership request",
            message=f"{request.user.get_full_name() or request.user.username} submitted a membership request.",
        )
        messages.success(
            request,
            "Your membership application has been submitted."
        )
        return redirect("clubs:club_detail", slug=slug)

    return render(
        request,
        "memberships/apply.html",
        {"club": club, "form": form},
    )


@login_required
def my_memberships(request):
    memberships = MembershipRequest.objects.filter(
        student=request.user
    ).select_related("club", "department", "reviewed_by").prefetch_related(
        "history"
    )
    notifications = Notification.objects.filter(
        recipient=request.user
    )[:10]

    return render(
        request,
        "memberships/my_memberships.html",
        {"memberships": memberships, "notifications": notifications}
    )


@login_required
@require_POST
def delete_membership_request(request, request_id):
    membership_request = get_object_or_404(
        MembershipRequest.objects.select_related("club"),
        pk=request_id,
        student=request.user,
    )
    club_slug = membership_request.club.slug
    was_approved = membership_request.status == MembershipRequest.Status.APPROVED
    if was_approved:
        MembershipHistory.objects.create(
            membership_request=membership_request,
            status=MembershipRequest.Status.LEFT,
            changed_by=request.user,
            department=membership_request.department,
            notes="Member left the club.",
        )
    membership_request.delete()

    if was_approved:
        messages.success(request, "You have left the club.")
    else:
        messages.success(request, "Your membership request was deleted.")

    if request.POST.get("return_to") == "club":
        return redirect("clubs:club_detail", slug=club_slug)
    return redirect("memberships:my_memberships")


@login_required
def manage_membership_requests(request, slug):
    club = _get_managed_club(request, slug)
    status = request.GET.get("status", "").strip()
    query = request.GET.get("q", "").strip()
    department_id = request.GET.get("department", "").strip()
    membership_requests = club.membership_requests.select_related(
        "student", "department", "reviewed_by"
    ).prefetch_related("history")
    if status:
        membership_requests = membership_requests.filter(status=status)
    if query:
        membership_requests = membership_requests.filter(
            Q(student__username__icontains=query)
            | Q(student__first_name__icontains=query)
            | Q(student__last_name__icontains=query)
            | Q(email__icontains=query)
        )
    if department_id.isdigit():
        membership_requests = membership_requests.filter(department_id=department_id)

    return render(
        request,
        "memberships/manage_requests.html",
        {
            "club": club,
            "membership_requests": membership_requests,
            "departments": club.departments.filter(status="ACTIVE"),
            "status_choices": MembershipRequest.Status.choices,
            "selected_status": status,
            "query": query,
            "selected_department": department_id,
        }
    )


@login_required
@require_POST
def review_membership_request(request, slug, request_id):
    club = _get_managed_club(request, slug)
    membership_request = get_object_or_404(
        MembershipRequest.objects.select_related("student", "department"),
        pk=request_id,
        club=club,
        status=MembershipRequest.Status.PENDING,
    )

    decisions = {
        "approve": MembershipRequest.Status.APPROVED,
        "reject": MembershipRequest.Status.REJECTED,
    }
    status = decisions.get(request.POST.get("action"))
    if status is None:
        messages.error(request, "Choose whether to approve or reject the request.")
        return redirect(
            "memberships:manage_membership_requests",
            slug=club.slug,
        )
    existing_department = membership_request.department

    form = MembershipReviewForm(
        request.POST,
        instance=membership_request,
        club=club,
    )
    if not form.is_valid():
        messages.error(request, "The selected department or notes are invalid.")
        return redirect(
            "memberships:manage_membership_requests",
            slug=club.slug,
        )
    with transaction.atomic():
        membership_request = form.save(commit=False)
        if not request.POST.get("department"):
            membership_request.department = existing_department
        membership_request.status = status
        membership_request.reviewed_by = request.user
        membership_request.reviewed_at = timezone.now()
        membership_request.save()
        MembershipHistory.objects.create(
            membership_request=membership_request,
            status=status,
            changed_by=request.user,
            department=membership_request.department,
            notes=membership_request.admin_notes,
        )
        MembershipNotification.objects.get_or_create(
            recipient=membership_request.student,
            club=club,
            membership_request=membership_request,
            kind=status,
            defaults={
                "message": (
                    f"Your membership request for {club.name} was "
                    f"{status.lower()}."
                )
            },
        )
        notify_membership_reviewed(membership_request, status)
        department_changed = membership_request.department_id != (
            existing_department.pk if existing_department else None
        )
        if department_changed or (
            status == MembershipRequest.Status.APPROVED
            and membership_request.department_id
        ):
            notify_department_assigned(membership_request)
    messages.success(
        request,
        f"Membership request {status.lower()}."
    )
    return redirect(
        "memberships:manage_membership_requests",
        slug=club.slug,
    )


def _get_managed_club(request, slug):
    club = get_object_or_404(
        Club.objects.select_related("application"),
        slug=slug,
        is_active=True,
    )
    if club.account_id != request.user.pk:
        raise PermissionDenied
    return club