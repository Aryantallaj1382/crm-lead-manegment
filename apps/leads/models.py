
from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError


class Lead(models.Model):

    def clean(self):
        super().clean()

        errors = {}

        if self.project_id and self.organization_id:
            if self.project.organization_id != self.organization_id:
                errors["project"] = "پروژه انتخاب‌شده متعلق به سازمان این لید نیست."

        if self.contact_id and self.organization_id:
            if self.contact.organization_id != self.organization_id:
                errors["contact"] = "مخاطب انتخاب‌شده متعلق به سازمان این لید نیست."

        if self.assigned_to_id and self.organization_id:
            from apps.organizations.models import OrganizationMembership

            membership_exists = OrganizationMembership.objects.filter(
                organization_id=self.organization_id,
                user_id=self.assigned_to_id,
                status=OrganizationMembership.Status.ACTIVE,
            ).exists()

            if not membership_exists and not self.assigned_to.is_superuser:
                errors["assigned_to"] = "کارشناس انتخاب‌شده عضو فعال این سازمان نیست."
        if self.campaign_ref_id:
            if self.campaign_ref.organization_id != self.organization_id:
                errors["campaign_ref"] = (
                    "کمپین انتخاب‌شده متعلق به این سازمان نیست."
                )

            elif self.campaign_ref.project_id != self.project_id:
                errors["campaign_ref"] = (
                    "کمپین انتخاب‌شده متعلق به پروژه این سرنخ نیست."
                )
        if errors:
            raise ValidationError(errors)

    class LeadType(models.TextChoices):
        DEMO = "demo", "درخواست دمو"
        CHECKLIST = "checklist", "دانلود چک‌لیست"

    class Status(models.TextChoices):
        NEW = "new", "جدید"
        IN_PROGRESS = "in_progress", "در حال پیگیری"
        QUALIFIED = "qualified", "واجد شرایط"
        CONVERTED = "converted", "تبدیل شده"
        CLOSED_LOST = "closed_lost", "از دست رفته"

    class Priority(models.TextChoices):
        LOW = "low", "کم"
        NORMAL = "normal", "معمولی"
        HIGH = "high", "زیاد"
        URGENT = "urgent", "فوری"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="leads",
        verbose_name="سازمان"
    )

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="leads",
        verbose_name="پروژه"
    )

    contact = models.ForeignKey(
        "contacts.Contact",
        on_delete=models.PROTECT,
        related_name="leads",
        verbose_name="مخاطب"
    )

    lead_type = models.CharField(
        max_length=20,
        choices=LeadType.choices,
        verbose_name="نوع لید"
    )
    subject = models.CharField(
        max_length=250,
        verbose_name="عنوان درخواست"
    )
    industry = models.CharField(
        max_length=255,
        blank=True,
        default="",
        verbose_name="صنعت",
    )

    description = models.TextField(
        blank=True,
        verbose_name="توضیحات"
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True,
        verbose_name="وضعیت"
    )

    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.NORMAL,
        verbose_name="اولویت"
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_leads",
        verbose_name="کارشناس مسئول"
    )

    referred_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name="زمان ارجاع به مسئول فعلی"
    )

    first_action_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name="زمان اولین اقدام"
    )

    next_action = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="اقدام بعدی"
    )

    next_action_due_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name="مهلت اقدام بعدی"
    )
    waiting_for_customer = models.BooleanField(
        default=False,
        verbose_name="در انتظار پاسخ مشتری",
        db_index=True,
    )


    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_leads",
        verbose_name="ایجادکننده"
    )

    # اطلاعات منبع جذب
    source = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="منبع جذب"
    )

    medium = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="کانال جذب"
    )

    campaign = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="کمپین"
    )

    utm_source = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="UTM Source"
    )

    utm_medium = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="UTM Medium"
    )

    utm_campaign = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="UTM Campaign"
    )

    landing_page = models.TextField(blank=True, default="")

    referrer = models.CharField(
        max_length=500,
        blank=True,
        verbose_name="ارجاع‌دهنده"
    )
    campaign_ref = models.ForeignKey(
        "marketing.Campaign",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads",
        verbose_name="کمپین مرتبط",
    )
    is_opportunity = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="فرصت فروش",
    )

    # اطلاعات فرم و ورودی
    # اطلاعات فرم و ورودی
    form_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        verbose_name="ایدی فرم وب‌سایت"
    )
    name_form = models.CharField(
        max_length=255,
        blank=True,
        default="",
        verbose_name="نام فرم وب‌سایت"
    )
    form_page = models.TextField(blank=True, default="")
    # اطلاعات UTM
    utm_content = models.CharField(max_length=150, blank=True, default="")
    utm_term = models.CharField(max_length=150, blank=True, default="")

    # اطلاعات بازدیدکننده
    device_type = models.CharField(max_length=20, blank=True, default="")
    first_visit = models.DateTimeField(null=True, blank=True)


    # اطلاعات فایل و منابع
    resource_name = models.CharField(max_length=200, blank=True, default="")
    resource_page = models.CharField(max_length=500, blank=True, default="")
    download_popup_id = models.CharField(max_length=50, blank=True, default="")

    # اطلاعات پیگیری و فروش
    contact_result = models.CharField(max_length=50, blank=True, default="")
    sales_note = models.TextField(blank=True, default="")
    demo_request_date = models.DateField(null=True, blank=True)

    # حفظ وضعیت و اطلاعات قدیمی
    legacy_status = models.CharField(max_length=50, blank=True, default="")
    legacy_is_answered = models.BooleanField(default=False)
    legacy_assigned_agent = models.CharField(
        max_length=150,
        blank=True,
        default=""
    )
    legacy_id = models.PositiveIntegerField(
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        verbose_name="شناسه لید قدیمی"
    )
    legacy_assigned_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="تاریخ تخصیص در سیستم قبلی"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="تاریخ ایجاد"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین بروزرسانی"
    )

    class Meta:
        db_table = "leads"
        ordering = ["-created_at"]
        verbose_name = "لید"
        verbose_name_plural = "لیدها"

        indexes = [
            models.Index(
                fields=["organization", "project", "status"],
                name="lead_org_proj_status_idx"
            ),
            models.Index(
                fields=["assigned_to", "status"],
                name="lead_assigned_status_idx"
            ),
        ]

    def __str__(self):
        return f"{self.subject} - {self.contact}"


