
from django.urls import path

from . import views

app_name = "activities"

urlpatterns = [
    path(
        "organization/<int:organization_id>/lead/<int:lead_id>/create/",
        views.activity_create,
        name="create",
    ),
path(
    "organization/<int:organization_id>/activity/<int:activity_id>/edit/",
    views.activity_update,
    name="update",
),

path(
    "organization/<int:organization_id>/activity/<int:activity_id>/followup/",
    views.activity_followup_update,
    name="followup_update",
),
path(
    "organization/<int:organization_id>/followups/",
    views.followup_list,
    name="followup_list",
),
]
