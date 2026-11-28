"""Reading delimited text into JSON objects."""

import io
import unittest

from csv2json.convert import Options, convert, convert_text, sniff_delimiter


def rows_of(text, options=None):
    rows, report = convert(io.StringIO(text, newline=""), options)
    return list(rows), report


class TestSniffDelimiter(unittest.TestCase):
    def test_guesses_each_candidate(self):
        cases = {
            "a,b\n1,2\n": ",",
            "a;b\n1;2\n": ";",
            "a\tb\n1\t2\n": "\t",
            "a|b\n1|2\n": "|",
        }
        for text, delimiter in cases.items():
            with self.subTest(delimiter=delimiter):
                self.assertEqual(sniff_delimiter(text), delimiter)

    def test_falls_back_when_there_is_nothing_to_guess(self):
        self.assertEqual(sniff_delimiter("name\nAda\n"), ",")
        self.assertEqual(sniff_delimiter(""), ",")


class TestConvert(unittest.TestCase):
    def test_header_becomes_camel_case_keys(self):
        rows, report = rows_of("first_name,LAST NAME\nAda,Lovelace\n")
        self.assertEqual(rows, [{"firstName": "Ada", "lastName": "Lovelace"}])
        self.assertEqual(report.keys, ["firstName", "lastName"])

    def test_report_is_filled_before_iteration(self):
        rows, report = convert(io.StringIO("a_b,c_d\n1,2\n", newline=""))
        self.assertEqual(report.keys, ["aB", "cD"])
        self.assertEqual(report.rows, 0)
        list(rows)
        self.assertEqual(report.rows, 1)

    def test_quoted_fields_with_delimiters_and_quotes(self):
        rows, _ = rows_of('a,b\n"x, y","say ""hi"""\n')
        self.assertEqual(rows, [{"a": "x, y", "b": 'say "hi"'}])

    def test_quoted_newline_inside_a_field(self):
        rows, _ = rows_of('a,b\n"line1\nline2",2\n')
        self.assertEqual(rows, [{"a": "line1\nline2", "b": 2}])

    def test_blank_lines_are_skipped_and_counted(self):
        rows, report = rows_of("a,b\n1,2\n\n\n3,4\n")
        self.assertEqual(len(rows), 2)
        self.assertEqual(report.blank_rows, 2)

    def test_short_row_is_padded_and_counted(self):
        rows, report = rows_of("a,b,c\n1\n")
        self.assertEqual(rows, [{"a": 1, "b": None, "c": None}])
        self.assertEqual(report.short_rows, 1)

    def test_surplus_cells_are_preserved_under_extra_values(self):
        rows, report = rows_of("a,b\n1,2,3,4\n")
        self.assertEqual(rows, [{"a": 1, "b": 2, "extraValues": ["3", "4"]}])
        self.assertEqual(report.long_rows, 1)

    def test_extra_values_dodges_a_real_column_of_that_name(self):
        rows, _ = rows_of("extra values,b\n1,2,3\n")
        self.assertEqual(rows, [{"extraValues": 1, "b": 2, "extraValues2": ["3"]}])

    def test_empty_input(self):
        rows, report = rows_of("")
        self.assertEqual(rows, [])
        self.assertEqual(report.keys, [])

    def test_header_only_input(self):
        rows, report = rows_of("a,b\n")
        self.assertEqual(rows, [])
        self.assertEqual(report.keys, ["a", "b"])

    def test_single_column_input(self):
        rows, _ = rows_of("full name\nAda Lovelace\n")
        self.assertEqual(rows, [{"fullName": "Ada Lovelace"}])

    def test_bare_newlines_are_accepted(self):
        rows, _ = rows_of("a,b\r\n1,2\r\n")
        self.assertEqual(rows, [{"a": 1, "b": 2}])

    def test_file_longer_than_the_sniff_window(self):
        body = "".join(f"{i},x\n" for i in range(100))
        rows, report = rows_of("a,b\n" + body)
        self.assertEqual(len(rows), 100)
        self.assertEqual(rows[-1], {"a": 99, "b": "x"})


class TestOptions(unittest.TestCase):
    def test_explicit_delimiter_overrides_the_guess(self):
        rows, report = rows_of("a;b\n1;2\n", Options(delimiter=";"))
        self.assertEqual(rows, [{"a": 1, "b": 2}])
        self.assertEqual(report.delimiter, ";")

    def test_tab_separated_values(self):
        rows, _ = rows_of("first_name\tage\nAda\t36\n", Options(delimiter="\t"))
        self.assertEqual(rows, [{"firstName": "Ada", "age": 36}])

    def test_no_header_names_columns_by_position(self):
        rows, report = rows_of("Ada,36\nGrace,45\n", Options(has_header=False))
        self.assertEqual(report.keys, ["column1", "column2"])
        self.assertEqual(rows[0], {"column1": "Ada", "column2": 36})
        self.assertEqual(len(rows), 2)

    def test_pascal_case(self):
        rows, _ = rows_of("first_name\nAda\n", Options(pascal_case=True))
        self.assertEqual(rows, [{"FirstName": "Ada"}])

    def test_pascal_case_extra_values(self):
        rows, _ = rows_of("a\n1,2\n", Options(pascal_case=True))
        self.assertEqual(rows, [{"A": 1, "ExtraValues": ["2"]}])

    def test_inference_off_keeps_strings(self):
        rows, _ = rows_of("a,b\n1,true\n", Options(infer_types=False))
        self.assertEqual(rows, [{"a": "1", "b": "true"}])

    def test_empty_cells_kept_as_strings(self):
        rows, _ = rows_of("a,b\n,2\n", Options(empty_as_null=False))
        self.assertEqual(rows, [{"a": "", "b": 2}])


class TestConvertText(unittest.TestCase):
    def test_returns_a_list(self):
        self.assertEqual(convert_text("a,b\n1,2\n"), [{"a": 1, "b": 2}])


if __name__ == "__main__":
    unittest.main()
