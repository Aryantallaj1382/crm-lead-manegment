from django.db.models import Q, Exists, OuterRef
from django.utils import timezone

from .models import Notification, NotificationRead


def get_user_notifications(user):
    """
    دریافت تمام اعلان‌های عمومی و اختصاصی کاربر
    """

    if not user or not user.is_authenticated:
        return Notification.objects.none()

    read_queryset = NotificationRead.objects.filter(
        notification_id=OuterRef("pk"),
        user=user,
    )

    return (
        Notification.objects
        .filter(
            Q(user__isnull=True) |
            Q(user=user)
        )
        .annotate(
            is_read=Exists(read_queryset)
        )
        .order_by("-created_at", "-id")
    )


def get_unread_notifications(user):
    """
    دریافت اعلان‌های خوانده‌نشده کاربر
    """

    return get_user_notifications(user).filter(
        is_read=False
    )


def get_unread_count(user):
    """
    تعداد اعلان‌های خوانده‌نشده
    """

    return get_unread_notifications(user).count()


def get_latest_notifications(user, limit=5):
    """
    آخرین اعلان‌های کاربر
    """

    return get_user_notifications(user)[:limit]


def create_notification(
    message,
    user=None,
    user_id=None,
    level=Notification.Level.INFO,
    link="",
):
    """
    ایجاد اعلان عمومی یا اختصاصی

    اگر user و user_id خالی باشند،
    اعلان برای تمام کاربران ایجاد می‌شود.
    """

    if user is not None and user_id is not None:
        raise ValueError(
            "فقط یکی از user یا user_id را ارسال کنید."
        )

    if not message or not message.strip():
        raise ValueError("متن اعلان نمی‌تواند خالی باشد.")

    if level not in Notification.Level.values:
        raise ValueError("نوع اعلان نامعتبر است.")

    if link and not (
        link.startswith("/")
        and not link.startswith("//")
    ):
        raise ValueError(
            "لینک اعلان باید یک مسیر داخلی معتبر باشد."
        )

    return Notification.objects.create(
        user=user,
        user_id=user_id,
        message=message.strip(),
        level=level,
        link=link,
    )


def notify_all(
    message,
    level=Notification.Level.INFO,
    link="",
):
    """
    ارسال اعلان برای تمام کاربران CRM
    """

    return create_notification(
        message=message,
        level=level,
        link=link,
    )


def notify_user(
    user_id,
    message,
    level=Notification.Level.INFO,
    link="",
):
    """
    ارسال اعلان برای یک کاربر مشخص
    """

    if not user_id:
        raise ValueError("شناسه کاربر الزامی است.")

    return create_notification(
        user_id=user_id,
        message=message,
        level=level,
        link=link,
    )


def mark_as_read(notification, user):
    """
    علامت‌گذاری یک اعلان به‌عنوان خوانده‌شده
    """

    read, created = NotificationRead.objects.get_or_create(
        notification=notification,
        user=user,
        defaults={
            "read_at": timezone.now(),
        },
    )

    return read


def mark_all_as_read(user):
    """
    علامت‌گذاری تمام اعلان‌های کاربر
    به‌عنوان خوانده‌شده
    """

    notifications = list(
        get_unread_notifications(user).only("id")
    )

    if not notifications:
        return 0

    NotificationRead.objects.bulk_create(
        [
            NotificationRead(
                notification_id=notification.id,
                user=user,
            )
            for notification in notifications
        ],
        ignore_conflicts=True,
    )

    return len(notifications)