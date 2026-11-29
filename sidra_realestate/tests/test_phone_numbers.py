# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""G49: Somaliland mobile numbers are stored as +252… on save and by the one-time patch.

The rule itself is tested without Frappe in services/tests/test_engine_phone_numbers.py.
Synthetic names and numbers only.
"""

import frappe
from frappe.tests import IntegrationTestCase

from sidra_realestate.install import ensure_contract_profiles
from sidra_realestate.patches.v0_5.set_international_phone_numbers import convert_existing
from sidra_realestate.tests.helpers import (
	BUYER,
	COMPANY,
	ensure_base_records,
	ensure_customer,
	make_scheme,
	make_unit,
	signing_values,
	unique,
)

IGNORE_TEST_RECORD_DEPENDENCIES = ["Customer", "Company", "User", "Sidra Unit", "Sidra Contract Profile"]

LOCAL = "0634123456"
INTERNATIONAL = "+252634123456"
FOREIGN = "+254712345678"
SHORT = "12345"


class TestPhoneNumbers(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_base_records()
		ensure_contract_profiles()

	def contact(self, rows, **values):
		return frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": unique("_Test Phone Contact"),
				"phone_nos": rows,
				**values,
			}
		).insert(ignore_permissions=True)

	def lead(self, **values):
		return frappe.get_doc({"doctype": "Lead", "first_name": unique("_Test Phone Lead"), **values}).insert(
			ignore_permissions=True
		)

	def kyc(self, **values):
		return frappe.get_doc(
			{
				"doctype": "Sidra Customer KYC",
				"customer": ensure_customer(unique("_Test Phone Buyer")),
				"id_type": "National ID",
				"id_number": unique("TEST"),
				"address": "_Test address, Hargeisa",
				**values,
			}
		).insert(ignore_permissions=True)

	def draft_contract(self, **values):
		unit = make_unit(unique("_T-PHN"), make_scheme("_TEST-PHN")).name
		return frappe.get_doc(
			{
				"doctype": "Sidra Sale Contract",
				"contract_type": "Installment",
				"customer": BUYER,
				"company": COMPANY,
				"signed_on": "2026-11-05",
				"contract_profile": "Profile A",
				"agreed_price": 10000,
				"units": [{"unit": unit, "allocated_price": 10000}],
				**signing_values(),
				**values,
			}
		).insert(ignore_permissions=True)

	# ------------------------------------------------------------ on save
	def test_lead_local_number_converted_others_kept(self):
		lead = self.lead(mobile_no=LOCAL, phone=FOREIGN, whatsapp_no=SHORT)
		lead.reload()
		self.assertEqual((lead.mobile_no, lead.phone), (INTERNATIONAL, FOREIGN))
		if lead.meta.get_field("whatsapp_no"):
			self.assertEqual(lead.whatsapp_no, SHORT)

	def test_customer_mobile_converted(self):
		name = ensure_customer(unique("_Test Phone Customer"))
		customer = frappe.get_doc("Customer", name)
		customer.mobile_no = "063 412 3456"
		customer.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value("Customer", name, "mobile_no"), INTERNATIONAL)

	def test_contact_rows_and_primary_fields_stay_consistent(self):
		contact = self.contact(
			[
				{"phone": LOCAL, "is_primary_mobile_no": 1},
				{"phone": "0712345678", "is_primary_phone": 1},
				{"phone": FOREIGN},
				{"phone": SHORT},
			]
		)
		contact.reload()
		self.assertEqual(
			[row.phone for row in contact.phone_nos],
			[INTERNATIONAL, "+252712345678", FOREIGN, SHORT],
		)
		self.assertEqual((contact.mobile_no, contact.phone), (INTERNATIONAL, "+252712345678"))
		primary = {row.phone for row in contact.phone_nos if row.is_primary_mobile_no}
		self.assertEqual(primary, {contact.mobile_no})

	def test_contact_unconvertible_primary_saved_as_typed(self):
		contact = self.contact([{"phone": SHORT, "is_primary_mobile_no": 1}])
		contact.reload()
		self.assertEqual((contact.phone_nos[0].phone, contact.mobile_no), (SHORT, SHORT))

	def test_kyc_phones(self):
		kyc = self.kyc(phone=LOCAL, guarantor_name="_Test Guarantor", guarantor_phone=FOREIGN)
		kyc.reload()
		self.assertEqual((kyc.phone, kyc.guarantor_phone), (INTERNATIONAL, FOREIGN))

	def test_contract_agent_and_party_phones(self):
		contract = self.draft_contract(buyer_agent_name="_Test Agent", buyer_agent_phone=LOCAL)
		contract.reload()
		self.assertEqual(contract.buyer_agent_phone, INTERNATIONAL)
		# signing_values() types them as "+252 63 000 000n".
		self.assertEqual(
			[row.phone for row in contract.parties],
			["+252630000001", "+252630000002", "+252630000003", "+252630000004"],
		)

	# ------------------------------------------------------------ existing records (patch)
	def test_patch_converts_existing_values_and_is_idempotent(self):
		lead = self.lead()
		contact = self.contact([{"phone": INTERNATIONAL, "is_primary_mobile_no": 1}, {"phone": FOREIGN}])
		kyc = self.kyc(phone=INTERNATIONAL)
		row = contact.phone_nos[0].name
		# Values saved before G49 (written without document events, as old records are).
		frappe.db.set_value("Lead", lead.name, {"mobile_no": LOCAL, "phone": SHORT}, update_modified=False)
		frappe.db.set_value("Contact", contact.name, "mobile_no", LOCAL, update_modified=False)
		frappe.db.set_value("Contact Phone", row, "phone", LOCAL, update_modified=False)
		frappe.db.set_value("Sidra Customer KYC", kyc.name, "phone", "00252634123456", update_modified=False)
		modified = frappe.db.get_value("Lead", lead.name, "modified")

		summary = convert_existing()

		self.assertEqual(
			frappe.db.get_value("Lead", lead.name, ["mobile_no", "phone"]), (INTERNATIONAL, SHORT)
		)
		self.assertEqual(frappe.db.get_value("Contact", contact.name, "mobile_no"), INTERNATIONAL)
		self.assertEqual(frappe.db.get_value("Contact Phone", row, "phone"), INTERNATIONAL)
		self.assertEqual(frappe.db.get_value("Sidra Customer KYC", kyc.name, "phone"), INTERNATIONAL)
		self.assertEqual(frappe.db.get_value("Lead", lead.name, "modified"), modified)
		self.assertIn((lead.name, "phone"), summary["Lead"]["review"])
		self.assertNotIn((contact.name, "phone_nos.phone"), summary["Contact"]["review"])  # +254 kept
		self.assertGreaterEqual(summary["Lead"]["converted"], 1)
		self.assertGreaterEqual(summary["Contact"]["converted"], 2)

		again = convert_existing()
		self.assertEqual(sum(counts["converted"] for counts in again.values()), 0)
		self.assertEqual(
			frappe.db.get_value("Lead", lead.name, ["mobile_no", "phone"]), (INTERNATIONAL, SHORT)
		)

	def test_patch_leaves_signed_contracts_as_signed(self):
		draft = self.draft_contract(buyer_agent_name="_Test Agent")
		signed = self.draft_contract(buyer_agent_name="_Test Agent")
		for name in (draft.name, signed.name):
			frappe.db.set_value(
				"Sidra Sale Contract", name, "buyer_agent_phone", LOCAL, update_modified=False
			)
		# A confirmed contract is frozen: simulate one saved before G49.
		frappe.db.set_value("Sidra Sale Contract", signed.name, "docstatus", 1, update_modified=False)
		party = signed.parties[0].name
		frappe.db.set_value("Sidra Contract Party", party, "phone", LOCAL, update_modified=False)

		convert_existing()

		self.assertEqual(
			frappe.db.get_value("Sidra Sale Contract", draft.name, "buyer_agent_phone"), INTERNATIONAL
		)
		self.assertEqual(frappe.db.get_value("Sidra Sale Contract", signed.name, "buyer_agent_phone"), LOCAL)
		self.assertEqual(frappe.db.get_value("Sidra Contract Party", party, "phone"), LOCAL)
