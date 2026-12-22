
from django import forms
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from apps.organizations.models import OrganizationMembership
from apps.leads.models import Lead, LeadReferral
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
            "industry",
            "description",
            "priority",
            "assigned_to",
            "waiting_for_customer",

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
            "industry": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "مثلاً فناوری اطلاعات، پزشکی، ساختمان و ..."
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

        is_new = lead.pk is None

        previous_assigned_to_id = (
            lead.assigned_to_id if not is_new else None
        )

        if self.organization:
            lead.organization = self.organization

        if self.user and is_new:
            lead.created_by = self.user

            if not self.can_assign:
                lead.assigned_to = self.user

        lead.full_clean()

        if commit:
            with transaction.atomic():
                lead.save()

                assignment_changed = (
                    previous_assigned_to_id != lead.assigned_to_id
                )

                should_record_referral = (
                    self.user is not None
                    and assignment_changed
                    and (
                        previous_assigned_to_id is not None
                        or lead.assigned_to_id is not None
                    )
                )

                if should_record_referral:
                    referral = LeadReferral.objects.create(
                        lead=lead,
                        from_user_id=previous_assigned_to_id,
                        to_user_id=lead.assigned_to_id,
                        referred_by=self.user,
                    )

                    lead.referred_at = referral.referred_at

                    lead.save(
                        update_fields=[
                            "referred_at",
                            "updated_at",
                        ]
                    )

                self.save_m2m()

        return lead




class LeadReferralForm(forms.Form):

    to_user = forms.ModelChoiceField(
        queryset=User.objects.none(),
        label="کارشناس جدید",
        empty_label="انتخاب کارشناس",
        widget=forms.Select(
            attrs={
                "class": "w-full border border-gray-300 rounded-xl px-4 py-3"
            }
        ),
    )

    note = forms.CharField(
        required=False,
        label="توضیحات ارجاع",
        widget=forms.Textarea(
            attrs={
                "class": "w-full border border-gray-300 rounded-xl px-4 py-3",
                "rows": 3,
                "placeholder": "دلیل ارجاع یا توضیحات لازم را وارد کنید...",
            }
        ),
    )

    def __init__(self, *args, organization, lead, **kwargs):
        super().__init__(*args, **kwargs)

        active_memberships = OrganizationMembership.objects.filter(
            organization=organization,
            status=OrganizationMembership.Status.ACTIVE,
            role__in=[
                OrganizationMembership.Role.SALES_EXPERT,
                OrganizationMembership.Role.SALES_MANAGER,
            ],
        ).select_related("user")

        if lead.assigned_to_id:
            active_memberships = active_memberships.exclude(
                user_id=lead.assigned_to_id
            )

        self.fields["to_user"].queryset = User.objects.filter(
            pk__in=active_memberships.values("user_id")
        ).order_by("first_name", "last_name", "username")

        self.fields["to_user"].label_from_instance = (
            lambda user: (
                user.get_full_name() or user.username
            )
        )
