from contextvars import ContextVar

current_actor = ContextVar("audit_actor", default=None)


def capture_actor(get_response):
    def middleware(request):
        token = current_actor.set(request.user)
        try:
            return get_response(request)
        finally:
            current_actor.reset(token)

    return middleware
