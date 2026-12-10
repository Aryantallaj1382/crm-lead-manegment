
from django.core.exceptions import PermissionDenied

from apps.organizations.models import OrganizationMembership
from apps.projects.models import Project, ProjectMembership


def get_organization_membership(user, organization):
    """
    دریافت عضویت فعال کاربر در یک سازمان.
    """

    if not user.is_authenticated:
        return None

    return OrganizationMembership.objects.filter(
        user=user,
        organization=organization,
        status=OrganizationMembership.Status.ACTIVE,
        organization__is_active=True,
    ).first()


def has_permission(user, organization, permission_code):
    """
    بررسی مجوز کاربر در محدوده یک سازمان.
    """

    if not user.is_authenticated:
        return False

    if user.is_superuser:
        return True

    membership = get_organization_membership(user, organization)

    if not membership:
        return False

    from apps.permissions.models import RolePermission

    return RolePermission.objects.filter(
        role=membership.role,
        permission__code=permission_code,
        permission__is_active=True,
    ).exists()


def require_permission(user, organization, permission_code):
    """
    در صورت نداشتن مجوز، دسترسی را رد می‌کند.
    """

    if not has_permission(user, organization, permission_code):
        raise PermissionDenied(
            "شما مجوز انجام این عملیات را ندارید."
        )



def get_accessible_organizations(user):
    """
    سازمان‌هایی که کاربر اجازه دسترسی به آن‌ها را دارد.
    """

    from apps.organizations.models import Organization

    if not user.is_authenticated:
        return Organization.objects.none()

    if user.is_superuser:
        return Organization.objects.filter(is_active=True)

    return Organization.objects.filter(
        memberships__user=user,
        memberships__status=OrganizationMembership.Status.ACTIVE,
        is_active=True,
    ).distinct()

def get_accessible_projects(user, organization=None):
    """
    پروژه‌هایی که کاربر عضو فعال آن‌هاست.
    """

    if not user.is_authenticated:
        return Project.objects.none()

    if user.is_superuser:
        queryset = Project.objects.all()

        if organization is not None:
            queryset = queryset.filter(
                organization=organization
            )

        return queryset

    queryset = Project.objects.filter(
        memberships__organization_membership__user=user,
        memberships__organization_membership__status=(
            OrganizationMembership.Status.ACTIVE
        ),
        memberships__status=ProjectMembership.Status.ACTIVE,
        organization__is_active=True,
        status=Project.Status.ACTIVE,
    )

    if organization is not None:
        queryset = queryset.filter(
            organization=organization
        )

    return queryset.distinct()


def can_access_project(user, project):
    """
    بررسی دسترسی کاربر به یک پروژه مشخص.
    """

    if not user.is_authenticated:
        return False

    if user.is_superuser:
        return True

    return ProjectMembership.objects.filter(
        project=project,
        organization_membership__user=user,
        organization_membership__status=(
            OrganizationMembership.Status.ACTIVE
        ),
        organization_membership__organization=project.organization,
        status=ProjectMembership.Status.ACTIVE,
        project__organization__is_active=True,
        project__status=Project.Status.ACTIVE,
    ).exists()


def require_project_access(user, project):
    """
    جلوگیری از دسترسی به پروژه غیرمجاز.
    """

    if not can_access_project(user, project):
        raise PermissionDenied(
            "شما به این پروژه دسترسی ندارید."
        )
