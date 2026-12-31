from apps.audit.signals import record, Kind
from apps.audit.views import can_view_log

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
from apps.leads.forms import LeadForm
from apps.leads.services.lead_queries import (
    get_visible_leads,
    get_lead_for_user,
)
from apps.leads.models import Lead, LeadSalesStage
import jdatetime


def parse_jalali_date(value):
    if not value:
        return None

    # پشتیبانی از ارقام فارسی و عربی
    value = str(value).translate(
        str.maketrans(
            "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
            "01234567890123456789",
        )
    )

    value = value.strip().replace("-", "/")
    parts = value.split("/")

    if len(parts) != 3:
        raise ValueError("فرمت تاریخ معتبر نیست.")

    year, month, day = map(int, parts)

    return jdatetime.date(
        year,
        month,
        day,
    ).togregorian()
def get_current_organization(request, organization_id):
    return get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )




@login_required
def lead_list(request, organization_id, project_id=None):
    organization = get_current_organization(request, organization_id)

    if not (
        request.user.is_superuser
        or has_permission(request.user, organization, "leads.view_all")
        or has_permission(request.user, organization, "leads.view_assigned")
    ):
        messages.error(request, "شما اجازه مشاهده لیدها را ندارید.")
        return redirect("dashboard:home")

    # بدون انتخاب پروژه، نمایش لیست مجاز نیست
    if project_id is None:
        messages.warning(request, "ابتدا یک پروژه را انتخاب کنید.")
        return redirect("dashboard:home")

    # بررسی دسترسی کاربر به پروژه انتخاب‌شده
    selected_project = get_object_or_404(
        get_accessible_projects(
            request.user,
            organization=organization,
        ),
        id=project_id,
    )

    # دریافت لیدهای قابل مشاهده فقط از پروژه انتخاب‌شده
    leads = get_visible_leads(
        request.user,
        organization,
    ).filter(
        project=selected_project,
    )

    search = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    lead_type = request.GET.get("lead_type", "").strip()
    followup_filter = request.GET.get("followup", "").strip()

    # بازه زمانی شمسی گزارش
    start_date = None
    end_date = None

    start_date_input = request.GET.get("start_date", "").strip()
    end_date_input = request.GET.get("end_date", "").strip()

    try:
        if start_date_input:
            start_date = parse_jalali_date(start_date_input)

        if end_date_input:
            end_date = parse_jalali_date(end_date_input)

        if start_date and end_date and start_date > end_date:
            start_date, end_date = end_date, start_date
            start_date_input, end_date_input = (
                end_date_input,
                start_date_input,
            )

    except (ValueError, TypeError):
        messages.error(request, "بازه تاریخ شمسی واردشده معتبر نیست.")
        start_date = None
        end_date = None
        start_date_input = ""
        end_date_input = ""

    # جست‌وجو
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

    # وضعیت فروش
    selected_sales_stage = request.GET.get("sales_stage", "")
    sales_stage_choices = LeadSalesStage.Stage.choices

    if selected_sales_stage in dict(sales_stage_choices):
        leads = leads.filter(
            sales_stages__stage=selected_sales_stage
        ).distinct()
    else:
        selected_sales_stage = ""

    # شاخص‌های عملکرد
    average_interval_seconds = get_average_followup_interval_seconds(
        organization,
        leads,
        start_date,
        end_date,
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

    salesperson_activity_counts = get_activity_count_by_salesperson(
        organization,
        leads,
        start_date,
        end_date,
    )

    # صفحه‌بندی
    paginator = Paginator(leads, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "leads/list.html", {
        "can_view_log": can_view_log(request.user, organization),
        "organization": organization,
        "selected_project": selected_project.id,
        "project": selected_project,

        "page_obj": page_obj,
        "leads": page_obj.object_list,

        "start_date_input": start_date_input,
        "end_date_input": end_date_input,

        "search": search,
        "selected_status": status,
        "selected_lead_type": lead_type,
        "followup_filter": followup_filter,

        "start_date": start_date,
        "end_date": end_date,

        "sales_stage_choices": sales_stage_choices,
        "selected_sales_stage": selected_sales_stage,

        "now": timezone.now(),

        "overdue_count": overdue_count,
        "no_action_count": no_action_count,

        "average_first_followup_seconds": average_first_followup_seconds,
        "average_first_followup_display": average_first_followup_display,

        "average_interval_seconds": average_interval_seconds,
        "average_interval_display": average_interval_display,

        "on_time_metrics": on_time_metrics,
        "salesperson_activity_counts": salesperson_activity_counts,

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

    can_update = (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "leads.update",
        )
    )

    selected_sales_stages = set(
        lead.sales_stages.values_list("stage", flat=True)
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

    record(lead, Kind.VIEW, Kind.VIEW.label, actor=request.user)
    return render(
        request,
        "leads/detail.html",
        {
            "can_refer_lead": can_refer_lead,
            "can_update": can_update,
            "sales_stage_choices": LeadSalesStage.Stage.choices,
            "selected_sales_stages": selected_sales_stages,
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
def lead_update_industry(request, organization_id, lead_id):
    organization = get_current_organization(
        request,
        organization_id,
    )

    if not (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "leads.update",
        )
    ):
        messages.error(request, "شما اجازه ویرایش صنعت این لید را ندارید.")
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=lead_id,
        )

    lead = get_lead_for_user(
        request.user,
        organization,
        lead_id,
    )

    if not lead:
        messages.error(request, "لید موردنظر پیدا نشد.")
        return redirect(
            "leads:list",
            organization_id=organization.id,
        )

    industry = request.POST.get("industry", "").strip()

    if len(industry) > 255:
        messages.error(request, "نام صنعت نباید بیشتر از ۲۵۵ کاراکتر باشد.")
    else:
        lead.industry = industry
        lead.save(update_fields=["industry", "updated_at"])

        messages.success(request, "صنعت لید با موفقیت ذخیره شد.")

    return redirect(
        "leads:detail",
        organization_id=organization.id,
        lead_id=lead.id,
    )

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
@login_required
@require_POST
def lead_toggle_opportunity(request, organization_id, lead_id):

    organization = get_current_organization(
        request,
        organization_id,
    )

    # بررسی مجوز ویرایش لید
    if not (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "leads.update",
        )
    ):
        messages.error(
            request,
            "شما اجازه تغییر وضعیت فرصت فروش را ندارید.",
        )
        return redirect(
            "leads:list",
            organization_id=organization.id,
        )

    lead = get_lead_for_user(
        request.user,
        organization,
        lead_id,
    )

    if not lead:
        messages.error(
            request,
            "لید موردنظر پیدا نشد یا اجازه دسترسی ندارید.",
        )
        return redirect(
            "leads:list",
            organization_id=organization.id,
        )

    # اگر checkbox تیک خورده باشد مقدار 1 ارسال می‌شود
    lead.is_opportunity = (
        request.POST.get("is_opportunity") == "1"
    )

    lead.save(update_fields=["is_opportunity", "updated_at"])

    if lead.is_opportunity:
        messages.success(
            request,
            "لید با موفقیت به فرصت‌های فروش اضافه شد.",
        )
    else:
        messages.success(
            request,
            "لید از فهرست فرصت‌های فروش خارج شد.",
        )

    return redirect(
        "leads:list",
        organization_id=organization.id,
    )



@login_required
@require_POST
def lead_toggle_sales_stage(request, organization_id, lead_id):

    organization = get_current_organization(
        request,
        organization_id,
    )



    lead = get_lead_for_user(
        request.user,
        organization,
        lead_id,
    )

    if not lead:
        messages.error(
            request,
            "لید موردنظر پیدا نشد یا اجازه دسترسی ندارید.",
        )
        return redirect(
            "leads:list",
            organization_id=organization.id,
        )

    stage = request.POST.get("stage", "")

    valid_stages = dict(LeadSalesStage.Stage.choices)

    if stage not in valid_stages:
        messages.error(request, "وضعیت انتخاب‌شده معتبر نیست.")
        return redirect(
            "leads:detail",
            organization_id=organization.id,
            lead_id=lead.id,
        )

    stage_record = LeadSalesStage.objects.filter(
        lead=lead,
        stage=stage,
    ).first()

    if stage_record:
        stage_record.delete()
        messages.success(
            request,
            f"وضعیت «{valid_stages[stage]}» غیرفعال شد.",
        )
    else:
        LeadSalesStage.objects.create(
            lead=lead,
            stage=stage,
            created_by=request.user,
        )
        messages.success(
            request,
            f"وضعیت «{valid_stages[stage]}» ثبت شد.",
        )

    return redirect(
        "leads:detail",
        organization_id=organization.id,
        lead_id=lead.id,
    )