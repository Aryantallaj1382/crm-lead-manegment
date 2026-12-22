import logging

from django.db import transaction

from apps.projects.models import Project, ProjectMembership
from apps.organizations.models import OrganizationMembership

logger = logging.getLogger(__name__)


@transaction.atomic
def assign_expert_to_all_projects(organization_membership):
    """
    عضویت کارشناس فروش را در «تمام» پروژه‌های سازمانش برقرار می‌کند.

    - رکورد گمشده می‌سازد؛ عضویت غیرفعال قبلی را دوباره فعال می‌کند.
    - idempotent است و اجرای مکرر رکورد تکراری نمی‌سازد.
    - برخلاف ignore_conflicts، اگر اسکیمای جدول با مدل هم‌خوان نباشد،
      خطا را بی‌صدا قورت نمی‌دهد و همان‌جا مشکل را نمایان می‌کند.
    """

    if organization_membership.role != OrganizationMembership.Role.SALES_EXPERT:
        return 0

    if organization_membership.status != OrganizationMembership.Status.ACTIVE:
        return 0

    projects = Project.objects.filter(
        organization_id=organization_membership.organization_id
    )

    memberships = [
        ProjectMembership(
            project=project,
            organization_membership=organization_membership,
            status=ProjectMembership.Status.ACTIVE,
        )
        for project in projects
    ]

    if not memberships:
        logger.warning(
            "assign_expert_to_all_projects: سازمان id=%s هیچ پروژه‌ای ندارد؛ "
            "عضویتی ساخته نشد.",
            organization_membership.organization_id,
        )
        return 0

    # upsert: اگر رکورد از قبل باشد status دوباره active می‌شود؛ اگر نباشد ساخته می‌شود
    ProjectMembership.objects.bulk_create(
        memberships,
        update_conflicts=True,
        unique_fields=["project", "organization_membership"],
        update_fields=["status"],
    )

    logger.info(
        "assign_expert_to_all_projects: عضویت کارشناس membership_id=%s در %s پروژه تضمین شد.",
        organization_membership.pk,
        len(memberships),
    )

    return len(memberships)


@transaction.atomic
def assign_org_experts_to_project(project):
    """
    عضویت «همه» کارشناسان فروش فعالِ سازمانِ پروژه را در آن پروژه برقرار می‌کند.
    (وقتی پروژه بعد از کارشناس‌ها ساخته می‌شود)
    """

    active_expert_memberships = OrganizationMembership.objects.filter(
        organization_id=project.organization_id,
        role=OrganizationMembership.Role.SALES_EXPERT,
        status=OrganizationMembership.Role.SALES_EXPERT and OrganizationMembership.Status.ACTIVE,
    )

    memberships = [
        ProjectMembership(
            project=project,
            organization_membership=organization_membership,
            status=ProjectMembership.Status.ACTIVE,
        )
        for organization_membership in active_expert_memberships
    ]


    if not memberships:
        return 0

    ProjectMembership.objects.bulk_create(
        memberships,
        update_conflicts=True,
        unique_fields=["project", "organization_membership"],
        update_fields=["status"],
    )

    return len(memberships)