from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Max, Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from apps.organizations.models import Organization, OrganizationMembership
from apps.permissions.services.access_control import get_accessible_projects, get_organization_membership
from .models import LeadEvent


def can_view_log(user, organization):
    if user.is_superuser:
        return True
    member = get_organization_membership(user, organization)
    return bool(member and member.role == OrganizationMembership.Role.SALES_MANAGER)


@login_required
def lead_log(request, organization_id):
    organization = get_object_or_404(Organization, pk=organization_id, is_active=True)
    if not can_view_log(request.user, organization):
        raise PermissionDenied
    events = LeadEvent.objects.filter(organization_id=organization.pk)
    projects = get_accessible_projects(request.user, organization)
    if not request.user.is_superuser:
        events = events.filter(project_id__in=projects.values("pk"))
    actors = events.exclude(actor_id=None).order_by().values("actor_id").annotate(
        label=Max("actor_name")
    ).order_by("label")
    for key in ("project", "actor", "lead"):
        value = request.GET.get(key)
        if value:
            if not value.isdecimal() or len(value) > 18:
                raise PermissionDenied
            events = events.filter(**{key + "_id": int(value)})
    if request.GET.get("kind"):
        events = events.filter(kind=request.GET["kind"])
    query = request.GET.get("q", "").strip()
    if query:
        match = Q(subject__icontains=query) | Q(actor_name__icontains=query)
        if query.isdecimal() and len(query) <= 18:
            match |= Q(lead_id=int(query))
        events = events.filter(match)
    period = request.GET.get("days")
    if period in ("1", "7", "30"):
        events = events.filter(occurred_at__date__gte=timezone.localdate() - timedelta(days=int(period)-1))
    page = Paginator(events, 30).get_page(request.GET.get("page"))
    names = {p.pk: p.name for p in projects}
    for event in page:
        event.project_name = names.get(event.project_id, "پروژه حذف‌شده")
    return render(request, "audit/log.html", {
        "organization": organization, "page": page, "projects": projects,
        "actors": actors, "kinds": LeadEvent.Kind.choices, "filters": request.GET,
        "periods": [("1", "امروز"), ("7", "۷ روز اخیر"), ("30", "۳۰ روز اخیر")],
    })
