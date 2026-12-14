
import sqlite3
from datetime import datetime, date, time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, connection
from django.utils import timezone

from apps.leads.models import Lead, LeadSalesStage


PROJECT_MAP = {
    "پاسبان": 3,
    "آلکا": 2,
    "پرگار": 1,
}

STAGE_MAP = {
    "is_demo_sent": "demo_sent",
    "is_proforma_sent": "proforma_sent",
    "is_final_sale": "final_sale",
}


def clean(value):
    if value is None:
        return ""
    return str(value).strip()


def is_true(value):
    return clean(value).lower() in ("1", "true", "yes", "on")


def get_valid_phone(row):
    """
    Select a valid phone number.
    Prefer normalized_mobile, then mobile.
    Never use URLs or non-numeric values as phone numbers.
    """
    normalized = clean(row["normalized_mobile"])
    mobile = clean(row["mobile"])

    if normalized.isdigit() and len(normalized) <= 20:
        return normalized

    if mobile.isdigit() and len(mobile) <= 20:
        return mobile

    return ""


def parse_datetime(value):
    value = clean(value)

    if not value:
        return None

    try:
        result = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if timezone.is_naive(result):
            result = timezone.make_aware(result)

        return result

    except (ValueError, TypeError):
        return None


def parse_date(value):
    value = clean(value)

    if not value:
        return None

    try:
        return date.fromisoformat(value[:10])

    except (ValueError, TypeError):
        return None


def contact_name(name):
    parts = clean(name).split()

    if not parts:
        return "", ""

    return parts[0], " ".join(parts[1:])


def get_lead_type(row):
    form = clean(row["form_name"]).lower()
    resource = clean(row["resource_name"]).lower()

    checklist_words = (
        "دانلود",
        "چک‌لیست",
        "چک لیست",
        "checklist",
        "catalog",
    )

    if resource or any(word in form for word in checklist_words):
        return "checklist"

    return "demo"


def get_lead_status(row):
    if is_true(row["is_final_sale"]):
        return "converted"

    old_status = clean(row["lead_status"]).lower()

    mapping = {
        "new": "new",
        "follow_up": "in_progress",
        "negotiating": "qualified",
        "closed": "closed_lost",
        "unsuccessful": "closed_lost",
    }

    return mapping.get(old_status, "new")


def get_contact_score(row):
    fields = (
        "name",
        "company_name",
        "email",
        "landline",
        "job_title",
        "city",
        "industry",
    )

    return sum(bool(clean(row[field])) for field in fields)


def get_database_column_limits(model):
    """
    Read actual varchar limits from the database.
    This also detects differences between Django models
    and the existing PostgreSQL schema.
    """
    with connection.cursor() as cursor:
        description = connection.introspection.get_table_description(
            cursor,
            model._meta.db_table,
        )

    return {
        column.name: column.internal_size
        for column in description
    }


def validate_char_fields(objects, model):
    """
    Check both Django max_length and actual database column limits.
    Do not silently truncate imported data.
    """
    if not objects:
        return []

    db_limits = get_database_column_limits(model)
    errors = []

    for obj in objects:
        for field in model._meta.fields:

            if field.get_internal_type() != "CharField":
                continue

            value = getattr(obj, field.attname, None)

            if not isinstance(value, str):
                continue

            limits = []

            if field.max_length:
                limits.append(field.max_length)

            db_limit = db_limits.get(field.column)

            if db_limit:
                limits.append(db_limit)

            if not limits:
                continue

            actual_limit = min(limits)

            if len(value) > actual_limit:
                errors.append(
                    f"Legacy ID={getattr(obj, 'legacy_id', 'Contact')}, "
                    f"Model={model.__name__}, "
                    f"Field={field.name}, "
                    f"Length={len(value)}, "
                    f"Limit={actual_limit}, "
                    f"Value={value[:200]!r}"
                )

    return errors


