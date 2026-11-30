# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Store Somaliland phone numbers as +252… on save (decision G49; docs/PHONE-NUMBERS_v0.1.md).

`normalise_phone_fields` is the `validate` hook for every DocType in `PHONE_FIELDS`. It runs after
the DocType's own `validate` (Frappe calls the controller first), so ERPNext has already copied a
Contact's primary rows into `mobile_no` / `phone`, and a verified Sidra Customer KYC has already
been compared with its saved copy (a format-only change does not send it back to Draft).

A value the rule cannot convert is saved exactly as typed: staff are never blocked.
The one-time patch `patches.v0_5.set_international_phone_numbers` uses the same field list.
"""

import frappe
from frappe.model import table_fields

from sidra_realestate.services.phone_numbers import normalise_phone

# DocType -> plain phone fields, and {table field: phone fields of its rows}.
# Fields a site's DocType does not have are skipped.
PHONE_FIELDS = {
	"Contact": {"fields": ("mobile_no", "phone"), "tables": {"phone_nos": ("phone",)}},
	"Customer": {"fields": ("mobile_no", "phone")},
	"Lead": {"fields": ("mobile_no", "phone", "whatsapp_no")},
	"Sidra Customer KYC": {"fields": ("phone", "guarantor_phone")},
	"Sidra Sale Contract": {"fields": ("buyer_agent_phone",), "tables": {"parties": ("phone",)}},
}

# Contact keeps the primary row's number in these fields (ERPNext `Contact.set_primary`).
CONTACT_PRIMARY = {"mobile_no": "is_primary_mobile_no", "phone": "is_primary_phone"}


def present_fields(meta, fieldnames) -> list[str]:
	return [f for f in fieldnames if meta.get_field(f)]


def present_tables(meta, tables: dict) -> dict:
	"""{table field: (child DocType, phone fields it has)} for tables the DocType has."""
	found = {}
	for table, fieldnames in tables.items():
		field = meta.get_field(table)
		if not field or field.fieldtype not in table_fields:
			continue
		fields = present_fields(frappe.get_meta(field.options), fieldnames)
		if fields:
			found[table] = (field.options, fields)
	return found


def _normalise(row, fieldname):
	result = normalise_phone(row.get(fieldname))
	if result.changed:
		row.set(fieldname, result.value)


def normalise_phone_fields(doc, method=None):
	"""Convert the document's Somaliland mobile numbers to +252…; leave everything else as typed."""
	spec = PHONE_FIELDS.get(doc.doctype)
	if not spec:
		return
	for fieldname in present_fields(doc.meta, spec["fields"]):
		_normalise(doc, fieldname)
	for table, (_child, fieldnames) in present_tables(doc.meta, spec.get("tables", {})).items():
		for row in doc.get(table) or []:
			for fieldname in fieldnames:
				_normalise(row, fieldname)
	if doc.doctype == "Contact":
		keep_contact_primary(doc)


def keep_contact_primary(doc):
	"""`mobile_no` / `phone` stay equal to their primary row, as ERPNext sets them."""
	rows = doc.get("phone_nos") or []
	for fieldname, flag in CONTACT_PRIMARY.items():
		if not doc.meta.get_field(fieldname):
			continue
		primary = [row for row in rows if row.get(flag)]
		if len(primary) == 1:
			doc.set(fieldname, primary[0].phone)
