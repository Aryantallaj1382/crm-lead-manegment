
from django.conf import settings
from django.db import models


class Contact(models.Model):

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="contacts",
        verbose_name="سازمان"
    )

    first_name = models.CharField(
        max_length=150,
        verbose_name="نام"
    )

    last_name = models.CharField(max_length=150, blank=True, default="")

    phone = models.CharField(
        max_length=20,
        db_index=True,
        verbose_name="شماره موبایل"
    )

    email = models.EmailField(
        blank=True,
        null=True,
        verbose_name="ایمیل"
    )

    company_name = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="نام شرکت"
    )

    job_title = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="سمت شغلی"
    )

    description = models.TextField(
        blank=True,
        verbose_name="توضیحات"
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_contacts",
        verbose_name="ایجادکننده"
    )
    landline = models.CharField(max_length=20, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    industry = models.CharField(max_length=150, blank=True, default="")
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ایجاد"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین بروزرسانی"
    )

    class Meta:
        db_table = "contacts"
        ordering = ["-created_at"]
        verbose_name = "مخاطب"
        verbose_name_plural = "مخاطبین"
        indexes = [
            models.Index(
                fields=["organization", "phone"],
                name="contact_org_phone_idx"
            ),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.phone}"
