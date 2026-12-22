
from django.urls import path
from . import views

app_name = "leads"

urlpatterns = [
    # مسیر لیست لیدهای یک پروژه
    path(
        "organization/<int:organization_id>/project/<int:project_id>/",
        views.lead_list,
        name="project_list",
    ),

    # مسیر قدیمی؛ در صورت ورود بدون پروژه، کاربر به داشبورد برمی‌گردد
    path(
        "organization/<int:organization_id>/",
        views.lead_list,
        name="list",
    ),

    path(
        "organization/<int:organization_id>/create/",
        views.lead_create,
        name="create",
    ),
    path(
        "organization/<int:organization_id>/<int:lead_id>/",
        views.lead_detail,
        name="detail",
    ),
    path(
        "organization/<int:organization_id>/<int:lead_id>/edit/",
        views.lead_update,
        name="update",
    ),
    path(
        "organization/<int:organization_id>/<int:lead_id>/refer/",
        views.lead_refer,
        name="refer",
    ),
    path(
        "organization/<int:organization_id>/<int:lead_id>/toggle-opportunity/",
        views.lead_toggle_opportunity,
        name="toggle_opportunity",
    ),
    path(
        "organization/<int:organization_id>/<int:lead_id>/toggle-sales-stage/",
        views.lead_toggle_sales_stage,
        name="toggle_sales_stage",
    ),

path(
    "organization/<int:organization_id>/lead/<int:lead_id>/industry/",
    views.lead_update_industry,
    name="update_industry",
),
]
