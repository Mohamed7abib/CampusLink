from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render

from clubs.models import Club
from organizations.models import OrganizationProfile, PartnershipRequest

from .services import (
    club_events_csv,
    club_memberships_csv,
    club_sponsorships_csv,
    club_analytics,
    organization_analytics,
    organization_sponsorships_csv,
    parse_period,
    partnership_csv,
    platform_analytics,
    platform_users_csv,
    student_analytics,
)


def _dashboard_context(request, data, period, dashboard_type):
    return {
        **data,
        "dashboard_type": dashboard_type,
        "period": period,
        "period_error": period.error,
        "selected_period": request.GET.get("period", period.key),
        "date_from": request.GET.get("date_from", ""),
        "date_to": request.GET.get("date_to", ""),
    }


@login_required
def dashboard(request):
    period = parse_period(request.GET)
    if request.user.is_staff:
        data = platform_analytics(period)
        dashboard_type = "platform"
    elif request.user.role == "CLUB":
        if not Club.objects.filter(account=request.user).exists():
            raise PermissionDenied
        data = club_analytics(request.user, period)
        dashboard_type = "club"
    elif request.user.role in {"SPONSOR", "PARTNER"}:
        if not OrganizationProfile.objects.filter(owner=request.user).exists():
            raise PermissionDenied
        data = organization_analytics(request.user, period)
        dashboard_type = "organization"
    elif request.user.role == "STUDENT":
        data = student_analytics(request.user, period)
        dashboard_type = "student"
    else:
        raise PermissionDenied
    return render(
        request,
        "analytics/dashboard.html",
        _dashboard_context(request, data, period, dashboard_type),
    )


@login_required
def export_report(request, report):
    period = parse_period(request.GET)
    if period.error:
        raise PermissionDenied("The analytics date range is invalid.")

    if report == "platform_users":
        if not request.user.is_staff:
            raise PermissionDenied
        return platform_users_csv(period)

    club = Club.objects.filter(account=request.user).first()
    if report == "club_memberships":
        if not club:
            raise PermissionDenied
        return club_memberships_csv(club, period)
    if report == "club_events":
        if not club:
            raise PermissionDenied
        return club_events_csv(club, period)
    if report == "club_sponsorships":
        if not club:
            raise PermissionDenied
        return club_sponsorships_csv(club, period)
    if report == "club_partnerships":
        if not club:
            raise PermissionDenied
        return partnership_csv(
            PartnershipRequest.objects.filter(requesting_club=club),
            "club-partnerships.csv",
            period,
        )

    organization = OrganizationProfile.objects.filter(owner=request.user).first()
    if report == "organization_sponsorships":
        if not organization:
            raise PermissionDenied
        return organization_sponsorships_csv(organization, period)
    if report == "organization_partnerships":
        if not organization:
            raise PermissionDenied
        return partnership_csv(
            PartnershipRequest.objects.filter(
                requesting_organization=organization
            ) | PartnershipRequest.objects.filter(
                receiving_organization=organization
            ),
            "organization-partnerships.csv",
            period,
        )
    raise PermissionDenied
