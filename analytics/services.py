import csv
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from io import StringIO

from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date

from accounts.models import User
from clubs.models import Club, ClubApplication, ClubFollow
from events.models import Event, EventRegistration
from memberships.models import MembershipHistory, MembershipRequest
from notifications.models import Notification
from organizations.models import (
    OrganizationProfile,
    PartnershipRequest,
    SponsorshipApplication,
    SponsorshipOpportunity,
)


PERIOD_LABELS = {
    "7": "Last 7 days",
    "30": "Last 30 days",
    "90": "Last 90 days",
    "year": "Current year",
    "custom": "Custom range",
}


@dataclass(frozen=True)
class AnalyticsPeriod:
    key: str
    label: str
    start: datetime
    end: datetime
    error: str = ""

    @property
    def date_start(self):
        return timezone.localtime(self.start).date()

    @property
    def date_end(self):
        return timezone.localtime(self.end).date()


def _aware_start(value):
    return timezone.make_aware(datetime.combine(value, time.min))


def _aware_end(value):
    return timezone.make_aware(datetime.combine(value + timedelta(days=1), time.min))


def parse_period(params, now=None):
    now = now or timezone.now()
    key = params.get("period", "30").strip().lower()
    if key in {"7", "30", "90"}:
        start = now - timedelta(days=int(key))
        return AnalyticsPeriod(key, PERIOD_LABELS[key], start, now)
    if key == "year":
        start = _aware_start(date(now.year, 1, 1))
        return AnalyticsPeriod(key, PERIOD_LABELS[key], start, now)
    if key == "custom":
        start_date = parse_date(params.get("date_from", "").strip())
        end_date = parse_date(params.get("date_to", "").strip())
        if not start_date or not end_date:
            return _default_period(now, "Enter both custom start and end dates.")
        if start_date > end_date:
            return _default_period(now, "The start date cannot be after the end date.")
        return AnalyticsPeriod(
            key,
            f"{start_date:%b %d, %Y} - {end_date:%b %d, %Y}",
            _aware_start(start_date),
            _aware_end(end_date),
        )
    return _default_period(now, "Choose a supported analytics period.")


def _default_period(now, error=""):
    return AnalyticsPeriod("30", PERIOD_LABELS["30"], now - timedelta(days=30), now, error)


def _in_period(queryset, period, field="created_at"):
    return queryset.filter(**{
        f"{field}__gte": period.start,
        f"{field}__lt": period.end,
    })


def _date_series(queryset, period, field="created_at", label="total"):
    rows = (
        _in_period(queryset, period, field)
        .annotate(bucket=TruncDate(field))
        .values("bucket")
        .annotate(total=Count("pk"))
        .order_by("bucket")
    )
    return [
        {"label": row["bucket"].isoformat(), "value": row["total"]}
        for row in rows
        if row["bucket"] is not None
    ]


def _metric(label, value, description):
    return {"label": label, "value": value, "description": description}