class LeadSalesStage(models.Model):

    class Stage(models.TextChoices):
        INFO_SENT = "info_sent", "ارسال اطلاعات"
        ONLINE_MEETING = "online_meeting", "جلسه آنلاین"
        DEMO_SENT = "demo_sent", "ارسال دمو"
        PROFORMA_SENT = "proforma_sent", "پیش‌فاکتور"
        FINAL_SALE = "final_sale", "فروش نهایی"

    lead = models.ForeignKey(
        Lead,
        on_delete=models.CASCADE,
        related_name="sales_stages",
        verbose_name="لید",
    )

    stage = models.CharField(
        max_length=30,
        choices=Stage.choices,
        verbose_name="وضعیت فروش",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="ثبت‌کننده",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ثبت",
    )

    class Meta:
        db_table = "lead_sales_stages"
        ordering = ["created_at"]
        verbose_name = "وضعیت فروش لید"
        verbose_name_plural = "وضعیت‌های فروش لید"

        constraints = [
            models.UniqueConstraint(
                fields=["lead", "stage"],
                name="unique_lead_sales_stage",
            ),
        ]

    def __str__(self):
        return f"{self.lead} - {self.get_stage_display()}"


class LeadReferral(models.Model):

    lead = models.ForeignKey(
        Lead,
        on_delete=models.CASCADE,
        related_name="referrals",
        verbose_name="لید"
    )

    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lead_referrals_from",
        verbose_name="مسئول قبلی"
    )

    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lead_referrals_to",
        verbose_name="مسئول جدید"
    )

    referred_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_lead_referrals",
        verbose_name="ارجاع‌دهنده"
    )

    referred_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="زمان ارجاع"
    )

    note = models.TextField(
        blank=True,
        verbose_name="توضیحات ارجاع"
    )

    class Meta:
        db_table = "lead_referrals"
        ordering = ["-referred_at"]
        verbose_name = "تاریخچه ارجاع لید"
        verbose_name_plural = "تاریخچه ارجاع لیدها"

    def __str__(self):
        return f"{self.lead} - {self.referred_at}"
