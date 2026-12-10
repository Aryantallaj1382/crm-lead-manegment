
from apps.activities.models import Activity
from apps.permissions.services.access_control import has_permission


def get_visible_activities(user, organization, lead):
    """
    مدیر فروش: تمام فعالیت‌های لید را مشاهده می‌کند.
    کارشناس فروش: فقط فعالیت‌هایی که خودش ثبت کرده است.
    سایر کاربران: دسترسی ندارند.
    """

    queryset = Activity.objects.filter(
        organization=organization,
        lead=lead,
    ).select_related(
        "created_by",
        "lead",
        "project",
    ).order_by("-happened_at")

    if not user.is_authenticated:
        return queryset.none()

    if user.is_superuser:
        return queryset

    if has_permission(
        user,
        organization,
        "sales.activities.view_all",
    ):
        return queryset

    if has_permission(
        user,
        organization,
        "sales.activities.view_own",
    ):
        return queryset.filter(created_by=user)

    return queryset.none()
