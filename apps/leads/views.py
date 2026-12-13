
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
from datetime import date

from apps.leads.services.followup_metrics import (
    get_average_first_followup_seconds,
    format_followup_duration,
    get_average_followup_interval_seconds,
    get_on_time_followup_metrics,
    get_activity_count_by_salesperson,
)
from django.views.decorators.http import require_POST
from django.db import transaction
from django.utils import timezone

from apps.leads.forms import LeadReferralForm
from apps.leads.models import LeadReferral
from apps.organizations.models import OrganizationMembership
from apps.leads.services.followup_metrics import (
    get_average_first_followup_seconds,
    format_followup_duration,
)

from django.utils import timezone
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
        organization=organization,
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
    followup_filter = request.GET.get("followup", "").strip()

    # بازه زمانی گزارش
    start_date = None
    end_date = None

    try:
        if request.GET.get("start_date"):
            start_date = date.fromisoformat(
                request.GET.get("start_date")
            )

        if request.GET.get("end_date"):
            end_date = date.fromisoformat(
                request.GET.get("end_date")
            )

        if start_date and end_date and start_date > end_date:
            start_date, end_date = end_date, start_date

    except ValueError:
        messages.error(request, "بازه تاریخ واردشده معتبر نیست.")

    # فیلترهای لید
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

    # میانگین زمان اولین پیگیری
    average_first_followup_seconds = (
        get_average_first_followup_seconds(
            organization,
            leads,
        )
    )

    average_first_followup_display = format_followup_duration(
        average_first_followup_seconds
    )

    # لیدهای معوق
    overdue_leads = leads.filter(
        next_action_due_at__lt=timezone.now(),
        waiting_for_customer=False,
    ).exclude(
        status__in=[
            Lead.Status.CONVERTED,
            Lead.Status.CLOSED_LOST,
        ]
    )

    overdue_count = overdue_leads.count()

    # لیدهای بدون اقدام بعدی
    no_action_leads = leads.filter(
        Q(next_action__isnull=True)
        | Q(next_action="")
        | Q(next_action_due_at__isnull=True)
    ).exclude(
        status__in=[
            Lead.Status.CONVERTED,
            Lead.Status.CLOSED_LOST,
        ]
    )

    no_action_count = no_action_leads.count()

    # فیلترهای پیگیری
    if followup_filter == "overdue":
        leads = overdue_leads

    elif followup_filter == "no_action":
        leads = no_action_leads

    # شاخص‌های جدید
    average_interval_seconds = (
        get_average_followup_interval_seconds(
            organization,
            leads,
            start_date,
            end_date,
        )
    )

    average_interval_display = format_followup_duration(
        average_interval_seconds
    )

    on_time_metrics = get_on_time_followup_metrics(
        organization,
        leads,
        start_date,
        end_date,
    )

    salesperson_activity_counts = (
        get_activity_count_by_salesperson(
            organization,
            leads,
            start_date,
            end_date,
        )
    )

    # صفحه‌بندی
    paginator = Paginator(leads, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "leads/list.html", {
        "organization": organization,
        "page_obj": page_obj,
        "leads": page_obj.object_list,

        # فیلترها
        "search": search,
        "projects": projects,
        "selected_status": status,
        "selected_lead_type": lead_type,
        "selected_project": project_id,
        "followup_filter": followup_filter,
        "start_date": start_date,
        "end_date": end_date,

        # اطلاعات پیگیری
        "now": timezone.now(),
        "overdue_count": overdue_count,
        "no_action_count": no_action_count,
        "average_first_followup_seconds": average_first_followup_seconds,
        "average_first_followup_display": average_first_followup_display,

        # شاخص‌های جدید
        "average_interval_seconds": average_interval_seconds,
        "average_interval_display": average_interval_display,
        "on_time_metrics": on_time_metrics,
        "salesperson_activity_counts": salesperson_activity_counts,

        # انتخاب‌های فرم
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
    can_refer_lead = (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "leads.assign"
        )
    )

    referral_form = None

    if can_refer_lead:
        referral_form = LeadReferralForm(
            organization=organization,
            lead=lead
        )

    referrals = lead.referrals.select_related(
        "from_user",
        "to_user",
        "referred_by",
    ).all()

    return render(
        request,
        "leads/detail.html",
        {
            "can_refer_lead": can_refer_lead,
            "referral_form": referral_form,
            "referrals": referrals,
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

@login_required
@require_POST
def lead_refer(request, organization_id, lead_id):

    organization = get_current_organization(
        request,
        organization_id
    )

    # بررسی مجوز ارجاع
    if not (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "leads.assign"
        )
    ):
        messages.error(
            request,
            "شما اجازه ارجاع لید را ندارید."
        )
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=lead_id
        )

    lead = get_lead_for_user(
        request.user,
        organization,
        lead_id
    )

    if not lead:
        messages.error(
            request,
            "لید موردنظر پیدا نشد یا اجازه دسترسی ندارید."
        )
        return redirect(
            "leads:list",
            organization_id=organization.id
        )

    form = LeadReferralForm(
        request.POST,
        organization=organization,
        lead=lead
    )

    if not form.is_valid():
        messages.error(
            request,
            "اطلاعات ارجاع معتبر نیست."
        )
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=lead.id
        )

    new_user = form.cleaned_data["to_user"]
    note = form.cleaned_data["note"]

    try:
        with transaction.atomic():

            lead = Lead.objects.select_for_update().get(
                pk=lead.pk,
                organization=organization
            )

            # بررسی مجدد عضویت فعال کارشناس
            is_active_member = OrganizationMembership.objects.filter(
                organization=organization,
                user=new_user,
                status=OrganizationMembership.Status.ACTIVE,
                role__in=[
                    OrganizationMembership.Role.SALES_EXPERT,
                    OrganizationMembership.Role.SALES_MANAGER,
                ],
            ).exists()

            if not is_active_member:
                messages.error(
                    request,
                    "کارشناس انتخاب‌شده عضو فعال این سازمان نیست."
                )
                return redirect(
                    "leads:detail",
                    organization_id=organization.id,
                    lead_id=lead.id
                )

            if lead.assigned_to_id == new_user.id:
                messages.warning(
                    request,
                    "این کارشناس در حال حاضر مسئول این لید است."
                )
                return redirect(
                    "leads:detail",
                    organization_id=organization.id,
                    lead_id=lead.id
                )

            referral = LeadReferral.objects.create(
                lead=lead,
                from_user_id=lead.assigned_to_id,
                to_user=new_user,
                referred_by=request.user,
                note=note,
            )

            lead.assigned_to = new_user
            lead.referred_at = referral.referred_at

            # شروع مجدد محاسبه اولین اقدام برای مسئول جدید
            lead.first_action_at = None

            lead.save(
                update_fields=[
                    "assigned_to",
                    "referred_at",
                    "first_action_at",
                    "updated_at",
                ]
            )

        messages.success(
            request,
            f"لید با موفقیت به {new_user.get_full_name() or new_user.username} ارجاع شد."
        )

    except Exception:
        messages.error(
            request,
            "هنگام ارجاع لید خطایی رخ داد."
        )

    return redirect(
        "leads:detail",
        organization_id=organization.id,
        lead_id=lead.id
    )
