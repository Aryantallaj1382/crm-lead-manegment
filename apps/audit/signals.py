from datetime import datetime

from django.db.models.signals import post_delete, post_save, pre_save


from apps.activities.models import Activity
from apps.common.templatetags.jalali import jalali_datetime
from apps.leads.models import Lead, LeadReferral, LeadSalesStage
from .middleware import current_actor
from .models import LeadEvent

Kind = LeadEvent.Kind
TRACKED = {
    Lead: Kind.LEAD,
    Activity: Kind.ACTIVITY,
    LeadReferral: Kind.REFERRAL,
    LeadSalesStage: Kind.STAGE,
}


def name(user):
    return user.get_full_name().strip() or user.username


def record(lead, kind, title, changes=None, actor=None):
    user = current_actor.get()
    if user and user.is_authenticated:
        actor = user
    LeadEvent.objects.using(lead._state.db).create(
        organization_id=lead.organization_id, project_id=lead.project_id,
        lead_id=lead.pk, subject=lead.subject, kind=kind, title=title,
        actor_id=actor.pk if actor else None,
        actor_name=name(actor) if actor else "سیستم",
        changes=changes or [],
    )


def display(instance, field):
    value = getattr(instance, field.attname)
    if value is None or value == "":
        return "—"
    if field.choices:
        return str(getattr(instance, f"get_{field.name}_display")())
    if field.is_relation:
        obj = getattr(instance, field.name)
        return name(obj) if hasattr(obj, "get_full_name") else str(obj)
    if isinstance(value, datetime):
        return jalali_datetime(value, "%Y/%m/%d %H:%M:%S")
    if isinstance(value, bool):
        return "بله" if value else "خیر"
    return str(value)


def before_save(sender, instance, using, raw, **kwargs):
    if not raw and not instance._state.adding:
        instance._audit_before = sender.objects.using(using).filter(pk=instance.pk).first()


def after_save(sender, instance, created, raw, update_fields, **kwargs):
    if raw:
        return
    old = None if created else getattr(instance, "_audit_before", None)
    changes = []
    changed = set()
    for field in instance._meta.fields:
        if field.primary_key or field.name in {"organization", "lead", "updated_at", "created_at"}:
            continue
        if update_fields and not {field.name, field.attname}.intersection(update_fields):
            continue
        value = getattr(instance, field.attname)
        if old and getattr(old, field.attname) == value:
            continue
        if created and (value is None or value == "" or value is False):
            continue
        changed.add(field.name)
        changes.append([str(field.verbose_name), display(old, field) if old else "", display(instance, field)])
    if not created and not changes:
        return
    kind = TRACKED[sender]
    title = ("ثبت " if created else "ویرایش ") + kind.label
    if sender is Lead and not created and "assigned_to" in changed:
        kind, title = Kind.OWNER, Kind.OWNER.label
    if sender is Activity:
        title += f" #{instance.pk} · {instance.get_activity_type_display()}"
    if sender is Activity and not created and "follow_up_status" in changed:
        kind, title = Kind.FOLLOWUP, "تغییر وضعیت پیگیری"
    if sender is LeadSalesStage:
        title += " · " + instance.get_stage_display()
    actor = None
    if created:
        actor = instance.referred_by if sender is LeadReferral else instance.created_by
    record(instance if sender is Lead else instance.lead, kind, title, changes, actor)


def after_delete(sender, instance, **kwargs):
    kind = TRACKED[sender]
    title = "حذف " + kind.label
    if sender is LeadSalesStage:
        title += " · " + instance.get_stage_display()
    record(instance if sender is Lead else instance.lead, kind, title,
           [["شناسه", str(instance.pk), "—"]])


for model in TRACKED:
    pre_save.connect(before_save, sender=model)
    post_save.connect(after_save, sender=model)
    post_delete.connect(after_delete, sender=model)
