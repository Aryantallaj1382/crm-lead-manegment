from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):

    class Level(models.TextChoices):
        INFO = "info", "اطلاع‌رسانی"
        SUCCESS = "success", "موفقیت"
        WARNING = "warning", "هشدار"
        ERROR = "error", "خطا"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
        verbose_name="کاربر دریافت‌کننده",
        help_text="در صورت خالی بودن، اعلان برای همه کاربران است.",
    )

    message = models.TextField(
        verbose_name="متن اعلان",
    )

    level = models.CharField(
        max_length=20,
        choices=Level.choices,
        default=Level.INFO,
        verbose_name="نوع اعلان",
    )

    link = models.CharField(
        max_length=500,
        blank=True,
        default="",
        verbose_name="لینک داخلی",
        help_text="مثال: /organizations/1/leads/",
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        verbose_name="زمان ایجاد",
    )

    class Meta:
        verbose_name = "اعلان"
        verbose_name_plural = "اعلان‌ها"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="notif_user_created_idx",
            ),
        ]

    @property
    def is_public(self):
        return self.user_id is None

    def __str__(self):
        if self.user_id:
            return f"کاربر {self.user_id}: {self.message[:50]}"

        return f"همه کاربران: {self.message[:50]}"


class NotificationRead(models.Model):

    notification = models.ForeignKey(
        Notification,
        on_delete=models.CASCADE,
        related_name="reads",
        verbose_name="اعلان",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_reads",
        verbose_name="کاربر",
    )

    read_at = models.DateTimeField(
        default=timezone.now,
        verbose_name="زمان خواندن",
    )

    class Meta:
        verbose_name = "وضعیت خواندن اعلان"
        verbose_name_plural = "وضعیت خواندن اعلان‌ها"
        constraints = [
            models.UniqueConstraint(
                fields=["notification", "user"],
                name="unique_notification_read_user",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "notification"],
                name="notif_read_user_idx",
            ),
        ]

    def __str__(self):
        return (
            f"اعلان {self.notification_id} "
            f"خوانده‌شده توسط کاربر {self.user_id}"
        )