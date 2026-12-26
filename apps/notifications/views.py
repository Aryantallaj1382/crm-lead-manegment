from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from .services import (
    get_user_notifications,
    get_unread_notifications,
    get_unread_count,
    mark_as_read,
    mark_all_as_read,
)


@login_required
def notification_list(request):
    """
    صفحه تمام اعلان‌ها
    """

    status = request.GET.get("status", "all")

    notifications = get_user_notifications(request.user)

    if status == "unread":
        notifications = notifications.filter(
            is_read=False
        )

    elif status == "read":
        notifications = notifications.filter(
            is_read=True
        )

    elif status != "all":
        status = "all"

    paginator = Paginator(notifications, 20)

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "notifications/list.html",
        {
            "notifications": page_obj,
            "page_obj": page_obj,
            "status": status,
            "unread_count": get_unread_count(
                request.user
            ),
        },
    )


@login_required
@require_POST
def notification_mark_read(request, notification_id):
    """
    خواندن یک اعلان
    """

    notification = get_object_or_404(
        get_user_notifications(request.user),
        pk=notification_id,
    )

    mark_as_read(
        notification=notification,
        user=request.user,
    )

    return JsonResponse({
        "success": True,
        "notification_id": notification.id,
        "unread_count": get_unread_count(
            request.user
        ),
    })


@login_required
@require_POST
def notification_mark_all_read(request):
    """
    خواندن تمام اعلان‌ها
    """

    count = mark_all_as_read(request.user)

    return JsonResponse({
        "success": True,
        "marked_count": count,
        "unread_count": get_unread_count(
            request.user
        ),
    })


@login_required
def notification_unread_count(request):
    """
    تعداد اعلان‌های خوانده‌نشده
    برای به‌روزرسانی هدر
    """

    return JsonResponse({
        "success": True,
        "unread_count": get_unread_count(
            request.user
        ),
    })