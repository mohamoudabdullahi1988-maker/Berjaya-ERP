"""Pure rules of the Berjaya Today page (docs/TODAY-PAGE_v0.1.md).

No Frappe import, so they run in the plain unit tests (`test_engine_today.py`). The server module
`api/today.py` reads the counts under the user's permissions and assembles them with these rules.

A count the user cannot read is None and its item is left out; a panel with nothing readable is
left out. A readable zero stays zero: it tells the user there is nothing waiting.
"""

from datetime import date, timedelta

from sidra_realestate.services.quotation import GENERAL_MANAGER, SALES_MANAGER

# "Expiring soon": today and the next three days.
SOON_DAYS = 3
TASK_PREVIEW = 5
SALES_ROLES = frozenset({"Sidra Sales User", SALES_MANAGER})
FINANCE_ROLES = frozenset({"Sidra Finance Reviewer", "Accounts User", "Accounts Manager"})
PROJECT_MANAGER = "Sidra Project Manager"
# ERPNext Lead statuses that still need someone to get back to the enquirer.
OPEN_LEAD_STATUSES = ("Lead", "Open", "Replied", "Interested")
# Panels the person acts on first come first.
PANEL_ORDER = ("tasks", "approvals", "sales", "finance")


def soon_window(today: date, days: int = SOON_DAYS) -> list[str]:
	"""[today, today + days] as ISO dates, for a `between` filter."""
	return [today.isoformat(), (today + timedelta(days=days)).isoformat()]


def discount_levels(roles) -> list[str]:
	"""The discount approval levels this user may approve (services/quotation.approval_problem)."""
	roles = set(roles)
	if GENERAL_MANAGER in roles:
		return [SALES_MANAGER, GENERAL_MANAGER]
	if SALES_MANAGER in roles:
		return [SALES_MANAGER]
	return []


def shows_sales(roles) -> bool:
	return bool(SALES_ROLES & set(roles))


def shows_finance(roles) -> bool:
	return bool(FINANCE_ROLES & set(roles))


def item(key: str, label: str, count, href: str, hint: str = "") -> dict | None:
	"""One line of a panel; None when the count is unreadable (never shown as zero)."""
	if count is None or isinstance(count, bool) or not isinstance(count, int) or count < 0:
		return None
	return {"key": key, "label": label, "hint": hint, "count": count, "href": href}


def panel(key: str, title: str, summary: str, items=(), links=(), tasks=None) -> dict | None:
	"""A panel with its readable items; None when the user can read nothing in it."""
	items = [row for row in items if row]
	links = [row for row in links if row]
	if not items and not links and tasks is None:
		return None
	result = {"key": key, "title": title, "summary": summary, "items": items, "links": links}
	if tasks is not None:
		result["tasks"] = tasks
	return result


def ordered(panels) -> list[dict]:
	"""Readable panels in PANEL_ORDER; unknown keys go last, in the order given."""
	rank = {key: index for index, key in enumerate(PANEL_ORDER)}
	present = [row for row in panels if row]
	return sorted(present, key=lambda row: rank.get(row["key"], len(rank)))


def due_by(tasks, today: date) -> int:
	"""Open tasks whose date is today or earlier."""
	limit = today.isoformat()
	return sum(1 for task in tasks if task.get("date") and str(task["date"])[:10] <= limit)
