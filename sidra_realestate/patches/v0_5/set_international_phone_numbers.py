# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Decision G49 (29 Nov 2026): store existing Somaliland mobile numbers as +252….

One-time and idempotent: a value already in +252 form, or one the rule cannot convert, is left
as it is, so a rerun changes nothing. Values are written with `frappe.db.set_value(...,
update_modified=False)`, so no document events, notifications or Version rows are created.
Records are read in batches by name, so large tables are safe.

The summary printed at the end gives, per DocType, how many values were converted and the record
name and field of every value left for review. Phone numbers themselves are never printed.
Originals are not kept (docs/PHONE-NUMBERS_v0.1.md §5).

Submitted and cancelled records of a submittable DocType (signed Sidra Sale Contracts and their
party rows) are frozen and are not rewritten; only drafts are converted.
"""

import frappe

from sidra_realestate.phone_hooks import PHONE_FIELDS, present_fields, present_tables
from sidra_realestate.services.phone_numbers import normalise_phone

BATCH = 500


def execute():
	print_summary(convert_existing())


def convert_existing() -> dict:
	"""{DocType: {"converted": int, "review": [(record, field), ...]}} for every DocType covered."""
	summary = {}
	for doctype, spec in PHONE_FIELDS.items():
		if not frappe.db.table_exists(doctype):
			continue
		meta = frappe.get_meta(doctype)
		fields = [f for f in present_fields(meta, spec["fields"]) if frappe.db.has_column(doctype, f)]
		counts = summary.setdefault(doctype, {"converted": 0, "review": []})
		drafts_only = bool(meta.is_submittable)  # signed records stay exactly as signed
		if fields:
			_convert_table(doctype, fields, counts, drafts_only=drafts_only)
		for table, (child, child_fields) in present_tables(meta, spec.get("tables", {})).items():
			child_fields = [f for f in child_fields if frappe.db.has_column(child, f)]
			if child_fields:
				_convert_table(
					child,
					child_fields,
					counts,
					parenttype=doctype,
					parentfield=table,
					drafts_only=drafts_only,
				)
	return summary


def _convert_table(doctype, fields, counts, parenttype=None, parentfield=None, drafts_only=False):
	"""Convert `fields` of `doctype` in batches; child rows are reported as parent + `table.field`.

	With `drafts_only`, only draft records (or child rows of draft parents) are touched.
	"""
	table = frappe.qb.DocType(doctype)
	parent_table = frappe.qb.DocType(parenttype) if parenttype else None
	columns = [table.name, *(table[f] for f in fields)]
	if parenttype:
		columns.append(table.parent)
	last = ""
	while True:
		query = frappe.qb.from_(table).select(*columns).where(table.name > last)
		if parenttype:
			query = query.where(table.parenttype == parenttype).where(table.parentfield == parentfield)
			if drafts_only:
				drafts = (
					frappe.qb.from_(parent_table).select(parent_table.name).where(parent_table.docstatus == 0)
				)
				query = query.where(table.parent.isin(drafts))
		elif drafts_only:
			query = query.where(table.docstatus == 0)
		rows = query.orderby(table.name).limit(BATCH).run(as_dict=True)
		if not rows:
			return
		for row in rows:
			changes = {}
			for field in fields:
				result = normalise_phone(row.get(field))
				if result.changed:
					changes[field] = result.value
				elif result.needs_review:
					label = f"{parentfield}.{field}" if parenttype else field
					counts["review"].append((row.parent if parenttype else row.name, label))
			if changes:
				frappe.db.set_value(doctype, row.name, changes, update_modified=False)
				counts["converted"] += len(changes)
		last = rows[-1].name


def print_summary(summary):
	print("G49 phone numbers: converted to +252 / left unchanged for review")
	for doctype, counts in summary.items():
		print(f"  {doctype}: {counts['converted']} converted, {len(counts['review'])} for review")
		for name, field in counts["review"]:
			print(f"    review: {doctype} {name} ({field})")
