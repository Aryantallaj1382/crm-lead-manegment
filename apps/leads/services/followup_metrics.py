from django.db import models
from apps.organizations.services.working_calendar import (
    calculate_working_seconds,
)
from itertools import groupby
from django.db.models import Count
from django.utils import timezone
from apps.activities.models import Activity

def get_average_first_followup_seconds(organization, leads):
    """
    میانگین زمان اولین اقدام بعد از ارجاع لیدها
    بر اساس ساعات کاری سازمان.
    """

    total_seconds = 0
    count = 0

    leads_with_first_action = leads.filter(
        referred_at__isnull=False,
        first_action_at__isnull=False,
        first_action_at__gte=models.F("referred_at"),
    )

    for lead in leads_with_first_action.iterator():

        seconds = calculate_working_seconds(
            organization,
            lead.referred_at,
            lead.first_action_at,
        )

        total_seconds += seconds
        count += 1

    if count == 0:
        return None

    return round(total_seconds / count)
def format_followup_duration(total_seconds):
    if total_seconds is None:
        return "بدون اطلاعات"

    total_minutes = total_seconds // 60

    days = total_minutes // (8 * 60)
    remaining_minutes = total_minutes % (8 * 60)

    hours = remaining_minutes // 60
    minutes = remaining_minutes % 60

    parts = []

    if days:
        parts.append(f"{days} روز")

    if hours:
        parts.append(f"{hours} ساعت")

    if minutes:
        parts.append(f"{minutes} دقیقه")

    return " و ".join(parts) if parts else "کمتر از یک دقیقه"


def get_average_followup_interval_seconds(
    organization,
    leads,
    start_date=None,
    end_date=None,
):
    """
    میانگین فاصله بین فعالیت‌های متوالی هر لید
    بر اساس ساعات کاری سازمان.
    """

    activities = Activity.objects.filter(
        organization=organization,
        lead__in=leads,
    ).order_by("lead_id", "happened_at")

    if start_date:
        activities = activities.filter(happened_at__date__gte=start_date)

    if end_date:
        activities = activities.filter(happened_at__date__lte=end_date)

    total_seconds = 0
    count = 0

    for lead_id, group in groupby(
        activities.iterator(),
        key=lambda activity: activity.lead_id,
    ):
        lead_activities = list(group)

        for index in range(1, len(lead_activities)):
            previous = lead_activities[index - 1]
            current = lead_activities[index]

            seconds = calculate_working_seconds(
                organization,
                previous.happened_at,
                current.happened_at,
            )

            total_seconds += seconds
            count += 1

    if count == 0:
        return None

    return round(total_seconds / count)


def get_on_time_followup_metrics(
    organization,
    leads,
    start_date=None,
    end_date=None,
):
    """
    درصد پیگیری‌های تکمیل‌شده در موعد مقرر.
    پیگیری‌های سررسیدشده و لغونشده در مخرج قرار می‌گیرند.
    """

    now = timezone.now()

    activities = Activity.objects.filter(
        organization=organization,
        lead__in=leads,
        follow_up_at__isnull=False,
        follow_up_at__lte=now,
    ).exclude(
        follow_up_status=Activity.FollowUpStatus.CANCELLED,
    )

    if start_date:
        activities = activities.filter(
            follow_up_at__date__gte=start_date
        )

    if end_date:
        activities = activities.filter(
            follow_up_at__date__lte=end_date
        )

    total_due = activities.count()

    if total_due == 0:
        return {
            "total_due": 0,
            "completed_on_time": 0,
            "percentage": None,
        }

    completed_on_time = activities.filter(
        follow_up_status=Activity.FollowUpStatus.COMPLETED,
        completed_at__isnull=False,
        completed_at__lte=models.F("follow_up_at"),
    ).count()

    return {
        "total_due": total_due,
        "completed_on_time": completed_on_time,
        "percentage": round(
            completed_on_time * 100 / total_due,
            1,
        ),
    }


def get_activity_count_by_salesperson(
    organization,
    leads,
    start_date=None,
    end_date=None,
):
    """
    تعداد فعالیت‌های اختصاص‌یافته به هر کارشناس.
    """

    activities = Activity.objects.filter(
        organization=organization,
        lead__in=leads,
        assigned_to__isnull=False,
    )

    if start_date:
        activities = activities.filter(
            happened_at__date__gte=start_date
        )

    if end_date:
        activities = activities.filter(
            happened_at__date__lte=end_date
        )

    return list(
        activities.values(
            "assigned_to_id",
            "assigned_to__first_name",
            "assigned_to__last_name",
            "assigned_to__username",
        ).annotate(
            activity_count=Count("id")
        ).order_by(
            "-activity_count"
        )
    )