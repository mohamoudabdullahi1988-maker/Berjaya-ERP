# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Standard construction materials: bought stock items, never sold, added only when missing."""

import frappe
from frappe.tests import IntegrationTestCase

from sidra_realestate.services.construction_catalogue import GROUPS, ITEMS, PARENT_GROUP
from sidra_realestate.services.construction_materials import ensure_construction_materials
from sidra_realestate.tests.helpers import ensure_base_records


class TestConstructionMaterials(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_base_records()
		ensure_construction_materials()

	def test_every_material_is_a_bought_stock_item(self):
		for code, name, group, uom in ITEMS:
			item = frappe.db.get_value(
				"Item",
				code,
				[
					"item_name",
					"item_group",
					"stock_uom",
					"is_stock_item",
					"is_purchase_item",
					"is_sales_item",
				],
				as_dict=True,
			)
			self.assertIsNotNone(item, code)
			self.assertEqual((item.item_name, item.item_group, item.stock_uom), (name, group, uom), code)
			self.assertEqual((item.is_stock_item, item.is_purchase_item, item.is_sales_item), (1, 1, 0), code)

	def test_groups_sit_under_construction_materials(self):
		self.assertTrue(frappe.db.get_value("Item Group", PARENT_GROUP, "is_group"))
		for group in GROUPS:
			self.assertEqual(frappe.db.get_value("Item Group", group, "parent_item_group"), PARENT_GROUP)

	def test_no_price_or_stock_is_created(self):
		codes = [code for code, *_ in ITEMS]
		self.assertFalse(frappe.get_all("Item Price", filters={"item_code": ["in", codes]}, limit=1))
		self.assertFalse(frappe.get_all("Stock Ledger Entry", filters={"item_code": ["in", codes]}, limit=1))
		self.assertFalse(
			frappe.get_all("Bin", filters={"item_code": ["in", codes], "actual_qty": ["!=", 0]}, limit=1)
		)

	def test_a_rerun_keeps_management_changes(self):
		code = ITEMS[0][0]
		before = frappe.db.get_value("Item", code, ["item_name", "disabled"])
		frappe.db.set_value("Item", code, {"item_name": "_Test renamed cement", "disabled": 1})
		try:
			created = ensure_construction_materials()
			self.assertEqual(created, {"uoms": [], "groups": [], "items": []})
			self.assertEqual(
				frappe.db.get_value("Item", code, ["item_name", "disabled"]), ("_Test renamed cement", 1)
			)
		finally:
			frappe.db.set_value("Item", code, {"item_name": before[0], "disabled": before[1]})
