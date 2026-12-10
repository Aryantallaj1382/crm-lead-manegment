
from django.contrib import admin
from .models import Project, Website


class WebsiteInline(admin.TabularInline):
    model = Website
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "organization",
        "project_manager",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "organization",
    )

    search_fields = (
        "name",
        "slug",
        "organization__name",
    )

    inlines = [WebsiteInline]

    readonly_fields = (
        "created_at",
        "updated_at",
    )


@admin.register(Website)
class WebsiteAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "domain",
        "project",
        "status",
    )

    list_filter = (
        "status",
        "project",
    )

    search_fields = (
        "name",
        "domain",
    )



from .models import ProjectMembership


@admin.register(ProjectMembership)
class ProjectMembershipAdmin(admin.ModelAdmin):

    list_display = (
        "project",
        "organization_membership",
        "status",
        "created_at",
    )

    list_filter = ("status", "project")

    search_fields = (
        "project__name",
        "organization_membership__user__username",
    )

    readonly_fields = ("created_at",)
