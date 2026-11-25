import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from clubs.models import Club
from memberships.models import MembershipRequest

from .forms import EventForm
from .models import Event, EventRegistration
from .services import (
    notify_event_cancelled,
    notify_event_updated,
    notify_registration,
    notify_registration_cancelled,
    notify_waitlist_promoted,
)


def _visible_events(request):
    visibility = Q(visibility=Event.Visibility.PUBLIC)
    if request.user.is_authenticated:
        visibility |= Q(
            visibility=Event.Visibility.FOLLOWERS,
            club__followers__user=request.user,
        )
        visibility |= Q(
            visibility=Event.Visibility.MEMBERS,
            club__membership_requests__student=request.user,
            club__membership_requests__status=MembershipRequest.Status.APPROVED,
        )
    return Event.objects.filter(
        club__is_active=True,
        club__is_hidden=False,
        status=Event.Status.PUBLISHED,
        is_hidden=False,
    ).filter(visibility).distinct()


def _managed_club(request):
    if request.user.role != "CLUB":
        raise PermissionDenied
    return get_object_or_404(
        Club,
        account=request.user,
        is_active=True,
    )


def _managed_event(request, event_id):
    club = _managed_club(request)
    return get_object_or_404(
        Event.objects.select_related("club"),
        pk=event_id,
        club=club,
    )


def _can_view_event(request, event):
    if event.is_hidden:
        return event.club.account_id == getattr(request.user, "pk", None)
    if event.club.account_id == getattr(request.user, "pk", None):
        return True
    if event.status not in {Event.Status.PUBLISHED, Event.Status.CANCELLED}:
        return False
    if event.visibility == Event.Visibility.PUBLIC:
        return True
    if not request.user.is_authenticated:
        return False
    if event.visibility == Event.Visibility.FOLLOWERS:
        return event.club.followers.filter(user=request.user).exists()
    return event.club.membership_requests.filter(
        student=request.user,
        status=MembershipRequest.Status.APPROVED,
    ).exists()


def _promote_waitlisted(event):
    if event.capacity is None:
        available = True
    else:
        available = event.registrations.filter(
            status=EventRegistration.Status.REGISTERED,
        ).count() < event.capacity
    if not available:
        return None
    registration = event.registrations.select_for_update().filter(
        status=EventRegistration.Status.WAITLISTED,
    ).select_related("student").order_by("created_at").first()
    if registration is None:
        return None
    registration.status = EventRegistration.Status.REGISTERED
    registration.save(update_fields=["status", "updated_at"])
    return registration


def discover_events(request):
    events = _visible_events(request).select_related("club")
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    club_id = request.GET.get("club", "").strip()
    period = request.GET.get("period", "upcoming").strip()
    sort = request.GET.get("sort", "date").strip()
    date_from = parse_date(request.GET.get("date_from", "").strip())
    date_to = parse_date(request.GET.get("date_to", "").strip())
    now = timezone.now()

    if query:
        events = events.filter(
            Q(title__icontains=query) | Q(description__icontains=query)
        )
    if category:
        events = events.filter(category=category)
    if club_id.isdigit():
        events = events.filter(club_id=club_id)
    if date_from:
        events = events.filter(start_at__date__gte=date_from)
    if date_to:
        events = events.filter(start_at__date__lte=date_to)
    if period == "ongoing":
        events = events.filter(start_at__lte=now, end_at__gt=now)
    elif period == "past":
        events = events.filter(end_at__lte=now)
    else:
        period = "upcoming"
        events = events.filter(start_at__gt=now)

    if sort == "title":
        events = events.order_by("title", "start_at")
    elif sort == "recent":
        events = events.order_by("-created_at")
    else:
        sort = "date"
        events = events.order_by("start_at", "title")

    page_obj = Paginator(events, 9).get_page(request.GET.get("page"))
    query_params = request.GET.copy()
    query_params.pop("page", None)
    return render(
        request,
        "events/discover.html",
        {
            "page_obj": page_obj,
            "events": page_obj.object_list,
            "categories": Event.objects.filter(
                club__is_active=True,
                club__is_hidden=False,
                status=Event.Status.PUBLISHED,
                is_hidden=False,
            ).values_list("category", flat=True).distinct().order_by("category"),
            "clubs": Club.objects.filter(
                is_active=True,
                is_hidden=False,
                events__status=Event.Status.PUBLISHED,
                events__is_hidden=False,
            ).distinct().order_by("name"),
            "query": query,
            "selected_category": category,
            "selected_club": club_id,
            "selected_period": period,
            "selected_sort": sort,
            "date_from": request.GET.get("date_from", ""),
            "date_to": request.GET.get("date_to", ""),
            "query_string": query_params.urlencode(),
        },
    )


