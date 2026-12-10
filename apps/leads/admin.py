
from django.contrib import admin

from .models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):

    list_display = (
        "subject",
        "contact",
        "project",
        "lead_type",
        "status",
        "priority",
        "assigned_to",
        "created_at",
    )

    list_filter = (
        "organization",
        "project",
        "lead_type",
        "status",
        "priority",
        "created_at",
    )

    search_fields = (
        "subject",
        "contact__first_name",
        "contact__last_name",
        "contact__phone",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    autocomplete_fields = (
        "contact",
        "assigned_to",
        "created_by",
    )
