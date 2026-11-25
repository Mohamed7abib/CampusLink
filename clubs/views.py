
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import (
    BooleanField,
    Count,
    Exists,
    OuterRef,
    Q,
    Value,
)
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from uuid import uuid4

from .forms import (
    ClubApplicationForm,
    ClubBureauMemberFormSet,
    ClubDepartmentFormSet,
    ClubPostForm,
    ClubSettingsForm,
    DepartmentFormSet,
    PostCommentForm,
    CampaignForm,
)
from notifications.services import (
    notify_application_submitted,
    notify_club_announcement,
)


def apply_for_club(request):
    if request.method == "POST":
        form = ClubApplicationForm(request.POST, request.FILES)
        department_formset = DepartmentFormSet(
            request.POST,
            prefix="departments"
        )

        if form.is_valid() and department_formset.is_valid():
            with transaction.atomic():
                application = form.save(commit=False)
                if request.user.is_authenticated:
                    application.submitted_by = request.user
                else:
                    User = get_user_model()
                    account = User.objects.filter(
                        email__iexact=form.cleaned_data["official_email"]
                    ).first()
                    if account is None:
                        account = User.objects.create_user(
                            username=f"pending-club-{uuid4().hex}",
                            email=form.cleaned_data["official_email"],
                            password=None,
                            phone=form.cleaned_data["phone"],
                            role=User.Role.CLUB,
                        )
                    application.submitted_by = account
                application.save()

                department_formset.instance = application
                department_formset.save()

            notify_application_submitted(application)
            messages.success(
                request,
                (
                    "Your club application has been submitted. After "
                    "administrative approval, the club will receive an email "
                    "to finish setting up its account."
                )
            )
            if not request.user.is_authenticated:
                return redirect("login")
            return redirect("home")

    else:
        form = ClubApplicationForm()
        department_formset = DepartmentFormSet(prefix="departments")

    return render(
        request,
        "clubs/apply.html",
        {
            "form": form,
            "department_formset": department_formset,
        }
    )


@login_required
def my_applications(request):
    applications = (
        ClubApplication.objects.filter(submitted_by=request.user)
        .prefetch_related("review_history")
        .order_by("-created_at")
    )
    return render(
        request,
        "clubs/my_applications.html",
        {"applications": applications},
    )

from .models import (
    Club,
    ClubApplication,
    ClubFollow,
    ClubNotification,
    ClubPost,
    PostComment,
    PostLike,
    AdvertisingCampaign,
    CampaignReview,
)
from memberships.models import MembershipRequest


def discover_clubs(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    sort = request.GET.get("sort", "name").strip()

    clubs = Club.objects.filter(is_active=True).annotate(
        follower_count=Count("followers", distinct=True),
        member_count=Count(
            "membership_requests",
            filter=Q(membership_requests__status=MembershipRequest.Status.APPROVED),
            distinct=True,
        ),
    )

    if query:
        clubs = clubs.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(category__icontains=query)
        )

    if category:
        clubs = clubs.filter(category=category)

    categories = (
        Club.objects.filter(is_active=True)
        .values_list("category", flat=True)
        .distinct()
        .order_by("category")
    )

    if sort == "popular":
        clubs = clubs.order_by("-follower_count", "-member_count", "name")
    else:
        sort = "name"
        clubs = clubs.order_by("name")

    page_obj = Paginator(clubs, 9).get_page(request.GET.get("page"))
    followed_ids = set()
    if request.user.is_authenticated and request.user.role == "STUDENT":
        followed_ids = set(
            ClubFollow.objects.filter(
                user=request.user,
                club__in=page_obj.object_list,
            ).values_list("club_id", flat=True)
        )

    context = {
        "clubs": page_obj,
        "page_obj": page_obj,
        "categories": categories,
        "query": query,
        "selected_category": category,
        "selected_sort": sort,
        "followed_ids": followed_ids,
    }

    return render(
        request,
        "clubs/discover.html",
        context
    )


@login_required
@require_POST
def toggle_follow(request, slug):
    if request.user.role != "STUDENT":
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"error": "Only students can follow clubs."}, status=403)
        messages.error(request, "Only students can follow clubs.")
        return redirect("clubs:club_detail", slug=slug)

    club = get_object_or_404(Club, slug=slug, is_active=True)
    follow, created = ClubFollow.objects.get_or_create(
        user=request.user,
        club=club,
    )
    if not created:
        follow.delete()

    following = created
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({
            "following": following,
            "follower_count": club.followers.count(),
        })
    messages.success(
        request,
        f"You are now {'following' if following else 'no longer following'} {club.name}.",
    )
    return redirect(request.POST.get("next") or "clubs:club_detail", slug=slug)


