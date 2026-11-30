# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Green / amber / red for a headline figure against its target (UX-10, 30 Nov 2026). No Frappe needed.

"at_least" targets (signed sales, cash collected) are met at or above the target; "at_most" limits
(overdue balance, overdue milestones) are met at or below it. Within `band_pct` of the line is amber.
"""

from decimal import Decimal

# Placeholder numbers (Mohamoud, 30 Nov 2026: "improvise numbers for now"). Shown as draft on Home
# until Sidra management confirms them in Sidra Dashboard Targets. Monthly, USD.
DRAFT = {
	"sales_value": ("at_least", Decimal("150000")),
	"cash_collected": ("at_least", Decimal("60000")),
	"overdue_balance": ("at_most", Decimal("20000")),
	"overdue_milestones": ("at_most", Decimal("5")),
}
DEFAULT_BAND_PCT = Decimal("10")


def rag(value, target, kind, band_pct=DEFAULT_BAND_PCT):
	"""'green', 'amber' or 'red'; None when there is no value or no target."""
	if value is None or target is None:
		return None
	value, target, band = Decimal(str(value)), Decimal(str(target)), Decimal(str(band_pct)) / 100
	if kind == "at_least":
		if value >= target:
			return "green"
		return "amber" if value >= target * (1 - band) else "red"
	if kind == "at_most":
		if value <= target:
			return "green"
		return "amber" if value <= target * (1 + band) else "red"
	raise ValueError("Unknown target kind")
