
import jdatetime

from datetime import datetime, date

from django import template
from django.utils import timezone


register = template.Library()


@register.filter
def jalali_date(value, date_format="%Y/%m/%d"):

    if not value:
        return "-"

    try:

        if isinstance(value, datetime):

            if timezone.is_aware(value):
                value = timezone.localtime(value)

            result = jdatetime.datetime.fromgregorian(
                datetime=value
            )

        elif isinstance(value, date):

            result = jdatetime.date.fromgregorian(
                date=value
            )

        else:
            return value

        return result.strftime(date_format)

    except (ValueError, TypeError, OverflowError):
        return value


@register.filter
def jalali_datetime(value, date_format="%Y/%m/%d %H:%M"):

    if not value:
        return "-"

    if not isinstance(value, datetime):
        return value

    try:

        if timezone.is_aware(value):
            value = timezone.localtime(value)

        result = jdatetime.datetime.fromgregorian(
            datetime=value
        )

        return result.strftime(date_format)

    except (ValueError, TypeError, OverflowError):
        return value
