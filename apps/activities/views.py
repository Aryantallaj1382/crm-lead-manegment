
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect, get_object_or_404
from django.db import models
from apps.activities.forms import ActivityForm
from apps.activities.models import Activity
from apps.organizations.models import Organization
from apps.leads.services.lead_queries import get_lead_for_user
from apps.permissions.services.access_control import (
    get_accessible_organizations,
    has_permission,
)
from django.utils import timezone
from datetime import timedelta


@login_required

@login_required
def activity_create(request, organization_id, lead_id):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )

    lead = get_lead_for_user(
        request.user,
        organization,
        lead_id,
    )

    if not lead:
        messages.error(request, "لید پیدا نشد یا دسترسی ندارید.")
        return redirect(
            "leads:list",
            organization_id=organization.id,
        )

    if not (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "sales.activities.create",
        )
    ):
        messages.error(
            request,
            "اجازه ثبت فعالیت فروش را ندارید.",
        )
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=lead.id,
        )

    if request.method == "POST":

        form = ActivityForm(
            request.POST,
            request.FILES,
            organization=organization,
            user=request.user,
        )

        if form.is_valid():

            activity = form.save(commit=False)

            activity.organization = organization
            activity.project = lead.project
            activity.lead = lead
            activity.created_by = request.user

            try:
                activity.full_clean()
                activity.save()

                messages.success(
                    request,
                    "فعالیت با موفقیت ثبت شد.",
                )

                return redirect(
                    "leads:detail",
                    organization_id=organization.id,
                    lead_id=lead.id,
                )

            except ValidationError as error:

                if hasattr(error, "message_dict"):

                    for field, errors in error.message_dict.items():

                        form.add_error(
                            field if field in form.fields else None,
                            errors,
                        )

                else:
                    form.add_error(None, error.messages)

    else:

        form = ActivityForm(
            organization=organization,
            user=request.user,
        )

    return render(
        request,
        "activities/create.html",
        {
            "organization": organization,
            "lead": lead,
            "form": form,
        },
    )


@login_required
def activity_update(request, organization_id, activity_id):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )

    activity = get_object_or_404(
        Activity.objects.select_related("lead", "project", "created_by"),
        id=activity_id,
        organization=organization,
    )

    # بررسی دسترسی ویرایش
    can_update = (
            request.user.is_superuser
            or has_permission(
        request.user,
        organization,
        "sales.activities.view_all",
    )
            or (
                    activity.created_by_id == request.user.id
                    and has_permission(
                request.user,
                organization,
                "sales.activities.update_own",
            )
            )
            or (
                    activity.assigned_to_id == request.user.id
                    and has_permission(
                request.user,
                organization,
                "sales.activities.update_assigned",
            )
            )
    )

    if not can_update:
        messages.error(
            request,
            "اجازه ویرایش این فعالیت را ندارید.",
        )

        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=activity.lead_id,
        )

    if request.method == "POST":

        form = ActivityForm(
            request.POST,
            request.FILES,
            instance=activity,
            organization=organization,
            user=request.user,
        )

        if form.is_valid():

            updated_activity = form.save(commit=False)

            # جلوگیری از تغییر اطلاعات مالکیت و ارتباطات
            updated_activity.organization = organization
            updated_activity.project = activity.project
            updated_activity.lead = activity.lead
            updated_activity.created_by = activity.created_by

            try:
                updated_activity.full_clean()
                updated_activity.save()

                messages.success(
                    request,
                    "فعالیت با موفقیت ویرایش شد.",
                )

                return redirect(
                    "leads:detail",
                    organization_id=organization.id,
                    lead_id=activity.lead_id,
                )

            except ValidationError as error:

                if hasattr(error, "message_dict"):

                    for field, errors in error.message_dict.items():

                        form.add_error(
                            field if field in form.fields else None,
                            errors,
                        )

                else:
                    form.add_error(None, error.messages)

    else:

        form = ActivityForm(
            instance=activity,
            organization=organization,
            user=request.user,
        )

    return render(
        request,
        "activities/update.html",
        {
            "organization": organization,
            "activity": activity,
            "lead": activity.lead,
            "form": form,
        },
    )

