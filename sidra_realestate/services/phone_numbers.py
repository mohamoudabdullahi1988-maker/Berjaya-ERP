# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Somaliland phone numbers in international form, +252… (decision G49; docs/PHONE-NUMBERS_v0.1.md).

WhatsApp click-to-chat and Call buttons in Berjaya only work with international numbers. One pure
rule, with no Frappe import, so it runs in the plain unit tests (`test_engine_phone_numbers.py`);
the save hooks (`sidra_realestate.phone_hooks`) and the one-time patch both call it.

The rule never guesses: a value is converted only when it is clearly a Somaliland mobile number
(national number of 9 digits starting 6, 7 or 9). Anything else is returned unchanged.
"""

import re
from typing import NamedTuple

COUNTRY_CODE = "252"
NATIONAL_LENGTH = 9
MOBILE_PREFIXES = ("6", "7", "9")

# What `normalise_phone` found.
EMPTY = "empty"  # blank: nothing to do
INTERNATIONAL = "international"  # already +252 and a mobile number, unchanged
CONVERTED = "converted"  # rewritten to +252…
OTHER_COUNTRY = "other_country"  # +<other country code>: already international, left unchanged
REVIEW = "review"  # not recognised (landline, too short/long, letters, …): left unchanged

_SEPARATORS = re.compile(r"[\s\-.()]")
_DIGITS = re.compile(r"[0-9]+", re.ASCII)
_PATTERNS = (
	re.compile(r"\+252([0-9]{9})", re.ASCII),
	re.compile(r"00252([0-9]{9})", re.ASCII),
	re.compile(r"252([0-9]{9})", re.ASCII),
	re.compile(r"0([0-9]{9})", re.ASCII),
	re.compile(r"([0-9]{9})", re.ASCII),
)
_OTHER_INTERNATIONAL = re.compile(r"\+[1-9][0-9]{6,14}", re.ASCII)


class PhoneResult(NamedTuple):
	value: str | None  # the value to store (the original when not converted)
	changed: bool  # True only when the stored value should be replaced by `value`
	status: str  # EMPTY, INTERNATIONAL, CONVERTED, OTHER_COUNTRY or REVIEW

	@property
	def needs_review(self) -> bool:
		"""Left unchanged because the rule could not tell what the number is."""
		return self.status == REVIEW


def normalise_phone(value) -> PhoneResult:
	"""Return the international form of a Somaliland mobile number, or the value unchanged.

	Spaces, dashes, dots and parentheses are ignored; a leading `+` is kept. Converted forms:
	`+252` + 9 digits, `00252` + 9 digits, `252` + 9 digits, `0` + 9 digits and 9 digits alone,
	provided the 9-digit national number starts with 6, 7 or 9.
	"""
	if value is None:
		return PhoneResult(None, False, EMPTY)
	text = str(value)
	if not text.strip():
		return PhoneResult(value, False, EMPTY)
	compact = _SEPARATORS.sub("", text)
	digits = compact[1:] if compact.startswith("+") else compact
	if not _DIGITS.fullmatch(digits):
		return PhoneResult(value, False, REVIEW)
	for pattern in _PATTERNS:
		match = pattern.fullmatch(compact)
		if match:
			national = match.group(1)
			if not national.startswith(MOBILE_PREFIXES):
				return PhoneResult(value, False, REVIEW)
			result = f"+{COUNTRY_CODE}{national}"
			if result == text:
				return PhoneResult(value, False, INTERNATIONAL)
			return PhoneResult(result, True, CONVERTED)
	if _OTHER_INTERNATIONAL.fullmatch(compact) and not compact.startswith("+" + COUNTRY_CODE):
		return PhoneResult(value, False, OTHER_COUNTRY)
	return PhoneResult(value, False, REVIEW)
