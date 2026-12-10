
from django import forms

from apps.sales.models import Opportunity
from apps.projects.models import Project
from apps.contacts.models import Contact
from apps.organizations.models import OrganizationMembership
from apps.permissions.services.access_control import has_permission
from django.contrib.auth import get_user_model
from apps.sales.models import Proposal

User = get_user_model()

class OpportunityForm(forms.ModelForm):

    class Meta:
        model = Opportunity
        fields = [
            "project",
            "contact",
            "title",
            "description",
            "value",
            "stage",
            "probability",
            "expected_close_date",
            "assigned_to",
        ]

        widgets = {
            "description": forms.Textarea(attrs={
                "rows": 4,
            }),

            "expected_close_date": forms.DateInput(attrs={
                "type": "date",
            }),

            "value": forms.NumberInput(attrs={
                "min": "0",
                "step": "0.01",
            }),

            "probability": forms.NumberInput(attrs={
                "min": "0",
                "max": "100",
            }),
        }

    def __init__(self, *args, organization=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.organization = organization
        self.user = user

        for field in self.fields.values():
            field.widget.attrs.update({
                "class": (
                    "w-full rounded-xl border border-gray-300 "
                    "px-4 py-3 focus:border-blue-500 "
                    "focus:ring-2 focus:ring-blue-100 outline-none"
                )
            })

        self.fields["project"].queryset = Project.objects.filter(
            organization=organization,
            status="active",
        )

        self.fields["contact"].queryset = Contact.objects.filter(
            organization=organization,
        )
        active_member_ids = OrganizationMembership.objects.filter(
            organization=organization,
            status="active",
        ).values_list("user_id", flat=True)

        self.fields["assigned_to"].queryset = User.objects.filter(
            id__in=active_member_ids,
            is_active=True,
        )

        self.fields["assigned_to"].label = "کارشناس فروش"
        self.fields["assigned_to"].required = False

        can_assign = False

        if user and user.is_authenticated:
            can_assign = (
                user.is_superuser
                or has_permission(
                    user,
                    organization,
                    "leads.assign",
                )
            )

        if not can_assign:
            self.fields["assigned_to"].disabled = True

            if self.instance.pk:
                self.initial["assigned_to"] = self.instance.assigned_to_id
            else:
                self.initial["assigned_to"] = user.pk if user else None

    def clean(self):
        cleaned_data = super().clean()

        project = cleaned_data.get("project")
        contact = cleaned_data.get("contact")

        if project and project.organization_id != self.organization.id:
            self.add_error("project", "پروژه انتخاب‌شده متعلق به این سازمان نیست.")

        if contact and contact.organization_id != self.organization.id:
            self.add_error("contact", "مخاطب انتخاب‌شده متعلق به این سازمان نیست.")

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)

        if not instance.pk:
            instance.organization = self.organization
            instance.created_by = self.user

        if commit:
            instance.full_clean()
            instance.save()

        return instance



from apps.sales.models import Proposal


class ProposalForm(forms.ModelForm):

    class Meta:
        model = Proposal

        fields = [
            "title",
            "description",
            "amount",
            "valid_until",
            "status",
        ]

        widgets = {
            "title": forms.TextInput(attrs={
                "class": "w-full rounded-lg border border-gray-300 px-3 py-2",
                "placeholder": "عنوان پیشنهاد فروش",
            }),

            "description": forms.Textarea(attrs={
                "class": "w-full rounded-lg border border-gray-300 px-3 py-2",
                "rows": 4,
                "placeholder": "توضیحات پیشنهاد",
            }),

            "amount": forms.NumberInput(attrs={
                "class": "w-full rounded-lg border border-gray-300 px-3 py-2",
                "min": "0",
                "step": "0.01",
            }),

            "valid_until": forms.DateInput(attrs={
                "class": "w-full rounded-lg border border-gray-300 px-3 py-2",
                "type": "date",
            }),

            "status": forms.Select(attrs={
                "class": "w-full rounded-lg border border-gray-300 px-3 py-2",
            }),
        }

    def __init__(self, *args, organization=None, user=None, opportunity=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.organization = organization
        self.user = user
        self.opportunity = opportunity

    def clean_amount(self):
        amount = self.cleaned_data.get("amount")

        if amount is not None and amount < 0:
            raise forms.ValidationError(
                "مبلغ پیشنهاد نمی‌تواند منفی باشد."
            )

        return amount

    def save(self, commit=True):
        instance = super().save(commit=False)

        if not instance.pk:
            instance.organization = self.organization
            instance.opportunity = self.opportunity
            instance.created_by = self.user

        if commit:
            instance.full_clean()
            instance.save()

        return instance
