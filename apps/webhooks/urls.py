
from django.urls import path
from . import views
from . import log_views

app_name = "webhooks"

urlpatterns = [
    path(
        "leads/",
        views.receive_lead,
        name="receive_lead"
    ),
path(
    "logs/",
    log_views.webhook_request_list,
    name="request_list",
),

path(
    "logs/<int:pk>/",
    log_views.webhook_request_detail,
    name="request_detail",
),
]