def event_detail(request, event_id):
    event = get_object_or_404(
        Event.objects.select_related("club"),
        pk=event_id,
    )
    registration = None
    if request.user.is_authenticated:
        registration = event.registrations.filter(student=request.user).first()
    if not _can_view_event(request, event) and registration is None:
        raise PermissionDenied
    registration_open = not (
        event.registration_deadline
        and timezone.now() > event.registration_deadline
    )
    return render(
        request,
        "events/detail.html",
        {
            "event": event,
            "registration": registration,
            "can_register": (
                request.user.is_authenticated
                and request.user.role == "STUDENT"
                and event.status == Event.Status.PUBLISHED
                and registration_open
            ),
            "registration_open": registration_open,
        },
    )


@login_required
@require_POST
def register_for_event(request, event_id):
    if request.user.role != "STUDENT":
        raise PermissionDenied
    with transaction.atomic():
        event = get_object_or_404(
            Event.objects.select_for_update().select_related("club"),
            pk=event_id,
            status=Event.Status.PUBLISHED,
        )
        if not _can_view_event(request, event):
            raise PermissionDenied
        if (
            event.registration_deadline
            and timezone.now() > event.registration_deadline
        ):
            messages.error(request, "Registration for this event has closed.")
            return redirect("events:detail", event_id=event.pk)
        registration = EventRegistration.objects.select_for_update().filter(
            event=event,
            student=request.user,
        ).first()
        if registration and registration.status != EventRegistration.Status.CANCELLED:
            messages.info(request, "You already have an active registration.")
            return redirect("events:detail", event_id=event.pk)

        registered_count = event.registrations.filter(
            status=EventRegistration.Status.REGISTERED,
        ).count()
        is_full = event.capacity is not None and registered_count >= event.capacity
        if is_full and not event.waitlist_enabled:
            messages.error(request, "This event is full.")
            return redirect("events:detail", event_id=event.pk)
        new_status = (
            EventRegistration.Status.WAITLISTED
            if is_full
            else EventRegistration.Status.REGISTERED
        )
        if registration:
            registration.status = new_status
            registration.attended_at = None
            registration.attended_by = None
            registration.save(
                update_fields=[
                    "status",
                    "attended_at",
                    "attended_by",
                    "updated_at",
                ]
            )
        else:
            registration = EventRegistration.objects.create(
                event=event,
                student=request.user,
                status=new_status,
            )
        notify_registration(registration)
    messages.success(
        request,
        (
            "You joined the event waitlist."
            if registration.status == EventRegistration.Status.WAITLISTED
            else "You are registered for this event."
        ),
    )
    return redirect("events:detail", event_id=event.pk)


@login_required
@require_POST
def cancel_registration(request, event_id):
    if request.user.role != "STUDENT":
        raise PermissionDenied
    registration = get_object_or_404(
        EventRegistration.objects.select_related("event"),
        event_id=event_id,
        student=request.user,
    )
    with transaction.atomic():
        registration = EventRegistration.objects.select_for_update().select_related(
            "event"
        ).get(pk=registration.pk)
        if registration.status == EventRegistration.Status.CANCELLED:
            messages.info(request, "Your registration is already cancelled.")
            return redirect("events:detail", event_id=event_id)
        if registration.event.start_at <= timezone.now():
            messages.error(request, "Registrations cannot be cancelled after the event starts.")
            return redirect("events:detail", event_id=event_id)
        registration.status = EventRegistration.Status.CANCELLED
        registration.save(update_fields=["status", "updated_at"])
        notify_registration_cancelled(registration)
        promoted = _promote_waitlisted(registration.event)
        if promoted:
            notify_waitlist_promoted(promoted)
    messages.success(request, "Your event registration was cancelled.")
    return redirect("events:detail", event_id=event_id)


@login_required
def my_registrations(request):
    registrations = EventRegistration.objects.filter(
        student=request.user,
    ).select_related("event", "event__club").order_by("-created_at")
    page_obj = Paginator(registrations, 10).get_page(request.GET.get("page"))
    return render(
        request,
        "events/my_registrations.html",
        {"page_obj": page_obj, "registrations": page_obj.object_list},
    )


@login_required
def manage_events(request):
    club = _managed_club(request)
    events = club.events.annotate(
        registration_total=Count(
            "registrations",
            filter=Q(
                registrations__status=EventRegistration.Status.REGISTERED
            ),
        ),
    ).order_by("-created_at")
    return render(
        request,
        "events/manage.html",
        {"club": club, "events": events},
    )


@login_required
def create_event(request):
    club = _managed_club(request)
    form = EventForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        event = form.save(commit=False)
        event.club = club
        event.save()
        messages.success(request, "Event draft created.")
        return redirect("events:manage")
    return render(
        request,
        "events/form.html",
        {"form": form, "club": club, "heading": "Create event"},
    )


@login_required
def edit_event(request, event_id):
    event = _managed_event(request, event_id)
    previous = {
        "start_at": event.start_at,
        "end_at": event.end_at,
        "location": event.location,
    }
    form = EventForm(request.POST or None, request.FILES or None, instance=event)
    if request.method == "POST" and form.is_valid():
        event = form.save()
        changes = [
            label
            for field, label in (
                ("start_at", "date or time"),
                ("end_at", "date or time"),
                ("location", "location"),
            )
            if previous[field] != getattr(event, field)
        ]
        if event.status == Event.Status.PUBLISHED and changes:
            notify_event_updated(event, sorted(set(changes)))
        messages.success(request, "Event updated.")
        return redirect("events:manage")
    return render(
        request,
        "events/form.html",
        {"form": form, "club": event.club, "event": event, "heading": "Edit event"},
    )


