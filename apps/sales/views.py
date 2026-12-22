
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
from django.contrib.auth import get_user_model
from django.db import transaction
from django.views.decorators.http import require_POST

from apps.leads.models import Lead, LeadSalesStage
from apps.leads.services.lead_queries import get_visible_leads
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
        id=organization_id,
    )

    # مدیر فروش و سوپر یوزر
    can_view_all = (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "leads.view_all",
        )
    )

    # کارشناس فروش
    can_view_assigned = has_permission(
        request.user,
        organization,
        "leads.view_assigned",
    )

    if not can_view_all and not can_view_assigned:
        raise PermissionDenied(
            "اجازه مشاهده قیف فروش را ندارید."
        )

    # مدیر فروش: تمام لیدها
    # کارشناس فروش: فقط لیدهای خودش
    if can_view_all:
        leads = Lead.objects.filter(
            organization=organization,
        )
    else:
        leads = Lead.objects.filter(
            organization=organization,
            assigned_to=request.user,
        )

    lead_ids = list(
        leads.values_list("id", flat=True)
    )

    stage_choices = [
        ("info_sent", "ارسال اطلاعات"),
        ("online_meeting", "جلسه آنلاین"),
        ("demo_sent", "ارسال دمو"),
        ("proforma_sent", "پیش‌فاکتور"),
        ("final_sale", "فروش نهایی"),
    ]

    stage_rank = {
        value: index
        for index, (value, label) in enumerate(stage_choices)
    }

    stage_records = LeadSalesStage.objects.filter(
        lead_id__in=lead_ids,
        lead__organization=organization,
    ).values_list("lead_id", "stage")

    current_stages = {}

    for lead_id, stage in stage_records:

        if stage not in stage_rank:
            continue

        current_stage = current_stages.get(lead_id)

        if (
            current_stage is None
            or stage_rank[stage] > stage_rank[current_stage]
        ):
            current_stages[lead_id] = stage

    stage_counts = {
        stage: 0
        for stage, label in stage_choices
    }

    for lead_id in lead_ids:

        current_stage = current_stages.get(
            lead_id,
            "info_sent",
        )

        stage_counts[current_stage] += 1

    pipeline_columns = []

    for stage_value, stage_label in stage_choices:
        pipeline_columns.append({
            "value": stage_value,
            "label": stage_label,
            "count": stage_counts[stage_value],
        })

    return render(
        request,
        "sales/opportunity_pipeline.html",
        {
            "organization": organization,
            "pipeline_columns": pipeline_columns,
            "total_leads": len(lead_ids),
        },
    )


@login_required
@require_POST
def pipeline_change_lead_stage(
    request,
    organization_id,
    lead_id,
):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )

    if not (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "leads.update",
        )
    ):
        raise PermissionDenied(
            "اجازه تغییر مرحله لید را ندارید."
        )

    lead = get_visible_leads(
        request.user,
        organization,
    ).filter(
        id=lead_id,
    ).first()

    if not lead:
        raise PermissionDenied(
            "به این لید دسترسی ندارید."
        )

    new_stage = request.POST.get("stage", "")

    stage_values = [
        value
        for value, label in LeadSalesStage.Stage.choices
    ]

    if new_stage not in stage_values:
        messages.error(
            request,
            "مرحله انتخاب‌شده معتبر نیست.",
        )
        return redirect(
            "sales:opportunity_pipeline",
            organization_id=organization.id,
        )

    # مراحل تا مرحله انتخاب‌شده باید فعال باشند
    target_stages = stage_values[
        :stage_values.index(new_stage) + 1
    ]

    with transaction.atomic():

        existing_stages = set(
            LeadSalesStage.objects.filter(
                lead=lead,
            ).values_list(
                "stage",
                flat=True,
            )
        )

        # حذف مراحل بعد از مرحله انتخاب‌شده
        LeadSalesStage.objects.filter(
            lead=lead,
        ).exclude(
            stage__in=target_stages,
        ).delete()

        # ثبت مراحل قبلی که هنوز وجود ندارند
        missing_stages = [
            stage
            for stage in target_stages
            if stage not in existing_stages
        ]

        LeadSalesStage.objects.bulk_create([
            LeadSalesStage(
                lead=lead,
                stage=stage,
                created_by=request.user,
            )
            for stage in missing_stages
        ])

    messages.success(
        request,
        "مرحله فروش لید با موفقیت تغییر کرد.",
    )

    return redirect(
        "sales:opportunity_pipeline",
        organization_id=organization.id,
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
