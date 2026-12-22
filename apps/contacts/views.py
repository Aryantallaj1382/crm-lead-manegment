
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.db.models import Q, Prefetch
from apps.leads.models import Lead
from apps.permissions.services.access_control import (
    get_accessible_organizations,
    has_permission,
)

from .models import Contact
from .forms import ContactForm


def get_contact_organization(request, organization_id):
    return get_object_or_404(
        get_accessible_organizations(request.user),
        id=organization_id,
    )


def user_can_view_contacts(user, organization):
    return (
        user.is_superuser
        or has_permission(user, organization, "contacts.view")
    )


def user_can_create_contacts(user, organization):
    return (
        user.is_superuser
        or has_permission(user, organization, "contacts.create")
    )


def user_can_update_contacts(user, organization):
    return (
        user.is_superuser
        or has_permission(user, organization, "contacts.update")
    )


def user_can_delete_contacts(user, organization):
    return (
        user.is_superuser
        or has_permission(user, organization, "contacts.delete")
    )




@login_required
def contact_list(request, organization_id):

    organization = get_contact_organization(
        request,
        organization_id,
    )

    if not user_can_view_contacts(request.user, organization):
        messages.error(request, "شما اجازه مشاهده مخاطبین را ندارید.")
        return redirect("dashboard:home")

    contacts = Contact.objects.filter(
        organization=organization
    ).select_related(
        "created_by",
    ).prefetch_related(
        Prefetch(
            "leads",
            queryset=Lead.objects.filter(
                organization=organization,
            ).exclude(
                industry__isnull=True,
            ).exclude(
                industry="",
            ).order_by(
                "created_at", "id"
            ),
            to_attr="industry_leads",
        ),
        Prefetch(
            "leads",
            queryset=Lead.objects.filter(
                organization=organization,
                project__isnull=False,
            ).select_related(
                "project",
            ).order_by(
                "created_at", "id"
            ),
            to_attr="project_leads",
        ),
    )

    search = request.GET.get("q", "").strip()

    if search:
        contacts = contacts.filter(
            Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(phone__icontains=search)
            | Q(email__icontains=search)
            | Q(company_name__icontains=search)
            | Q(job_title__icontains=search)
        )

    paginator = Paginator(contacts, 15)

    page_obj = paginator.get_page(request.GET.get("page"))
    project_id = request.GET.get("project")
    context = {
        "organization": organization,
        "project_id": project_id,
        "contacts": page_obj,
        "page_obj": page_obj,
        "search": search,
        "can_create": user_can_create_contacts(request.user, organization),
        "can_update": user_can_update_contacts(request.user, organization),
        "can_delete": user_can_delete_contacts(request.user, organization),
    }

    return render(
        request,
        "contacts/list.html",
        context,
    )


@login_required
def contact_create(request, organization_id):

    organization = get_contact_organization(
        request,
        organization_id,
    )

    if not user_can_create_contacts(request.user, organization):
        messages.error(request, "شما اجازه ایجاد مخاطب را ندارید.")
        return redirect("contacts:contact_list", organization_id=organization.id)

    if request.method == "POST":
        form = ContactForm(
            request.POST,
            organization=organization,
        )

        if form.is_valid():
            contact = form.save(commit=False)
            contact.organization = organization
            contact.created_by = request.user
            contact.save()

            messages.success(request, "مخاطب با موفقیت ثبت شد.")

            return redirect(
                "contacts:contact_detail",
                organization_id=organization.id,
                contact_id=contact.id,
            )

    else:
        form = ContactForm(organization=organization)

    return render(
        request,
        "contacts/form.html",
        {
            "organization": organization,
            "form": form,
            "is_update": False,
        },
    )


@login_required
def contact_detail(request, organization_id, contact_id):

    organization = get_contact_organization(
        request,
        organization_id,
    )

    if not user_can_view_contacts(request.user, organization):
        messages.error(request, "شما اجازه مشاهده مخاطبین را ندارید.")
        return redirect("dashboard:home")

    contact = get_object_or_404(
        Contact.objects.select_related("created_by"),
        id=contact_id,
        organization=organization,
    )

    can_view_opportunities = (
        request.user.is_superuser
        or has_permission(
            request.user,
            organization,
            "sales.opportunities.manage",
        )
    )

    can_view_leads = (
        request.user.is_superuser
        or has_permission(request.user, organization, "leads.view_all")
        or has_permission(request.user, organization, "leads.view_assigned")
    )

    opportunities = []

    if can_view_opportunities:
        opportunities = contact.opportunities.filter(
            organization=organization
        ).select_related(
            "project",
            "assigned_to",
        ).order_by("-created_at")

    leads = []

    if can_view_leads:
        leads = contact.leads.filter(
            organization=organization
        ).select_related(
            "project",
            "assigned_to",
        ).order_by("-created_at")

    industry_lead = None
    project_lead = None

    if can_view_leads:
        industry_lead = contact.leads.filter(
            organization=organization,
        ).exclude(
            industry__isnull=True,
        ).exclude(
            industry="",
        ).order_by(
            "created_at", "id"
        ).first()

        project_lead = contact.leads.filter(
            organization=organization,
            project__isnull=False,
        ).select_related(
            "project"
        ).order_by(
            "created_at", "id"
        ).first()

    return render(
        request,
        "contacts/detail.html",
        {
            "organization": organization,
            "contact": contact,
            "industry_lead": industry_lead,
            "project_lead": project_lead,
            "can_update": user_can_update_contacts(
                request.user, organization
            ),
            "can_delete": user_can_delete_contacts(
                request.user, organization
            ),
            "can_view_opportunities": can_view_opportunities,
            "opportunities": opportunities,
            "can_view_leads": can_view_leads,
            "leads": leads,
        },
    )
@login_required
def contact_update(request, organization_id, contact_id):

    organization = get_contact_organization(
        request,
        organization_id,
    )

    if not user_can_update_contacts(request.user, organization):
        messages.error(request, "شما اجازه ویرایش مخاطب را ندارید.")
        return redirect("contacts:contact_list", organization_id=organization.id)

    contact = get_object_or_404(
        Contact,
        id=contact_id,
        organization=organization,
    )

    if request.method == "POST":
        form = ContactForm(
            request.POST,
            instance=contact,
            organization=organization,
        )

        if form.is_valid():
            form.save()

            messages.success(request, "اطلاعات مخاطب بروزرسانی شد.")

            return redirect(
                "contacts:contact_detail",
                organization_id=organization.id,
                contact_id=contact.id,
            )

    else:
        form = ContactForm(
            instance=contact,
            organization=organization,
        )

    return render(
        request,
        "contacts/form.html",
        {
            "organization": organization,
            "contact": contact,
            "form": form,
            "is_update": True,
        },
    )


@login_required
@require_POST
def contact_delete(request, organization_id, contact_id):

    organization = get_contact_organization(
        request,
        organization_id,
    )

    if not user_can_delete_contacts(request.user, organization):
        messages.error(request, "شما اجازه حذف مخاطب را ندارید.")
        return redirect("contacts:contact_list", organization_id=organization.id)

    contact = get_object_or_404(
        Contact,
        id=contact_id,
        organization=organization,
    )

    try:
        contact.delete()
        messages.success(request, "مخاطب با موفقیت حذف شد.")

    except Exception:
        messages.error(
            request,
            "امکان حذف این مخاطب وجود ندارد؛ احتمالاً در بخش‌های دیگر استفاده شده است."
        )

    return redirect(
        "contacts:contact_list",
        organization_id=organization.id,
    )
