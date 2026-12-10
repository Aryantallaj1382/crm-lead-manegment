
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from apps.activities.services import get_visible_activities
from django.db.models import Q
from apps.activities.models import Activity
from django.shortcuts import render, redirect, get_object_or_404
from apps.permissions.services.access_control import get_accessible_projects
from apps.organizations.models import Organization
from apps.permissions.services.access_control import (
    get_accessible_organizations,
    has_permission,
)
from apps.leads.models import Lead
from apps.leads.forms import LeadForm
from apps.leads.services.lead_queries import (
    get_visible_leads,
    get_lead_for_user,
)


def get_current_organization(request, organization_id):
    return get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )


@login_required
def lead_list(request, organization_id):
    organization = get_current_organization(request, organization_id)
    projects = get_accessible_projects(
        request.user,
        organization=organization
    )
    if not (
        request.user.is_superuser
        or has_permission(request.user, organization, "leads.view_all")
        or has_permission(request.user, organization, "leads.view_assigned")
    ):
        messages.error(request, "شما اجازه مشاهده لیدها را ندارید.")
        return redirect("dashboard:home")

    leads = get_visible_leads(request.user, organization)

    search = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    lead_type = request.GET.get("lead_type", "").strip()
    project_id = request.GET.get("project", "").strip()

    if search:
        leads = leads.filter(
            Q(subject__icontains=search)
            | Q(contact__first_name__icontains=search)
            | Q(contact__last_name__icontains=search)
            | Q(contact__phone__icontains=search)
        )

    if status:
        leads = leads.filter(status=status)

    if lead_type:
        leads = leads.filter(lead_type=lead_type)

    if project_id:
        leads = leads.filter(project_id=project_id)

    paginator = Paginator(leads, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "leads/list.html", {
        "organization": organization,
        "page_obj": page_obj,
        "leads": page_obj.object_list,
        "search": search,
        "projects": projects,
        "selected_status": status,
        "selected_lead_type": lead_type,
        "selected_project": project_id,
        "status_choices": Lead.Status.choices,
        "lead_type_choices": Lead.LeadType.choices,
    })


@login_required
def lead_create(request, organization_id):
    organization = get_current_organization(request, organization_id)

    if not (
        request.user.is_superuser
        or has_permission(request.user, organization, "leads.create")
    ):
        messages.error(request, "شما اجازه ثبت لید را ندارید.")
        return redirect("dashboard:home")

    if request.method == "POST":
        form = LeadForm(
            request.POST,
            organization=organization,
            user=request.user,
        )

        if form.is_valid():
            form.save()
            messages.success(request, "لید با موفقیت ثبت شد.")
            return redirect(
                "leads:list",
                organization_id=organization.id,
            )
    else:
        form = LeadForm(
            organization=organization,
            user=request.user,
        )

    return render(request, "leads/create.html", {
        "organization": organization,
        "form": form,
    })



@login_required
def lead_detail(request, organization_id, lead_id):
    organization = get_current_organization(request, organization_id)

    lead = get_lead_for_user(
        request.user,
        organization,
        lead_id,
    )

    if not lead:
        messages.error(
            request,
            "لید موردنظر پیدا نشد یا اجازه مشاهده آن را ندارید."
        )
        return redirect(
            "leads:list",
            organization_id=organization.id,
        )

    can_view_all_activities = (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "sales.activities.view_all",
        )
    )

    can_view_own_activities = has_permission(
        request.user,
        organization,
        "sales.activities.view_own",
    )

    can_view_assigned_activities = has_permission(
        request.user,
        organization,
        "sales.activities.update_assigned",
    )

    activities = Activity.objects.filter(
        organization=organization,
        lead=lead,
    )

    if not can_view_all_activities:
        from django.db.models import Q

        filters = Q(pk__in=[])

        if can_view_own_activities:
            filters |= Q(created_by=request.user)

        if can_view_assigned_activities:
            filters |= Q(assigned_to=request.user)

        activities = activities.filter(filters)

    activities = activities.select_related(
        "created_by",
        "assigned_to",
    ).order_by("-happened_at")

    can_update_all_activities = can_view_all_activities

    can_update_own_activities = has_permission(
        request.user,
        organization,
        "sales.activities.update_own",
    )

    can_update_assigned_activities = has_permission(
        request.user,
        organization,
        "sales.activities.update_assigned",
    )

    for activity in activities:
        activity.can_update_for_user = (
            can_update_all_activities
            or (
                activity.created_by_id == request.user.id
                and can_update_own_activities
            )
            or (
                activity.assigned_to_id == request.user.id
                and can_update_assigned_activities
            )
        )

    can_create_activity = (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "sales.activities.create",
        )
    )

    return render(
        request,
        "leads/detail.html",
        {
            "organization": organization,
            "lead": lead,
            "activities": activities,
            "can_create_activity": can_create_activity,
        },
    )


@login_required
def lead_update(request, organization_id, lead_id):
    organization = get_current_organization(request, organization_id)

    lead = get_lead_for_user(
        request.user,
        organization,
        lead_id,
    )

    if not lead:
        messages.error(request, "لید موردنظر پیدا نشد یا اجازه ویرایش آن را ندارید.")
        return redirect(
            "leads:list",
            organization_id=organization.id,
        )

    can_update = (
        request.user.is_superuser
        or has_permission(request.user, organization, "leads.update")
    )

    if not can_update:
        messages.error(request, "شما اجازه ویرایش این لید را ندارید.")
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=lead.id,
        )

    if request.method == "POST":
        form = LeadForm(
            request.POST,
            instance=lead,
            organization=organization,
            user=request.user,
        )

        if form.is_valid():
            form.save()
            messages.success(request, "لید با موفقیت ویرایش شد.")
            return redirect(
                "leads:detail",
                organization_id=organization.id,
                lead_id=lead.id,
            )
    else:
        form = LeadForm(
            instance=lead,
            organization=organization,
            user=request.user,
        )
    can_update = (
            request.user.is_superuser
            or has_permission(request.user, organization, "leads.update")
    )
    return render(request, "leads/create.html", {
        "organization": organization,
        "form": form,
        "lead": lead,
        "is_update": True,
         "can_update": can_update,

    })
