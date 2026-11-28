"""Column name to JSON key conversion."""

import unittest

from csv2json.keys import make_keys, split_words, to_camel_case, unique_key


class TestSplitWords(unittest.TestCase):
    def test_separators_are_dropped(self):
        self.assertEqual(split_words("first_name"), ["first", "name"])
        self.assertEqual(split_words("First Name"), ["First", "Name"])
        self.assertEqual(split_words("first-name"), ["first", "name"])
        self.assertEqual(split_words("order.total"), ["order", "total"])
        self.assertEqual(split_words("  spaced   out  "), ["spaced", "out"])

    def test_case_transitions_split(self):
        self.assertEqual(split_words("firstName"), ["first", "Name"])
        self.assertEqual(split_words("iPhone"), ["i", "Phone"])

    def test_acronym_keeps_its_letters_together(self):
        self.assertEqual(split_words("HTTPStatusCode"), ["HTTP", "Status", "Code"])
        self.assertEqual(split_words("customerID"), ["customer", "ID"])
        self.assertEqual(split_words("ID"), ["ID"])

    def test_digits_are_their_own_word(self):
        self.assertEqual(split_words("Q1"), ["Q", "1"])
        self.assertEqual(split_words("total2024"), ["total", "2024"])
        self.assertEqual(split_words("2024 Total"), ["2024", "Total"])

    def test_nothing_usable(self):
        self.assertEqual(split_words(""), [])
        self.assertEqual(split_words("***"), [])


class TestToCamelCase(unittest.TestCase):
    def test_spellings_of_one_column_agree(self):
        for header in ("first_name", "First Name", "FIRST-NAME", "firstName", "First  name"):
            with self.subTest(header=header):
                self.assertEqual(to_camel_case(header), "firstName")

    def test_acronyms_fold_like_words(self):
        self.assertEqual(to_camel_case("HTTPStatusCode"), "httpStatusCode")
        self.assertEqual(to_camel_case("customerID"), "customerId")

    def test_no_underscores_survive(self):
        self.assertNotIn("_", to_camel_case("a_very__long___name"))
        self.assertEqual(to_camel_case("a_very__long___name"), "aVeryLongName")

    def test_digits_stay_attached(self):
        self.assertEqual(to_camel_case("q1 revenue"), "q1Revenue")
        self.assertEqual(to_camel_case("2024 total"), "2024Total")

    def test_idempotent(self):
        once = to_camel_case("annual salary")
        self.assertEqual(to_camel_case(once), once)

    def test_pascal_case(self):
        self.assertEqual(to_camel_case("first_name", pascal=True), "FirstName")
        self.assertEqual(to_camel_case("customerID", pascal=True), "CustomerId")

    def test_non_latin_letters_are_kept(self):
        self.assertEqual(to_camel_case("año_total"), "añoTotal")

    def test_unusable_name_is_empty(self):
        self.assertEqual(to_camel_case("%%%"), "")


class TestMakeKeys(unittest.TestCase):
    def test_header_order_is_preserved(self):
        self.assertEqual(
            make_keys(["employee_id", "First Name", "LAST NAME"]),
            ["employeeId", "firstName", "lastName"],
        )

    def test_collisions_are_numbered_in_column_order(self):
        self.assertEqual(
            make_keys(["first_name", "First Name", "firstName"]),
            ["firstName", "firstName2", "firstName3"],
        )

    def test_blank_header_falls_back_to_position(self):
        self.assertEqual(make_keys(["a", "", "***"]), ["a", "column2", "column3"])

    def test_fallback_also_dodges_collisions(self):
        self.assertEqual(make_keys(["column2", ""]), ["column2", "column22"])

    def test_reserved_keys_are_avoided(self):
        self.assertEqual(make_keys(["extra_values"], reserved=["extraValues"]), ["extraValues2"])

    def test_keys_are_unique(self):
        keys = make_keys(["id", "ID", "Id", "i d"])
        self.assertEqual(len(set(keys)), 4)


class TestUniqueKey(unittest.TestCase):
    def test_free_name_is_returned_as_is(self):
        self.assertEqual(unique_key("extraValues", ["a", "b"]), "extraValues")

    def test_taken_name_is_numbered(self):
        self.assertEqual(unique_key("extraValues", ["extraValues"]), "extraValues2")


if __name__ == "__main__":
    unittest.main()
