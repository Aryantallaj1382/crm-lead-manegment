from django.db import migrations


def import_history(apps, schema_editor):
    Event = apps.get_model("audit", "LeadEvent")
    db = schema_editor.connection.alias
    sources = [
        ("leads.Lead", "lead", "ثبت لید", "created_at", "created_by"),
        ("activities.Activity", "activity", "ثبت فعالیت", "created_at", "created_by"),
        ("leads.LeadReferral", "referral", "ثبت ارجاع", "referred_at", "referred_by"),
        ("leads.LeadSalesStage", "stage", "ثبت مرحله فروش", "created_at", "created_by"),
    ]
    for model, kind, title, timestamp, author in sources:
        records = apps.get_model(model).objects.using(db).select_related(author)
        if kind != "lead":
            records = records.select_related("lead")
        batch = []
        for obj in records.order_by("pk").iterator(chunk_size=500):
            user = getattr(obj, author)
            lead = obj if kind == "lead" else obj.lead
            label = "نامشخص"
            if user:
                label = f"{user.first_name} {user.last_name}".strip() or user.username
            details = [["شناسه", "", str(obj.pk)]]
            if kind == "activity":
                details.append(["شرح فعلی", "", obj.description])
            if kind == "stage":
                details.append(["مرحله", "", obj.get_stage_display()])
            if kind == "referral":
                details.append(["شناسه مسئول", str(obj.from_user_id or "—"), str(obj.to_user_id or "—")])
            batch.append(Event(
                organization_id=lead.organization_id, project_id=lead.project_id,
                lead_id=lead.pk, subject=lead.subject, kind=kind, title=title,
                actor_id=user.pk if user else None, actor_name=label,
                occurred_at=getattr(obj, timestamp), historical=True, changes=details,
            ))
            if len(batch) == 500:
                Event.objects.using(db).bulk_create(batch)
                batch.clear()
        Event.objects.using(db).bulk_create(batch)


def undo_history(apps, schema_editor):
    apps.get_model("audit", "LeadEvent").objects.using(
        schema_editor.connection.alias
    ).filter(historical=True).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0001_initial"),
        ("leads", "0015_assign_first_activity_creator"),
        ("activities", "0003_activity_completed_at"),
    ]
    operations = [migrations.RunPython(import_history, undo_history)]
