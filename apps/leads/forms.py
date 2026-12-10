
from django import forms
from django.contrib.auth import get_user_model

from apps.leads.models import Lead
from apps.contacts.models import Contact
from apps.projects.models import Project
from apps.marketing.models import Campaign
from apps.permissions.services.access_control import has_permission

User = get_user_model()


class LeadForm(forms.ModelForm):

    class Meta:
        model = Lead

        fields = [
            "project",
            "contact",
            "campaign_ref",
            "lead_type",
            "subject",
            "description",
            "priority",
            "assigned_to",
        ]

        widgets = {
            "project": forms.Select(attrs={"class": "form-select"}),
            "contact": forms.Select(attrs={"class": "form-select"}),
            "campaign_ref": forms.Select(attrs={"class": "form-select"}),
            "lead_type": forms.Select(attrs={"class": "form-select"}),
            "subject": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
            }),
            "priority": forms.Select(attrs={"class": "form-select"}),
            "assigned_to": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, organization=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.organization = organization
        self.user = user

        self.can_assign = (
            user is not None
            and organization is not None
            and (
                user.is_superuser
                or has_permission(user, organization, "leads.assign")
            )
        )

        if organization:
            self.fields["project"].queryset = Project.objects.filter(
                organization=organization,
                status=Project.Status.ACTIVE,
            ).order_by("name")

            self.fields["contact"].queryset = Contact.objects.filter(
                organization=organization
            ).order_by("first_name", "last_name")

            self.fields["assigned_to"].queryset = User.objects.filter(
                organization_memberships__organization=organization,
                organization_memberships__status="active",
                is_active=True,
            ).distinct().order_by("first_name", "last_name")

            # تعیین پروژه انتخاب‌شده
            if self.is_bound:
                project_id = self.data.get("project")
            else:
                project_id = self.instance.project_id

            # فقط کمپین‌های همان سازمان و پروژه
            self.fields["campaign_ref"].queryset = Campaign.objects.filter(
                organization=organization,
                project_id=project_id,
            ).order_by("-created_at") if project_id else Campaign.objects.none()

        else:
            self.fields["project"].queryset = Project.objects.none()
            self.fields["contact"].queryset = Contact.objects.none()
            self.fields["assigned_to"].queryset = User.objects.none()
            self.fields["campaign_ref"].queryset = Campaign.objects.none()

        self.fields["campaign_ref"].required = False

        if not self.can_assign:
            self.fields.pop("assigned_to", None)

    def clean(self):
        cleaned_data = super().clean()

        project = cleaned_data.get("project")
        contact = cleaned_data.get("contact")
        campaign = cleaned_data.get("campaign_ref")

        if project and self.organization:
            if project.organization_id != self.organization.id:
                self.add_error(
                    "project",
                    "پروژه انتخاب‌شده متعلق به این سازمان نیست."
                )

        if contact and self.organization:
            if contact.organization_id != self.organization.id:
                self.add_error(
                    "contact",
                    "مخاطب انتخاب‌شده متعلق به این سازمان نیست."
                )

        if campaign and project:
            if campaign.project_id != project.id:
                self.add_error(
                    "campaign_ref",
                    "کمپین انتخاب‌شده متعلق به پروژه انتخاب‌شده نیست."
                )

        return cleaned_data

    def save(self, commit=True):
        lead = super().save(commit=False)

        if self.organization:
            lead.organization = self.organization

        if self.user and not lead.pk:
            lead.created_by = self.user

            if not self.can_assign:
                lead.assigned_to = self.user

        lead.full_clean()

        if commit:
            lead.save()
            self.save_m2m()

        return lead
