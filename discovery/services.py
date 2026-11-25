from dataclasses import dataclass
from datetime import date, timedelta

from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.db.models import Count, Q
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date

from clubs.models import Club, ClubFollow
from events.models import Event, EventRegistration
from memberships.models import MembershipRequest
from organizations.models import (
    OrganizationProfile,
    PartnershipRequest,
    SponsorshipOpportunity,
)


CONTENT_TYPES = {
    "club": "Clubs",
    "event": "Events",
    "organization": "Organizations",
    "opportunity": "Sponsorship opportunities",
    "partnership": "Partnership requests",
}
PUBLIC_TYPES = {"club", "event", "organization", "opportunity"}
SORTS = {"relevance", "newest", "popular"}


@dataclass(frozen=True)
class SearchFilters:
    query: str = ""
    content_types: tuple[str, ...] = ()
    category: str = ""
    date_from: date | None = None
    date_to: date | None = None
    sort: str = "relevance"
    date_range_valid: bool = True


def normalize_filters(params):
    requested_types = tuple(
        item for item in params.getlist("type") if item in CONTENT_TYPES
    )
    sort = params.get("sort", "relevance").strip().lower()
    if sort not in SORTS:
        sort = "relevance"
    date_from = parse_date(params.get("date_from", "").strip())
    date_to = parse_date(params.get("date_to", "").strip())
    return SearchFilters(
        query=params.get("q", "").strip()[:100],
        content_types=requested_types,
        category=params.get("category", "").strip()[:100],
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        date_range_valid=not (date_from and date_to and date_from > date_to),
    )


def _visible_events(user):
    visibility = Q(visibility=Event.Visibility.PUBLIC)
    if getattr(user, "is_authenticated", False):
        visibility |= Q(
            visibility=Event.Visibility.FOLLOWERS,
            club__followers__user=user,
        )
        visibility |= Q(
            visibility=Event.Visibility.MEMBERS,
            club__membership_requests__student=user,
            club__membership_requests__status=MembershipRequest.Status.APPROVED,
        )
    return Event.objects.filter(
        club__is_active=True,
        status=Event.Status.PUBLISHED,
    ).filter(visibility).distinct()


def _can_see_partnerships(user):
    if not getattr(user, "is_authenticated", False):
        return Q(pk__in=[])
    return (
        Q(requesting_organization__owner=user)
        | Q(receiving_organization__owner=user)
        | Q(requesting_club__account=user)
    )


def _query_filter(query, fields):
    if not query:
        return Q()
    condition = Q(**{f"{fields[0]}__icontains": query})
    for field in fields[1:]:
        condition |= Q(**{f"{field}__icontains": query})
    return condition


def _apply_search(queryset, query, fields):
    if not query:
        return queryset
    if connection.vendor == "postgresql":
        vector = SearchVector(*fields)
        return queryset.annotate(search_rank=SearchRank(vector, SearchQuery(query))).filter(
            search_rank__gt=0
        )
    return queryset.filter(_query_filter(query, fields))


def _relevance(instance, query, fields):
    if hasattr(instance, "search_rank"):
        return float(instance.search_rank)
    haystack = " ".join(str(getattr(instance, field, "")) for field in fields).casefold()
    return haystack.count(query.casefold()) if query else 0


