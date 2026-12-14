
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.core.exceptions import PermissionDenied, ValidationError
from apps.sales.models import Opportunity
from apps.sales.forms import OpportunityForm
from apps.permissions.services.access_control import (
    get_accessible_organizations,
    has_permission,
)
from django.db import models
from apps.sales.forms import ProposalForm
from apps.sales.models import Proposal

def can_manage_opportunities(user, organization):
    return (
        user.is_superuser
        or has_permission(
            user,
            organization,
            "sales.opportunities.manage",
        )
    )



@login_required
def opportunity_list(request, organization_id):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )

    if not can_manage_opportunities(request.user, organization):
        raise PermissionDenied("اجازه مشاهده فرصت‌های فروش را ندارید.")

    from apps.leads.models import Lead

    opportunities = Lead.objects.filter(
        organization=organization,
        is_opportunity=True,
    ).select_related(
        "project",
        "contact",
        "assigned_to",
        "created_by",
    )

    search = request.GET.get("q", "").strip()
    project_id = request.GET.get("project", "").strip()

    if search:
        opportunities = opportunities.filter(
            models.Q(subject__icontains=search)
            | models.Q(contact__first_name__icontains=search)
            | models.Q(contact__last_name__icontains=search)
        )

    if project_id:
        if project_id.isdigit():
            opportunities = opportunities.filter(
                project_id=project_id
            )
        else:
            project_id = ""

    paginator = Paginator(opportunities, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "sales/opportunity_list.html",
        {
            "organization": organization,
            "opportunities": page_obj,
            "page_obj": page_obj,
            "search": search,
            "project_id": project_id,
        },
    )


@login_required
def opportunity_create(request, organization_id):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )

    if not can_manage_opportunities(request.user, organization):
        raise PermissionDenied("اجازه ایجاد فرصت فروش را ندارید.")

    if request.method == "POST":
        form = OpportunityForm(
            request.POST,
            organization=organization,
            user=request.user,
        )

        if form.is_valid():
            opportunity = form.save(commit=False)
            opportunity.organization = organization
            opportunity.created_by = request.user

            try:
                opportunity.full_clean()
                opportunity.save()
            except Exception as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, "فرصت فروش با موفقیت ایجاد شد.")


                return redirect(
                    "sales:opportunity_detail",
                    organization_id=organization.id,
                    opportunity_id=opportunity.id,
                )
    else:
        form = OpportunityForm(
            organization=organization,
            user=request.user,
        )

    return render(
        request,
        "sales/opportunity_form.html",
        {
            "organization": organization,
            "form": form,
            "page_title": "ایجاد فرصت فروش",
        },
    )



@login_required
def opportunity_detail(request, organization_id, opportunity_id):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )

    if not can_manage_opportunities(request.user, organization):
        raise PermissionDenied("اجازه مشاهده این فرصت فروش را ندارید.")

    opportunity = get_object_or_404(
        Opportunity.objects.select_related(
            "project",
            "contact",
            "assigned_to",
            "created_by",
        ),
        id=opportunity_id,
        organization=organization,
    )

    proposals = Proposal.objects.filter(
        organization=organization,
        opportunity=opportunity,
    ).select_related(
        "created_by"
    )

    return render(
        request,
        "sales/opportunity_detail.html",
        {
            "organization": organization,
            "opportunity": opportunity,
            "proposals": proposals,
        },
    )


@login_required
def opportunity_update(request, organization_id, opportunity_id):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )

    if not can_manage_opportunities(request.user, organization):
        raise PermissionDenied("اجازه ویرایش فرصت فروش را ندارید.")

    opportunity = get_object_or_404(
        Opportunity,
        id=opportunity_id,
        organization=organization,
    )

    if request.method == "POST":
        form = OpportunityForm(
            request.POST,
            instance=opportunity,
            organization=organization,
            user=request.user,
        )

        if form.is_valid():
            updated_opportunity = form.save(commit=False)

            try:
                updated_opportunity.full_clean()
                updated_opportunity.save()
            except Exception as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, "فرصت فروش با موفقیت بروزرسانی شد.")

                return redirect(
                    "sales:opportunity_detail",
                    organization_id=organization.id,
                    opportunity_id=opportunity.id,
                )
    else:
        form = OpportunityForm(
            instance=opportunity,
            organization=organization,
            user=request.user,
        )

    return render(
        request,
        "sales/opportunity_form.html",
        {
            "organization": organization,
            "form": form,
            "opportunity": opportunity,
            "page_title": "ویرایش فرصت فروش",
        },
    )

from collections import defaultdict


