from django.contrib import messages
from django.http import FileResponse, Http404
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from pathlib import Path
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from clubs.models import Club

from .forms import (
    ApplicationReviewForm,
    OrganizationProfileForm,
    PartnershipRequestForm,
    SponsorshipApplicationForm,
    SponsorshipOpportunityForm,
)
from .models import (
    OrganizationProfile,
    PartnershipRequest,
    SponsorshipApplication,
    SponsorshipOpportunity,
)
from .services import (
    notify_application_status,
    notify_application_submitted,
    notify_partnership_decision,
    notify_partnership_received,
)


def _organization(request, allowed_types=None):
    if not request.user.is_authenticated or request.user.role not in {
        User.Role.SPONSOR,
        User.Role.PARTNER,
    }:
        raise PermissionDenied
    organization, _ = OrganizationProfile.objects.get_or_create(
        owner=request.user,
        defaults={
            "name": request.user.get_full_name() or request.user.username,
            "description": "",
            "organization_type": request.user.role,
            "contact_email": request.user.email,
        },
    )
    if allowed_types and organization.organization_type not in allowed_types:
        raise PermissionDenied
    return organization


def _managed_club(request):
    if request.user.role != User.Role.CLUB:
        raise PermissionDenied
    return get_object_or_404(Club, account=request.user, is_active=True)


def organization_profile(request, slug):
    organization = get_object_or_404(OrganizationProfile, slug=slug, is_hidden=False)
    return render(request, "organizations/profile.html", {"organization": organization})


@login_required
def dashboard(request):
    organization = _organization(request)
    if request.method == "POST":
        form = OrganizationProfileForm(request.POST, request.FILES, instance=organization)
        if form.is_valid():
            form.save()
            messages.success(request, "Organization profile updated.")
            return redirect("organizations:dashboard")
    else:
        form = OrganizationProfileForm(instance=organization)

    opportunities = organization.opportunities.all()
    applications = SponsorshipApplication.objects.filter(
        opportunity__organization=organization,
    ).select_related("club", "opportunity")
    sent_requests = PartnershipRequest.objects.filter(
        requesting_organization=organization,
    ).select_related("receiving_organization")
    received_requests = PartnershipRequest.objects.filter(
        receiving_organization=organization,
    ).select_related("requesting_organization", "requesting_club")
    return render(
        request,
        "organizations/dashboard.html",
        {
            "organization": organization,
            "form": form,
            "opportunities": opportunities[:5],
            "published_opportunities": opportunities.filter(status=SponsorshipOpportunity.Status.PUBLISHED).count(),
            "total_applications": applications.count(),
            "pending_applications": applications.filter(status=SponsorshipApplication.Status.PENDING).count(),
            "recent_applications": applications.order_by("-submitted_at")[:5],
            "sent_requests": sent_requests[:5],
            "received_requests": received_requests[:5],
            "accepted_partnerships": received_requests.filter(status=PartnershipRequest.Status.ACCEPTED).count()
            + sent_requests.filter(status=PartnershipRequest.Status.ACCEPTED).count(),
        },
    )


def discover_opportunities(request):
    opportunities = SponsorshipOpportunity.objects.filter(
        status=SponsorshipOpportunity.Status.PUBLISHED,
        application_deadline__gt=timezone.now(),
        is_hidden=False,
    ).select_related("organization")
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    organization_id = request.GET.get("organization", "").strip()
    if query:
        opportunities = opportunities.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if category:
        opportunities = opportunities.filter(category=category)
    if organization_id.isdigit():
        opportunities = opportunities.filter(organization_id=organization_id)
    page_obj = Paginator(opportunities, 9).get_page(request.GET.get("page"))
    return render(
        request,
        "organizations/opportunities.html",
        {
            "page_obj": page_obj,
            "opportunities": page_obj.object_list,
            "query": query,
            "selected_category": category,
            "selected_organization": organization_id,
            "categories": SponsorshipOpportunity.objects.filter(status=SponsorshipOpportunity.Status.PUBLISHED, is_hidden=False).values_list("category", flat=True).distinct().order_by("category"),
            "organizations": OrganizationProfile.objects.filter(is_hidden=False, opportunities__status=SponsorshipOpportunity.Status.PUBLISHED, opportunities__is_hidden=False).distinct().order_by("name"),
        },
    )


def opportunity_detail(request, opportunity_id):
    opportunity = get_object_or_404(
        SponsorshipOpportunity.objects.select_related("organization"),
        pk=opportunity_id,
        is_hidden=False,
    )
    if (
        opportunity.status != SponsorshipOpportunity.Status.PUBLISHED
        and (
            not request.user.is_authenticated
            or opportunity.organization.owner_id != request.user.pk
        )
    ):
        raise PermissionDenied
    application = None
    if request.user.is_authenticated and request.user.role == User.Role.CLUB:
        club = Club.objects.filter(account=request.user).first()
        if club:
            application = opportunity.applications.filter(club=club).first()
    return render(request, "organizations/opportunity_detail.html", {"opportunity": opportunity, "application": application})


