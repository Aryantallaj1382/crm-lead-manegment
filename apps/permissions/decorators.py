
from functools import wraps

from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required

from apps.permissions.services.access_control import has_permission


def organization_permission_required(permission_code, organization_kwarg="organization"):

    def decorator(view_func):

        @login_required
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            organization = kwargs.get(organization_kwarg)

            if organization is None:
                raise PermissionDenied(
                    "سازمان درخواست مشخص نشده است."
                )

            if not has_permission(
                request.user,
                organization,
                permission_code
            ):
                raise PermissionDenied(
                    "شما مجوز دسترسی به این بخش را ندارید."
                )

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator
