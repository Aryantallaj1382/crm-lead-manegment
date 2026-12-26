from .services import (
    get_latest_notifications,
    get_unread_count,
)


def notifications_context(request):

    if not request.user.is_authenticated:
        return {
            "header_notifications": [],
            "header_unread_count": 0,
        }

    return {
        "header_notifications": get_latest_notifications(
            request.user,
            limit=5,
        ),
        "header_unread_count": get_unread_count(
            request.user
        ),
    }