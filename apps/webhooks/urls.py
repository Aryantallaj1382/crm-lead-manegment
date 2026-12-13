
from django.urls import path
from . import views

app_name = "webhooks"

urlpatterns = [
    path(
        "leads/",
        views.receive_lead,
        name="receive_lead"
    ),
]
