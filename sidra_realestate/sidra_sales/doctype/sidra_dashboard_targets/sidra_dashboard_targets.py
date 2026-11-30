# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Monthly targets for the headline figures on Berjaya Home (UX-10, 30 Nov 2026).

Until the General Manager saves this page, the placeholder numbers in services/targets.DRAFT apply
and Home marks every target as draft. Ticking "Targets confirmed" removes the draft label.
"""

from decimal import Decimal

import frappe
from frappe import _
from frappe.model.document import Document

from sidra_realestate.services.targets import DEFAULT_BAND_PCT, DRAFT

DOCTYPE = "Sidra Dashboard Targets"
FIELDS = {
	"sales_value": "sales_value_target",
	"cash_collected": "cash_collected_target",
	"overdue_balance": "overdue_balance_limit",
	"overdue_milestones": "overdue_milestones_limit",
}


class SidraDashboardTargets(Document):
	def validate(self):
		for field in (*FIELDS.values(), "amber_band_pct"):
			if (self.get(field) or 0) < 0:
				frappe.throw(_("{0} cannot be negative").format(self.meta.get_label(field)))
		if (self.amber_band_pct or 0) > 50:
			frappe.throw(_("Keep the amber band at 50% or less"))


def _stored():
	"""Saved values only (get_single_value turns a never-saved field into 0, which is not a target)."""
	return dict(frappe.db.sql("select field, value from `tabSingles` where doctype=%s", (DOCTYPE,)))


def dashboard_targets():
	"""{"targets": {metric: (kind, Decimal target)}, "band_pct": Decimal, "draft": bool}."""
	saved = _stored()
	targets = {}
	for metric, (kind, draft_value) in DRAFT.items():
		value = saved.get(FIELDS[metric])
		targets[metric] = (kind, draft_value if value in (None, "") else Decimal(str(value)))
	band = saved.get("amber_band_pct")
	return {
		"targets": targets,
		"band_pct": DEFAULT_BAND_PCT if band in (None, "") else Decimal(str(band)),
		"draft": str(saved.get("targets_confirmed") or "0") not in ("1", "1.0"),
	}