class Command(BaseCommand):
    help = "Import legacy leads from SQLite SQL dump"

    def add_arguments(self, parser):

        parser.add_argument(
            "--file",
            default="leads_lead.sql",
            help="Path to SQLite SQL dump",
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview import without saving",
        )

        parser.add_argument(
            "--organization-id",
            type=int,
            default=1,
        )

    def handle(self, *args, **options):

        file_path = Path(options["file"])

        if not file_path.is_absolute():
            file_path = Path(settings.BASE_DIR) / file_path

        if not file_path.exists():
            raise CommandError(
                f"SQL file not found: {file_path}"
            )

        organization_id = options["organization_id"]
        dry_run = options["dry_run"]

        self.stdout.write("Reading SQLite SQL dump...")

        sqlite_connection = sqlite3.connect(":memory:")
        sqlite_connection.row_factory = sqlite3.Row

        try:
            sql_text = file_path.read_text(
                encoding="utf-8-sig"
            )

            sqlite_connection.executescript(sql_text)

            rows = sqlite_connection.execute(
                "SELECT * FROM leads_lead ORDER BY id"
            ).fetchall()

        except Exception as exc:
            raise CommandError(
                f"Cannot read SQL dump: {exc}"
            )

        finally:
            sqlite_connection.close()

        # -------------------------------------------------
        # 1. Filter eligible rows
        # -------------------------------------------------

        eligible = []

        for row in rows:
            name = clean(row["name"])
            phone = get_valid_phone(row)

            if name and phone:
                eligible.append(row)

        # -------------------------------------------------
        # 2. Find already imported leads
        # -------------------------------------------------

        legacy_ids = [
            row["id"]
            for row in eligible
        ]

        existing_ids = set(
            Lead.objects.filter(
                legacy_id__in=legacy_ids
            ).values_list(
                "legacy_id",
                flat=True,
            )
        )

        pending = [
            row
            for row in eligible
            if row["id"] not in existing_ids
        ]

        # -------------------------------------------------
        # 3. Select best Contact data per phone
        # -------------------------------------------------

        contact_candidates = {}

        for row in pending:

            phone = get_valid_phone(row)

            if not phone:
                continue

            current = contact_candidates.get(phone)

            if current is None:
                contact_candidates[phone] = row
                continue

            new_score = get_contact_score(row)
            old_score = get_contact_score(current)

            if new_score > old_score:
                contact_candidates[phone] = row

            elif (
                new_score == old_score
                and row["id"] < current["id"]
            ):
                contact_candidates[phone] = row

        # -------------------------------------------------
        # 4. Resolve models and organization
        # -------------------------------------------------

        Contact = Lead._meta.get_field(
            "contact"
        ).related_model

        Project = Lead._meta.get_field(
            "project"
        ).related_model

        Organization = Lead._meta.get_field(
            "organization"
        ).related_model

        try:
            organization = Organization.objects.get(
                pk=organization_id
            )

            projects = {
                site: Project.objects.get(
                    pk=project_id,
                    organization_id=organization_id,
                )
                for site, project_id in PROJECT_MAP.items()
            }

        except Exception as exc:
            raise CommandError(
                f"Organization or project configuration error: {exc}"
            )

        # -------------------------------------------------
        # 5. Existing Contact cache
        # -------------------------------------------------

        existing_contacts = Contact.objects.filter(
            organization_id=organization_id
        )

        contact_cache = {
            contact.phone: contact
            for contact in existing_contacts
        }

        new_contact_count = sum(
            1
            for phone in contact_candidates
            if phone not in contact_cache
        )

        # -------------------------------------------------
        # 6. Import preview
        # -------------------------------------------------

        self.stdout.write("")

        self.stdout.write(
            "========== IMPORT PREVIEW =========="
        )

        self.stdout.write(
            f"Source rows: {len(rows)}"
        )

        self.stdout.write(
            f"Eligible rows: {len(eligible)}"
        )

        self.stdout.write(
            f"Already imported: {len(existing_ids)}"
        )

        self.stdout.write(
            f"New leads: {len(pending)}"
        )

        self.stdout.write(
            f"Unique phones in pending leads: {len(contact_candidates)}"
        )

        self.stdout.write(
            f"New contacts: {new_contact_count}"
        )

        self.stdout.write(
            f"Organization: {organization}"
        )

        self.stdout.write(
            "===================================="
        )

        if dry_run:
            self.stdout.write(
                self.style.SUCCESS(
                    "Dry-run completed. No database records were changed."
                )
            )
            return

        if not pending:
            self.stdout.write(
                self.style.WARNING(
                    "There are no new leads to import."
                )
            )
            return

        now = timezone.now()

        # -------------------------------------------------
        # 7. Create Contacts and Leads transactionally
        # -------------------------------------------------

        with transaction.atomic():

            # Build Contact objects first.
            new_contacts = []

            for phone, row in contact_candidates.items():

                if phone in contact_cache:
                    continue

                first_name, last_name = contact_name(
                    row["name"]
                )

                contact = Contact(
                    organization=organization,
                    first_name=first_name,
                    last_name=last_name,
                    phone=phone,
                    email=clean(row["email"]) or None,
                    company_name=clean(row["company_name"]),
                    job_title=clean(row["job_title"]),
                    landline=clean(row["landline"]),
                    city=clean(row["city"]),
                    industry=clean(row["industry"]),
                    description="",
                    created_by=None,
                )

                new_contacts.append(contact)

            # Validate Contact field lengths before saving.
            contact_errors = validate_char_fields(
                new_contacts,
                Contact,
            )

            if contact_errors:
                raise CommandError(
                    "Contact fields exceed database limits:\n"
                    + "\n".join(contact_errors)
                )

            # Save Contacts.
            for contact in new_contacts:
                contact.save()
                contact_cache[contact.phone] = contact

            # -------------------------------------------------
            # 8. Build Lead objects
            # -------------------------------------------------

            lead_objects = []
            lead_stage_data = []

            for row in pending:

                legacy_id = row["id"]
                phone = get_valid_phone(row)
                site = clean(row["site"])

                if not phone:
                    raise CommandError(
                        f"Invalid phone for legacy lead {legacy_id}"
                    )

                if site not in projects:
                    raise CommandError(
                        f"Unknown project '{site}' "
                        f"for legacy lead {legacy_id}"
                    )

                created_at = (
                    parse_datetime(row["created_at"]) or now
                )

                updated_at = (
                    parse_datetime(row["updated_at"])
                    or created_at
                )

                follow_up_date = parse_date(
                    row["next_follow_up_date"]
                )

                next_action_due_at = None

                if follow_up_date:
                    next_action_due_at = timezone.make_aware(
                        datetime.combine(
                            follow_up_date,
                            time.min,
                        )
                    )

                form_name = clean(row["form_name"])
                resource_name = clean(row["resource_name"])

                subject = (
                    form_name
                    or resource_name
                    or clean(row["name"])
                )

                subject_limit = (
                    Lead._meta.get_field("subject").max_length
                    or 250
                )

                subject = subject[:subject_limit]

                lead = Lead(
                    organization=organization,
                    project=projects[site],
                    contact=contact_cache[phone],

                    lead_type=get_lead_type(row),
                    subject=subject,
                    description="",

                    status=get_lead_status(row),
                    priority="normal",

                    assigned_to=None,
                    created_by=None,

                    source=clean(row["utm_source"]),
                    medium=clean(row["utm_medium"]),
                    campaign=clean(row["utm_campaign"]),

                    utm_source=clean(row["utm_source"]),
                    utm_medium=clean(row["utm_medium"]),
                    utm_campaign=clean(row["utm_campaign"]),
                    utm_content=clean(row["utm_content"]),
                    utm_term=clean(row["utm_term"]),

                    landing_page=clean(row["landing_page"]),
                    referrer=clean(row["referrer"]),

                    form_name=form_name,
                    form_page=clean(row["form_page"]),

                    device_type=clean(row["device_type"]),
                    first_visit=parse_datetime(
                        row["first_visit"]
                    ),

                    resource_name=resource_name,
                    resource_page=clean(row["resource_page"]),
                    download_popup_id=clean(
                        row["download_popup_id"]
                    ),

                    contact_result=clean(
                        row["contact_result"]
                    ),

                    sales_note=clean(row["sales_note"]),

                    demo_request_date=parse_date(
                        row["demo_request_date"]
                    ),

                    legacy_status=clean(
                        row["lead_status"]
                    ),

                    legacy_is_answered=is_true(
                        row["is_answered"]
                    ),

                    legacy_assigned_agent=clean(
                        row["assigned_agent"]
                    ),

                    legacy_id=legacy_id,

                    legacy_assigned_at=parse_datetime(
                        row["assigned_at"]
                    ),

                    next_action=(
                        "پیگیری از سیستم قبلی"
                        if next_action_due_at
                        else ""
                    ),

                    next_action_due_at=next_action_due_at,

                    is_opportunity=False,

                    created_at=created_at,
                    updated_at=updated_at,
                )

                lead_objects.append(lead)

                # Preserve old sales stages.
                for old_field, stage_name in STAGE_MAP.items():

                    if is_true(row[old_field]):
                        lead_stage_data.append(
                            (lead, stage_name)
                        )

            # -------------------------------------------------
            # 9. Validate Lead field lengths
            # -------------------------------------------------

            lead_errors = validate_char_fields(
                lead_objects,
                Lead,
            )

            if lead_errors:
                raise CommandError(
                    "Lead fields exceed database limits:\n"
                    + "\n".join(lead_errors)
                )

            # -------------------------------------------------
            # 10. Save Leads
            # -------------------------------------------------

            Lead.objects.bulk_create(
                lead_objects,
                batch_size=200,
            )

            # -------------------------------------------------
            # 11. Save sales stages
            # -------------------------------------------------

            stages = [
                LeadSalesStage(
                    lead=lead,
                    stage=stage_name,
                    created_by=None,
                )
                for lead, stage_name in lead_stage_data
            ]

            if stages:
                LeadSalesStage.objects.bulk_create(
                    stages,
                    batch_size=200,
                )

        # -------------------------------------------------
        # 12. Final report
        # -------------------------------------------------

        self.stdout.write("")

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully imported {len(lead_objects)} leads."
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {new_contact_count} new contacts."
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {len(lead_stage_data)} sales stages."
            )
        )
