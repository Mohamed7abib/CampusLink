from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from clubs.models import Club
from organizations.models import OrganizationProfile

from .forms import MessageForm, MessageReportForm
from .models import Conversation, Message, MessageReport
from .services import (
    can_edit_message,
    can_start_conversation,
    get_or_create_conversation,
    notify_new_message,
)


def _conversation_for_user(request, conversation_id):
    return get_object_or_404(
        Conversation.objects.select_related("participant_one", "participant_two"),
        Q(participant_one=request.user) | Q(participant_two=request.user),
        pk=conversation_id,
    )


def _unread_filter(user):
    return Q(messages__read_at__isnull=True) & ~Q(messages__sender=user)


@login_required
def inbox(request):
    conversations = Conversation.objects.filter(
        Q(participant_one=request.user) | Q(participant_two=request.user),
    ).annotate(
        unread_count=Count("messages", filter=_unread_filter(request.user)),
    ).select_related("participant_one", "participant_two").order_by("-updated_at")
    query = request.GET.get("q", "").strip()
    if query:
        conversations = conversations.filter(
            Q(participant_one__username__icontains=query)
            | Q(participant_one__email__icontains=query)
            | Q(participant_two__username__icontains=query)
            | Q(participant_two__email__icontains=query)
        )
    page_obj = Paginator(conversations, 10).get_page(request.GET.get("page"))
    return render(
        request,
        "communications/inbox.html",
        {
            "page_obj": page_obj,
            "conversations": page_obj.object_list,
            "query": query,
        },
    )


@login_required
def conversation_detail(request, conversation_id):
    conversation = _conversation_for_user(request, conversation_id)
    messages_page = Paginator(
        conversation.messages.select_related("sender").order_by("-created_at"),
        20,
    ).get_page(request.GET.get("page"))
    return render(
        request,
        "communications/conversation.html",
        {
            "conversation": conversation,
            "messages_page": messages_page,
            "message_form": MessageForm(),
            "report_form": MessageReportForm(),
            "other_participant": conversation.participant_for(request.user),
            "can_edit_minutes": getattr(settings, "MESSAGE_EDIT_WINDOW_MINUTES", 15),
        },
    )


@login_required
@require_POST
def send_message(request, conversation_id):
    conversation = _conversation_for_user(request, conversation_id)
    form = MessageForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a valid message before sending.")
        return redirect("communications:conversation", conversation_id=conversation.pk)
    with transaction.atomic():
        message = form.save(commit=False)
        message.conversation = conversation
        message.sender = request.user
        message.save()
        conversation.save(update_fields=["updated_at"])
        notify_new_message(message)
    messages.success(request, "Message sent.")
    return redirect("communications:conversation", conversation_id=conversation.pk)


@login_required
def start_conversation(request, user_id):
    recipient = get_object_or_404(User, pk=user_id)
    if not can_start_conversation(request.user, recipient):
        raise PermissionDenied
    form = MessageForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            conversation, _ = get_or_create_conversation(request.user, recipient)
            message = form.save(commit=False)
            message.conversation = conversation
            message.sender = request.user
            message.save()
            conversation.save(update_fields=["updated_at"])
            notify_new_message(message)
        messages.success(request, "Message sent.")
        return redirect("communications:conversation", conversation_id=conversation.pk)
    return render(
        request,
        "communications/start.html",
        {"recipient": recipient, "form": form},
    )


@login_required
@require_POST
def mark_conversation_read(request, conversation_id):
    conversation = _conversation_for_user(request, conversation_id)
    conversation.messages.filter(
        read_at__isnull=True,
    ).exclude(sender=request.user).update(read_at=timezone.now())
    return redirect("communications:conversation", conversation_id=conversation.pk)


@login_required
@require_POST
def edit_message(request, message_id):
    message = get_object_or_404(
        Message.objects.select_related("conversation"),
        pk=message_id,
        sender=request.user,
    )
    if not message.conversation.has_participant(request.user):
        raise PermissionDenied
    if not can_edit_message(message):
        messages.error(request, "This message can no longer be edited.")
        return redirect("communications:conversation", conversation_id=message.conversation_id)
    form = MessageForm(request.POST, instance=message)
    if form.is_valid():
        message = form.save(commit=False)
        message.edited_at = timezone.now()
        message.save(update_fields=["body", "edited_at"])
        messages.success(request, "Message edited.")
    else:
        messages.error(request, "Enter a valid message before saving.")
    return redirect("communications:conversation", conversation_id=message.conversation_id)


@login_required
@require_POST
def delete_message(request, message_id):
    message = get_object_or_404(
        Message.objects.select_related("conversation"),
        pk=message_id,
        sender=request.user,
    )
    if not message.conversation.has_participant(request.user):
        raise PermissionDenied
    if not can_edit_message(message):
        messages.error(request, "This message can no longer be deleted.")
    else:
        conversation_id = message.conversation_id
        message.soft_delete()
        messages.success(request, "Message deleted.")
        return redirect("communications:conversation", conversation_id=conversation_id)
    return redirect("communications:conversation", conversation_id=message.conversation_id)


@login_required
@require_POST
def report_message(request, message_id):
    message = get_object_or_404(
        Message.objects.select_related("conversation"),
        pk=message_id,
    )
    if not message.conversation.has_participant(request.user):
        raise PermissionDenied
    if message.sender_id == request.user.pk:
        messages.error(request, "You cannot report your own message.")
        return redirect("communications:conversation", conversation_id=message.conversation_id)
    form = MessageReportForm(request.POST)
    if form.is_valid():
        report, created = MessageReport.objects.get_or_create(
            message=message,
            reporter=request.user,
            defaults={
                "reason": form.cleaned_data["reason"],
                "details": form.cleaned_data["details"],
            },
        )
        messages.success(
            request,
            "Message reported." if created else "You already reported this message.",
        )
    else:
        messages.error(request, "Please provide a report reason.")
    return redirect("communications:conversation", conversation_id=message.conversation_id)


@login_required
def contact_club(request, slug):
    club = get_object_or_404(Club, slug=slug, is_active=True, is_hidden=False)
    if club.account_id is None:
        raise PermissionDenied
    return redirect("communications:start", user_id=club.account_id)


@login_required
def contact_organization(request, slug):
    organization = get_object_or_404(
        OrganizationProfile, slug=slug, is_hidden=False
    )
    if request.user.role != User.Role.CLUB:
        raise PermissionDenied
    return redirect("communications:start", user_id=organization.owner_id)
