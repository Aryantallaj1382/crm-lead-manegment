
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.organizations.models import Organization, OrganizationMembership
from apps.projects.models import Project
from apps.contacts.models import Contact


class Opportunity(models.Model):

    class Stage(models.TextChoices):
        NEW = "new", "جدید"
        QUALIFICATION = "qualification", "ارزیابی اولیه"
        NEEDS_ANALYSIS = "needs_analysis", "نیازسنجی"
        PROPOSAL = "proposal", "ارسال پیشنهاد"
        NEGOTIATION = "negotiation", "مذاکره"
        WON = "won", "موفق"
        LOST = "lost", "ناموفق"

    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="opportunities",
        verbose_name="سازمان",
    )

    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="opportunities",
        verbose_name="پروژه",
    )

    contact = models.ForeignKey(
        Contact,
        on_delete=models.PROTECT,
        related_name="opportunities",
        verbose_name="مخاطب",
    )

    title = models.CharField(
        max_length=255,
        verbose_name="عنوان فرصت فروش",
    )

    description = models.TextField(
        blank=True,
        verbose_name="توضیحات",
    )

    value = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        verbose_name="ارزش احتمالی قرارداد",
    )



    stage = models.CharField(
        max_length=30,
        choices=Stage.choices,
        default=Stage.NEW,
        verbose_name="مرحله فروش",
    )

    probability = models.PositiveSmallIntegerField(
        default=10,
        verbose_name="احتمال موفقیت (درصد)",
    )

    expected_close_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="تاریخ احتمالی نهایی شدن",
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_opportunities",
        verbose_name="کارشناس فروش",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_opportunities",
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

    class Meta:
        db_table = "opportunities"
        verbose_name = "فرصت فروش"
        verbose_name_plural = "فرصت‌های فروش"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["organization", "stage"],
                name="opp_org_stage_idx",
            ),
            models.Index(
                fields=["assigned_to", "stage"],
                name="opp_assigned_stage_idx",
            ),
        ]

    def clean(self):
        errors = {}

        if self.project_id and self.organization_id:
            if self.project.organization_id != self.organization_id:
                errors["project"] = "پروژه متعلق به این سازمان نیست."

        if self.contact_id and self.organization_id:
            if self.contact.organization_id != self.organization_id:
                errors["contact"] = "مخاطب متعلق به این سازمان نیست."

        if self.assigned_to_id and self.organization_id:
            is_member = OrganizationMembership.objects.filter(
                organization=self.organization,
                user=self.assigned_to,
                status="active",
            ).exists()

            if not is_member and not self.assigned_to.is_superuser:
                errors["assigned_to"] = "کارشناس عضو فعال این سازمان نیست."

        if self.probability > 100:
            errors["probability"] = "احتمال موفقیت نمی‌تواند بیشتر از ۱۰۰ باشد."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.title



from django.utils import timezone


class Proposal(models.Model):

    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        SENT = "sent", "ارسال‌شده"
        ACCEPTED = "accepted", "پذیرفته‌شده"
        REJECTED = "rejected", "ردشده"
        EXPIRED = "expired", "منقضی‌شده"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="proposals",
        verbose_name="سازمان"
    )

    opportunity = models.ForeignKey(
        "sales.Opportunity",
        on_delete=models.PROTECT,
        related_name="proposals",
        verbose_name="فرصت فروش"
    )

    title = models.CharField(
        max_length=255,
        verbose_name="عنوان پیشنهاد"
    )

    description = models.TextField(
        blank=True,
        verbose_name="توضیحات پیشنهاد"
    )

    amount = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        verbose_name="مبلغ پیشنهاد"
    )

    valid_until = models.DateField(
        null=True,
        blank=True,
        verbose_name="تاریخ اعتبار"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name="وضعیت"
    )

    sent_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="تاریخ ارسال"
    )

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_proposals",
        verbose_name="ثبت‌کننده"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ثبت"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین ویرایش"
    )

    class Meta:
        db_table = "proposals"
        verbose_name = "پیشنهاد فروش"
        verbose_name_plural = "پیشنهادهای فروش"
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["organization", "status"],
                name="proposal_org_status_idx"
            ),
            models.Index(
                fields=["opportunity", "status"],
                name="proposal_opp_status_idx"
            ),
        ]

    def clean(self):
        super().clean()

        if self.opportunity_id and self.organization_id:
            if self.opportunity.organization_id != self.organization_id:
                raise ValidationError(
                    "فرصت فروش باید متعلق به همین سازمان باشد."
                )

        if self.amount is not None and self.amount < 0:
            raise ValidationError(
                "مبلغ پیشنهاد نمی‌تواند منفی باشد."
            )

        if self.status == self.Status.SENT and not self.sent_at:
            self.sent_at = timezone.now()

    def __str__(self):
        return self.title
