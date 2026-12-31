from apps.audit.views import can_view_log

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
from .forms import (
    SalesExpertCreateForm,
    SalesExpertUpdateForm,
)
from apps.projects.services import assign_expert_to_all_projects
from apps.projects.models import Project   # ← این خط اضافه شد
from apps.projects.services import assign_expert_to_all_projects
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import redirect
from apps.dashboard.forms import SalesExpertCreateForm
@login_required
def dashboard_home(request):

    organizations = get_accessible_organizations(request.user)

    organization_items = []

    for organization in organizations:

        membership_role = None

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
            membership_role = membership.role

        organization_items.append({
            "organization": organization,
            "role": role,
            "membership_role": membership_role,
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
        "can_view_log": can_view_log(request.user, organization),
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
        "can_view_log": can_view_log(request.user, organization),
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



User = get_user_model()


def get_sales_manager_organization(request, organization_id):
    organization = get_object_or_404(
        Organization,
        id=organization_id,
        is_active=True,
    )

    if request.user.is_superuser:
        return organization

    get_object_or_404(
        OrganizationMembership,
        user=request.user,
        organization=organization,
        role=OrganizationMembership.Role.SALES_MANAGER,
        status=OrganizationMembership.Status.ACTIVE,
    )

    return organization


@login_required
def sales_experts_list(request, organization_id):
    organization = get_sales_manager_organization(
        request,
        organization_id,
    )

    experts = OrganizationMembership.objects.filter(
        organization=organization,
        role=OrganizationMembership.Role.SALES_EXPERT,
        status=OrganizationMembership.Status.ACTIVE,
    ).select_related(
        "user"
    ).order_by(
        "user__first_name",
        "user__last_name",
    )

    return render(
        request,
        "dashboard/sales_experts/list.html",
        {
            "organization": organization,
            "experts": experts,
        },
    )



@login_required
def sales_expert_create(request, organization_id):
    organization = get_sales_manager_organization(
        request,
        organization_id,
    )

    if request.method == "POST":
        form = SalesExpertCreateForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                expert = User.objects.create_user(
                    username=form.cleaned_data["username"],
                    first_name=form.cleaned_data["first_name"],
                    last_name=form.cleaned_data["last_name"],
                    email=form.cleaned_data["email"],
                    phone=form.cleaned_data["phone"] or None,
                    password=form.cleaned_data["password1"],
                    role=User.Role.SALES_EXPERT,
                    is_active=True,
                )

                membership = OrganizationMembership.objects.create(
                    organization=organization,
                    user=expert,
                    role=OrganizationMembership.Role.SALES_EXPERT,
                    status=OrganizationMembership.Status.ACTIVE,
                )

                assigned_count = assign_expert_to_all_projects(membership)

            org_projects_count = Project.objects.filter(
                organization=organization,
            ).count()

            if assigned_count:
                messages.success(
                    request,
                    f"کارشناس فروش با موفقیت ایجاد شد و عضویت او در "
                    f"{assigned_count} پروژه سازمان برقرار شد.",
                )
            elif org_projects_count == 0:
                messages.warning(
                    request,
                    "کارشناس فروش ایجاد شد، اما این سازمان هنوز هیچ پروژه‌ای "
                    "ندارد؛ با ساخت هر پروژه جدید، عضویت کارشناسان فروش "
                    "به‌صورت خودکار برقرار می‌شود.",
                )
            else:
                messages.warning(
                    request,
                    "کارشناس فروش ایجاد شد، اما عضویت پروژه‌ها برقرار نشد؛ "
                    "لطفاً دستور python manage.py backfill_project_memberships "
                    "را اجرا کنید.",
                )

            return redirect(
                "dashboard:sales_experts",
                organization_id=organization.id,
            )

    else:
        form = SalesExpertCreateForm()

    return render(
        request,
        "dashboard/sales_experts/create.html",
        {
            "organization": organization,
            "form": form,
        },
    )



@login_required
def sales_expert_edit(
    request,
    organization_id,
    membership_id,
):
    organization = get_sales_manager_organization(
        request,
        organization_id,
    )

    membership = get_object_or_404(
        OrganizationMembership.objects.select_related("user"),
        id=membership_id,
        organization=organization,
        role=OrganizationMembership.Role.SALES_EXPERT,
        status=OrganizationMembership.Status.ACTIVE,
    )

    expert = membership.user

    if request.method == "POST":
        form = SalesExpertUpdateForm(
            request.POST,
            instance=expert,
        )

        if form.is_valid():
            with transaction.atomic():
                form.save()

            messages.success(
                request,
                "اطلاعات کارشناس فروش با موفقیت ویرایش شد.",
            )

            return redirect(
                "dashboard:sales_experts",
                organization_id=organization.id,
            )

    else:
        form = SalesExpertUpdateForm(
            instance=expert,
        )

    return render(
        request,
        "dashboard/sales_experts/edit.html",
        {
            "organization": organization,
            "membership": membership,
            "expert": expert,
            "form": form,
        },
    )