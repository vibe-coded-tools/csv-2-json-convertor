# csv-2-json-convertor

Converts CSV data into JSON, naming every key in camelCase.

Point it at a file or pipe the data in. Column names arrive in whatever shape
the spreadsheet left them (`employee_id`, `First Name`, `HTTPStatusCode`) and
come out as JSON keys a program can use (`employeeId`, `firstName`,
`httpStatusCode`), with no underscores, spaces or punctuation left behind.

## Requirements

Python 3.10 or newer. No third-party packages.

## Usage

No install needed:

```sh
cd csv-2-json-convertor
python3 -m csv2json samples/employees.csv -o employees.json
```

Or put the wrapper on your `PATH`:

```sh
./bin/csv-2-json-convertor data.csv -o data.json
```

With no file argument it reads standard input, so pasted or piped data works:

```sh
pbpaste | csv-2-json-convertor
psql -c 'copy (select * from orders) to stdout csv header' | csv-2-json-convertor
```

A summary goes to standard error, so it stays out of the JSON even when the
output is piped:

```
4 rows, 10 columns, comma delimited
```

## How column names become keys

Words are found first, then re-cased. Punctuation, whitespace and underscores
separate words. Inside a run of characters, a boundary falls on a case change,
on a letter/digit change, and before the last capital of an acronym that runs
into a word.

| Column name | Key |
|---|---|
| `employee_id` | `employeeId` |
| `First Name` | `firstName` |
| `LAST NAME` | `lastName` |
| `annual salary` | `annualSalary` |
| `HTTPStatusCode` | `httpStatusCode` |
| `customerID` | `customerId` |
| `order.total` | `orderTotal` |
| `Q1 revenue` | `q1Revenue` |
| `año_total` | `añoTotal` |
| `firstName` | `firstName` |

Four consequences worth knowing:

- Every spelling of a column lands on the same key, so `first_name`,
  `First Name` and `firstName` are interchangeable, and running the tool on its
  own output changes nothing.
- Acronyms fold like ordinary words: `ID` becomes `Id`, not `ID`.
- A blank or unusable header (`""`, `"***"`) falls back to its position:
  `column3` for the third column.
- Two columns that collapse to the same key are numbered in column order:
  `firstName`, `firstName2`.

`--pascal-case` capitalises the first word too, giving `FirstName`.

## How cell values become JSON values

Everything in a CSV file is text, so `42` and `"42"` look identical on disk.
Values are converted to the JSON type a reader almost certainly wants:

| Cell | Value |
|---|---|
| `42`, `-7`, `0` | number |
| `142500.50`, `1e3` | number |
| `true`, `TRUE`, `False` | boolean |
| `null`, `NULL`, `N/A`, `none`, `nil` | `null` |
| empty cell | `null` |
| anything else | string |

The conversions that would quietly corrupt data are refused, and those cells
stay strings:

- zero-padded identifiers: `02142`, `007`;
- integers longer than 15 digits, which lose precision in any consumer that
  parses JSON numbers into a double: `4111111111111111`;
- spellings that would not survive a round trip: `+5`, `-0`, `1,000`, `1_000`,
  `.5`, `0x1f`;
- values that are not finite: `1e400`, `NaN`, `Infinity`.

Dates are left as strings, since JSON has no date type and the original text is
the only lossless form.

Two escape hatches: `--no-infer-types` keeps every value as a string, and
`--keep-empty-strings` renders an empty cell as `""` instead of `null`.

What inference cannot do is read intent. A zip code of `23666` has nothing to
distinguish it from the number 23666, so it converts; `02142` does not. If a
column must stay text, use `--no-infer-types`.

## Messy input

Real exports are rarely clean, so the awkward cases have defined answers
rather than crashes:

- **Delimiter.** Guessed from the first 20 lines between comma, semicolon, tab
  and pipe. `--delimiter` overrides it and accepts `tab`, `comma`,
  `semicolon`, `pipe` or a literal character.
- **Quoting.** Standard CSV quoting, so delimiters, doubled quotes and
  newlines inside a quoted field all survive.
- **Blank lines.** Skipped, and counted in the summary.
- **Short rows.** Missing columns become `null`, which keeps every object the
  same shape.
- **Long rows.** Cells past the last header column are kept as a list under
  `extraValues`, so nothing is silently dropped.
- **Encoding.** UTF-8 with an optional BOM by default; `--encoding` takes
  anything Python knows.
- **No header row.** `--no-header` treats the first line as data and names the
  columns `column1`, `column2`, and so on.

## Output shapes

The default is an indented array. For large files or shell pipelines:

| Flag | Output |
|---|---|
| *(none)* | indented JSON array |
| `--compact` | the whole array on one line |
| `--jsonl` | one JSON object per line (JSON Lines) |

Rows are converted and written one at a time, so memory stays flat no matter
how large the file is, and `--jsonl` output starts flowing immediately:

```sh
csv-2-json-convertor huge.csv --jsonl --quiet | head -5
```

## Use as a library

```python
from csv2json import Options, convert, convert_text

convert_text("first_name,age\nAda,36\n")
# [{'firstName': 'Ada', 'age': 36}]

convert_text("a;b\n1;2\n", Options(delimiter=";", infer_types=False))
# [{'a': '1', 'b': '2'}]
```

`convert(stream, options)` returns an iterator of rows plus a report holding
the keys, the delimiter and the row counts, for streaming a file too large to
hold in memory.

## Sample

`samples/employees.csv` collects the awkward cases in one small file: mixed
header styles, an acronym, a quoted comma, escaped quotes, a zero-padded zip
code, an empty cell and a literal `NULL`. `samples/expected-output.json` is
what the tool makes of it.

## Development

```sh
python3 -m unittest discover
```

94 tests, no third-party packages needed.