@login_required
def community_feed(request):
    if request.user.role != "STUDENT":
        raise PermissionDenied
    followed_ids = ClubFollow.objects.filter(
        user=request.user,
    ).values("club_id")
    posts = ClubPost.objects.filter(
        club_id__in=followed_ids,
        club__is_active=True,
    ).select_related("club").order_by("-created_at")
    page_obj = Paginator(posts, 10).get_page(request.GET.get("page"))
    return render(
        request,
        "clubs/feed.html",
        {"page_obj": page_obj, "posts": page_obj.object_list},
    )


@login_required
def campaign_list(request):
    """List advertising campaigns for a club's dashboard."""
    club = _get_account_club(request)
    campaigns = club.advertising_campaigns.annotate(
        reviewer_count=Count("reviews", distinct=True)
    ).order_by("-created_at")
    return render(
        request,
        "clubs/campaign_list.html",
        {"club": club, "campaigns": campaigns},
    )


@login_required
def campaign_create(request, campaign_id=None):
    """Create or edit an advertising campaign."""
    club = _get_account_club(request)
    if campaign_id:
        campaign = get_object_or_404(
            AdvertisingCampaign, pk=campaign_id, club=club
        )
    else:
        campaign = AdvertisingCampaign(club=club)

    if request.method == "POST":
        form = CampaignForm(request.POST, request.FILES, instance=campaign)
        if form.is_valid():
            campaign = form.save(commit=False)
            campaign.club = club
            if form.cleaned_data["status"] == AdvertisingCampaign.Status.PUBLISHED:
                campaign.status = AdvertisingCampaign.Status.PENDING_REVIEW
            campaign.save()
            messages.success(request, "Campaign saved.")
            return redirect("clubs:campaign_detail", campaign_id=campaign.pk)
    else:
        form = CampaignForm(instance=campaign)

    return render(
        request,
        "clubs/campaign_form.html",
        {"club": club, "form": form, "is_edit": bool(campaign_id), "campaign": campaign},
    )


@login_required
def campaign_detail(request, campaign_id):
    """Public detail of a published campaign."""
    campaign = get_object_or_404(
        AdvertisingCampaign,
        pk=campaign_id,
        status=AdvertisingCampaign.Status.PUBLISHED,
        is_hidden=False,
    )
    return render(
        request,
        "clubs/campaign_detail.html",
        {"campaign": campaign},
    )


@login_required
@require_POST
def campaign_submit_for_review(request, campaign_id):
    """Submit a campaign for internal club review."""
    campaign = get_object_or_404(
        AdvertisingCampaign,
        pk=campaign_id,
        club__account=request.user,
    )
    if campaign.status != AdvertisingCampaign.Status.DRAFT:
        messages.error(request, "Only draft campaigns can be submitted for review.")
        return redirect("clubs:campaign_list")
    campaign.status = AdvertisingCampaign.Status.PENDING_REVIEW
    campaign.save()
    messages.success(request, "Campaign submitted for internal review.")
    return redirect("clubs:campaign_list")


@login_required
@require_POST
def campaign_review(request, campaign_id):
    """Handle club member review of a campaign."""
    from clubs.models import ClubFollow, MembershipRequest, CampaignReview

    campaign = get_object_or_404(
        AdvertisingCampaign,
        pk=campaign_id,
        status=AdvertisingCampaign.Status.PENDING_REVIEW,
    )

    # Check if user is a club member or officer
    is_member = campaign.club.membership_requests.filter(
        student=request.user,
        status=MembershipRequest.Status.APPROVED,
    ).exists()
    is_officer = request.user.role == "CLUB" and ClubFollow.objects.filter(
        user=request.user,
        club=campaign.club,
    ).exists()

    if not (is_member or is_officer):
        messages.error(request, "Only club members can review campaigns.")
        return redirect("clubs:campaign_detail", campaign_id=campaign.pk)

    if request.method == "POST":
        decision = request.POST.get("decision")
        feedback = request.POST.get("feedback", "").strip()

        if decision not in ("approve", "request_changes", "reject"):
            messages.error(request, "Invalid decision.")
            return redirect("clubs:campaign_detail", campaign_id=campaign.pk)

        review, created = CampaignReview.objects.get_or_create(
            campaign=campaign,
            reviewer=request.user,
        )
        review.decision = decision
        review.feedback = feedback
        review.save()

        if decision == "approve":
            campaign.status = AdvertisingCampaign.Status.APPROVED
            messages.success(request, "Campaign approved internally.")
        elif decision == "request_changes":
            campaign.status = AdvertisingCampaign.Status.CHANGES_REQUESTED
            messages.info(request, "Changes requested from campaign creator.")
        else:
            campaign.status = AdvertisingCampaign.Status.REJECTED
            messages.error(request, "Campaign rejected.")

        campaign.save()
        return redirect("clubs:campaign_detail", campaign_id=campaign.pk)

    my_review = CampaignReview.objects.filter(
        campaign=campaign,
        reviewer=request.user,
    ).first()

    return render(
        request,
        "clubs/campaign_review.html",
        {
            "campaign": campaign,
            "my_review": my_review,
            "decision_choices": [
                ("approve", "Approve"),
                ("request_changes", "Request Changes"),
                ("reject", "Reject"),
            ],
        },
    )


