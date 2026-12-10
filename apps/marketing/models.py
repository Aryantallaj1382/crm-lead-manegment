
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Campaign(models.Model):

    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        PLANNED = "planned", "برنامه‌ریزی‌شده"
        ACTIVE = "active", "فعال"
        PAUSED = "paused", "متوقف‌شده"
        COMPLETED = "completed", "تکمیل‌شده"
        CANCELLED = "cancelled", "لغوشده"

    class Channel(models.TextChoices):
        WEBSITE = "website", "وب‌سایت"
        INSTAGRAM = "instagram", "اینستاگرام"
        TELEGRAM = "telegram", "تلگرام"
        GOOGLE = "google", "گوگل"
        EMAIL = "email", "ایمیل مارکتینگ"
        SMS = "sms", "پیامک"
        ADS = "ads", "تبلیغات"
        OTHER = "other", "سایر"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="marketing_campaigns",
        verbose_name="سازمان",
    )

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="marketing_campaigns",
        verbose_name="پروژه",
    )

    name = models.CharField(
        max_length=200,
        verbose_name="نام کمپین",
    )

    description = models.TextField(
        blank=True,
        verbose_name="توضیحات",
    )

    channel = models.CharField(
        max_length=30,
        choices=Channel.choices,
        default=Channel.OTHER,
        verbose_name="کانال بازاریابی",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
        verbose_name="وضعیت",
    )

    budget = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        verbose_name="بودجه کمپین",
    )

    actual_cost = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        verbose_name="هزینه واقعی",
    )

    start_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="تاریخ شروع",
    )

    end_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="تاریخ پایان",
    )

    landing_page = models.URLField(
        blank=True,
        verbose_name="صفحه فرود",
    )

    utm_source = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="UTM Source",
    )

    utm_medium = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="UTM Medium",
    )

    utm_campaign = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="UTM Campaign",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_marketing_campaigns",
        verbose_name="ایجادکننده",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ایجاد",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین بروزرسانی",
    )

    def clean(self):
        super().clean()

        errors = {}

        if self.project_id and self.organization_id:
            if self.project.organization_id != self.organization_id:
                errors["project"] = "پروژه انتخاب‌شده متعلق به این سازمان نیست."

        if self.budget < 0:
            errors["budget"] = "بودجه نمی‌تواند منفی باشد."

        if self.actual_cost < 0:
            errors["actual_cost"] = "هزینه واقعی نمی‌تواند منفی باشد."

        if self.start_date and self.end_date:
            if self.end_date < self.start_date:
                errors["end_date"] = "تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد."

        if errors:
            raise ValidationError(errors)

    class Meta:
        db_table = "marketing_campaigns"
        ordering = ["-created_at"]
        verbose_name = "کمپین بازاریابی"
        verbose_name_plural = "کمپین‌های بازاریابی"

        indexes = [
            models.Index(
                fields=["organization", "status"],
                name="mkt_org_status_idx",
            ),
            models.Index(
                fields=["project", "status"],
                name="mkt_project_status_idx",
            ),
        ]

    def __str__(self):
        return self.name
