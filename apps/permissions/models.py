
from django.db import models


class Permission(models.Model):

    class Category(models.TextChoices):
        LEADS = "leads", "مدیریت لیدها"
        PROJECTS = "projects", "مدیریت پروژه‌ها"
        MARKETING = "marketing", "مارکتینگ"
        SALES = "sales", "فروش"
        REPORTS = "reports", "گزارش‌ها"
        USERS = "users", "کاربران"
        SETTINGS = "settings", "تنظیمات"
        EXPORTS = "exports", "خروجی اطلاعات"

    code = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="کد مجوز"
    )

    name = models.CharField(
        max_length=150,
        verbose_name="عنوان مجوز"
    )

    category = models.CharField(
        max_length=30,
        choices=Category.choices,
        verbose_name="دسته‌بندی"
    )

    description = models.TextField(
        blank=True,
        verbose_name="توضیحات"
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="فعال"
    )

    class Meta:
        db_table = "permissions"
        ordering = ["category", "code"]
        verbose_name = "مجوز"
        verbose_name_plural = "مجوزها"

    def __str__(self):
        return f"{self.name} ({self.code})"

class RolePermission(models.Model):

    role = models.CharField(
        max_length=30,
        choices=[
            ("marketing_manager", "مدیر مارکتینگ"),
            ("sales_manager", "مدیر فروش"),
            ("sales_expert", "کارشناس فروش"),
        ],
        verbose_name="نقش"
    )

    permission = models.ForeignKey(
        Permission,
        on_delete=models.CASCADE,
        related_name="role_assignments",
        verbose_name="مجوز"
    )

    class Meta:
        db_table = "role_permissions"
        verbose_name = "مجوز نقش"
        verbose_name_plural = "مجوزهای نقش"
        constraints = [
            models.UniqueConstraint(
                fields=["role", "permission"],
                name="unique_role_permission"
            )
        ]

    def __str__(self):
        return f"{self.role} - {self.permission.code}"

