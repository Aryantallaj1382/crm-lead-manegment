
from django.contrib import admin
from .models import Organization, OrganizationMembership


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "slug",
        "owner",
        "is_active",
        "created_at",
    )

    search_fields = ("name", "slug", "legal_name")

    list_filter = ("is_active", "created_at")

    readonly_fields = ("created_at", "updated_at")


@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "organization",
        "role",
        "status",
        "joined_at",
    )

    list_filter = ("role", "status", "organization")

    search_fields = (
        "user__username",
        "user__first_name",
        "user__last_name",
        "organization__name",
    )

    readonly_fields = ("joined_at",)
