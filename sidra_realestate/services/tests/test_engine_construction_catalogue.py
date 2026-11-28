"""Pure tests for the standard construction material list. No Frappe needed."""

import unittest

from sidra_realestate.services.construction_catalogue import (
	GROUPS,
	ITEMS,
	PARENT_GROUP,
	UOMS,
	catalogue_problems,
)


class TestConstructionCatalogue(unittest.TestCase):
	def test_the_list_can_be_created_as_given(self):
		self.assertEqual(catalogue_problems(), [])

	def test_every_group_has_materials(self):
		used = {group for _code, _name, group, _uom in ITEMS}
		self.assertEqual(used, set(GROUPS))
		self.assertNotIn(PARENT_GROUP, GROUPS)

	def test_local_market_units(self):
		units = {code: uom for code, _name, _group, uom in ITEMS}
		self.assertEqual(units["CEM-OPC-425"], "Bag")
		self.assertEqual(units["STL-REBAR-12"], "Bar")
		self.assertEqual(units["AGG-SAND-COARSE"], "Cubic Meter")
		self.assertEqual(units["BLK-HOLLOW-20"], "Nos")
		self.assertTrue(UOMS["Bag"])
		self.assertFalse(UOMS["Cubic Meter"])

	def test_problems_are_reported(self):
		rows = (
			("CEM-A", "Cement", "Cement and Binders", "Bag"),
			("CEM-A", "cement", "Cement and Binders", "Bag"),
			("XYZ-B", "Bolt", "Cement and Binders", "Bag"),
			("CEM-C", "Lime", "Nowhere", "Bag"),
			("CEM-D", "Sand", "Cement and Binders", "Truck"),
		)
		problems = "\n".join(catalogue_problems(rows))
		self.assertIn("CEM-A: item code is listed twice", problems)
		self.assertIn("listed twice", problems)
		self.assertIn("XYZ-B: code does not start with CEM-", problems)
		self.assertIn("CEM-C: unknown group", problems)
		self.assertIn("CEM-D: unknown unit", problems)


if __name__ == "__main__":
	unittest.main()
