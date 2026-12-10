
from django.urls import path

from . import views

app_name = "contacts"

urlpatterns = [
    path(
        "organization/<int:organization_id>/",
        views.contact_list,
        name="contact_list",
    ),

    path(
        "organization/<int:organization_id>/create/",
        views.contact_create,
        name="contact_create",
    ),

    path(
        "organization/<int:organization_id>/<int:contact_id>/",
        views.contact_detail,
        name="contact_detail",
    ),

    path(
        "organization/<int:organization_id>/<int:contact_id>/edit/",
        views.contact_update,
        name="contact_update",
    ),

    path(
        "organization/<int:organization_id>/<int:contact_id>/delete/",
        views.contact_delete,
        name="contact_delete",
    ),
]