@login_required
def opportunity_pipeline(request, organization_id):
    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id
    )

    if not can_manage_opportunities(request.user, organization):
        raise PermissionDenied

    opportunities = (
        Opportunity.objects
        .filter(organization=organization)
        .select_related(
            "project",
            "contact",
            "assigned_to",
            "created_by",
        )
    )

    grouped_opportunities = defaultdict(list)

    for opportunity in opportunities:
        grouped_opportunities[opportunity.stage].append(opportunity)

    pipeline_columns = []

    for stage_value, stage_label in Opportunity.Stage.choices:
        stage_opportunities = grouped_opportunities.get(stage_value, [])

        pipeline_columns.append({
            "value": stage_value,
            "label": stage_label,
            "opportunities": stage_opportunities,
            "count": len(stage_opportunities),
            "total_value": sum(
                item.value for item in stage_opportunities
            ),
        })
    project_id = request.GET.get("project")

    if project_id and not project_id.isdigit():
        project_id = None
    return render(
        request,
        "sales/opportunity_pipeline.html",
        {
            "stage_choices": Opportunity.Stage.choices,
            "organization": organization,
            "pipeline_columns": pipeline_columns,
            "project_id": project_id,

        }
    )

@login_required
def opportunity_change_stage(request, organization_id, opportunity_id):
    if request.method != "POST":
        raise PermissionDenied

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id
    )

    if not can_manage_opportunities(request.user, organization):
        raise PermissionDenied

    opportunity = get_object_or_404(
        Opportunity,
        id=opportunity_id,
        organization=organization
    )

    new_stage = request.POST.get("stage")

    valid_stages = dict(Opportunity.Stage.choices)

    if new_stage not in valid_stages:
        messages.error(request, "مرحله انتخاب‌شده معتبر نیست.")
        return redirect(
            "sales:opportunity_pipeline",
            organization_id=organization.id
        )

    opportunity.stage = new_stage

    try:
        opportunity.full_clean()
        opportunity.save(update_fields=["stage", "updated_at"])
    except Exception:
        messages.error(request, "تغییر مرحله فرصت فروش انجام نشد.")
    else:
        messages.success(
            request,
            f"مرحله فرصت «{opportunity.title}» به «{valid_stages[new_stage]}» تغییر کرد."
        )

    return redirect(
        "sales:opportunity_pipeline",
        organization_id=organization.id
    )




def can_manage_proposals(user, organization):
    return (
        user.is_superuser
        or has_permission(
            user,
            organization,
            "sales.proposals.manage"
        )
    )


@login_required
def proposal_list(request, organization_id, opportunity_id):
    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id
    )

    if not can_manage_proposals(request.user, organization):
        raise PermissionDenied

    opportunity = get_object_or_404(
        Opportunity,
        id=opportunity_id,
        organization=organization
    )

    proposals = Proposal.objects.filter(
        organization=organization,
        opportunity=opportunity
    ).select_related("created_by")

    return render(
        request,
        "sales/proposal_list.html",
        {
            "organization": organization,
            "opportunity": opportunity,
            "proposals": proposals,
        }
    )


@login_required
def proposal_create(request, organization_id, opportunity_id):
    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id
    )

    if not can_manage_proposals(request.user, organization):
        raise PermissionDenied

    opportunity = get_object_or_404(
        Opportunity,
        id=opportunity_id,
        organization=organization
    )

    if request.method == "POST":
        form = ProposalForm(
            request.POST,
            organization=organization,
            user=request.user,
            opportunity=opportunity
        )

        if form.is_valid():
            proposal = form.save(commit=False)

            try:
                proposal.full_clean()
                proposal.save()

            except ValidationError as exc:
                form.add_error(None, exc)

            else:
                messages.success(
                    request,
                    "پیشنهاد فروش با موفقیت ثبت شد."
                )

                return redirect(
                    "sales:proposal_list",
                    organization_id=organization.id,
                    opportunity_id=opportunity.id
                )

    else:
        form = ProposalForm(
            organization=organization,
            user=request.user,
            opportunity=opportunity
        )

    return render(
        request,
        "sales/proposal_form.html",
        {
            "form": form,
            "organization": organization,
            "opportunity": opportunity,
        }
    )



@login_required
def proposal_update(request, organization_id, opportunity_id, proposal_id):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id
    )

    if not can_manage_proposals(request.user, organization):
        raise PermissionDenied("اجازه ویرایش پیشنهاد فروش را ندارید.")

    opportunity = get_object_or_404(
        Opportunity,
        id=opportunity_id,
        organization=organization
    )

    proposal = get_object_or_404(
        Proposal,
        id=proposal_id,
        organization=organization,
        opportunity=opportunity
    )

    if request.method == "POST":
        form = ProposalForm(
            request.POST,
            instance=proposal,
            organization=organization,
            user=request.user,
            opportunity=opportunity
        )

        if form.is_valid():
            updated_proposal = form.save(commit=False)

            try:
                updated_proposal.full_clean()
                updated_proposal.save()

            except ValidationError as exc:
                form.add_error(None, exc)

            else:
                messages.success(
                    request,
                    "پیشنهاد فروش با موفقیت ویرایش شد."
                )

                return redirect(
                    "sales:proposal_list",
                    organization_id=organization.id,
                    opportunity_id=opportunity.id
                )

    else:
        form = ProposalForm(
            instance=proposal,
            organization=organization,
            user=request.user,
            opportunity=opportunity
        )

    return render(
        request,
        "sales/proposal_form.html",
        {
            "form": form,
            "organization": organization,
            "opportunity": opportunity,
            "proposal": proposal,
            "is_update": True,
        }
    )
