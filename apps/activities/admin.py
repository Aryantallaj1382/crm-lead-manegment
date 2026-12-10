
from django.contrib import admin
from .models import Activity


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):

    list_display = (
        "lead",
        "activity_type",
        "channel",
        "result",
        "created_by",
        "happened_at",
        "follow_up_at",
    )

    list_filter = (
        "activity_type",
        "channel",
        "result",
        "follow_up_status",
        "happened_at",
    )

    search_fields = (
        "lead__subject",
        "lead__contact__first_name",
        "lead__contact__last_name",
        "lead__contact__phone",
        "description",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    date_hierarchy = "happened_at"
