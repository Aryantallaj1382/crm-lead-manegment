
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect, get_object_or_404
from django.db import models
from apps.activities.forms import ActivityForm
from apps.activities.models import Activity
from apps.organizations.models import Organization
from django.db import transaction
from apps.leads.services.lead_queries import get_lead_for_user
from apps.permissions.services.access_control import (
    get_accessible_organizations,
    has_permission,
)
import jdatetime

from datetime import timedelta
from django.utils import timezone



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

            # اگر کاربر مجوز واگذاری ندارد، خودش مسئول پیگیری باشد
            if not form.can_assign:
                activity.assigned_to = request.user

            try:
                with transaction.atomic():

                    activity.full_clean()
                    activity.save()

                    # دریافت مجدد لید با قفل دیتابیس
                    lead = type(lead).objects.select_for_update().get(
                        pk=lead.pk
                    )

                    # ثبت زمان اولین اقدام لید، فقط یک بار
                    if lead.first_action_at is None:
                        lead.first_action_at = activity.happened_at

                        lead.save(
                            update_fields=[
                                "first_action_at",
                                "updated_at",
                            ]
                        )

                    # همگام‌سازی اقدام بعدی با اطلاعات لید
                    if activity.follow_up_at:
                        lead.next_action = activity.next_action
                        lead.next_action_due_at = activity.follow_up_at

                        lead.save(
                            update_fields=[
                                "next_action",
                                "next_action_due_at",
                                "updated_at",
                            ]
                        )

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
        "sales.activities.update_all",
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
            "sales.activities.update_all",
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

    # ثبت زمان واقعی تکمیل پیگیری
    if new_status == Activity.FollowUpStatus.COMPLETED:
        if activity.follow_up_status != Activity.FollowUpStatus.COMPLETED:
            activity.completed_at = timezone.now()

    else:
        # در صورت بازگشت پیگیری به وضعیت انتظار یا لغو
        activity.completed_at = None

    activity.follow_up_status = new_status

    activity.full_clean()

    activity.save(
        update_fields=[
            "follow_up_status",
            "completed_at",
            "updated_at",
        ]
    )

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
        "sales.activities.view_assigned",
    )

    if not can_view_all and not can_view_own and not can_view_assigned:
        messages.error(request, "اجازه مشاهده پیگیری‌ها را ندارید.")
        return redirect("dashboard:home")

    project_id = request.GET.get("project")

    if project_id and project_id.isdigit():
        project_id = int(project_id)
    else:
        project_id = None

    # مجموعه اصلی پیگیری‌ها
    base_activities = Activity.objects.filter(
        organization=organization,
        follow_up_at__isnull=False,
    ).select_related(
        "lead",
        "lead__contact",
        "project",
        "created_by",
        "assigned_to",
    )


    project_id = request.GET.get("project")

    if project_id and project_id.isdigit():
        project_id = int(project_id)
    else:
        project_id = None

    # اعمال سطح دسترسی
    from django.db.models import Q

    if not can_view_all:
        access_filter = Q(pk__in=[])

        if can_view_own:
            access_filter |= Q(created_by=request.user)

        if can_view_assigned:
            access_filter |= Q(assigned_to=request.user)

        base_activities = base_activities.filter(
            access_filter
        ).distinct()

    today = timezone.localdate()

    # -------------------------------------------------
    # تقویم شمسی
    # -------------------------------------------------

    current_jalali = jdatetime.date.fromgregorian(date=today)

    try:
        calendar_year = int(request.GET.get("year", current_jalali.year))
        calendar_month = int(request.GET.get("month", current_jalali.month))

        if not 1 <= calendar_month <= 12:
            raise ValueError

        if not 1300 <= calendar_year <= 1500:
            raise ValueError

        first_jalali_day = jdatetime.date(
            calendar_year,
            calendar_month,
            1,
        )

    except (ValueError, TypeError):
        calendar_year = current_jalali.year
        calendar_month = current_jalali.month

        first_jalali_day = jdatetime.date(
            calendar_year,
            calendar_month,
            1,
        )

    # تعداد روزهای ماه شمسی
    month_days = jdatetime.j_days_in_month[calendar_month - 1]

    # تبدیل اولین روز ماه به میلادی
    first_gregorian_day = first_jalali_day.togregorian()

    # شروع هفته از شنبه
    # در Python: دوشنبه=0 و یکشنبه=6
    offset = (first_gregorian_day.weekday() + 2) % 7

    calendar_start = first_gregorian_day - timedelta(days=offset)

    # ساخت ۶ هفته کامل
    calendar_days = []

    for index in range(42):

        gregorian_day = calendar_start + timedelta(days=index)

        jalali_day = jdatetime.date.fromgregorian(
            date=gregorian_day
        )

        calendar_days.append({
            "date": gregorian_day,
            "jalali_day": jalali_day.day,
            "in_month": (
                jalali_day.year == calendar_year
                and jalali_day.month == calendar_month
            ),
            "is_today": gregorian_day == today,
            "events": [],
        })

    # دریافت پیگیری‌های محدوده تقویم
    calendar_end = calendar_start + timedelta(days=41)

    calendar_activities = base_activities.filter(
        follow_up_at__date__gte=calendar_start,
        follow_up_at__date__lte=calendar_end,
    ).order_by("follow_up_at")

    # قرار دادن هر پیگیری در روز مربوطه
    days_map = {
        day["date"]: day
        for day in calendar_days
    }

    for activity in calendar_activities:

        local_datetime = timezone.localtime(
            activity.follow_up_at
        )

        activity_date = local_datetime.date()

        if activity_date not in days_map:
            continue

        # تعیین رنگ وضعیت
        if activity.follow_up_status == "completed":
            activity.calendar_color = "green"

        elif activity.follow_up_status == "pending":

            if activity_date < today:
                activity.calendar_color = "red"

            elif activity_date == today:
                activity.calendar_color = "blue"

            else:
                activity.calendar_color = "amber"

        else:
            activity.calendar_color = "gray"

        days_map[activity_date]["events"].append(activity)

    # تقسیم روزها به هفته‌های هفت‌روزه
    calendar_weeks = [
        calendar_days[index:index + 7]
        for index in range(0, 42, 7)
    ]

    # نام ماه‌های شمسی
    jalali_month_names = [
        "فروردین",
        "اردیبهشت",
        "خرداد",
        "تیر",
        "مرداد",
        "شهریور",
        "مهر",
        "آبان",
        "آذر",
        "دی",
        "بهمن",
        "اسفند",
    ]

    calendar_month_name = jalali_month_names[
        calendar_month - 1
    ]

    # ماه قبل
    if calendar_month == 1:
        previous_month = 12
        previous_year = calendar_year - 1
    else:
        previous_month = calendar_month - 1
        previous_year = calendar_year

    # ماه بعد
    if calendar_month == 12:
        next_month = 1
        next_year = calendar_year + 1
    else:
        next_month = calendar_month + 1
        next_year = calendar_year

    previous_month_name = jalali_month_names[previous_month - 1]
    next_month_name = jalali_month_names[next_month - 1]

    # -------------------------------------------------
    # فیلتر لیست پیگیری‌ها
    # -------------------------------------------------

    bucket = request.GET.get("bucket", "today")

    activities = base_activities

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

    # -------------------------------------------------
    # آمار پیگیری‌ها
    # -------------------------------------------------

    counts = {
        "overdue": base_activities.filter(
            follow_up_at__date__lt=today,
            follow_up_status="pending",
        ).count(),

        "today": base_activities.filter(
            follow_up_at__date=today,
            follow_up_status="pending",
        ).count(),

        "upcoming": base_activities.filter(
            follow_up_at__date__gt=today,
            follow_up_status="pending",
        ).count(),

        "completed": base_activities.filter(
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
            "previous_month_name": previous_month_name,
            "next_month_name": next_month_name,
            "bucket": bucket,
            "counts": counts,
            "project_id": project_id,

            # اطلاعات تقویم
            "calendar_weeks": calendar_weeks,
            "calendar_year": calendar_year,
            "calendar_month": calendar_month,
            "calendar_month_name": calendar_month_name,
            "previous_year": previous_year,
            "previous_month": previous_month,
            "next_year": next_year,
            "next_month": next_month,
        },
    )