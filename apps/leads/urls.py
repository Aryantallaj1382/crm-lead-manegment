
from django.urls import path
from . import views

app_name = "leads"

urlpatterns = [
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
]
