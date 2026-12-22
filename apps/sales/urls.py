
from django.urls import path

from apps.sales import views

app_name = "sales"

urlpatterns = [
    path(
        "organization/<int:organization_id>/opportunities/",
        views.opportunity_list,
        name="opportunity_list",
    ),

    path(
        "organization/<int:organization_id>/opportunities/create/",
        views.opportunity_create,
        name="opportunity_create",
    ),

    path(
        "organization/<int:organization_id>/opportunities/<int:opportunity_id>/",
        views.opportunity_detail,
        name="opportunity_detail",
    ),

    path(
        "organization/<int:organization_id>/opportunities/<int:opportunity_id>/edit/",
        views.opportunity_update,
        name="opportunity_update",
    ),
path(
    "organization/<int:organization_id>/opportunities/pipeline/",
    views.opportunity_pipeline,
    name="opportunity_pipeline",
),

path(
    "organization/<int:organization_id>/opportunities/<int:opportunity_id>/change-stage/",
    views.opportunity_change_stage,
    name="opportunity_change_stage",
),
path(
    "organization/<int:organization_id>/opportunities/<int:opportunity_id>/proposals/",
    views.proposal_list,
    name="proposal_list",
),

path(
    "organization/<int:organization_id>/opportunities/<int:opportunity_id>/proposals/create/",
    views.proposal_create,
    name="proposal_create",
),

path(
    "organization/<int:organization_id>/opportunities/<int:opportunity_id>/proposals/<int:proposal_id>/edit/",
    views.proposal_update,
    name="proposal_update",
),
path(
    "organization/<int:organization_id>/pipeline/leads/<int:lead_id>/change-stage/",
    views.pipeline_change_lead_stage,
    name="pipeline_change_lead_stage",
),

]
