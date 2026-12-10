
from django.urls import path

from apps.marketing import views

app_name = "marketing"

urlpatterns = [
    path(
        "api/project-campaigns/",
        views.project_campaigns,
        name="project_campaigns",
    ),
]
