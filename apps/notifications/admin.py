from django.contrib import admin

from .models import Notification, NotificationRead


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "short_message",
        "audience",
        "level",
        "created_at",
    )

    list_filter = (
        "level",
        "created_at",
    )

    search_fields = (
        "message",
        "user__username",
        "user__first_name",
        "user__last_name",
    )

    autocomplete_fields = (
        "user",
    )

    ordering = (
        "-created_at",
        "-id",
    )

    readonly_fields = (
        "created_at",
    )

    list_select_related = (
        "user",
    )

    fieldsets = (

        (
            "اطلاعات اعلان",
            {
                "fields": (
                    "message",
                    "level",
                    "link",
                ),
            },
        ),

        (
            "مخاطب",
            {
                "fields": (
                    "user",
                ),
                "description": (
                    "اگر کاربر انتخاب نشود، "
                    "اعلان برای همه کاربران خواهد بود."
                ),
            },
        ),

        (
            "زمان ثبت",
            {
                "fields": (
                    "created_at",
                ),
            },
        ),

    )


    @admin.display(
        description="متن اعلان"
    )
    def short_message(self, obj):

        if len(obj.message) > 80:
            return obj.message[:80] + "..."

        return obj.message


    @admin.display(
        description="مخاطب"
    )
    def audience(self, obj):

        if obj.user_id:

            return (
                obj.user.get_full_name()
                or obj.user.username
            )

        return "همه کاربران"


@admin.register(NotificationRead)
class NotificationReadAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "notification",
        "user",
        "read_at",
    )

    list_filter = (
        "read_at",
    )

    search_fields = (
        "notification__message",
        "user__username",
    )

    list_select_related = (
        "notification",
        "user",
    )

    readonly_fields = (
        "notification",
        "user",
        "read_at",
    )

    def has_add_permission(self, request):

        return False

    def has_change_permission(
        self,
        request,
        obj=None,
    ):

        return False