
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, router, transaction
from apps.leads.models import Lead
from apps.organizations.models import OrganizationMembership


class Activity(models.Model):

    class ActivityType(models.TextChoices):
        CALL = "call", "تماس تلفنی"
        MEETING = "meeting", "جلسه"
        EMAIL = "email", "ایمیل"
        MESSAGE = "message", "پیام"
        DEMO = "demo", "برگزاری دمو"
        FOLLOW_UP = "follow_up", "پیگیری"
        OTHER = "other", "سایر"

    class Channel(models.TextChoices):
        PHONE = "phone", "تلفن"
        WHATSAPP = "whatsapp", "واتساپ"
        EMAIL = "email", "ایمیل"
        IN_PERSON = "in_person", "حضوری"
        WEBSITE = "website", "وب‌سایت"
        OTHER = "other", "سایر"

    class Result(models.TextChoices):
        SUCCESSFUL = "successful", "موفق"
        NO_ANSWER = "no_answer", "پاسخ نداد"
        BUSY = "busy", "مشغول بود"
        NOT_INTERESTED = "not_interested", "عدم تمایل"
        CALLBACK = "callback", "درخواست تماس مجدد"
        DEMO_SCHEDULED = "demo_scheduled", "دمو برنامه‌ریزی شد"
        OTHER = "other", "سایر"

    class FollowUpStatus(models.TextChoices):
        PENDING = "pending", "در انتظار"
        COMPLETED = "completed", "انجام شده"
        CANCELLED = "cancelled", "لغو شده"

    @property
    def follow_up_status_choices(self):
        return self.FollowUpStatus.choices
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="activities",
        verbose_name="سازمان",
    )

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="activities",
        verbose_name="پروژه",
    )

    lead = models.ForeignKey(
        "leads.Lead",
        on_delete=models.PROTECT,
        related_name="activities",
        verbose_name="لید",
    )

    activity_type = models.CharField(
        max_length=30,
        choices=ActivityType.choices,
        verbose_name="نوع فعالیت",
    )

    channel = models.CharField(
        max_length=30,
        choices=Channel.choices,
        verbose_name="کانال ارتباطی",
    )

    result = models.CharField(
        max_length=30,
        choices=Result.choices,
        verbose_name="نتیجه فعالیت",
    )

    description = models.TextField(
        verbose_name="شرح فعالیت",
    )

    happened_at = models.DateTimeField(
        verbose_name="زمان انجام فعالیت",
    )

    next_action = models.CharField(
        max_length=250,
        blank=True,
        verbose_name="اقدام بعدی",
    )

    follow_up_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="زمان پیگیری بعدی",
    )

    follow_up_status = models.CharField(
        max_length=20,
        choices=FollowUpStatus.choices,
        default=FollowUpStatus.PENDING,
        verbose_name="وضعیت پیگیری",
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="زمان انجام پیگیری",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_activities",
        verbose_name="ثبت‌کننده",
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_sales_activities",
        verbose_name="کارشناس مسئول پیگیری",
    )
    attachment = models.FileField(
        upload_to="activities/attachments/%Y/%m/",
        null=True,
        blank=True,
        verbose_name="فایل پیوست",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ثبت",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین بروزرسانی",
    )

    class Meta:
        db_table = "activities"
        ordering = ["-happened_at"]
        verbose_name = "فعالیت فروش"
        verbose_name_plural = "فعالیت‌های فروش"

        indexes = [
            models.Index(
                fields=["organization", "lead", "happened_at"],
                name="activity_org_lead_date_idx",
            ),
            models.Index(
                fields=["organization", "follow_up_at"],
                name="activity_org_followup_idx",
            ),
        ]

    def save(self, **kwargs):
        if not self._state.adding:
            return super().save(**kwargs)

        using = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        kwargs["using"] = using
        with transaction.atomic(using=using):
            # Serialize first registrations, including activities created in admin.
            self.lead = Lead.objects.using(using).select_for_update().get(
                pk=self.lead_id, organization_id=self.organization_id,
            )
            # first_action_at can be reset by referrals, unlike activity history.
            first = not Activity.objects.using(using).filter(lead_id=self.lead_id).exists()
            super().save(**kwargs)
            if first and self.lead.assigned_to_id != self.created_by_id:
                self.lead.assigned_to_id = self.created_by_id
                self.lead.save(using=using, update_fields=["assigned_to", "updated_at"])

    def clean(self):
        super().clean()

        errors = {}
        if self.assigned_to and self.organization_id:
            is_member = OrganizationMembership.objects.filter(
                organization=self.organization,
                user=self.assigned_to,
                status="active",
            ).exists()

            if not is_member and not self.assigned_to.is_superuser:
                raise ValidationError({
                    "assigned_to": "این کاربر عضو فعال سازمان نیست."
                })

        if self.project_id and self.organization_id:
            if self.project.organization_id != self.organization_id:
                errors["project"] = "پروژه متعلق به این سازمان نیست."

        if self.lead_id and self.organization_id:
            if self.lead.organization_id != self.organization_id:
                errors["lead"] = "لید متعلق به این سازمان نیست."

            elif self.project_id and self.lead.project_id != self.project_id:
                errors["lead"] = "لید متعلق به پروژه انتخاب‌شده نیست."

        if self.follow_up_at and self.happened_at:
            if self.follow_up_at < self.happened_at:
                errors["follow_up_at"] = "زمان پیگیری نمی‌تواند قبل از زمان فعالیت باشد."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.get_activity_type_display()} - {self.lead.subject}"
