
import json
import re
from urllib.parse import urljoin
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.db import transaction
from django.core.exceptions import ValidationError
from apps.webhooks.models import WebhookRequest
from apps.projects.models import Project
from apps.contacts.models import Contact
from apps.leads.models import Lead
import logging

logger = logging.getLogger("crm.webhook")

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
        # ثبت اطلاعات خام درخواست
        raw_body = request.body

        # ذخیره درخواست قبل از هر پردازش
        webhook_request = WebhookRequest.objects.create(

            method=request.method,

            path=request.get_full_path(),

            content_type=request.META.get(
                "CONTENT_TYPE",
                ""
            ),

            ip_address=request.META.get(
                "REMOTE_ADDR"
            ) or None,

            user_agent=request.META.get(
                "HTTP_USER_AGENT",
                ""
            ),

            raw_body=raw_body,

            raw_text=raw_body.decode(
                "utf-8",
                errors="replace"
            ),

        )

        logger.warning(
            "[WEBHOOK] Request saved in database. ID: %s",
            webhook_request.pk
        )

        logger.warning(
            "\n"
            "========== WEBHOOK REQUEST RECEIVED ==========\n"
            "Path: %s\n"
            "Method: %s\n"
            "IP: %s\n"
            "Content-Type: %s\n"
            "Content-Length: %s\n"
            "User-Agent: %s\n"
            "Raw Body: %s\n"
            "==============================================",
            request.path,
            request.method,
            request.META.get("REMOTE_ADDR"),
            request.content_type,
            request.META.get("CONTENT_LENGTH"),
            request.META.get("HTTP_USER_AGENT"),
            raw_body.decode("utf-8", errors="replace"),
        )

        # دریافت اطلاعات
        if request.content_type == "application/json":
            payload = json.loads(raw_body.decode("utf-8"))

        elif request.content_type == "application/x-www-form-urlencoded":
            payload = request.POST.dict()

        else:
            return JsonResponse({
                "success": False,
                "message": "Content-Type پشتیبانی نمی‌شود.",
            }, status=415)

        # ثبت اطلاعات پردازش‌شده
        logger.warning(
            "[WEBHOOK] Parsed Payload: %s",
            json.dumps(payload, ensure_ascii=False, indent=2)
        )

        # ادامه کد فعلی تابع از اینجا
        # شناسه پروژه
        project_id = get_payload_value(payload, "form_name")
        form_id = project_id
        form_title = get_payload_value(payload, "name_form")

        if not project_id or not project_id.isdigit():
            return JsonResponse({
                "success": False,
                "message": "شناسه پروژه در form_name معتبر نیست."
            }, status=400)

        # اطلاعات مخاطب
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

        if len(phone) < 8 or len(phone) > 20:
            return JsonResponse({
                "success": False,
                "message": "شماره تماس معتبر نیست."
            }, status=400)

        # ثبت اطلاعات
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


            landing_page = get_payload_value(
                payload,
                "landing_page"
            )

            if landing_page:
                landing_page = urljoin(
                    get_payload_value(payload, "آدرس صفحه") or
                    get_payload_value(payload, "referrer") or
                    "https://pasbanguard.com/",
                    landing_page
                )
            lead = Lead(
                organization=project.organization,
                project=project,
                contact=contact,
                lead_type=Lead.LeadType.DEMO,
                form_name=form_id,
                name_form=form_title,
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
                landing_page=landing_page,
                referrer=get_payload_value(payload, "referrer"),
            )

            logger.warning(
                "[WEBHOOK] Form data: form_name=%s, name_form=%s",
                lead.form_name,
                lead.name_form,
            )

            lead.full_clean()



            lead.save()



        return JsonResponse({
            "success": True,
            "status": "success",
            "message": "Lead saved",
            "lead_id": lead.pk,
            "idempotent_replay": False,
            "project_id": project.pk
        }, status=200)


    except Exception:

        logger.exception("[WEBHOOK] Internal error while saving lead")

        return JsonResponse({

            "success": False,

            "message": "خطای داخلی هنگام ثبت لید رخ داد."

        }, status=500)

    except ValidationError as error:

        errors = (
            error.message_dict
            if hasattr(error, "message_dict")
            else error.messages
        )


        return JsonResponse({
            "success": False,
            "message": "اطلاعات ارسالی معتبر نیست.",
            "errors": errors
        }, status=400)

    except Exception:

        return JsonResponse({
            "success": False,
            "message": "خطای داخلی هنگام ثبت لید رخ داد."
        }, status=500)
