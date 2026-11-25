
import logging

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Count, Q
from django.views.decorators.http import require_GET

from clubs.models import Club, ClubFollow
from memberships.models import MembershipRequest
from notifications.models import Notification, NotificationPreference
from events.models import Event, EventRegistration

logger = logging.getLogger("campuslink")


@require_GET
def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        logger.exception("Health check database probe failed")
        return JsonResponse({"status": "unhealthy"}, status=503)
    return JsonResponse({"status": "ok"})


def bad_request(request, exception):
    return render(request, "errors/400.html", status=400)


def permission_denied(request, exception):
    return render(request, "errors/403.html", status=403)


def page_not_found(request, exception):
    return render(request, "errors/404.html", status=404)


def server_error(request):
    logger.error("Unhandled server error", extra={"path": request.path})
    return render(request, "errors/500.html", status=500)


def home_view(request):
    context = {}
    if request.user.is_authenticated and request.user.role == "STUDENT":
        followed_ids = ClubFollow.objects.filter(
            user=request.user,
        ).values_list("club_id", flat=True)
        followed_clubs = Club.objects.filter(
            id__in=followed_ids,
            is_active=True,
            is_hidden=False,
        ).annotate(
            follower_count=Count("followers", distinct=True),
        ).order_by("name")
        recommendations = Club.objects.filter(
            is_active=True,
            is_hidden=False,
        ).exclude(
            id__in=followed_ids,
        ).annotate(
            follower_count=Count("followers", distinct=True),
            member_count=Count(
                "membership_requests",
                filter=Q(
                    membership_requests__status=MembershipRequest.Status.APPROVED
                ),
                distinct=True,
            ),
        ).order_by("-follower_count", "-member_count", "name")[:6]
        context.update({
            "followed_clubs": followed_clubs,
            "recommended_clubs": recommendations,
            "club_applications": request.user.club_applications.order_by(
                "-created_at"
            )[:5],
            "memberships": request.user.membership_requests.select_related(
                "club", "department"
            ).order_by("-updated_at")[:5],
            "notifications": Notification.objects.filter(
                recipient=request.user,
            )[:5],
            "upcoming_events": Event.objects.filter(
                status=Event.Status.PUBLISHED,
                is_hidden=False,
                start_at__gt=timezone.now(),
                registrations__student=request.user,
                registrations__status=EventRegistration.Status.REGISTERED,
            ).filter(club__is_active=True, club__is_hidden=False).select_related("club").distinct()[:5],
        })
    return render(request, "core/home.html", context)
