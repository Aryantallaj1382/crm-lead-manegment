from django.db import models
from django.utils import timezone


class LeadEvent(models.Model):
    class Kind(models.TextChoices):
        VIEW = "view", "مشاهده جزئیات"
        LEAD = "lead", "لید"
        ACTIVITY = "activity", "فعالیت"
        REFERRAL = "referral", "ارجاع"
        STAGE = "stage", "مرحله فروش"
        FOLLOWUP = "followup", "پیگیری"
        OWNER = "owner", "تغییر کارشناس"

    # Snapshots survive deletion of the original objects.
    organization_id = models.BigIntegerField()
    project_id = models.BigIntegerField()
    lead_id = models.BigIntegerField(db_index=True)
    subject = models.CharField(max_length=500)
    actor_id = models.BigIntegerField(null=True)
    actor_name = models.CharField(max_length=350)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    title = models.CharField(max_length=250)
    changes = models.JSONField(default=list)
    occurred_at = models.DateTimeField(default=timezone.now)
    historical = models.BooleanField(default=False)

    class Meta:
        ordering = ["-occurred_at", "-pk"]
        indexes = [
            models.Index(fields=["organization_id", "project_id", "-occurred_at"]),
            models.Index(fields=["organization_id", "-occurred_at"]),
        ]
