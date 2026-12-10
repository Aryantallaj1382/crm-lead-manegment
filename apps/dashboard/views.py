
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404
from apps.permissions.services.access_control import has_permission
from apps.organizations.models import Organization, OrganizationMembership
from apps.projects.models import Project
from apps.permissions.services.access_control import get_accessible_organizations
from apps.permissions.services.access_control import (
    get_accessible_organizations,
    get_accessible_projects,
)

@login_required
def dashboard_home(request):

    organizations = get_accessible_organizations(request.user)

    organization_items = []

    for organization in organizations:

        if request.user.is_superuser:
            role = "مدیر فنی"

        else:
            membership = OrganizationMembership.objects.filter(
                user=request.user,
                organization=organization,
                status=OrganizationMembership.Status.ACTIVE
            ).first()

            if not membership:
                continue

            role = membership.get_role_display()

        organization_items.append({
            "organization": organization,
            "role": role,
        })

    context = {
        "organization_items": organization_items,
    }

    return render(
        request,
        "dashboard/home.html",
        context
    )


@login_required
def organization_projects(request, organization_id):

    # دریافت سازمان‌هایی که کاربر اجازه دسترسی به آن‌ها را دارد
    organizations = get_accessible_organizations(request.user)

    organization = get_object_or_404(
        organizations,
        id=organization_id
    )

    # مدیر فنی تمام پروژه‌های سازمان را مشاهده می‌کند
    if request.user.is_superuser:

        projects = Project.objects.filter(
            organization=organization
        ).select_related(
            "project_manager"
        ).order_by("name")

    else:

        # کاربران عادی فقط پروژه‌هایی را می‌بینند
        # که عضویت فعال در آن‌ها دارند
        projects = Project.objects.filter(
            organization=organization,
            status=Project.Status.ACTIVE,
            memberships__organization_membership__user=request.user,
            memberships__organization_membership__status=OrganizationMembership.Status.ACTIVE,
            memberships__status="active",
        ).select_related(
            "project_manager"
        ).distinct().order_by("name")

    context = {
        "organization": organization,
        "projects": projects,
    }

    return render(
        request,
        "dashboard/organization_projects.html",
        context
    )


@login_required
def project_workspace(request, organization_id, project_id):
    organizations = get_accessible_organizations(request.user)

    organization = get_object_or_404(
        organizations,
        id=organization_id,
    )

    accessible_projects = get_accessible_projects(
        request.user,
        organization=organization,
    )

    project = get_object_or_404(
        accessible_projects,
        id=project_id,
    )

    can_view_leads = (
        request.user.is_superuser
        or has_permission(request.user, organization, "leads.view_all")
        or has_permission(request.user, organization, "leads.view_assigned")
    )

    can_create_leads = (
        request.user.is_superuser
        or has_permission(request.user, organization, "leads.create")
    )
    can_view_contacts = (
            request.user.is_superuser
            or has_permission(request.user, organization, "contacts.view")
    )

    can_create_contacts = (
            request.user.is_superuser
            or has_permission(request.user, organization, "contacts.create")
    )
    can_view_sales_activities = (
            request.user.is_superuser
            or has_permission(request.user, organization, "sales.activities.view_all")
            or has_permission(request.user, organization, "sales.activities.view_own")
            or has_permission(request.user, organization, "sales.activities.update_assigned")
    )

    can_manage_opportunities = (
            request.user.is_superuser
            or has_permission(request.user, organization, "sales.opportunities.manage")
    )

    can_manage_pipeline = (
            request.user.is_superuser
            or has_permission(request.user, organization, "sales.pipeline.manage")
    )

    return render(request, "dashboard/project_workspace.html", {
        "organization": organization,
        "can_view_contacts": can_view_contacts,
        "can_create_contacts": can_create_contacts,
        "project": project,
        "can_view_leads": can_view_leads,
        "can_create_leads": can_create_leads,
        "can_view_sales_activities": can_view_sales_activities,
        "can_manage_opportunities": can_manage_opportunities,
        "can_manage_pipeline": can_manage_pipeline,
    })
