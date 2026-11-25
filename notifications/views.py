from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Notification, NotificationPreference


@login_required
def notification_preferences(request):
    """Display and update notification preferences."""
    # Get or create preferences for each category
    preferences = {}
    for category in dict(NotificationPreference.Category.choices).keys():
        obj, created = NotificationPreference.objects.get_or_create(
            user=request.user,
            category=category,
        )
        preferences[category] = obj.enabled

    if request.method == "POST":
        for category in dict(NotificationPreference.Category.choices).keys():
            enabled = request.POST.get(f"category_{category}") == "on"
            pref, created = NotificationPreference.objects.get_or_create(
                user=request.user,
                category=category,
            )
            pref.enabled = enabled
            pref.save()
        messages.success(request, "Notification preferences saved.")
        return redirect("notifications:preferences")

    category_choices = list(NotificationPreference.Category.choices)
    enabled = {cat: enabled for cat, enabled in preferences.items()}

    return render(
        request,
        "notifications/preferences.html",
        {"category_choices": category_choices, "enabled": enabled},
    )


@login_required
def notification_list(request):
    selected_filter = request.GET.get("filter", "all")
    notifications = Notification.objects.filter(recipient=request.user)
    if selected_filter == "unread":
        notifications = notifications.filter(is_read=False)
    elif selected_filter == "read":
        notifications = notifications.filter(is_read=True)
    else:
        selected_filter = "all"

    page_obj = Paginator(notifications, 10).get_page(request.GET.get("page"))
    return render(
        request,
        "notifications/list.html",
        {
            "page_obj": page_obj,
            "notifications": page_obj.object_list,
            "selected_filter": selected_filter,
        },
    )


@login_required
@require_POST
def mark_notification_read(request, notification_id):
    notification = get_object_or_404(
        Notification,
        pk=notification_id,
        recipient=request.user,
    )
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    return redirect("notifications:list")


@login_required
@require_POST
def mark_all_notifications_read(request):
    Notification.objects.filter(
        recipient=request.user,
        is_read=False,
    ).update(is_read=True)
    return redirect("notifications:list")
