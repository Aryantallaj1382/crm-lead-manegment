
from datetime import datetime, time, timedelta

from django.utils import timezone

from apps.organizations.models import (
    OrganizationWorkingHours,
    OrganizationHoliday,
)


def get_working_hours(organization):
    """
    ساعات کاری هفتگی سازمان را به شکل دیکشنری برمی‌گرداند.
    کلیدها: 0 تا 6، از شنبه تا جمعه.
    """

    return {
        item.weekday: item
        for item in OrganizationWorkingHours.objects.filter(
            organization=organization
        )
    }


def get_holidays(organization, start_date, end_date):
    """
    تاریخ تعطیلات سازمان را دریافت می‌کند.
    """

    return set(
        OrganizationHoliday.objects.filter(
            organization=organization,
            date__range=(start_date, end_date),
        ).values_list("date", flat=True)
    )


def get_weekday_index(value):
    """
    تبدیل روز هفته میلادی پایتون به ترتیب هفته ایران:
    شنبه = 0، جمعه = 6
    """

    return (value.weekday() + 2) % 7


def calculate_working_seconds(
    organization,
    start_at,
    end_at,
):
    """
    محاسبه تعداد ثانیه‌های کاری بین دو زمان.

    ساعات خارج از برنامه کاری و تعطیلات سازمان
    در محاسبه لحاظ نمی‌شوند.
    """

    if not start_at or not end_at:
        return 0

    if timezone.is_aware(start_at):
        start_at = timezone.localtime(start_at)

    if timezone.is_aware(end_at):
        end_at = timezone.localtime(end_at)

    if end_at <= start_at:
        return 0

    working_hours = get_working_hours(organization)

    if not working_hours:
        return 0

    holidays = get_holidays(
        organization,
        start_at.date(),
        end_at.date(),
    )

    total_seconds = 0
    current_date = start_at.date()

    while current_date <= end_at.date():

        weekday = get_weekday_index(current_date)

        daily_schedule = working_hours.get(weekday)

        if (
            daily_schedule
            and daily_schedule.is_working_day
            and current_date not in holidays
        ):

            day_start = timezone.make_aware(
                datetime.combine(
                    current_date,
                    daily_schedule.start_time,
                )
            )

            day_end = timezone.make_aware(
                datetime.combine(
                    current_date,
                    daily_schedule.end_time,
                )
            )

            interval_start = max(
                start_at,
                day_start,
            )

            interval_end = min(
                end_at,
                day_end,
            )

            if interval_end > interval_start:
                total_seconds += (
                    interval_end - interval_start
                ).total_seconds()

        current_date += timedelta(days=1)

    return int(total_seconds)

def format_working_duration(total_seconds):
    """
    تبدیل ثانیه به متن خوانا.
    """

    total_seconds = max(0, int(total_seconds))

    days, remaining = divmod(total_seconds, 28800)
    hours, remaining = divmod(remaining, 3600)
    minutes, _ = divmod(remaining, 60)

    parts = []

    if days:
        parts.append(f"{days} روز")

    if hours:
        parts.append(f"{hours} ساعت")

    if minutes:
        parts.append(f"{minutes} دقیقه")

    return " و ".join(parts) if parts else "کمتر از یک دقیقه"
