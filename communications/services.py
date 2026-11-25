from django.conf import settings
from django.urls import reverse
from datetime import timedelta
from django.utils import timezone

from accounts.models import User
from clubs.models import Club
from organizations.models import OrganizationProfile

from notifications.models import Notification
from notifications.services import create_notification

from .models import Conversation


def ordered_participants(first, second):
    return (first, second) if first.pk < second.pk else (second, first)


def can_start_conversation(sender, recipient):
    if not sender.is_authenticated or sender.pk == recipient.pk:
        return False
    if sender.role == User.Role.STUDENT and recipient.role == User.Role.CLUB:
        return Club.objects.filter(
            account=recipient, is_active=True, is_hidden=False
        ).exists()
    if sender.role == User.Role.CLUB and recipient.role == User.Role.STUDENT:
        return False
    if sender.role == User.Role.CLUB and recipient.role in {
        User.Role.SPONSOR,
        User.Role.PARTNER,
    }:
        return OrganizationProfile.objects.filter(
            owner=recipient, is_hidden=False
        ).exists()
    if sender.role in {User.Role.SPONSOR, User.Role.PARTNER} and recipient.role == User.Role.CLUB:
        return Club.objects.filter(
            account=recipient, is_active=True, is_hidden=False
        ).exists()
    return False


def get_or_create_conversation(first, second):
    participant_one, participant_two = ordered_participants(first, second)
    return Conversation.objects.get_or_create(
        participant_one=participant_one,
        participant_two=participant_two,
    )


def notify_new_message(message):
    recipient = message.conversation.participant_for(message.sender)
    if recipient is None or recipient.pk == message.sender_id:
        return None
    return create_notification(
        recipient,
        Notification.Type.MESSAGE_RECEIVED,
        "New message",
        f"{message.sender.get_full_name() or message.sender.username} sent you a message.",
        reverse("communications:conversation", kwargs={"conversation_id": message.conversation_id}),
    )


def can_edit_message(message):
    window_minutes = getattr(settings, "MESSAGE_EDIT_WINDOW_MINUTES", 15)
    return (
        not message.is_deleted
        and message.created_at >= timezone.now() - timedelta(minutes=window_minutes)
    )
