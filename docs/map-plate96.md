# Convert a labelled 96-well plate export before auditing

Use this offline, dependency-free Python 3.11+ converter for one explicitly
identified measurement endpoint and one experiment from a standard 96-well
CSV/TSV matrix. It produces an AssayGuard-compatible long CSV and a transparent
manifest. It never guesses biological replicates, groups, blank roles or sample
IDs from well positions.

For Excel users, the [bilingual starter workbook](../examples/AssayGuard-96well-pilot.xlsx) separates the original synthetic example from empty input sheets. Export one matrix and one well-map sheet individually to UTF-8 comma-delimited CSV, preserving values and field counts. The included example was exported using LibreOffice and independently matched the original CSV fields and expected mapping counts. Native Excel export on the user's device has not been tested. AssayGuard does not read XLSX directly.

## 1. Prepare the matrix

UTF-8 (optional BOM), comma-separated by default; specify `--delimiter tab`
for TSV. The matrix has exactly nine logical records: one header, then eight
rows. First header cell must be empty or `row` (lowercase). The other header
cells must be the exact strings 1 through 12, once each. The first cell of each
data row must be the exact uppercase letter A through H, once each.
Each data row has precisely 12 measurement cells. Labels may be shuffled;
the converter resolves by label, never position. Do not include metadata,
merged headers, summary rows, duplicate labels, or 01-style column labels.

Example (excerpt only; the actual file must contain rows A–H):

```csv
row,1,2,3,4,5,6,7,8,9,10,11,12
A,0.12,0.13,,,,,,,,,,
B,0.07,,,,,,,,,,,
```

Do not alter raw measurement strings to make the file look valid. A mapped blank,
whitespace-only cell, censored string or nonnumeric reading is retained unchanged
for the auditor to flag. The converter treats only an exactly empty cell as blank.

## 2. Prepare the explicit well map

Use UTF-8 comma-separated CSV, regardless of the matrix delimiter.
Required headers: `well,sample_id,group,technical_rep`. Optional headers:
`pair_id,exclude_reason`. Header order is arbitrary; names are exact.
A well ID must be one of A1 through H12 (not A01). Each well may occur at
most once. The experiment ID is supplied separately, and the sample ID
identifies the independently assigned experimental unit within that experiment.
Two technical readings of the same unit use the same sample ID but distinct
technical replicate IDs. A different well does not automatically mean a different
sample. Only supply a pair ID if the matching unit has been established.

```csv
well,sample_id,group,technical_rep,exclude_reason
A1,culture-01,control,1,
A2,culture-01,control,2,
B1,,,,instrument reference reading
```

Every nonblank matrix well must be either mapped or explicitly excluded. An
exclusion is a well map row with empty sample/group/technical/pair IDs and a
nonblank reason; the value and reason are preserved in the manifest. Do not
exclude a measured well merely because its outcome is inconvenient. An unlisted
exactly empty well is counted and listed as an unplanned blank. A mapped blank
is kept as a planned measurement with missing data. A well excluded from this
single-endpoint mapping is not automatically excluded from any other analysis.

## 3. Run and inspect

**Local browser (no command line conversion needed):** Start AssayGuard's existing `web/serve.py` (Windows users can use `start-windows.bat`). Open the optional 96-well converter panel. Download or prepare a matrix and the separate explicit well map. Select both files (maximum 1 MiB each), choose the matrix delimiter, enter the confirmed experiment ID, analyte and unit, check the well-map confirmation, and convert. Review all counts and download the complete manifest and long CSV. Manually select the converted CSV in the main audit panel; the converter does not alter a previous audit or confirm independence. Files are processed on the same computer.

Try the complete [synthetic matrix](../examples/plate96-matrix.csv) and [explicit well map](../examples/plate96-map.csv) first. This example contains eight retained readings, one deliberately designated instrument reference, and 87 unplanned blank wells. It represents two candidate experimental units per group, not eight independent samples; independence remains unconfirmed until separately checked.

Provide the real experiment ID, analyte name and original measurement unit.
No unit conversions, imputation, duplicate repair, or statistical calculation
are performed.

```sh
python skills/assayguard/scripts/map_plate96.py examples/plate96-matrix.csv --mapping examples/plate96-map.csv --experiment-id synthetic-run --analyte viability --unit absorbance --out-dir mapped-plate
python skills/assayguard/scripts/audit.py mapped-plate/mapped.csv
```

Use a new output directory. Existing output paths are refused. All validation
occurs before output directory creation; if a filesystem failure interrupts
writing, choose a new output directory rather than reusing the incomplete one.
Exit 0 means mapping succeeded, not that an experiment passed quality control.
Exit 1 reports invalid input or filesystem failure.

Output:
- `mapped.csv`: one retained reading per row in canonical A1–A12, B1–B12,
  … H1–H12 order, with well/source-record/source-column provenance. The original
  value is preserved, including invalid strings and missing values.
- `manifest.json`: SHA-256 of both original files and mapped CSV; supplied
  experiment/analyte/unit; all 96 wells with status, source logical record,
  source column label and one-based column index, original value, mapping record
  and output record where applicable; explicit exclusion reasons and counts.

The manifest deliberately sets `experimental_unit_confirmed` to false and is
not an audit design specification. Run the auditor separately, inspect its
provisional candidate counts, and confirm unit independence using study documents.
Link planned groups, expected repeats or reference groups only when established.
This mapping cannot identify missing whole experiments, undisclosed planned wells,
whether a reading should be excluded, or the original workbook position if
the export was already transformed. It does not perform p-values or endorse
an inference. The manifest contains measurement values and sample mapping:
keep it private where the underlying data are private. CSV contents are raw
untrusted data; do not open formula-like strings in spreadsheet software that
automatically evaluates them; use a text viewer or import them as text.