@login_required
@require_POST
def delete_event(request, event_id):
    event = _managed_event(request, event_id)
    if event.registrations.filter(
        status__in=[
            EventRegistration.Status.REGISTERED,
            EventRegistration.Status.WAITLISTED,
        ]
    ).exists():
        messages.error(request, "Events with active registrations cannot be deleted.")
        return redirect("events:manage")
    event.delete()
    messages.success(request, "Event deleted.")
    return redirect("events:manage")


@login_required
@require_POST
def publish_event(request, event_id):
    event = _managed_event(request, event_id)
    if event.status != Event.Status.DRAFT:
        messages.error(request, "Only draft events can be published.")
        return redirect("events:manage")
    if event.start_at <= timezone.now():
        messages.error(request, "An event must start in the future.")
        return redirect("events:manage")
    event.status = Event.Status.PUBLISHED
    event.save(update_fields=["status", "updated_at"])
    messages.success(request, "Event published.")
    return redirect("events:manage")


@login_required
@require_POST
def cancel_event(request, event_id):
    event = _managed_event(request, event_id)
    if event.status == Event.Status.CANCELLED:
        messages.info(request, "This event is already cancelled.")
        return redirect("events:manage")
    event.status = Event.Status.CANCELLED
    event.save(update_fields=["status", "updated_at"])
    notify_event_cancelled(event)
    messages.success(request, "Event cancelled.")
    return redirect("events:manage")


@login_required
def participants(request, event_id):
    event = _managed_event(request, event_id)
    registrations = event.registrations.filter(
        status__in=[
            EventRegistration.Status.REGISTERED,
            EventRegistration.Status.WAITLISTED,
        ]
    ).select_related("student").order_by("status", "created_at")
    return render(
        request,
        "events/participants.html",
        {
            "event": event,
            "registrations": registrations,
            "registered_count": registrations.filter(
                status=EventRegistration.Status.REGISTERED
            ).count(),
            "attended_count": registrations.filter(
                attended_at__isnull=False
            ).count(),
        },
    )


@login_required
def export_participants(request, event_id):
    event = _managed_event(request, event_id)
    registrations = event.registrations.filter(
        status__in=[
            EventRegistration.Status.REGISTERED,
            EventRegistration.Status.WAITLISTED,
        ]
    ).select_related("student")
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = (
        f'attachment; filename="event-{event.pk}-participants.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(["Username", "Email", "Status", "Attended", "Registered at"])
    for registration in registrations:
        writer.writerow(
            [
                registration.student.username,
                registration.student.email,
                registration.get_status_display(),
                "Yes" if registration.attended_at else "No",
                registration.created_at.isoformat(),
            ]
        )
    return response


@login_required
@require_POST
def mark_attendance(request, event_id):
    event = _managed_event(request, event_id)
    registration = get_object_or_404(
        EventRegistration,
        pk=request.POST.get("registration_id"),
        event=event,
        status=EventRegistration.Status.REGISTERED,
    )
    registration.attended_at = timezone.now()
    registration.attended_by = request.user
    registration.save(update_fields=["attended_at", "attended_by", "updated_at"])
    messages.success(request, "Attendance marked.")
    return redirect("events:participants", event_id=event.pk)


@login_required
def registration_token(request, registration_id):
    registration = get_object_or_404(
        EventRegistration.objects.select_related("event", "event__club"),
        pk=registration_id,
        status=EventRegistration.Status.REGISTERED,
    )
    is_owner = registration.event.club.account_id == request.user.pk
    if registration.student_id != request.user.pk and not is_owner:
        raise PermissionDenied
    token = registration.issue_attendance_token()
    return render(
        request,
        "events/registration_token.html",
        {
            "registration": registration,
            "check_in_url": request.build_absolute_uri(
                f"/events/manage/{registration.event_id}/check-in/"
            ),
            "token": token,
        },
    )


@login_required
@require_POST
def check_in(request, event_id):
    event = _managed_event(request, event_id)
    token = request.POST.get("token", "").strip()
    registration = EventRegistration.objects.filter(
        event=event,
        status=EventRegistration.Status.REGISTERED,
        attendance_token_hash__isnull=False,
    ).select_related("student")
    matched_registration = None
    for candidate in registration:
        if candidate.has_valid_attendance_token(token):
            matched_registration = candidate
            break
    if matched_registration is None:
        messages.error(request, "The attendance token is invalid or expired.")
        return redirect("events:participants", event_id=event.pk)
    matched_registration.attended_at = timezone.now()
    matched_registration.attended_by = request.user
    matched_registration.save(
        update_fields=["attended_at", "attended_by", "updated_at"]
    )
    messages.success(request, "Attendance marked from the secure token.")
    return redirect("events:participants", event_id=event.pk)
