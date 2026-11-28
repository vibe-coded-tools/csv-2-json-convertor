"""Cell text to JSON value inference."""

import unittest

from csv2json.values import convert_row, to_json_value


class TestNumbers(unittest.TestCase):
    def test_integers(self):
        self.assertEqual(to_json_value("42"), 42)
        self.assertEqual(to_json_value("-7"), -7)
        self.assertEqual(to_json_value("0"), 0)

    def test_decimals(self):
        self.assertEqual(to_json_value("142500.50"), 142500.5)
        self.assertEqual(to_json_value("-0.5"), -0.5)
        self.assertEqual(to_json_value("1e3"), 1000.0)

    def test_surrounding_whitespace_is_ignored(self):
        self.assertEqual(to_json_value("  42  "), 42)

    def test_zero_padded_identifiers_stay_text(self):
        self.assertEqual(to_json_value("02142"), "02142")
        self.assertEqual(to_json_value("007"), "007")

    def test_non_canonical_spellings_stay_text(self):
        for cell in ("+5", "-0", "1,000", "42 ducks", "1_000", "0x1f", ".5", "5."):
            with self.subTest(cell=cell):
                self.assertEqual(to_json_value(cell), cell)

    def test_long_digit_runs_stay_text(self):
        card = "4111111111111111"
        self.assertEqual(to_json_value(card), card)
        self.assertEqual(to_json_value("+15551234567"), "+15551234567")

    def test_fifteen_digits_still_convert(self):
        self.assertEqual(to_json_value("123456789012345"), 123456789012345)

    def test_infinities_stay_text(self):
        self.assertEqual(to_json_value("1e400"), "1e400")
        self.assertEqual(to_json_value("Infinity"), "Infinity")
        self.assertEqual(to_json_value("NaN"), "NaN")


class TestBooleansAndNulls(unittest.TestCase):
    def test_booleans_in_any_case(self):
        self.assertIs(to_json_value("true"), True)
        self.assertIs(to_json_value("TRUE"), True)
        self.assertIs(to_json_value("False"), False)

    def test_booleanish_words_stay_text(self):
        for cell in ("yes", "no", "Y", "1.0"):
            with self.subTest(cell=cell):
                self.assertNotIsInstance(to_json_value(cell), bool)

    def test_null_words(self):
        for cell in ("null", "NULL", "N/A", "none", "nil"):
            with self.subTest(cell=cell):
                self.assertIsNone(to_json_value(cell))

    def test_empty_cell(self):
        self.assertIsNone(to_json_value(""))
        self.assertIsNone(to_json_value("   "))

    def test_empty_cell_kept_as_string(self):
        self.assertEqual(to_json_value("", empty_as_null=False), "")
        self.assertEqual(to_json_value("  ", empty_as_null=False), "  ")


class TestText(unittest.TestCase):
    def test_text_keeps_its_original_spelling(self):
        self.assertEqual(to_json_value("  Ada Lovelace  "), "  Ada Lovelace  ")
        self.assertEqual(to_json_value("2021-03-01"), "2021-03-01")


class TestConvertRow(unittest.TestCase):
    def test_pairs_keys_with_cells(self):
        self.assertEqual(
            convert_row(["a", "b"], ["1", "x"]),
            {"a": 1, "b": "x"},
        )

    def test_short_row_is_padded_with_null(self):
        self.assertEqual(convert_row(["a", "b", "c"], ["1"]), {"a": 1, "b": None, "c": None})

    def test_surplus_cells_are_left_to_the_caller(self):
        self.assertEqual(convert_row(["a"], ["1", "2"]), {"a": 1})

    def test_inference_can_be_turned_off(self):
        self.assertEqual(
            convert_row(["a", "b"], ["1", ""], infer_types=False),
            {"a": "1", "b": ""},
        )


if __name__ == "__main__":
    unittest.main()
