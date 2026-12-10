
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET

from apps.marketing.models import Campaign
from apps.projects.models import Project
from apps.permissions.services.access_control import has_permission


@login_required
@require_GET
def project_campaigns(request):
    organization_id = request.GET.get("organization")
    project_id = request.GET.get("project")

    if not organization_id or not project_id:
        return JsonResponse(
            {"results": []},
            status=400,
        )

    try:
        project = Project.objects.get(
            id=project_id,
            organization_id=organization_id,
        )
    except Project.DoesNotExist:
        return JsonResponse(
            {"results": []},
            status=404,
        )

    if not (
        request.user.is_superuser
        or has_permission(
            request.user,
            project.organization,
            "marketing.view",
        )
    ):
        return JsonResponse(
            {"detail": "دسترسی غیرمجاز"},
            status=403,
        )

    campaigns = Campaign.objects.filter(
        organization=project.organization,
        project=project,
    ).order_by("-created_at")

    results = [
        {
            "id": campaign.id,
            "name": campaign.name,
            "channel": campaign.get_channel_display(),
            "status": campaign.get_status_display(),
        }
        for campaign in campaigns
    ]

    return JsonResponse({"results": results})
