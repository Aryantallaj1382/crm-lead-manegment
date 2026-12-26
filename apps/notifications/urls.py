from django.urls import path

from . import views


app_name = "notifications"


urlpatterns = [
    path(
        "",
        views.notification_list,
        name="list",
    ),

    path(
        "mark-read/<int:notification_id>/",
        views.notification_mark_read,
        name="mark_read",
    ),

    path(
        "mark-all-read/",
        views.notification_mark_all_read,
        name="mark_all_read",
    ),

    path(
        "unread-count/",
        views.notification_unread_count,
        name="unread_count",
    ),
]