@login_required
def campaign_publish(request, campaign_id):
    """Publish an approved campaign (staff or club owner)."""
    campaign = get_object_or_404(
        AdvertisingCampaign,
        pk=campaign_id,
        club__account=request.user,
    )
    if campaign.status != AdvertisingCampaign.Status.APPROVED:
        messages.error(request, "Only approved campaigns can be published.")
        return redirect("clubs:campaign_list")
    campaign.status = AdvertisingCampaign.Status.PUBLISHED
    campaign.save()
    messages.success(request, "Campaign published and visible to all users.")
    return redirect("clubs:campaign_list")


@login_required
def campaign_schedule(request, campaign_id):
    """Schedule a campaign for future publication."""
    campaign = get_object_or_404(
        AdvertisingCampaign,
        pk=campaign_id,
        club__account=request.user,
    )
    if campaign.status != AdvertisingCampaign.Status.APPROVED:
        messages.error(request, "Only approved campaigns can be scheduled.")
        return redirect("clubs:campaign_list")
    campaign.status = AdvertisingCampaign.Status.SCHEDULED
    campaign.save()
    messages.success(request, "Campaign scheduled for future publication.")
    return redirect("clubs:campaign_list")


@login_required
def campaign_archive(request, campaign_id):
    """Archive a campaign."""
    campaign = get_object_or_404(
        AdvertisingCampaign,
        pk=campaign_id,
        club__account=request.user,
    )
    campaign.status = AdvertisingCampaign.Status.ARCHIVED
    campaign.save()
    messages.success(request, "Campaign archived.")
    return redirect("clubs:campaign_list")


def club_detail(request, slug):
    club = get_object_or_404(
        Club.objects.select_related("application").prefetch_related(
            "bureau_members",
            "departments",
        ),
        slug=slug,
        is_active=True
    )
    posts = club.posts.annotate(
        like_count=Count("likes", distinct=True)
    ).prefetch_related("comments__user")

    if request.user.is_authenticated and request.user.role != "CLUB":
        posts = posts.annotate(
            user_has_liked=Exists(
                PostLike.objects.filter(
                    post_id=OuterRef("pk"),
                    user=request.user,
                )
            )
        )
    else:
        posts = posts.annotate(
            user_has_liked=Value(False, output_field=BooleanField())
        )

    membership_request = None
    is_following = False
    if request.user.is_authenticated and request.user.role == "STUDENT":
        membership_request = MembershipRequest.objects.filter(
            student=request.user,
            club=club,
        ).first()
        is_following = ClubFollow.objects.filter(
            user=request.user,
            club=club,
        ).exists()

    return render(
        request,
        "clubs/club_detail.html",
        {
            "club": club,
            "can_manage_memberships": (
                request.user.is_authenticated
                and club.account_id == request.user.pk
            ),
            "posts": posts,
            "membership_request": membership_request,
            "is_following": is_following,
            "follower_count": club.followers.count(),
            "member_count": club.membership_requests.filter(
                status=MembershipRequest.Status.APPROVED,
            ).count(),
        }
    )