@login_required
def activity_followup_update(request, organization_id, activity_id):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )

    activity = get_object_or_404(
        Activity.objects.select_related("lead"),
        id=activity_id,
        organization=organization,
    )

    can_update = (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "sales.activities.view_all",
        )
        or (
            activity.created_by_id == request.user.id
            and has_permission(
                request.user,
                organization,
                "sales.activities.update_own",
            )
        )
    )

    if not can_update:
        messages.error(request, "اجازه تغییر وضعیت این پیگیری را ندارید.")
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=activity.lead_id,
        )

    if request.method != "POST":
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=activity.lead_id,
        )

    new_status = request.POST.get("follow_up_status")

    allowed_statuses = {
        choice[0]
        for choice in Activity.FollowUpStatus.choices
    }

    if new_status not in allowed_statuses:
        messages.error(request, "وضعیت انتخاب‌شده معتبر نیست.")
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=activity.lead_id,
        )

    if not activity.follow_up_at:
        messages.error(request, "برای این فعالیت زمان پیگیری تعیین نشده است.")
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=activity.lead_id,
        )

    activity.follow_up_status = new_status
    activity.full_clean()
    activity.save(update_fields=["follow_up_status", "updated_at"])

    messages.success(request, "وضعیت پیگیری با موفقیت تغییر کرد.")

    return redirect(
        "leads:detail",
        organization_id=organization.id,
        lead_id=activity.lead_id,
    )



@login_required
def followup_list(request, organization_id):

    organization = get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )

    can_view_all = (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "sales.activities.view_all",
        )
    )

    can_view_own = has_permission(
        request.user,
        organization,
        "sales.activities.view_own",
    )

    can_view_assigned = has_permission(
        request.user,
        organization,
        "sales.activities.update_assigned",
    )

    if not can_view_all and not can_view_own and not can_view_assigned:
        messages.error(request, "اجازه مشاهده پیگیری‌ها را ندارید.")
        return redirect("dashboard:home")

    activities = Activity.objects.filter(
        organization=organization,
        follow_up_at__isnull=False,
    ).select_related(
        "lead",
        "lead__contact",
        "project",
        "created_by",
        "assigned_to",
    )

    from django.db.models import Q

    if not can_view_all:
        filters = Q(pk__in=[])

        if can_view_own:
            filters |= Q(created_by=request.user)

        if can_view_assigned:
            filters |= Q(assigned_to=request.user)

        activities = activities.filter(filters).distinct()

    today = timezone.localdate()
    bucket = request.GET.get("bucket", "today")

    if bucket == "overdue":
        activities = activities.filter(
            follow_up_at__date__lt=today,
            follow_up_status="pending",
        )

    elif bucket == "today":
        activities = activities.filter(
            follow_up_at__date=today,
            follow_up_status="pending",
        )

    elif bucket == "upcoming":
        activities = activities.filter(
            follow_up_at__date__gt=today,
            follow_up_status="pending",
        )

    elif bucket == "completed":
        activities = activities.filter(
            follow_up_status="completed",
        )

    else:
        bucket = "today"

    activities = activities.order_by("follow_up_at")

    counts_queryset = Activity.objects.filter(
        organization=organization,
        follow_up_at__isnull=False,
    )

    if not can_view_all:
        filters = Q(pk__in=[])

        if can_view_own:
            filters |= Q(created_by=request.user)

        if can_view_assigned:
            filters |= Q(assigned_to=request.user)

        counts_queryset = counts_queryset.filter(filters).distinct()

    counts = {
        "overdue": counts_queryset.filter(
            follow_up_at__date__lt=today,
            follow_up_status="pending",
        ).count(),

        "today": counts_queryset.filter(
            follow_up_at__date=today,
            follow_up_status="pending",
        ).count(),

        "upcoming": counts_queryset.filter(
            follow_up_at__date__gt=today,
            follow_up_status="pending",
        ).count(),

        "completed": counts_queryset.filter(
            follow_up_status="completed",
        ).count(),
    }

    project_id = request.GET.get("project")

    if project_id and not project_id.isdigit():
        project_id = None
    return render(
        request,
        "activities/followups.html",
        {
            "organization": organization,
            "activities": activities,
            "bucket": bucket,
            "counts": counts,
            "project_id": project_id,

        },
    )
