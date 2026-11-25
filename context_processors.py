from notifications.models import Notification
from communications.models import Conversation


def notification_context(request):
    if not request.user.is_authenticated:
        return {}
    notifications = Notification.objects.filter(recipient=request.user)
    return {
        "notification_unread_count": notifications.filter(is_read=False).count(),
        "recent_notifications": notifications[:5],
        "message_unread_count": Conversation.objects.filter(
            participant_one=request.user,
        ).filter(
            messages__read_at__isnull=True,
        ).exclude(
            messages__sender=request.user,
        ).count()
        + Conversation.objects.filter(
            participant_two=request.user,
        ).filter(
            messages__read_at__isnull=True,
        ).exclude(
            messages__sender=request.user,
        ).count(),
    }
