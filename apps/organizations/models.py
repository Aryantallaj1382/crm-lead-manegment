
from django.db import models
from django.conf import settings
from django.utils.text import slugify


class Organization(models.Model):

    name = models.CharField(
        max_length=200,
        verbose_name="نام سازمان"
    )

    slug = models.SlugField(
        max_length=220,
        unique=True,
        verbose_name="شناسه سازمان"
    )

    legal_name = models.CharField(
        max_length=250,
        blank=True,
        verbose_name="نام حقوقی"
    )

    description = models.TextField(
        blank=True,
        verbose_name="توضیحات"
    )

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_organizations",
        verbose_name="مدیر سازمان"
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="فعال"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ایجاد"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین بروزرسانی"
    )

    class Meta:
        db_table = "organizations"
        ordering = ["name"]
        verbose_name = "سازمان"
        verbose_name_plural = "سازمان‌ها"

    def __str__(self):
        return self.name


class OrganizationMembership(models.Model):

    class Role(models.TextChoices):
        MARKETING_MANAGER = "marketing_manager", "مدیر مارکتینگ"
        SALES_MANAGER = "sales_manager", "مدیر فروش"
        SALES_EXPERT = "sales_expert", "کارشناس فروش"

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        INACTIVE = "inactive", "غیرفعال"
        PENDING = "pending", "در انتظار تأیید"

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="سازمان"
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="organization_memberships",
        verbose_name="کاربر"
    )

    role = models.CharField(
        max_length=30,
        choices=Role.choices,
        verbose_name="نقش در سازمان"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        verbose_name="وضعیت عضویت"
    )

    joined_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ عضویت"
    )

    class Meta:
        db_table = "organization_memberships"
        verbose_name = "عضویت سازمان"
        verbose_name_plural = "عضویت‌های سازمان"
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"],
                name="unique_user_organization_membership"
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.organization} - {self.get_role_display()}"