def platform_analytics(period):
    now = timezone.now()
    users = User.objects.all()
    events = Event.objects.all()
    memberships = MembershipRequest.objects.all()
    sponsorships = SponsorshipApplication.objects.all()
    partnerships = PartnershipRequest.objects.all()
    notifications = Notification.objects.all()
    return {
        "title": "Platform analytics",
        "subtitle": f"Staff overview · {period.label}",
        "metrics": [
            _metric("Total registered users", users.count(), "All accounts"),
            _metric("Active users", users.filter(last_login__gte=period.start).count(), f"Logged in since {period.date_start:%b %d, %Y}"),
            _metric("Students", users.filter(role=User.Role.STUDENT).count(), "All registered accounts"),
            _metric("Teachers", users.filter(role=User.Role.TEACHER).count(), "All registered accounts"),
            _metric("Sponsors", users.filter(role=User.Role.SPONSOR).count(), "All registered accounts"),
            _metric("Partners", users.filter(role=User.Role.PARTNER).count(), "All registered accounts"),
            _metric("Approved clubs", Club.objects.filter(is_active=True).count(), "Active official clubs"),
            _metric("Pending club applications", ClubApplication.objects.filter(status=ClubApplication.Status.PENDING).count(), "Current queue"),
            _metric("Published events", events.filter(status=Event.Status.PUBLISHED).count(), "All published events"),
            _metric("Upcoming events", events.filter(status=Event.Status.PUBLISHED, start_at__gt=now).count(), "Starting after now"),
            _metric("Completed events", events.filter(status=Event.Status.PUBLISHED, end_at__lte=now).count(), "Ended published events"),
            _metric("Membership requests", memberships.count(), "All requests"),
            _metric("Approved memberships", memberships.filter(status=MembershipRequest.Status.APPROVED).count(), "Current approved requests"),
            _metric("Pending memberships", memberships.filter(status=MembershipRequest.Status.PENDING).count(), "Current pending requests"),
            _metric("Rejected memberships", memberships.filter(status=MembershipRequest.Status.REJECTED).count(), "All rejected requests"),
            _metric("Sponsorship opportunities", SponsorshipOpportunity.objects.count(), "All lifecycle states"),
            _metric("Sponsorship applications", sponsorships.count(), "All applications"),
            _metric("Partnership requests", partnerships.count(), "All lifecycle states"),
            _metric("Notification activity", _in_period(notifications, period).count(), "Created during selected period"),
        ],
        "tables": [
            {
                "title": "Sponsorship application statuses",
                "headers": ["Status", "Applications"],
                "rows": [
                    [label, sponsorships.filter(status=value).count()]
                    for value, label in SponsorshipApplication.Status.choices
                ],
            },
            {
                "title": "Partnership request statuses",
                "headers": ["Status", "Requests"],
                "rows": [
                    [label, partnerships.filter(status=value).count()]
                    for value, label in PartnershipRequest.Status.choices
                ],
            },
        ],
        "charts": {
            "userGrowth": {
                "label": "New users by day",
                "data": _date_series(users, period),
            },
            "membershipTrend": {
                "label": "Membership requests by day",
                "data": _date_series(memberships, period),
            },
            "applicationStatus": {
                "label": "Sponsorship applications by status",
                "data": [
                    {"label": label, "value": sponsorships.filter(status=value).count()}
                    for value, label in SponsorshipApplication.Status.choices
                ],
            },
        },
        "exports": [("platform_users", "Export user statistics")],
    }


def club_analytics(user, period):
    club = Club.objects.get(account=user)
    memberships = MembershipRequest.objects.filter(club=club)
    histories = MembershipHistory.objects.filter(membership_request__club=club)
    events = Event.objects.filter(club=club)
    registrations = EventRegistration.objects.filter(event__club=club)
    applications = SponsorshipApplication.objects.filter(club=club)
    registered = registrations.filter(status=EventRegistration.Status.REGISTERED)
    attended = registered.filter(attended_at__isnull=False)
    return {
        "title": f"{club.name} analytics",
        "subtitle": f"Club leader overview · {period.label}",
        "metrics": [
            _metric("Total followers", ClubFollow.objects.filter(club=club).count(), "All-time followers"),
            _metric("Active members", memberships.filter(status=MembershipRequest.Status.APPROVED).count(), "Current approved members"),
            _metric("Pending membership requests", memberships.filter(status=MembershipRequest.Status.PENDING).count(), "Current queue"),
            _metric("Events created", _in_period(events, period).count(), "Created during selected period"),
            _metric("Event registrations", _in_period(registered, period).count(), "Registered during selected period"),
            _metric("Attendance rate", f"{(attended.count() / registered.count() * 100):.1f}%" if registered.exists() else "0.0%", "Attended / registered"),
            _metric("Sponsorship applications", applications.count(), "All submitted applications"),
            _metric("Accepted sponsorships", applications.filter(status=SponsorshipApplication.Status.ACCEPTED).count(), "All accepted applications"),
        ],
        "tables": [
            {
                "title": "Membership decisions during period",
                "headers": ["Decision", "Changes"],
                "rows": [
                    [label, _in_period(histories.filter(status=value), period).count()]
                    for value, label in MembershipRequest.Status.choices
                    if value in {MembershipRequest.Status.APPROVED, MembershipRequest.Status.REJECTED}
                ],
            },
            {
                "title": "Recent club activity",
                "headers": ["Activity", "Date"],
                "rows": [
                    [f"Event: {event.title}", event.created_at.strftime("%Y-%m-%d")]
                    for event in events.order_by("-created_at")[:5]
                ] + [
                    [f"Membership request: {item.student.username}", item.updated_at.strftime("%Y-%m-%d")]
                    for item in memberships.select_related("student").order_by("-updated_at")[:5]
                ],
            },
        ],
        "charts": {
            "membershipTrend": {"label": "Membership decisions by day", "data": _date_series(histories, period)},
            "registrationTrend": {"label": "Event registrations by day", "data": _date_series(registered, period)},
            "sponsorshipStatus": {
                "label": "Sponsorship applications by status",
                "data": [
                    {"label": label, "value": applications.filter(status=value).count()}
                    for value, label in SponsorshipApplication.Status.choices
                ],
            },
        },
        "exports": [
            ("club_memberships", "Export membership report"),
            ("club_events", "Export event attendance report"),
            ("club_sponsorships", "Export sponsorship report"),
            ("club_partnerships", "Export partnership report"),
        ],
    }


