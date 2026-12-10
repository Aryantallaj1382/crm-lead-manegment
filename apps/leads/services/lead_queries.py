
from apps.leads.models import Lead
from apps.permissions.services.access_control import has_permission


def get_visible_leads(user, organization):
    """
    لیدهایی را برمی‌گرداند که کاربر اجازه مشاهده آن‌ها را دارد.

    مدیر فروش:
        تمام لیدهای سازمان

    کارشناس فروش:
        فقط لیدهای اختصاص‌یافته به خودش

    مدیر مارکتینگ:
        دسترسی به این فهرست ندارد؛ گزارش‌های تجمیعی
        مارکتینگ از مسیر جداگانه ارائه می‌شوند.

    مدیر فنی:
        تمام لیدهای سازمان
    """

    queryset = Lead.objects.filter(
        organization=organization
    ).select_related(
        "organization",
        "project",
        "contact",
        "assigned_to",
        "created_by",
    )

    if not user.is_authenticated:
        return queryset.none()

    if user.is_superuser:
        return queryset

    if has_permission(user, organization, "leads.view_all"):
        return queryset

    if has_permission(user, organization, "leads.view_assigned"):
        return queryset.filter(assigned_to=user)

    return queryset.none()


def get_lead_for_user(user, organization, lead_id):
    """
    دریافت یک لید با رعایت دسترسی کاربر.
    اگر لید متعلق به سازمان یا محدوده دسترسی کاربر نباشد،
    در خروجی پیدا نمی‌شود.
    """
    return get_visible_leads(
        user=user,
        organization=organization,
    ).filter(id=lead_id).first()
