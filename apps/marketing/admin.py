
from django.contrib import admin
from .models import Campaign


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "organization",
        "project",
        "channel",
        "status",
        "budget",
        "actual_cost",
        "start_date",
        "end_date",
    )

    list_filter = (
        "status",
        "channel",
        "organization",
        "project",
    )

    search_fields = (
        "name",
        "description",
        "utm_campaign",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )
