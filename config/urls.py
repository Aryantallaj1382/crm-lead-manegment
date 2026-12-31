from apps.audit.views import lead_log
from django.contrib import admin
from django.urls import path, include


urlpatterns = [
    path("log/<int:organization_id>/", lead_log, name="lead_log"),
    path("admin/", admin.site.urls),

    path(
        "accounts/",
        include("apps.accounts.urls"),
    ),

    path(
        "contacts/",
        include("apps.contacts.urls", namespace="contacts"),
    ),

    path(
        "",
        include("apps.dashboard.urls"),
    ),

    path(
        "leads/",
        include("apps.leads.urls", namespace="leads"),
    ),

    path(
        "activities/",
        include("apps.activities.urls", namespace="activities"),
    ),

    path(
        "sales/",
        include("apps.sales.urls", namespace="sales"),
    ),

    path(
        "marketing/",
        include("apps.marketing.urls", namespace="marketing"),
    ),

    path(
        "api/webhooks/",
        include("apps.webhooks.urls"),
    ),

    path(
        "notifications/",
        include(
            "apps.notifications.urls",
            namespace="notifications",
        ),
    ),
]