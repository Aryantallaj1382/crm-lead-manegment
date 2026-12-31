from django.db import models


class WebhookRequest(models.Model):

    method = models.CharField(
        max_length=10,
        default="POST",
        verbose_name="متد درخواست",
    )

    path = models.CharField(
        max_length=500,
        blank=True,
        default="",
        verbose_name="مسیر درخواست",
    )

    content_type = models.CharField(
        max_length=255,
        blank=True,
        default="",
        verbose_name="نوع محتوا",
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        verbose_name="آدرس IP",
    )

    user_agent = models.TextField(
        blank=True,
        default="",
        verbose_name="مرورگر یا فرستنده",
    )

    raw_body = models.BinaryField(
        verbose_name="محتوای خام اصلی",
    )

    raw_text = models.TextField(
        blank=True,
        default="",
        verbose_name="متن درخواست",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="زمان دریافت",
    )

    class Meta:
        ordering = ["-id"]
        verbose_name = "درخواست وب‌هوک"
        verbose_name_plural = "درخواست‌های وب‌هوک"

    def __str__(self):
        return f"Webhook #{self.pk}"

    @property
    def body_size(self):
        return len(self.raw_body or b"")

    @property
    def content_type_label(self):
        if "application/json" in self.content_type:
            return "JSON"

        if "application/x-www-form-urlencoded" in self.content_type:
            return "FORM"

        if "multipart/form-data" in self.content_type:
            return "MULTIPART"

        return self.content_type or "UNKNOWN"