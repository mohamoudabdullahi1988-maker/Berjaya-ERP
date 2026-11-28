# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Standard construction materials as ERPNext Items (docs/CONSTRUCTION-MATERIALS_v0.1.md).

Runs on install and every migrate and only adds what is missing: the units, the
*Construction Materials* item groups and the items of `construction_catalogue.ITEMS`.
An existing record is never changed, so an item that management renamed, re-priced or
disabled stays as they left it. To retire a material, disable the Item; do not delete it,
or the next migrate adds it again.

Each material is a stock item that is bought and not sold, so it can be requested for and
moved to a house's site store (G42) and used there. No price, valuation rate, opening stock
or ledger entry is created; stock moves that post to the ledger stay refused until Finance
approves the stock accounts.
"""

import frappe

from sidra_realestate.services.construction_catalogue import GROUPS, ITEMS, PARENT_GROUP, UOMS

ROOT_GROUP = "All Item Groups"


def ensure_construction_materials():
	"""Create the missing units, groups and items; return what was created."""
	if not frappe.db.exists("Item Group", ROOT_GROUP):
		return None  # ERPNext's setup wizard has not run yet; the next migrate does this
	created = {"uoms": [], "groups": [], "items": []}
	for uom, whole in UOMS.items():
		if not frappe.db.exists("UOM", uom):
			frappe.get_doc({"doctype": "UOM", "uom_name": uom, "must_be_whole_number": int(whole)}).insert(
				ignore_permissions=True
			)
			created["uoms"].append(uom)
	if _ensure_group(PARENT_GROUP, ROOT_GROUP, is_group=1):
		created["groups"].append(PARENT_GROUP)
	for group in GROUPS:
		if _ensure_group(group, PARENT_GROUP):
			created["groups"].append(group)
	for code, name, group, uom in ITEMS:
		if frappe.db.exists("Item", code):
			continue
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": code,
				"item_name": name,
				"description": name,
				"item_group": group,
				"stock_uom": uom,
				"is_stock_item": 1,
				"is_purchase_item": 1,
				"is_sales_item": 0,
				"include_item_in_manufacturing": 0,
				"opening_stock": 0,
				"valuation_rate": 0,
				"standard_rate": 0,
			}
		).insert(ignore_permissions=True)
		created["items"].append(code)
	return created


def _ensure_group(name, parent, is_group=0):
	if frappe.db.exists("Item Group", name):
		return False
	frappe.get_doc(
		{"doctype": "Item Group", "item_group_name": name, "parent_item_group": parent, "is_group": is_group}
	).insert(ignore_permissions=True)
	return True
