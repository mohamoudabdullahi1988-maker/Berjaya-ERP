# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Assign, Snooze and Resolve on Needs attention items (UX-12)."""

from datetime import timedelta
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days

from sidra_realestate.api import attention
from sidra_realestate.api.executive_dashboard import snapshot_time
from sidra_realestate.api.staff_dashboard import get_dashboard
from sidra_realestate.tests.helpers import (
	COMPANY,
	GENERAL_MANAGER,
	PROJECT_MANAGER,
	SALES_MANAGER,
	as_user,
	ensure_base_records,
	make_job,
)

JOB = "Sidra Construction Job"


class TestAttention(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_base_records()

	def setUp(self):
		super().setUp()
		# Oldest first and the server sends ten items: a very old date keeps this job in view.
		late = add_days(snapshot_time().date(), -900)
		self.job = make_job(
			status="In Progress",
			engineer=PROJECT_MANAGER,
			stages=[{"stage_name": "_Test UX-12 late", "planned_end": late, "completion_pct": 20}],
		)
		for user in (GENERAL_MANAGER, PROJECT_MANAGER):
			frappe.defaults.clear_user_default(attention.SNOOZE_KEY, user=user)

	def item(self, user=GENERAL_MANAGER):
		with as_user(user):
			decisions = get_dashboard(company=COMPANY)["executive"]["decisions"]
		return next((i for i in decisions["items"] if i["reference"] == self.job.name), None), decisions

	def test_assign_to_someone_who_can_read_it_shows_as_owner(self):
		with as_user(PROJECT_MANAGER):
			result = attention.assign(JOB, self.job.name, GENERAL_MANAGER)
		self.assertEqual(result["assigned_to"], [GENERAL_MANAGER])
		item, _ = self.item()
		self.assertEqual(item["doctype"], JOB)
		self.assertEqual(item["assigned_to"], [GENERAL_MANAGER])
		self.assertTrue(
			frappe.db.exists(
				"ToDo", {"reference_type": JOB, "reference_name": self.job.name, "allocated_to": GENERAL_MANAGER}
			)
		)

	def test_assign_refuses_a_user_who_cannot_open_the_record(self):
		with as_user(PROJECT_MANAGER), self.assertRaises(frappe.ValidationError):
			attention.assign(JOB, self.job.name, SALES_MANAGER)  # no construction access; nothing is shared
		self.assertFalse(frappe.db.exists("DocShare", {"share_name": self.job.name, "user": SALES_MANAGER}))
		with as_user(PROJECT_MANAGER):
			picker = [u["user"] for u in attention.assignable_users(JOB, self.job.name)]
		self.assertIn(GENERAL_MANAGER, picker)
		self.assertNotIn(SALES_MANAGER, picker)

	def test_snooze_hides_the_item_for_me_until_the_date(self):
		today = snapshot_time().date()
		self.assertIsNotNone(self.item()[0])
		with as_user(GENERAL_MANAGER):
			attention.snooze(JOB, self.job.name, str(add_days(today, 7)))
		item, decisions = self.item()
		self.assertIsNone(item)
		self.assertGreaterEqual(decisions["snoozed"], 1)
		with as_user(GENERAL_MANAGER), patch(
			"sidra_realestate.api.executive_dashboard.snapshot_time",
			return_value=snapshot_time() + timedelta(days=7),
		):
			self.assertNotIn(f"{JOB}::{self.job.name}", attention.snoozed())  # back on its date
		with as_user(GENERAL_MANAGER):
			attention.unsnooze(JOB, self.job.name)
		self.assertIsNotNone(self.item()[0])

	def test_snooze_date_must_be_soon_and_in_the_future(self):
		today = snapshot_time().date()
		with as_user(GENERAL_MANAGER):
			for day in (today, add_days(today, -1), add_days(today, attention.MAX_SNOOZE_DAYS + 1)):
				with self.subTest(day=day), self.assertRaises(frappe.ValidationError):
					attention.snooze(JOB, self.job.name, str(day))

	def test_resolve_closes_the_task_but_keeps_the_item(self):
		with as_user(PROJECT_MANAGER):
			attention.assign(JOB, self.job.name, GENERAL_MANAGER)
		with as_user(GENERAL_MANAGER):
			result = attention.resolve(JOB, self.job.name)
		self.assertEqual((result["closed"], result["assigned_to"]), (1, []))
		item, _ = self.item()
		self.assertIsNotNone(item)  # the stage is still late: only fixing the job removes it
		self.assertEqual(item["assigned_to"], [])
		with as_user(GENERAL_MANAGER), self.assertRaises(frappe.ValidationError):
			attention.resolve(JOB, self.job.name)  # nothing left to close

	def test_only_attention_records(self):
		with as_user(GENERAL_MANAGER), self.assertRaises(frappe.ValidationError):
			attention.snooze("Sales Invoice", "ANY", str(add_days(snapshot_time().date(), 3)))
