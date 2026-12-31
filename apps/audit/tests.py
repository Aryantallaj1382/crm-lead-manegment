from importlib import import_module

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.activities.models import Activity
from apps.contacts.models import Contact
from apps.leads.models import Lead, LeadSalesStage
from apps.organizations.models import Organization, OrganizationMembership
from apps.projects.models import Project, ProjectMembership
from .models import LeadEvent


class LogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create(username="admin", is_superuser=True)
        cls.manager = User.objects.create(username="manager")
        cls.agent = User.objects.create(username="agent")
        cls.org = Organization.objects.create(name="Company", slug="test", owner=cls.admin)
        cls.project = Project.objects.create(organization=cls.org, name="Demo", slug="demo")
        for role, user in [("sales_manager", cls.manager), ("sales_expert", cls.agent)]:
            OrganizationMembership.objects.create(organization=cls.org, user=user, role=role)
        contact = Contact.objects.create(organization=cls.org, first_name="Test", phone="09120000000")
        cls.lead = Lead.objects.create(
            organization=cls.org, project=cls.project, subject="Sample",
            lead_type="demo", contact=contact, created_by=cls.agent,
        )
        cls.url = reverse("lead_log", args=[cls.org.pk])

    def test_visibility(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.agent)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_login(self.manager)
        self.assertNotContains(self.client.get(self.url), "Sample")
        ProjectMembership.objects.create(
            project=self.project,
            organization_membership=OrganizationMembership.objects.get(user=self.manager),
        )
        self.assertContains(self.client.get(self.url), "Sample")
        other = Organization.objects.create(name="Other", slug="other", owner=self.admin)
        self.assertEqual(self.client.get(reverse("lead_log", args=[other.pk])).status_code, 403)
        OrganizationMembership.objects.filter(user=self.manager).update(status="inactive")
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_request_actor_and_filters(self):
        self.client.force_login(self.admin)
        args = [self.org.pk, self.lead.pk]
        self.client.get(reverse("leads:detail", args=args))
        self.client.post(reverse("leads:toggle_sales_stage", args=args), {"stage": "demo_sent"})
        event = LeadEvent.objects.get(kind="stage")
        self.assertEqual(event.actor_id, self.admin.pk)
        self.assertTrue(LeadEvent.objects.filter(kind="view", actor_id=self.admin.pk).exists())
        response = self.client.get(self.url, {"kind": "stage", "days": "1", "actor": self.admin.pk})
        self.assertContains(response, "ارسال دمو")
        self.assertEqual(response.context["page"].paginator.count, 1)
        self.assertNotContains(self.client.get(self.url, {"q": "absent"}), "Sample")
        LeadSalesStage.objects.get().delete()
        self.assertEqual(LeadEvent.objects.filter(kind="stage").count(), 2)

    def test_changes_and_old_history(self):
        activity = Activity.objects.create(
            organization=self.org, project=self.project, lead=self.lead, created_by=self.agent,
            activity_type="call", channel="phone", result="successful",
            description="before", happened_at=timezone.now(),
        )
        activity.description = "after"
        activity.save(update_fields=["description"])
        event = LeadEvent.objects.filter(kind="activity").first()
        self.assertEqual(event.changes[0][1:], ["before", "after"])
        self.assertTrue(LeadEvent.objects.filter(kind="owner").exists())
        history = import_module("apps.audit.migrations.0002_existing_history")
        with connection.schema_editor(atomic=False) as editor:
            history.import_history(apps, editor)
        old = LeadEvent.objects.get(historical=True, kind="activity")
        self.assertEqual(old.actor_id, self.agent.pk)
        self.assertEqual(old.occurred_at, activity.created_at)
