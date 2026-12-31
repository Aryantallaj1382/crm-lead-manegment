import json
from email import policy
from email.parser import BytesParser
from urllib.parse import parse_qsl

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.http import parse_header_parameters
from django.views.decorators.http import require_GET

from .models import WebhookRequest


def check_webhook_access(request):
    if not request.user.is_staff:
        raise PermissionDenied("شما به گزارش وب‌هوک‌ها دسترسی ندارید.")


def parse_payload(raw, content_type):
    """Return kind, ordered field pairs, formatted representation and diagnostic."""
    try:
        media_type, params = parse_header_parameters(content_type or "")
    except ValueError:
        media_type, params = "", {}
    media_type = media_type.lower()
    charset = params.get("charset", "utf-8")
    if media_type == "application/x-www-form-urlencoded":
        try:
            text = raw.decode(charset, errors="replace")
            pairs = parse_qsl(text, keep_blank_values=True, encoding=charset, errors="replace")
            grouped = {}
            for key, value in pairs:
                grouped.setdefault(key, []).append(value)
            grouped = {key: values[0] if len(values) == 1 else values for key, values in grouped.items()}
            return "form", pairs, json.dumps(grouped, ensure_ascii=False, indent=4), ""
        except (LookupError, ValueError) as exc:
            return "raw", [], "", str(exc)
    if media_type == "multipart/form-data":
        try:
            header = ("Content-Type: " + content_type + "\r\nMIME-Version: 1.0\r\n\r\n").encode("ascii")
            message = BytesParser(policy=policy.default).parsebytes(header + raw)
            if not message.is_multipart():
                raise ValueError("Invalid multipart body")
            pairs, grouped = [], {}
            for part in message.iter_parts():
                name = part.get_param("name", header="content-disposition")
                if name is None:
                    continue
                filename = part.get_filename()
                if filename is not None:
                    value = "[فایل: %s — %s بایت]" % (filename, len(part.get_payload(decode=True) or b""))
                else:
                    value = part.get_content()
                pairs.append((name, value))
                grouped.setdefault(name, []).append(value)
            grouped = {key: values[0] if len(values) == 1 else values for key, values in grouped.items()}
            return "multipart", pairs, json.dumps(grouped, ensure_ascii=False, indent=4), ""
        except (ValueError, LookupError, UnicodeError) as exc:
            return "raw", [], "", str(exc)
    try:
        parsed = json.loads(raw)
        formatted = json.dumps(parsed, ensure_ascii=False, indent=4)
        return "json", list(parsed.items()) if isinstance(parsed, dict) else [], formatted, ""
    except (ValueError, UnicodeError) as exc:
        return "raw", [], "", str(exc) if media_type == "application/json" else ""


@login_required
@require_GET
def webhook_request_list(request):
    check_webhook_access(request)
    requests = WebhookRequest.objects.all()
    search = request.GET.get("q", "").strip()
    content_type = request.GET.get("type", "").strip()
    total_count = requests.count()
    today_count = requests.filter(created_at__date=timezone.localdate()).count()
    latest_request = requests.first()
    if search:
        search_filter = (Q(raw_text__icontains=search) | Q(path__icontains=search)
                         | Q(content_type__icontains=search) | Q(user_agent__icontains=search))
        # inet is not a text column; cast before using text search.
        from django.db.models.functions import Cast
        from django.db.models import CharField
        requests = requests.annotate(ip_text=Cast("ip_address", CharField()))
        search_filter |= Q(ip_text__icontains=search)
        if search.isdigit():
            search_filter |= Q(pk=int(search))
        requests = requests.filter(search_filter)
    types = {"json": "application/json", "form": "application/x-www-form-urlencoded", "multipart": "multipart/form-data"}
    if content_type in types:
        requests = requests.filter(content_type__icontains=types[content_type])
    page_obj = Paginator(requests, 25).get_page(request.GET.get("page"))
    return render(request, "webhooks/request_list.html", {
        "page_obj": page_obj, "webhook_requests": page_obj.object_list,
        "total_count": total_count, "today_count": today_count,
        "latest_request": latest_request, "search": search, "selected_type": content_type,
    })


@login_required
@require_GET
def webhook_request_detail(request, pk):
    check_webhook_access(request)
    obj = get_object_or_404(WebhookRequest, pk=pk)
    raw = bytes(obj.raw_body or b"")
    kind, pairs, formatted, error = parse_payload(raw, obj.content_type)
    # Stored raw_text is the original display representation; bytes remain authoritative.
    raw_text = raw.decode("utf-8", errors="replace")
    return render(request, "webhooks/request_detail.html", {
        "webhook_request": obj, "raw_text": raw_text, "formatted_json": formatted,
        "is_json": kind == "json", "payload_kind": kind, "payload_pairs": pairs,
        "json_error": error,
        "previous_request": WebhookRequest.objects.filter(pk__lt=pk).order_by("-pk").first(),
        "next_request": WebhookRequest.objects.filter(pk__gt=pk).order_by("pk").first(),
    })
