from django.db import migrations
from django.db.models import Exists, OuterRef, Subquery


def assign_missing_experts(apps, schema_editor):
    db = schema_editor.connection.alias
    Lead = apps.get_model("leads", "Lead")
    Activity = apps.get_model("activities", "Activity")
    activities = Activity.objects.using(db).filter(
        lead_id=OuterRef("pk"), organization_id=OuterRef("organization_id")
    ).order_by("created_at", "pk")
    Lead.objects.using(db).filter(
        Exists(activities), assigned_to__isnull=True
    ).update(assigned_to_id=Subquery(activities.values("created_by_id")[:1]))


class Migration(migrations.Migration):
    dependencies = [
        ("leads", "0014_lead_name_form_alter_lead_form_name"),
        ("activities", "0003_activity_completed_at"),
    ]
    operations = [
        migrations.RunPython(assign_missing_experts, migrations.RunPython.noop),
    ]