@login_required
def create_opportunity(request):
    organization = _organization(request, {OrganizationProfile.OrganizationType.SPONSOR})
    form = SponsorshipOpportunityForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        opportunity = form.save(commit=False)
        opportunity.organization = organization
        opportunity.save()
        messages.success(request, "Sponsorship opportunity saved as a draft.")
        return redirect("organizations:manage_opportunities")
    return render(request, "organizations/opportunity_form.html", {"form": form, "heading": "Create opportunity"})


@login_required
def edit_opportunity(request, opportunity_id):
    organization = _organization(request, {OrganizationProfile.OrganizationType.SPONSOR})
    opportunity = get_object_or_404(SponsorshipOpportunity, pk=opportunity_id, organization=organization)
    form = SponsorshipOpportunityForm(request.POST or None, instance=opportunity)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Sponsorship opportunity updated.")
        return redirect("organizations:manage_opportunities")
    return render(request, "organizations/opportunity_form.html", {"form": form, "heading": "Edit opportunity", "opportunity": opportunity})


@login_required
def manage_opportunities(request):
    organization = _organization(request, {OrganizationProfile.OrganizationType.SPONSOR})
    return render(request, "organizations/manage_opportunities.html", {"organization": organization, "opportunities": organization.opportunities.all()})


@login_required
@require_POST
def publish_opportunity(request, opportunity_id):
    organization = _organization(request, {OrganizationProfile.OrganizationType.SPONSOR})
    opportunity = get_object_or_404(SponsorshipOpportunity, pk=opportunity_id, organization=organization)
    if opportunity.application_deadline <= timezone.now():
        messages.error(request, "The application deadline must be in the future.")
    else:
        opportunity.status = SponsorshipOpportunity.Status.PUBLISHED
        opportunity.save(update_fields=["status", "updated_at"])
        messages.success(request, "Opportunity published.")
    return redirect("organizations:manage_opportunities")


@login_required
@require_POST
def close_opportunity(request, opportunity_id):
    organization = _organization(request, {OrganizationProfile.OrganizationType.SPONSOR})
    opportunity = get_object_or_404(SponsorshipOpportunity, pk=opportunity_id, organization=organization)
    opportunity.status = SponsorshipOpportunity.Status.CLOSED
    opportunity.save(update_fields=["status", "updated_at"])
    messages.success(request, "Opportunity closed.")
    return redirect("organizations:manage_opportunities")


@login_required
@require_POST
def delete_opportunity(request, opportunity_id):
    organization = _organization(request, {OrganizationProfile.OrganizationType.SPONSOR})
    opportunity = get_object_or_404(SponsorshipOpportunity, pk=opportunity_id, organization=organization)
    if opportunity.applications.exists():
        messages.error(request, "Opportunities with applications cannot be deleted.")
    else:
        opportunity.delete()
        messages.success(request, "Opportunity deleted.")
    return redirect("organizations:manage_opportunities")


@login_required
def apply_for_opportunity(request, opportunity_id):
    club = _managed_club(request)
    opportunity = get_object_or_404(
        SponsorshipOpportunity,
        pk=opportunity_id,
        status=SponsorshipOpportunity.Status.PUBLISHED,
        application_deadline__gt=timezone.now(),
        is_hidden=False,
    )
    if SponsorshipApplication.objects.filter(club=club, opportunity=opportunity).exists():
        messages.info(request, "Your club already has an application for this opportunity.")
        return redirect("organizations:opportunity_detail", opportunity_id=opportunity.pk)
    form = SponsorshipApplicationForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            application = form.save(commit=False)
            application.club = club
            application.opportunity = opportunity
            application.save()
            notify_application_submitted(application)
        messages.success(request, "Sponsorship application submitted.")
        return redirect("organizations:my_applications")
    return render(request, "organizations/application_form.html", {"form": form, "opportunity": opportunity})


@login_required
def my_applications(request):
    club = _managed_club(request)
    applications = SponsorshipApplication.objects.filter(club=club).select_related("opportunity", "opportunity__organization")
    return render(request, "organizations/my_applications.html", {"club": club, "applications": applications})


@login_required
def application_detail(request, application_id):
    application = get_object_or_404(
        SponsorshipApplication.objects.select_related("club", "opportunity", "opportunity__organization"),
        pk=application_id,
    )
    is_club_owner = application.club.account_id == request.user.pk
    is_org_owner = application.opportunity.organization.owner_id == request.user.pk
    if not (is_club_owner or is_org_owner):
        raise PermissionDenied
    form = ApplicationReviewForm(instance=application) if is_org_owner else None
    return render(request, "organizations/application_detail.html", {"application": application, "review_form": form, "can_review": is_org_owner})


@login_required
@require_POST
def review_application(request, application_id):
    application = get_object_or_404(
        SponsorshipApplication.objects.select_related(
            "club__account",
            "opportunity__organization",
        ),
        pk=application_id,
        opportunity__organization__owner=request.user,
    )
    old_status = application.status
    form = ApplicationReviewForm(request.POST, instance=application)
    if form.is_valid():
        new_status = form.cleaned_data["status"]
        application = form.save()
        if old_status != new_status:
            notify_application_status(application)
        messages.success(request, "Application review saved.")
    else:
        messages.error(request, "Please correct the review form.")
    return redirect("organizations:application_detail", application_id=application.pk)


