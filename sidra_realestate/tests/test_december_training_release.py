"""Exercise the release's actual house and milestone flows with ordinary role accounts."""

import json
import runpy
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import frappe
from frappe.tests import IntegrationTestCase

from sidra_realestate.api.test_payment_notices import (
	FINANCE,
	GM,
	REPORTER,
	WALLET,
	PaymentNoticeFixtures,
)
from sidra_realestate.tests.helpers import BUYER, COMPANY, PROJECT_MANAGER, unique


class TestTrainingCutover(TestCase):
	def test_recovery_on_either_side_of_directory_switch(self):
		folder = Path(__file__).resolve().parents[2] / "deploy/training_release"
		subprocess.run(["bash", "-n", str(folder / "deploy.sh")], check=True)
		with patch("pwd.getpwnam", return_value=Mock()):
			release = runpy.run_path(str(folder / "release.py"))
		environment = release["restore_previous"].__globals__
		with TemporaryDirectory() as location:
			base = Path(location)
			active, old, state = base / "site", base / "previous", base / "journal.json"
			active.mkdir()
			old.mkdir()
			for swapped in (False, True):
				previous = {"db_name": "original"}
				training = {release["MARK"]: "candidate"}
				release["save"](active / "site_config.json", training if swapped else previous)
				release["save"](old / "site_config.json", previous if swapped else training)
				release["save"](state, dict(id="candidate", previous=str(old), services=[]))
				with patch.dict(environment, TARGET=active, health=Mock(), start=Mock()):
					release["restore_previous"](state)
				self.assertEqual(json.loads((active / "site_config.json").read_text()), previous)
				self.assertEqual(json.loads(state.read_text())["status"], "rolled-back")


class TestDecemberTrainingRelease(PaymentNoticeFixtures, IntegrationTestCase):
	def test_sale_stage_receipt_and_gm_draft(self):
		module = Path(__file__).resolve().parents[2] / "deploy/training_release/seed.py"
		api = runpy.run_path(str(module))
		api["document"].__globals__["COMPANY"] = COMPANY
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
			notice = api["intake"](house, sale, users, self.day, 1)
			self.assertEqual(frappe.db.get_value("Sidra Payment Notice", notice, "status"), "Reported")
			notice = api["intake"](job, phase, users, self.day, 2)
			self.assertEqual(frappe.db.get_value("Sidra Payment Notice", notice, "status"), "Confirmed")
