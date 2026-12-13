
import json
import re

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.db import transaction
from django.core.exceptions import ValidationError

from apps.projects.models import Project
from apps.contacts.models import Contact
from apps.leads.models import Lead


def normalize_digits(value):
    """تبدیل اعداد فارسی و عربی به انگلیسی."""

    persian_digits = "۰۱۲۳۴۵۶۷۸۹"
    arabic_digits = "٠١٢٣٤٥٦٧٨٩"

    for index in range(10):
        value = value.replace(persian_digits[index], str(index))
        value = value.replace(arabic_digits[index], str(index))

    return value


def get_payload_value(payload, *keys):
    for key in keys:
        value = payload.get(key)

        if value is not None and str(value).strip():
            return str(value).strip()

    return ""


@csrf_exempt
@require_POST
def receive_lead(request):

    try:
        payload = json.loads(request.body.decode("utf-8"))

        if not isinstance(payload, dict):
            return JsonResponse({
                "success": False,
                "message": "ساختار اطلاعات ارسالی معتبر نیست."
            }, status=400)

    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({
            "success": False,
            "message": "JSON ارسالی معتبر نیست."
        }, status=400)

    # دریافت شناسه پروژه از form_name
    project_id = get_payload_value(payload, "form_name")

    if not project_id or not project_id.isdigit():
        return JsonResponse({
            "success": False,
            "message": "شناسه پروژه در form_name معتبر نیست."
        }, status=400)

    # دریافت اطلاعات مخاطب
    full_name = get_payload_value(
        payload,
        "نام",
        "نام ",
        "name",
        "full_name"
    )

    phone = normalize_digits(
        get_payload_value(
            payload,
            "شماره تماس",
            "شماره موبایل",
            "phone",
            "mobile"
        )
    )

    phone = re.sub(r"[\s\-()]", "", phone)

    if not full_name or not phone:
        return JsonResponse({
            "success": False,
            "message": "نام و شماره تماس الزامی هستند."
        }, status=400)

    # اعتبارسنجی اولیه شماره تماس
    if len(phone) < 8 or len(phone) > 20:
        return JsonResponse({
            "success": False,
            "message": "شماره تماس معتبر نیست."
        }, status=400)

    try:
        with transaction.atomic():

            project = Project.objects.select_related(
                "organization"
            ).get(
                pk=int(project_id),
                status=Project.Status.ACTIVE,
                organization__is_active=True
            )

            name_parts = full_name.split(maxsplit=1)

            first_name = name_parts[0]
            last_name = name_parts[1] if len(name_parts) > 1 else ""

            contact = Contact.objects.filter(
                organization=project.organization,
                phone=phone
            ).first()

            if contact is None:
                contact = Contact.objects.create(
                    organization=project.organization,
                    first_name=first_name,
                    last_name=last_name,
                    phone=phone
                )

            lead = Lead(
                organization=project.organization,
                project=project,
                contact=contact,
                lead_type=Lead.LeadType.DEMO,
                subject=f"درخواست جدید از وب‌سایت - {full_name}",
                description=get_payload_value(
                    payload,
                    "توضیحات",
                    "description"
                ),
                source=get_payload_value(payload, "referrer"),
                medium=get_payload_value(payload, "utm_medium"),
                campaign=get_payload_value(payload, "utm_campaign"),
                utm_source=get_payload_value(payload, "utm_source"),
                utm_medium=get_payload_value(payload, "utm_medium"),
                utm_campaign=get_payload_value(payload, "utm_campaign"),
                landing_page=get_payload_value(
                    payload,
                    "landing_page"
                ),
                referrer=get_payload_value(payload, "referrer"),
            )

            lead.full_clean()
            lead.save()

        return JsonResponse({
            "success": True,
            "message": "لید با موفقیت ثبت شد.",
            "lead_id": lead.pk,
            "project_id": project.pk
        }, status=201)

    except Project.DoesNotExist:
        return JsonResponse({
            "success": False,
            "message": "پروژه موردنظر پیدا نشد یا غیرفعال است."
        }, status=404)

    except ValidationError as error:
        return JsonResponse({
            "success": False,
            "message": "اطلاعات ارسالی معتبر نیست.",
            "errors": error.message_dict if hasattr(error, "message_dict") else error.messages
        }, status=400)

    except Exception:
        return JsonResponse({
            "success": False,
            "message": "خطای داخلی هنگام ثبت لید رخ داد."
        }, status=500)
