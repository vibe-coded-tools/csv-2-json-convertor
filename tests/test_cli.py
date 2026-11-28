"""End to end runs of the command line tool."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from csv2json.cli import main, resolve_delimiter
from csv2json.convert import ConversionError

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "employees.csv"


class CliCase(unittest.TestCase):
    def run_cli(self, argv, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        saved = sys.stdin
        if stdin is not None:
            sys.stdin = io.StringIO(stdin)
        try:
            with redirect_stdout(out), redirect_stderr(err):
                code = main(argv)
        finally:
            sys.stdin = saved
        return code, out.getvalue(), err.getvalue()


class TestStdin(CliCase):
    def test_pasted_data_converts(self):
        code, out, err = self.run_cli([], stdin="first_name,age\nAda,36\n")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [{"firstName": "Ada", "age": 36}])
        self.assertIn("1 row, 2 columns, comma delimited", err)

    def test_explicit_dash_is_stdin(self):
        code, out, _ = self.run_cli(["-"], stdin="a_b\n1\n")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [{"aB": 1}])

    def test_quiet_suppresses_the_summary(self):
        _, _, err = self.run_cli(["--quiet"], stdin="a\n1\n")
        self.assertEqual(err, "")


class TestFileInput(CliCase):
    def test_sample_file(self):
        code, out, err = self.run_cli([str(SAMPLE)])
        self.assertEqual(code, 0)
        rows = json.loads(out)

        self.assertEqual(
            list(rows[0]),
            [
                "employeeId",
                "firstName",
                "lastName",
                "emailAddress",
                "httpStatusCode",
                "hireDate",
                "annualSalary",
                "isManager",
                "zipCode",
                "notes",
            ],
        )
        self.assertEqual(rows[0]["employeeId"], 1)
        self.assertEqual(rows[0]["annualSalary"], 142500.50)
        self.assertIs(rows[0]["isManager"], True)
        self.assertEqual(rows[0]["zipCode"], "02142")
        self.assertEqual(rows[0]["notes"], "Writes notes, with commas")
        self.assertIsNone(rows[1]["notes"])
        self.assertIs(rows[2]["isManager"], False)
        self.assertEqual(rows[2]["notes"], 'Said "hello" once')
        self.assertEqual(rows[3]["annualSalary"], 0)
        self.assertIsNone(rows[3]["notes"])
        self.assertEqual(len(rows), 4)
        self.assertIn("4 rows, 10 columns", err)

    def test_no_key_contains_an_underscore_or_space(self):
        _, out, _ = self.run_cli([str(SAMPLE), "--quiet"])
        for key in json.loads(out)[0]:
            self.assertNotIn("_", key)
            self.assertNotIn(" ", key)
            self.assertTrue(key[0].islower())

    def test_missing_file_reports_and_exits_nonzero(self):
        code, out, err = self.run_cli(["no-such-file.csv"])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("cannot read no-such-file.csv", err)

    def test_bom_is_stripped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bom.csv"
            path.write_text("first_name,age\nAda,36\n", encoding="utf-8-sig")
            _, out, _ = self.run_cli([str(path), "--quiet"])
        self.assertEqual(json.loads(out), [{"firstName": "Ada", "age": 36}])

    def test_latin1_encoding(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "latin1.csv"
            path.write_bytes("city\nZürich\n".encode("latin-1"))
            _, out, _ = self.run_cli([str(path), "--quiet", "--encoding", "latin-1"])
        self.assertEqual(json.loads(out), [{"city": "Zürich"}])


class TestOutputFile(CliCase):
    def test_writes_to_the_given_path(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out.json"
            code, out, _ = self.run_cli(["-o", str(path)], stdin="a\n1\n")
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), [{"a": 1}])

    def test_unwritable_path_reports_and_exits_nonzero(self):
        code, _, err = self.run_cli(["-o", "no/such/dir/out.json"], stdin="a\n1\n")
        self.assertEqual(code, 1)
        self.assertIn("cannot write", err)


class TestFlags(CliCase):
    def test_compact(self):
        _, out, _ = self.run_cli(["--compact", "--quiet"], stdin="a,b\n1,2\n")
        self.assertEqual(out, '[{"a":1,"b":2}]\n')

    def test_jsonl(self):
        _, out, _ = self.run_cli(["--jsonl", "--quiet"], stdin="a\n1\n2\n")
        self.assertEqual(out, '{"a":1}\n{"a":2}\n')

    def test_compact_and_jsonl_conflict(self):
        with self.assertRaises(SystemExit):
            self.run_cli(["--compact", "--jsonl"], stdin="a\n1\n")

    def test_pascal_case(self):
        _, out, _ = self.run_cli(["--pascal-case", "--quiet"], stdin="first_name\nAda\n")
        self.assertEqual(json.loads(out), [{"FirstName": "Ada"}])

    def test_no_infer_types(self):
        _, out, _ = self.run_cli(["--no-infer-types", "--quiet"], stdin="a,b\n1,\n")
        self.assertEqual(json.loads(out), [{"a": "1", "b": ""}])

    def test_keep_empty_strings(self):
        _, out, _ = self.run_cli(["--keep-empty-strings", "--quiet"], stdin="a\n\n")
        self.assertEqual(json.loads(out), [])

    def test_no_header(self):
        _, out, _ = self.run_cli(["--no-header", "--quiet"], stdin="Ada,36\n")
        self.assertEqual(json.loads(out), [{"column1": "Ada", "column2": 36}])

    def test_named_delimiter(self):
        _, out, err = self.run_cli(["-d", "tab", "--quiet"], stdin="a\tb\n1\t2\n")
        self.assertEqual(json.loads(out), [{"a": 1, "b": 2}])

    def test_summary_names_the_delimiter(self):
        _, _, err = self.run_cli(["-d", "semicolon"], stdin="a;b\n1;2\n")
        self.assertIn("semicolon delimited", err)

    def test_summary_reports_ragged_rows(self):
        _, _, err = self.run_cli([], stdin="a,b\n1\n1,2,3\n\n")
        self.assertIn("1 blank lines skipped", err)
        self.assertIn("1 rows padded with null", err)
        self.assertIn("1 rows had surplus cells", err)

    def test_version(self):
        with self.assertRaises(SystemExit) as caught:
            self.run_cli(["--version"])
        self.assertEqual(caught.exception.code, 0)


class TestResolveDelimiter(unittest.TestCase):
    def test_names_and_literals(self):
        self.assertEqual(resolve_delimiter("tab"), "\t")
        self.assertEqual(resolve_delimiter("TAB"), "\t")
        self.assertEqual(resolve_delimiter("\\t"), "\t")
        self.assertEqual(resolve_delimiter("semicolon"), ";")
        self.assertEqual(resolve_delimiter("|"), "|")
        self.assertIsNone(resolve_delimiter(None))

    def test_multi_character_delimiter_is_rejected(self):
        with self.assertRaises(ConversionError):
            resolve_delimiter("::")


if __name__ == "__main__":
    unittest.main()
