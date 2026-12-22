
from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path(
        "",
        views.dashboard_home,
        name="home"
    ),

    path(
        "organization/<int:organization_id>/projects/",
        views.organization_projects,
        name="organization_projects"
    ),

    path(
        "organization/<int:organization_id>/project/<int:project_id>/",
        views.project_workspace,
        name="project_workspace"
    ),

path(
    "organization/<int:organization_id>/sales-experts/",
    views.sales_experts_list,
    name="sales_experts",
),

path(
    "organization/<int:organization_id>/sales-experts/create/",
    views.sales_expert_create,
    name="sales_expert_create",
),
]