def _base_results(filters, user):
    selected = set(filters.content_types) or PUBLIC_TYPES
    now = timezone.now()
    results = []

    if "club" in selected:
        clubs = Club.objects.filter(is_active=True, is_hidden=False).annotate(
            popularity=Count("followers", distinct=True)
            + Count(
                "membership_requests",
                filter=Q(membership_requests__status=MembershipRequest.Status.APPROVED),
                distinct=True,
            )
        )
        clubs = _apply_search(
            clubs, filters.query, ("name", "description", "category", "activities")
        )
        if filters.category:
            clubs = clubs.filter(category=filters.category)
        for club in clubs:
            results.append({
                "type": "club", "type_label": "Club", "title": club.name,
                "description": club.description, "category": club.category,
                "date": club.created_at, "popularity": club.popularity,
                "url": reverse("clubs:club_detail", kwargs={"slug": club.slug}),
                "metadata": f"{club.popularity} community connections",
                "relevance": _relevance(
                    club, filters.query, ("name", "description", "category", "activities")
                ),
            })

    if "event" in selected:
        events = _visible_events(user).select_related("club"        ).annotate(
            popularity=Count(
                "registrations",
                filter=Q(registrations__status=EventRegistration.Status.REGISTERED),
                distinct=True,
            )
        )
        events = _apply_search(
            events, filters.query, ("title", "description", "category", "location")
        )
        if filters.category:
            events = events.filter(category=filters.category)
        if filters.date_from:
            events = events.filter(start_at__date__gte=filters.date_from)
        if filters.date_to:
            events = events.filter(start_at__date__lte=filters.date_to)
        for event in events:
            results.append({
                "type": "event", "type_label": "Event", "title": event.title,
                "description": event.description, "category": event.category,
                "date": event.start_at, "popularity": event.popularity,
                "url": reverse("events:detail", kwargs={"event_id": event.pk}),
                "metadata": f"{event.club.name} · {event.start_at:%b %d, %Y}",
                "relevance": _relevance(
                    event, filters.query, ("title", "description", "category", "location")
                ),
            })

    if "organization" in selected:
        organizations = OrganizationProfile.objects.filter(is_hidden=False).annotate(popularity=Count(
            "opportunities",
            filter=Q(opportunities__status=SponsorshipOpportunity.Status.PUBLISHED),
            distinct=True,
        ))
        organizations = _apply_search(
            organizations, filters.query, ("name", "description", "industry")
        )
        if filters.category:
            organizations = organizations.filter(industry__iexact=filters.category)
        for organization in organizations:
            results.append({
                "type": "organization", "type_label": "Organization",
                "title": organization.name, "description": organization.description,
                "category": organization.industry or organization.get_organization_type_display(),
                "date": organization.created_at, "popularity": organization.popularity,
                "url": reverse("organizations:profile", kwargs={"slug": organization.slug}),
                "metadata": organization.get_organization_type_display(),
                "relevance": _relevance(
                    organization, filters.query, ("name", "description", "industry")
                ),
            })

    if "opportunity" in selected:
        opportunities = SponsorshipOpportunity.objects.filter(
            status=SponsorshipOpportunity.Status.PUBLISHED,
            application_deadline__gt=now,
            is_hidden=False,
        ).select_related("organization").annotate(
            popularity=Count("applications", distinct=True)
        )
        opportunities = _apply_search(
            opportunities,
            filters.query,
            ("title", "description", "category", "required_activities"),
        )
        if filters.category:
            opportunities = opportunities.filter(category=filters.category)
        if filters.date_from:
            opportunities = opportunities.filter(application_deadline__date__gte=filters.date_from)
        if filters.date_to:
            opportunities = opportunities.filter(application_deadline__date__lte=filters.date_to)
        for opportunity in opportunities:
            results.append({
                "type": "opportunity", "type_label": "Sponsorship opportunity",
                "title": opportunity.title, "description": opportunity.description,
                "category": opportunity.category, "date": opportunity.created_at,
                "popularity": opportunity.popularity,
                "url": reverse("organizations:opportunity_detail", kwargs={"opportunity_id": opportunity.pk}),
                "metadata": f"{opportunity.organization.name} · Deadline {opportunity.application_deadline:%b %d, %Y}",
                "relevance": _relevance(
                    opportunity,
                    filters.query,
                    ("title", "description", "category", "required_activities"),
                ),
            })

    if "partnership" in selected and getattr(user, "is_authenticated", False):
        partnerships = PartnershipRequest.objects.filter(
            _can_see_partnerships(user)
        )
        partnerships = _apply_search(
            partnerships, filters.query, ("subject", "description", "partnership_type")
        )
        if filters.category:
            partnerships = partnerships.filter(partnership_type=filters.category)
        if filters.date_from:
            partnerships = partnerships.filter(
                Q(proposed_start__gte=filters.date_from) | Q(proposed_end__gte=filters.date_from)
            )
        if filters.date_to:
            partnerships = partnerships.filter(
                Q(proposed_start__lte=filters.date_to) | Q(proposed_end__lte=filters.date_to)
            )
        for partnership in partnerships:
            results.append({
                "type": "partnership", "type_label": "Partnership request",
                "title": partnership.subject, "description": partnership.description,
                "category": partnership.get_partnership_type_display(),
                "date": partnership.created_at, "popularity": 0,
                "url": reverse("organizations:partnership_detail", kwargs={"request_id": partnership.pk}),
                "metadata": f"{partnership.requester_name} · {partnership.get_status_display()}",
                "relevance": _relevance(
                    partnership, filters.query, ("subject", "description", "partnership_type")
                ),
            })

    return results


