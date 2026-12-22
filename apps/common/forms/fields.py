
import jdatetime

from datetime import datetime

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone


JALALI_DATETIME_FORMAT = "%Y/%m/%d %H:%M"


def normalize_digits(value):
    """
    تبدیل اعداد فارسی و عربی به انگلیسی.
    """

    return str(value).translate(
        str.maketrans(
            "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
            "01234567890123456789",
        )
    )



class JalaliDateTimeInput(forms.TextInput):

    def __init__(self, attrs=None, format=None):

        default_attrs = {
            "class": "form-control jalali-datetime",
            "type": "text",
            "placeholder": "۱۴۰۵/۱۰/۰۱ ۱۲:۳۰",
            "autocomplete": "off",
            "dir": "ltr",
            "data-jdp": "",
        }

        if attrs:
            default_attrs.update(attrs)

        super().__init__(default_attrs)

        self.format = format or JALALI_DATETIME_FORMAT

    def format_value(self, value):

        if not value:
            return ""

        if isinstance(value, datetime):

            if timezone.is_aware(value):
                value = timezone.localtime(value)

            jalali_value = jdatetime.datetime.fromgregorian(
                datetime=value
            )

            return jalali_value.strftime(self.format)

        return value


class JalaliDateTimeField(forms.DateTimeField):
    """
    دریافت تاریخ شمسی و تحویل datetime میلادی به Django.
    """

    default_error_messages = {
        "invalid": (
            "تاریخ معتبر نیست. فرمت صحیح: "
            "۱۴۰۵/۱۰/۰۱ ۱۲:۳۰"
        ),
    }

    def __init__(self, *args, **kwargs):

        kwargs.setdefault(
            "widget",
            JalaliDateTimeInput(),
        )

        super().__init__(*args, **kwargs)

    def to_python(self, value):

        if value in self.empty_values:
            return None

        if isinstance(value, datetime):
            return value

        value = normalize_digits(value).strip()

        try:

            jalali_datetime = jdatetime.datetime.strptime(
                value,
                JALALI_DATETIME_FORMAT,
            )

            gregorian_datetime = jalali_datetime.togregorian()

            if settings.USE_TZ:
                gregorian_datetime = timezone.make_aware(
                    gregorian_datetime,
                    timezone.get_current_timezone(),
                )

            return gregorian_datetime

        except (ValueError, TypeError, OverflowError):

            raise ValidationError(
                self.error_messages["invalid"],
                code="invalid",
            )