@login_required
@require_POST
def withdraw_application(request, application_id):
    club = _managed_club(request)
    application = get_object_or_404(SponsorshipApplication, pk=application_id, club=club)
    if application.status not in {SponsorshipApplication.Status.PENDING, SponsorshipApplication.Status.UNDER_REVIEW}:
        messages.error(request, "This application can no longer be withdrawn.")
    else:
        application.status = SponsorshipApplication.Status.WITHDRAWN
        application.save(update_fields=["status", "updated_at"])
        messages.success(request, "Application withdrawn.")
    return redirect("organizations:my_applications")


@login_required
def download_application_document(request, application_id):
    application = get_object_or_404(
        SponsorshipApplication.objects.select_related(
            "club", "opportunity__organization"
        ),
        pk=application_id,
    )
    authorized = (
        application.club.account_id == request.user.pk
        or application.opportunity.organization.owner_id == request.user.pk
    )
    if not authorized:
        raise PermissionDenied
    if not application.supporting_document:
        raise Http404
    filename = Path(application.supporting_document.name).name
    response = FileResponse(
        application.supporting_document.open("rb"),
        as_attachment=True,
        filename=filename,
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
def create_partnership_request(request, organization_id):
    organization = get_object_or_404(
        OrganizationProfile, pk=organization_id, is_hidden=False
    )
    if request.user.role == User.Role.CLUB:
        requester = {"requesting_club": _managed_club(request)}
    elif request.user.role in {User.Role.SPONSOR, User.Role.PARTNER}:
        requester = {"requesting_organization": _organization(request)}
        if requester["requesting_organization"].pk == organization.pk:
            raise PermissionDenied
    else:
        raise PermissionDenied
    form = PartnershipRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        partnership = form.save(commit=False)
        partnership.receiving_organization = organization
        for field, value in requester.items():
            setattr(partnership, field, value)
        partnership.save()
        notify_partnership_received(partnership)
        messages.success(request, "Partnership request sent.")
        return redirect("organizations:partnerships")
    return render(request, "organizations/partnership_form.html", {"form": form, "organization": organization})


@login_required
def partnerships(request):
    if request.user.role not in {User.Role.CLUB, User.Role.SPONSOR, User.Role.PARTNER}:
        raise PermissionDenied
    sent = PartnershipRequest.objects.filter(
        Q(requesting_organization__owner=request.user) | Q(requesting_club__account=request.user)
    ).select_related("receiving_organization", "requesting_organization", "requesting_club")
    received = PartnershipRequest.objects.filter(
        receiving_organization__owner=request.user,
    ).select_related("receiving_organization", "requesting_organization", "requesting_club")
    return render(request, "organizations/partnerships.html", {"sent_requests": sent, "received_requests": received})


@login_required
def partnership_detail(request, request_id):
    partnership = get_object_or_404(
        PartnershipRequest.objects.select_related("receiving_organization", "requesting_organization", "requesting_club"),
        pk=request_id,
    )
    is_recipient = partnership.receiving_organization.owner_id == request.user.pk
    is_requester = (
        partnership.requesting_organization
        and partnership.requesting_organization.owner_id == request.user.pk
    ) or (
        partnership.requesting_club
        and partnership.requesting_club.account_id == request.user.pk
    )
    if not (is_recipient or is_requester):
        raise PermissionDenied
    return render(request, "organizations/partnership_detail.html", {"partnership": partnership, "can_review": is_recipient})


@login_required
@require_POST
def update_partnership(request, request_id):
    partnership = get_object_or_404(PartnershipRequest, pk=request_id, receiving_organization__owner=request.user)
    status = request.POST.get("status")
    if status not in {PartnershipRequest.Status.ACCEPTED, PartnershipRequest.Status.REJECTED} or partnership.status != PartnershipRequest.Status.PENDING:
        messages.error(request, "This partnership request cannot be updated.")
    else:
        partnership.status = status
        partnership.review_notes = request.POST.get("review_notes", "").strip()
        partnership.save(update_fields=["status", "review_notes", "updated_at"])
        notify_partnership_decision(partnership)
        messages.success(request, "Partnership request updated.")
    return redirect("organizations:partnership_detail", request_id=partnership.pk)


@login_required
@require_POST
def cancel_partnership(request, request_id):
    partnership = get_object_or_404(PartnershipRequest, pk=request_id)
    requester = (
        partnership.requesting_organization
        and partnership.requesting_organization.owner_id == request.user.pk
    ) or (
        partnership.requesting_club
        and partnership.requesting_club.account_id == request.user.pk
    )
    if not requester:
        raise PermissionDenied
    if partnership.status == PartnershipRequest.Status.PENDING:
        partnership.status = PartnershipRequest.Status.CANCELLED
        partnership.save(update_fields=["status", "updated_at"])
        messages.success(request, "Partnership request cancelled.")
    return redirect("organizations:partnerships")
