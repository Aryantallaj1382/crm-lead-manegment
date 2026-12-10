
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):

    class Role(models.TextChoices):
        MARKETING_MANAGER = "marketing_manager", "مدیر مارکتینگ"
        SALES_MANAGER = "sales_manager", "مدیر فروش"
        SALES_EXPERT = "sales_expert", "کارشناس فروش"

    role = models.CharField(
        max_length=30,
        choices=Role.choices,
        null=True,
        blank=True,
        verbose_name="نقش کاربر"
    )

    phone = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        verbose_name="شماره موبایل"
    )

    avatar = models.ImageField(
        upload_to="users/avatars/",
        null=True,
        blank=True,
        verbose_name="تصویر پروفایل"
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
        db_table = "users"
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"

    def __str__(self):
        return self.get_full_name() or self.username