def organization_analytics(user, period):
    organization = OrganizationProfile.objects.get(owner=user)
    opportunities = SponsorshipOpportunity.objects.filter(
        organization=organization,
    ).annotate(
        application_count=Count("applications", distinct=True),
        accepted_count=Count(
            "applications",
            filter=Q(applications__status=SponsorshipApplication.Status.ACCEPTED),
            distinct=True,
        ),
    )
    applications = SponsorshipApplication.objects.filter(opportunity__organization=organization)
    sent = PartnershipRequest.objects.filter(requesting_organization=organization)
    received = PartnershipRequest.objects.filter(receiving_organization=organization)
    metrics = [
        _metric("Published opportunities", opportunities.filter(status=SponsorshipOpportunity.Status.PUBLISHED).count(), "Current published opportunities"),
        _metric("Total applications", applications.count(), "All submitted applications"),
        _metric("Pending applications", applications.filter(status=SponsorshipApplication.Status.PENDING).count(), "Current pending applications"),
        _metric("Accepted applications", applications.filter(status=SponsorshipApplication.Status.ACCEPTED).count(), "All accepted applications"),
        _metric("Rejected applications", applications.filter(status=SponsorshipApplication.Status.REJECTED).count(), "All rejected applications"),
        _metric("Sent partnership requests", sent.count(), "All sent requests"),
        _metric("Received partnership requests", received.count(), "All received requests"),
        _metric("Accepted partnerships", sent.filter(status=PartnershipRequest.Status.ACCEPTED).count() + received.filter(status=PartnershipRequest.Status.ACCEPTED).count(), "Sent and received"),
    ]
    return {
        "title": f"{organization.name} analytics",
        "subtitle": f"{organization.get_organization_type_display()} overview · {period.label}",
        "metrics": metrics,
        "tables": [
            {
                "title": "Opportunity performance",
                "headers": ["Opportunity", "Applications", "Accepted"],
                "rows": [
                    [
                        opportunity.title,
                        opportunity.application_count,
                        opportunity.accepted_count,
                    ]
                    for opportunity in opportunities.order_by("-created_at")
                ],
            },
            {
                "title": "Partnership status",
                "headers": ["Status", "Sent", "Received"],
                "rows": [
                    [
                        label,
                        sent.filter(status=value).count(),
                        received.filter(status=value).count(),
                    ]
                    for value, label in PartnershipRequest.Status.choices
                ],
            },
        ],
        "charts": {
            "applicationTrend": {"label": "Applications by day", "data": _date_series(applications, period, "submitted_at")},
            "applicationStatus": {
                "label": "Applications by status",
                "data": [
                    {"label": label, "value": applications.filter(status=value).count()}
                    for value, label in SponsorshipApplication.Status.choices
                ],
            },
            "partnershipTrend": {"label": "Partnership requests by day", "data": _date_series(
                PartnershipRequest.objects.filter(
                    Q(requesting_organization=organization) | Q(receiving_organization=organization)
                ), period
            )},
        },
        "exports": [("organization_sponsorships", "Export sponsorship report"), ("organization_partnerships", "Export partnership report")],
    }


