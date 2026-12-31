from datetime import timedelta
from importlib import import_module

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.contacts.models import Contact
from apps.leads.models import Lead
from apps.organizations.models import Organization
from apps.projects.models import Project
from .models import Activity


class LeadAssignmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.first = get_user_model().objects.create(username="first")
        cls.other = get_user_model().objects.create(username="other")
        cls.org = Organization.objects.create(name="CRM", slug="crm", owner=cls.first)
        cls.project = Project.objects.create(organization=cls.org, name="Demo", slug="demo")
        cls.contact = Contact.objects.create(
            organization=cls.org, first_name="Demo", phone="09120000000"
        )

    def lead(self, owner=None):
        return Lead.objects.create(
            organization=self.org, project=self.project, contact=self.contact,
            subject="Demo", lead_type="demo", assigned_to=owner,
        )

    def activity(self, lead, author, days_ago=0):
        return Activity.objects.create(
            organization=self.org, project=self.project, lead=lead,
            created_by=author, assigned_to=self.other, activity_type="call",
            channel="phone", result="successful", description="Called",
            happened_at=timezone.now() - timedelta(days=days_ago),
        )

    def test_first_creator_replaces_previous_owner_and_later_activity_cannot(self):
        lead = self.lead(self.other)
        self.activity(lead, self.first)
        lead.refresh_from_db()
        self.assertEqual(lead.assigned_to, self.first)
        self.activity(lead, self.other, days_ago=1)
        lead.refresh_from_db()
        self.assertEqual(lead.assigned_to, self.first)

    def test_referral_survives_edits_and_new_activity(self):
        lead = self.lead()
        activity = self.activity(lead, self.first)
        lead.refresh_from_db()
        self.assertEqual(lead.assigned_to, self.first)
        lead.assigned_to = self.other
        lead.save(update_fields=["assigned_to"])
        activity.save()
        self.activity(lead, self.first)
        lead.refresh_from_db()
        self.assertEqual(lead.assigned_to, self.other)

    def test_backfill_only_missing_with_activity(self):
        missing, assigned, empty = self.lead(), self.lead(), self.lead()
        for lead in (missing, assigned):
            self.activity(lead, self.first)
            self.activity(lead, self.other, days_ago=2)
        Lead.objects.filter(pk=missing.pk).update(assigned_to=None)
        Lead.objects.filter(pk=assigned.pk).update(assigned_to=self.other)
        migration = import_module("apps.leads.migrations.0015_assign_first_activity_creator")
        with connection.schema_editor(atomic=False) as editor:
            migration.assign_missing_experts(apps, editor)
        for lead, expected in ((missing, self.first), (assigned, self.other), (empty, None)):
            lead.refresh_from_db()
            self.assertEqual(lead.assigned_to, expected)

    def test_list_and_detail_display_first_creator(self):
        viewer = get_user_model().objects.create(username="viewer", is_superuser=True)
        self.client.force_login(viewer)
        lead = self.lead()
        self.first.first_name = "کارشناس نمونه"
        self.first.save()
        self.activity(lead, self.first)
        listing = self.client.get(reverse("leads:project_list", args=[self.org.pk, self.project.pk]))
        detail = self.client.get(reverse("leads:detail", args=[self.org.pk, lead.pk]))
        self.assertContains(listing, self.first.first_name)
        self.assertContains(detail, self.first.first_name)