def search_content(filters, user=None):
    user = user or AnonymousUser()
    if not filters.date_range_valid:
        return []
    results = _base_results(filters, user)
    for result in results:
        result.setdefault("relevance", 0)
    if filters.sort == "newest":
        results.sort(key=lambda result: result["date"], reverse=True)
    elif filters.sort == "popular":
        results.sort(key=lambda result: (result["popularity"], result["date"]), reverse=True)
    else:
        results.sort(key=lambda result: (result["relevance"], result["date"]), reverse=True)
    return results


def _category_signals(user):
    categories = set(
        ClubFollow.objects.filter(user=user).values_list("club__category", flat=True)
    )
    categories.update(
        MembershipRequest.objects.filter(
            student=user, status=MembershipRequest.Status.APPROVED
        ).values_list("club__category", flat=True)
    )
    categories.update(
        EventRegistration.objects.filter(
            student=user,
            status__in=[EventRegistration.Status.REGISTERED, EventRegistration.Status.CANCELLED],
        ).values_list("event__category", flat=True)
    )
    return {category for category in categories if category}


def get_recommendations(user, limit=8):
    if not getattr(user, "is_authenticated", False):
        return []
    categories = _category_signals(user)
    followed_clubs = set(ClubFollow.objects.filter(user=user).values_list("club_id", flat=True))
    owned_club = Club.objects.filter(account=user).values_list("pk", flat=True).first()
    registered_events = set(
        EventRegistration.objects.filter(
            student=user,
            status__in=[EventRegistration.Status.REGISTERED, EventRegistration.Status.WAITLISTED],
        ).values_list("event_id", flat=True)
    )
    now = timezone.now()
    recommendations = []

    clubs = Club.objects.filter(is_active=True, is_hidden=False).exclude(pk=owned_club).annotate(
        popularity=Count("followers", distinct=True)
    )
    for club in clubs:
        score = club.popularity
        reasons = []
        if club.category in categories:
            score += 5
            reasons.append(f"Because you follow or joined the {club.category} category.")
        if not reasons:
            reasons.append("Popular with the CampusLink community.")
        recommendations.append(("club", club.name, club.description, club.category,
                                reverse("clubs:club_detail", kwargs={"slug": club.slug}), score, reasons))

    events = _visible_events(user).filter(
        start_at__gt=now,
    ).exclude(pk__in=registered_events).select_related("club")
    for event in events:
        score = 2
        reasons = []
        if event.created_at >= now - timedelta(days=30):
            score += 1
            reasons.append("Recently added to CampusLink.")
        if event.category in categories:
            score += 5
            reasons.append(f"Because you follow or joined the {event.category} category.")
        if event.club_id in followed_clubs:
            score += 4
            reasons.append(f"Because you follow {event.club.name}.")
        if not reasons:
            reasons.append("A new upcoming event you can access.")
        recommendations.append(("event", event.title, event.description, event.category,
                                reverse("events:detail", kwargs={"event_id": event.pk}), score, reasons))

    opportunities = SponsorshipOpportunity.objects.filter(
        status=SponsorshipOpportunity.Status.PUBLISHED,
        application_deadline__gt=now,
        is_hidden=False,
    ).select_related("organization").exclude(organization__owner=user)
    if user.role == "CLUB":
        for opportunity in opportunities:
            score = 5 if opportunity.category in categories else 1
            reason = (
                f"Because it matches the {opportunity.category} category."
                if opportunity.category in categories
                else "An open opportunity for eligible clubs."
            )
            recommendations.append(("opportunity", opportunity.title, opportunity.description,
                                    opportunity.category, reverse(
                                        "organizations:opportunity_detail",
                                        kwargs={"opportunity_id": opportunity.pk},
                                    ), score, [reason]))

    organizations = OrganizationProfile.objects.filter(
        is_hidden=False,
        opportunities__status=SponsorshipOpportunity.Status.PUBLISHED,
        opportunities__application_deadline__gt=now,
    ).distinct()
    for organization in organizations:
        reason = "An organization with active opportunities."
        score = 1
        recommendations.append(("organization", organization.name, organization.description,
                                organization.industry or organization.get_organization_type_display(),
                                reverse("organizations:profile", kwargs={"slug": organization.slug}),
                                score, [reason]))

    recommendations.sort(key=lambda item: (item[5], item[1]), reverse=True)
    return [
        {
            "type": item[0], "title": item[1], "description": item[2],
            "category": item[3], "url": item[4], "score": item[5], "reasons": item[6],
        }
        for item in recommendations[:limit]
    ]
