
from django.contrib import admin

from .models import (
    Organization,
    OrganizationMembership,
    OrganizationWorkingHours,
    OrganizationHoliday,
)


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


@admin.register(OrganizationWorkingHours)
class OrganizationWorkingHoursAdmin(admin.ModelAdmin):

    list_display = (
        "organization",
        "weekday",
        "start_time",
        "end_time",
        "is_working_day",
    )

    list_filter = (
        "organization",
        "weekday",
        "is_working_day",
    )

    ordering = ("organization", "weekday")


@admin.register(OrganizationHoliday)
class OrganizationHolidayAdmin(admin.ModelAdmin):

    list_display = (
        "organization",
        "date",
        "title",
    )

    list_filter = (
        "organization",
        "date",
    )

    search_fields = (
        "title",
        "description",
        "organization__name",
    )

    ordering = ("date",)
