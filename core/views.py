
from django.shortcuts import render
from django.db.models import Count, Q

from clubs.models import Club, ClubFollow, ClubNotification
from memberships.models import MembershipRequest


def home_view(request):
    context = {}
    if request.user.is_authenticated and request.user.role == "STUDENT":
        followed_ids = ClubFollow.objects.filter(
            user=request.user,
        ).values_list("club_id", flat=True)
        followed_clubs = Club.objects.filter(
            id__in=followed_ids,
            is_active=True,
        ).annotate(
            follower_count=Count("followers", distinct=True),
        ).order_by("name")
        recommendations = Club.objects.filter(
            is_active=True,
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
            "notifications": ClubNotification.objects.filter(
                club__in=followed_ids,
            )[:5],
        })
    return render(request, "core/home.html", context)