@login_required
def club_dashboard(request):
    club = _get_account_club(request)
    if request.method == "POST":
        settings_form = ClubSettingsForm(request.POST, instance=club)
        bureau_formset = ClubBureauMemberFormSet(
            request.POST,
            instance=club,
            prefix="bureau",
        )
        department_formset = ClubDepartmentFormSet(
            request.POST,
            instance=club,
            prefix="departments",
        )
        if (
            settings_form.is_valid()
            and bureau_formset.is_valid()
            and department_formset.is_valid()
        ):
            with transaction.atomic():
                club = settings_form.save()
                club.account.email = club.official_email
                club.account.save(update_fields=["email"])
                bureau_formset.save()
                department_formset.save()
            messages.success(request, "Club information has been updated.")
            return redirect("clubs:dashboard")
    else:
        settings_form = ClubSettingsForm(instance=club)
        bureau_formset = ClubBureauMemberFormSet(
            instance=club,
            prefix="bureau",
        )
        department_formset = ClubDepartmentFormSet(
            instance=club,
            prefix="departments",
        )

    return render(
        request,
        "clubs/dashboard.html",
        {
            "club": club,
            "settings_form": settings_form,
            "bureau_formset": bureau_formset,
            "department_formset": department_formset,
            "post_form": ClubPostForm(),
            "member_count": MembershipRequest.objects.filter(
                club=club,
                status=MembershipRequest.Status.APPROVED,
            ).count(),
            "pending_membership_count": MembershipRequest.objects.filter(
                club=club,
                status=MembershipRequest.Status.PENDING,
            ).count(),
            "members_by_department": MembershipRequest.objects.filter(
                club=club,
                status=MembershipRequest.Status.APPROVED,
            ).values("department__name").annotate(total=Count("id")).order_by(
                "department__name"
            ),
            "recent_membership_activity": MembershipRequest.objects.filter(
                club=club,
            ).select_related("student", "department").order_by("-updated_at")[:5],
            "recent_notifications": club.notifications.all()[:5],
        },
    )


@login_required
@require_POST
def create_post(request):
    club = _get_account_club(request)
    form = ClubPostForm(request.POST)
    if form.is_valid():
        post = form.save(commit=False)
        post.club = club
        post.save()
        notify_club_announcement(club, form.cleaned_data["content"])
        if club.followers.exists() and not club.notifications.filter(
            title="New club announcement",
            message=form.cleaned_data["content"],
        ).exists():
            ClubNotification.objects.create(
                club=club,
                title="New club announcement",
                message=form.cleaned_data["content"],
            )
        messages.success(request, "Your post has been published.")
    else:
        messages.error(request, form.errors["content"][0])
    return redirect("clubs:dashboard")


@login_required
def edit_post(request, post_id):
    club = _get_account_club(request)
    post = get_object_or_404(ClubPost, pk=post_id, club=club)
    if request.method == "POST":
        form = ClubPostForm(request.POST, instance=post)
        if form.is_valid():
            post = form.save(commit=False)
            post.save()
            messages.success(request, "Post updated.")
        else:
            messages.error(request, form.errors["content"][0])
        return redirect("clubs:club_detail", slug=club.slug)
    else:
        form = ClubPostForm(instance=post)
        return render(
            request,
            "clubs/edit_post.html",
            {"club": club, "form": form, "post": post},
        )


@login_required
@require_POST
def delete_post(request, post_id):
    club = _get_account_club(request)
    post = get_object_or_404(ClubPost, pk=post_id, club=club)
    if post.club.account_id == club.account_id:
        post.delete()
        messages.success(request, "Post deleted.")
    else:
        messages.error(request, "Not authorized to delete this post.")
    return redirect("clubs:club_detail", slug=club.slug)


@login_required
@require_POST
def toggle_post_like(request, post_id):
    if request.user.role == "CLUB":
        messages.error(request, "Club accounts cannot react to posts.")
        return redirect("clubs:discover_clubs")

    post = get_object_or_404(
        ClubPost.objects.select_related("club"),
        pk=post_id,
        club__is_active=True,
    )
    like, created = PostLike.objects.get_or_create(
        post=post,
        user=request.user,
    )
    if not created:
        like.delete()
    return redirect("clubs:club_detail", slug=post.club.slug)


@login_required
@require_POST
def add_post_comment(request, post_id):
    if request.user.role == "CLUB":
        messages.error(request, "Club accounts cannot comment on posts.")
        return redirect("clubs:discover_clubs")

    post = get_object_or_404(
        ClubPost.objects.select_related("club"),
        pk=post_id,
        club__is_active=True,
    )
    form = PostCommentForm(request.POST)
    if form.is_valid():
        PostComment.objects.create(
            post=post,
            user=request.user,
            content=form.cleaned_data["content"],
        )
    else:
        messages.error(request, form.errors["content"][0])
    return redirect("clubs:club_detail", slug=post.club.slug)


def _get_account_club(request):
    if request.user.role != "CLUB":
        raise PermissionDenied
    return get_object_or_404(
        Club,
        account=request.user,
        is_active=True,
    )
