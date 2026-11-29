"""Pure tests for the +252 phone rule (decision G49). No Frappe needed. Synthetic numbers only."""

import unittest

from sidra_realestate.services.phone_numbers import (
	CONVERTED,
	EMPTY,
	INTERNATIONAL,
	OTHER_COUNTRY,
	REVIEW,
	normalise_phone,
)

TARGET = "+252634123456"


class TestConverted(unittest.TestCase):
	def test_local_forms_become_international(self):
		for raw in (
			"0634123456",
			"634123456",
			"252634123456",
			"00252634123456",
			"+252 63 412 3456",
			"+252-63-412-3456",
			"(063) 412.3456",
			"063 412 3456",
			" +252634123456 ",
		):
			with self.subTest(raw=raw):
				result = normalise_phone(raw)
				self.assertEqual(result, (TARGET, True, CONVERTED))
				self.assertFalse(result.needs_review)

	def test_mobile_ranges_6_7_9(self):
		self.assertEqual(normalise_phone("0712345678").value, "+252712345678")
		self.assertEqual(normalise_phone("907123456").value, "+252907123456")

	def test_result_is_stable(self):
		once = normalise_phone("0634123456").value
		self.assertEqual(normalise_phone(once), (once, False, INTERNATIONAL))


class TestUnchanged(unittest.TestCase):
	def test_already_international(self):
		self.assertEqual(normalise_phone(TARGET), (TARGET, False, INTERNATIONAL))

	def test_empty(self):
		for raw in (None, "", "   "):
			with self.subTest(raw=raw):
				result = normalise_phone(raw)
				self.assertEqual((result.value, result.changed, result.status), (raw, False, EMPTY))
				self.assertFalse(result.needs_review)

	def test_other_country_codes_are_kept(self):
		for raw in ("+254712345678", "+971 50 123 4567", "+44 20 7946 0000"):
			with self.subTest(raw=raw):
				self.assertEqual(normalise_phone(raw), (raw, False, OTHER_COUNTRY))

	def test_not_recognised_left_for_review(self):
		for raw in (
			"12345",  # too short
			"06341234567",  # too long
			"063412345",  # 0 + 8 digits
			"0234123456",  # not a mobile range (landline)
			"+252234123456",  # +252 but not a mobile range
			"252534123456",
			"+2520634123456",  # trunk 0 after the country code: not guessed
			"0063 412 3456",
			"00971501234567",  # other country without +: not guessed
			"063-ABC-3456",  # letters
			"0634123456 ext 2",
			"+252 63 1",
			"063412345６",  # non-ASCII digit
			"+",
			"++252634123456",
		):
			with self.subTest(raw=raw):
				result = normalise_phone(raw)
				self.assertEqual(result, (raw, False, REVIEW))
				self.assertTrue(result.needs_review)

	def test_never_changes_what_it_does_not_convert(self):
		for raw in ("+254712345678", "12345", "0234123456", None, ""):
			with self.subTest(raw=raw):
				result = normalise_phone(raw)
				self.assertIs(result.value, raw)
				self.assertFalse(result.changed)


if __name__ == "__main__":
	unittest.main()
