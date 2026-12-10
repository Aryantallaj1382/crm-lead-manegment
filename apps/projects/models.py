
from django.db import models
from django.conf import settings
from django.utils.text import slugify


class Project(models.Model):

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        INACTIVE = "inactive", "غیرفعال"
        ARCHIVED = "archived", "آرشیو شده"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="projects",
        verbose_name="سازمان"
    )

    name = models.CharField(
        max_length=200,
        verbose_name="نام پروژه"
    )

    slug = models.SlugField(
        max_length=220,
        verbose_name="شناسه پروژه"
    )

    description = models.TextField(
        blank=True,
        verbose_name="توضیحات"
    )

    project_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_projects",
        verbose_name="مدیر پروژه"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        verbose_name="وضعیت"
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
        db_table = "projects"
        ordering = ["-created_at"]
        verbose_name = "پروژه"
        verbose_name_plural = "پروژه‌ها"
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "slug"],
                name="unique_project_slug_per_organization"
            )
        ]

    def __str__(self):
        return self.name


class Website(models.Model):

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        INACTIVE = "inactive", "غیرفعال"

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="websites",
        verbose_name="پروژه"
    )

    name = models.CharField(
        max_length=200,
        verbose_name="نام وب‌سایت"
    )

    domain = models.CharField(
        max_length=255,
        unique=True,
        verbose_name="دامنه"
    )

    base_url = models.URLField(
        blank=True,
        verbose_name="آدرس اصلی"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        verbose_name="وضعیت"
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
        db_table = "websites"
        ordering = ["name"]
        verbose_name = "وب‌سایت"
        verbose_name_plural = "وب‌سایت‌ها"

    def __str__(self):
        return self.domain



class ProjectMembership(models.Model):

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        INACTIVE = "inactive", "غیرفعال"

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="پروژه"
    )

    organization_membership = models.ForeignKey(
        "organizations.OrganizationMembership",
        on_delete=models.CASCADE,
        related_name="project_memberships",
        verbose_name="عضویت سازمانی"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        verbose_name="وضعیت"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ایجاد"
    )

    class Meta:
        db_table = "project_memberships"
        verbose_name = "عضویت پروژه"
        verbose_name_plural = "عضویت‌های پروژه"
        constraints = [
            models.UniqueConstraint(
                fields=["project", "organization_membership"],
                name="unique_organization_membership_per_project"
            )
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if (
            self.project_id
            and self.organization_membership_id
            and self.project.organization_id
            != self.organization_membership.organization_id
        ):
            raise ValidationError(
                "عضو انتخاب‌شده متعلق به سازمان این پروژه نیست."
            )

    def __str__(self):
        return f"{self.organization_membership.user} - {self.project}"
