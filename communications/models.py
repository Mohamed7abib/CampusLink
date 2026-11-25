from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from accounts.models import User


class Conversation(models.Model):
    participant_one = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations_as_first_participant",
    )
    participant_two = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations_as_second_participant",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["participant_one", "participant_two"],
                name="unique_conversation_participants",
            ),
            models.CheckConstraint(
                condition=~models.Q(participant_one=models.F("participant_two")),
                name="conversation_distinct_participants",
            ),
        ]
        indexes = [models.Index(fields=["participant_one", "-updated_at"])]

    def clean(self):
        if self.participant_one_id == self.participant_two_id:
            raise ValidationError("A conversation needs two different participants.")

    def participant_for(self, user):
        if self.participant_one_id == user.pk:
            return self.participant_two
        if self.participant_two_id == user.pk:
            return self.participant_one
        return None

    def has_participant(self, user):
        return user.is_authenticated and user.pk in {
            self.participant_one_id,
            self.participant_two_id,
        }

    def __str__(self):
        return f"Conversation {self.pk}"


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_messages",
    )
    body = models.TextField(max_length=5000)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["conversation", "-created_at"]),
            models.Index(fields=["conversation", "read_at"]),
        ]

    def soft_delete(self):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.body = ""
        self.save(update_fields=["is_deleted", "deleted_at", "body"])

    def __str__(self):
        return f"Message {self.pk} in conversation {self.conversation_id}"


class MessageReport(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        REVIEWED = "REVIEWED", "Reviewed"
        DISMISSED = "DISMISSED", "Dismissed"

    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name="reports",
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="message_reports",
    )
    reason = models.CharField(max_length=120)
    details = models.TextField(blank=True, max_length=2000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["message", "reporter"],
                name="unique_message_reporter",
            ),
        ]

    def clean(self):
        if self.message_id and self.reporter_id:
            conversation = self.message.conversation
            if self.reporter_id not in {
                conversation.participant_one_id,
                conversation.participant_two_id,
            }:
                raise ValidationError("Only conversation participants may report a message.")