def student_analytics(user, period):
    follows = ClubFollow.objects.filter(user=user)
    memberships = MembershipRequest.objects.filter(student=user)
    registrations = EventRegistration.objects.filter(student=user)
    sponsorships = SponsorshipApplication.objects.filter(club__account=user)
    return {
        "title": "My campus insights",
        "subtitle": f"Personal overview · {period.label}",
        "metrics": [
            _metric("Followed clubs", follows.count(), "Current follows"),
            _metric("Active memberships", memberships.filter(status=MembershipRequest.Status.APPROVED).count(), "Current approved memberships"),
            _metric("Event registrations", _in_period(registrations, period).count(), "Created during selected period"),
            _metric("Attended events", registrations.filter(attended_at__isnull=False).count(), "All attended events"),
            _metric("Sponsorship applications", sponsorships.count(), "Only available to eligible club accounts"),
        ],
        "tables": [
            {
                "title": "Recent personal activity",
                "headers": ["Activity", "Date"],
                "rows": [
                    [f"Followed {follow.club.name}", follow.created_at.strftime("%Y-%m-%d")]
                    for follow in follows.select_related("club").order_by("-created_at")[:5]
                ] + [
                    [f"Registered for {registration.event.title}", registration.created_at.strftime("%Y-%m-%d")]
                    for registration in registrations.select_related("event").order_by("-created_at")[:5]
                ],
            },
        ],
        "charts": {
            "registrationTrend": {"label": "My event registrations by day", "data": _date_series(registrations, period)},
        },
        "exports": [],
    }


def _safe_csv_value(value):
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def csv_response(filename, headers, rows):
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow([_safe_csv_value(header) for header in headers])
    for row in rows:
        writer.writerow([_safe_csv_value(value) for value in row])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def platform_users_csv(period):
    rows = _in_period(User.objects.all().order_by("date_joined"), period).values_list(
        "date_joined", "role", "is_active"
    )
    return csv_response(
        "campuslink-user-statistics.csv",
        ["Registered at", "Role", "Active account"],
        rows,
    )


def club_memberships_csv(club, period):
    rows = _in_period(
        MembershipRequest.objects.filter(club=club).select_related("student", "department"),
        period,
    ).values_list("created_at", "status", "department__name")
    return csv_response("club-memberships.csv", ["Requested at", "Status", "Department"], rows)


def club_events_csv(club, period):
    rows = _in_period(
        EventRegistration.objects.filter(event__club=club).select_related("event"),
        period,
        "created_at",
    ).values_list("event__title", "status", "attended_at", "created_at")
    return csv_response("club-event-attendance.csv", ["Event", "Status", "Attended at", "Registered at"], rows)


def club_sponsorships_csv(club, period):
    rows = _in_period(
        SponsorshipApplication.objects.filter(club=club).select_related("opportunity"),
        period,
        "submitted_at",
    ).values_list("opportunity__title", "status", "submitted_at")
    return csv_response("club-sponsorship-applications.csv", ["Opportunity", "Status", "Submitted at"], rows)


def organization_sponsorships_csv(organization, period):
    rows = _in_period(
        SponsorshipApplication.objects.filter(opportunity__organization=organization).select_related("club", "opportunity"),
        period,
        "submitted_at",
    ).values_list("opportunity__title", "club__name", "status", "submitted_at")
    return csv_response("organization-sponsorship-applications.csv", ["Opportunity", "Club", "Status", "Submitted at"], rows)


def partnership_csv(queryset, filename, period):
    rows = _in_period(queryset.select_related("requesting_organization", "requesting_club", "receiving_organization"), period).values_list(
        "subject", "partnership_type", "status", "created_at"
    )
    return csv_response(filename, ["Subject", "Type", "Status", "Created at"], rows)
