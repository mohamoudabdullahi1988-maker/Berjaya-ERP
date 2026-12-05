"""Exercise rehearsal billing and collections with the site's normal role fixtures."""

import runpy
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import frappe
from frappe.tests import IntegrationTestCase

from sidra_realestate.api.test_payment_notices import FINANCE, GM, REPORTER, WALLET, PaymentNoticeFixtures
from sidra_realestate.tests.helpers import BUYER, COMPANY, PROJECT_MANAGER, unique

SEED = Path(__file__).resolve().parents[2] / "deploy/rehearsal_training/seed.py"


class TestRehearsalManifest(IntegrationTestCase):
	def test_worker_loads_before_frappe_site_initialization(self):
		with TemporaryDirectory() as directory:
			process = subprocess.run(
				[sys.executable, "-c", "import runpy, sys; runpy.run_path(sys.argv[1])", str(SEED)],
				cwd=directory,
				capture_output=True,
				text=True,
				check=False,
			)
		self.assertEqual(process.returncode, 0, process.stderr)

	def test_manifest_round_trips_with_an_orphan_from_an_earlier_attempt(self):
		seed = runpy.run_path(str(SEED))["main"].__globals__
		seed["MANIFEST"] = f"{unique('rehearsal-manifest')}.json"
		orphan = Path(frappe.get_site_path("private", "files", seed["MANIFEST"]))
		orphan.write_bytes(b"previous attempt")
		self.addCleanup(orphan.unlink)
		report = {"cases": [{"house": "fictional-agreement"}]}
		with seed["as_user"]("Administrator"):
			self.assertIsNone(seed["load_manifest"]())
			seed["save_manifest"](report)
			self.assertEqual(seed["load_manifest"](), report)
			self.assertEqual(orphan.read_bytes(), b"previous attempt")


class TestDecemberTrainingRelease(PaymentNoticeFixtures, IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		# IntegrationTestCase rolls back the fixture's Fiscal Year but Redis keeps the cached row.
		# Register first so this runs after Frappe's class rollback.
		cls.addClassCleanup(lambda: frappe.cache.delete_key("fiscal_years"))
		super().setUpClass()

	def test_sale_stage_receipt_and_gm_draft(self):
		api = runpy.run_path(str(SEED))["main"].__globals__
		api["COMPANY"] = COMPANY
		users = dict(sales=REPORTER, finance=FINANCE, gm=GM, pm=PROJECT_MANAGER, mode=WALLET)
		key = unique("_T-BJT")
		with api["as_user"]("Administrator"):
			scheme = api["document"](
				"Sidra Scheme", scheme_code=key, scheme_name=key, company=COMPANY,
			)
			template = api["make_terms"](self.day)
			house = api["house_contract"](key+"-H", BUYER, scheme.name, users, self.day)
			draft = api["house_contract"](key+"-GM", BUYER, scheme.name, users, self.day, pending=True)
			self.assertEqual(draft.docstatus, 0)
			job = api["construction"](key+"-C", BUYER, users, self.day)
			item = self.invoice.items[0].item_code
			with api["as_user"](FINANCE):
				sale = api["house_invoice"](house, template, self.day)
				phase = api["phase_invoice"](job, item, self.day, submit=True)
			self.assertEqual(len(sale.payment_schedule), 41)
			self.assertEqual(phase.grand_total, 6000)
			self.assertIsNone(api["intake"](house, sale, users, self.day, 3))
			notice = api["intake"](job, phase, users, self.day, 2)
			self.assertEqual(frappe.db.get_value("Sidra Payment Notice", notice, "status"), "Confirmed")
			deposit = api["intake"](house, sale, users, self.day, 2)
			self.assertEqual(frappe.db.get_value("Sidra Payment Notice", deposit, "status"), "Confirmed")
			installment = api["intake"](house, sale, users, self.day, 1, installment=True)
			self.assertEqual(frappe.db.get_value("Sidra Payment Notice", installment, "amount"), 300)
