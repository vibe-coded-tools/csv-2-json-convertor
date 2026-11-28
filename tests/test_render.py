"""JSON output shapes."""

import io
import json
import unittest

from csv2json.render import write_array, write_compact, write_lines

ROWS = [{"firstName": "Ada", "age": 36}, {"firstName": "Grace", "age": None}]


def render(writer, rows=ROWS):
    out = io.StringIO()
    count = writer(rows, out)
    return out.getvalue(), count


class TestWriteArray(unittest.TestCase):
    def test_round_trips(self):
        text, count = render(write_array)
        self.assertEqual(json.loads(text), ROWS)
        self.assertEqual(count, 2)

    def test_layout_is_indented(self):
        text, _ = render(write_array, [{"a": 1}])
        self.assertEqual(text, '[\n  {\n    "a": 1\n  }\n]\n')

    def test_empty_input(self):
        text, count = render(write_array, [])
        self.assertEqual(text, "[]\n")
        self.assertEqual(count, 0)

    def test_non_ascii_is_not_escaped(self):
        text, _ = render(write_array, [{"city": "Zürich"}])
        self.assertIn("Zürich", text)


class TestWriteCompact(unittest.TestCase):
    def test_single_line(self):
        text, count = render(write_compact)
        self.assertEqual(text.count("\n"), 1)
        self.assertEqual(json.loads(text), ROWS)
        self.assertEqual(count, 2)

    def test_empty_input(self):
        text, _ = render(write_compact, [])
        self.assertEqual(text, "[]\n")


class TestWriteLines(unittest.TestCase):
    def test_one_object_per_line(self):
        text, count = render(write_lines)
        lines = text.splitlines()
        self.assertEqual(count, 2)
        self.assertEqual([json.loads(line) for line in lines], ROWS)

    def test_empty_input(self):
        text, _ = render(write_lines, [])
        self.assertEqual(text, "")


class TestStreaming(unittest.TestCase):
    def test_rows_are_written_as_they_arrive(self):
        seen = []

        def source():
            for index in range(3):
                seen.append(index)
                yield {"a": index}

        out = io.StringIO()
        write_array(source(), out)
        self.assertEqual(seen, [0, 1, 2])
        self.assertEqual(json.loads(out.getvalue()), [{"a": 0}, {"a": 1}, {"a": 2}])


if __name__ == "__main__":
    unittest.main()
