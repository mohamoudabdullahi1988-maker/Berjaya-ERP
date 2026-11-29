# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Decision G48 (29 Nov 2026): the Sidra General Manager confirms sale contracts (D7 as amended).

The DocType's own rules, the patch for sites with customised rules, and the workflow role."""

import frappe
from frappe.tests import IntegrationTestCase

from sidra_realestate.api.workflow import APPROVER_ROLE, KYC_VERIFIER_ROLE
from sidra_realestate.patches.v0_4 import move_contract_confirmation_to_gm

DOCTYPE = "Sidra Sale Contract"
GM = "Sidra General Manager"
SM = "Sidra Sales Manager"


def rights(rows, role):
	"""The level-0 rights a role holds in a list of permission rows."""
	held = set()
	for row in rows:
		if row.role == role and not row.permlevel and not row.if_owner:
			held |= {right for right in ("read", "write", "create", "submit", "cancel") if row.get(right)}
	return held


class TestG48Confirmation(IntegrationTestCase):
	def test_doctype_rules_move_submit_to_the_general_manager(self):
		perms = frappe.get_meta(DOCTYPE, cached=False).permissions
		self.assertTrue({"read", "write", "submit"} <= rights(perms, GM))
		self.assertNotIn("submit", rights(perms, SM))
		self.assertTrue({"read", "write", "create"} <= rights(perms, SM))  # Sales still prepares
		self.assertNotIn("submit", rights(perms, "Sidra Sales User"))
		self.assertNotIn("cancel", rights(perms, GM))  # cancel/amend unchanged: nobody has them

	def test_workflow_roles(self):
		self.assertEqual(APPROVER_ROLE, GM)
		self.assertEqual(KYC_VERIFIER_ROLE, SM)  # SAL-07 / G12 unchanged

	def test_patch_does_nothing_without_custom_rules(self):
		frappe.db.delete("Custom DocPerm", {"parent": DOCTYPE})
		move_contract_confirmation_to_gm.execute()
		self.assertFalse(frappe.db.exists("Custom DocPerm", {"parent": DOCTYPE}))

	def test_patch_moves_customised_rules_and_is_idempotent(self):
		from frappe.permissions import setup_custom_perms, update_permission_property

		frappe.db.delete("Custom DocPerm", {"parent": DOCTYPE})
		try:
			# A site customised before G48: the Sales Manager submits, the GM only reads.
			setup_custom_perms(DOCTYPE)
			update_permission_property(DOCTYPE, SM, 0, "submit", 1, validate=False)
			for right in ("write", "submit"):
				update_permission_property(DOCTYPE, GM, 0, right, 0, validate=False)

			move_contract_confirmation_to_gm.execute()
			move_contract_confirmation_to_gm.execute()  # a rerun changes nothing

			rows = frappe.get_all("Custom DocPerm", filters={"parent": DOCTYPE}, fields=["*"])
			self.assertTrue({"read", "write", "submit"} <= rights(rows, GM))
			self.assertNotIn("submit", rights(rows, SM))
			self.assertTrue({"read", "write", "create"} <= rights(rows, SM))
			self.assertEqual(
				len([row for row in rows if row.role == GM and not row.permlevel and not row.if_owner]), 1
			)
		finally:
			frappe.db.delete("Custom DocPerm", {"parent": DOCTYPE})
			frappe.clear_cache(doctype=DOCTYPE)
