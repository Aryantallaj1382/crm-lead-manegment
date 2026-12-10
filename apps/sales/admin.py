
from django.contrib import admin
from .models import Opportunity


@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "organization",
        "project",
        "contact",
        "stage",
        "value",
        "probability",
        "assigned_to",
        "created_at",
    )

    list_filter = (
        "stage",
        "organization",
        "created_at",
    )

    search_fields = (
        "title",
        "contact__first_name",
        "contact__last_name",
        "project__name",
    )

    autocomplete_fields = (
        "organization",
        "project",
        "contact",
        "assigned_to",
        "created_by",
    )
