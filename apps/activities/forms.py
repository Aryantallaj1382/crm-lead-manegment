
from django import forms

from apps.activities.models import Activity
from apps.organizations.models import OrganizationMembership
from apps.permissions.services.access_control import has_permission


class ActivityForm(forms.ModelForm):

    class Meta:
        model = Activity

        fields = [
            "activity_type",
            "channel",
            "result",
            "description",
            "happened_at",
            "next_action",
            "follow_up_at",
            "assigned_to",
            "attachment",
        ]

        widgets = {
            "activity_type": forms.Select(
                attrs={"class": "form-select"}
            ),
            "channel": forms.Select(
                attrs={"class": "form-select"}
            ),
            "result": forms.Select(
                attrs={"class": "form-select"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "شرح کامل فعالیت را وارد کنید...",
                }
            ),
            "happened_at": forms.DateTimeInput(
                attrs={
                    "class": "form-control",
                    "type": "datetime-local",
                },
                format="%Y-%m-%dT%H:%M",
            ),
            "next_action": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "مثلاً تماس مجدد با مشتری",
                }
            ),
            "follow_up_at": forms.DateTimeInput(
                attrs={
                    "class": "form-control",
                    "type": "datetime-local",
                },
                format="%Y-%m-%dT%H:%M",
            ),
            "assigned_to": forms.Select(
                attrs={"class": "form-select"}
            ),
            "attachment": forms.ClearableFileInput(
                attrs={"class": "form-control"}
            ),
        }

    def __init__(
        self,
        *args,
        organization=None,
        user=None,
        **kwargs
    ):
        super().__init__(*args, **kwargs)

        self.organization = organization
        self.user = user

        self.fields["happened_at"].input_formats = [
            "%Y-%m-%dT%H:%M"
        ]

        self.fields["follow_up_at"].input_formats = [
            "%Y-%m-%dT%H:%M"
        ]

        self.fields["follow_up_at"].required = False
        self.fields["next_action"].required = False
        self.fields["attachment"].required = False
        self.fields["assigned_to"].required = False

        self.fields["assigned_to"].label = "کارشناس مسئول پیگیری"

        # فقط اعضای فعال سازمان مجاز به انتخاب هستند
        if organization:
            active_members = OrganizationMembership.objects.filter(
                organization=organization,
                status="active",
            ).values_list("user_id", flat=True)

            self.fields["assigned_to"].queryset = (
                self.fields["assigned_to"].queryset.filter(
                    pk__in=active_members
                )
            )
        else:
            self.fields["assigned_to"].queryset = (
                self.fields["assigned_to"].queryset.none()
            )

        # بررسی مجوز واگذاری فعالیت
        can_assign = False

        if user and user.is_authenticated:
            can_assign = (
                user.is_superuser
                or (
                    organization
                    and has_permission(
                        user,
                        organization,
                        "sales.activities.assign",
                    )
                )
            )

        self.can_assign = can_assign

        if not can_assign:
            # کاربر عادی اجازه تغییر مسئول فعالیت را ندارد
            self.fields["assigned_to"].disabled = True

            if self.instance and self.instance.pk:
                # هنگام ویرایش، مسئول قبلی حفظ می‌شود
                self.initial["assigned_to"] = self.instance.assigned_to_id
            else:
                # هنگام ثبت فعالیت جدید، خود کاربر مسئول می‌شود
                self.initial["assigned_to"] = (
                    user.pk if user and user.is_authenticated else None
                )

    def clean(self):
        cleaned_data = super().clean()

        happened_at = cleaned_data.get("happened_at")
        follow_up_at = cleaned_data.get("follow_up_at")

        if happened_at and follow_up_at:
            if follow_up_at < happened_at:
                self.add_error(
                    "follow_up_at",
                    "زمان پیگیری باید بعد از زمان فعالیت باشد."
                )

        return cleaned_data
