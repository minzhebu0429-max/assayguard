# Bring an existing spreadsheet export without renaming all your columns

AssayGuard's auditor uses a fixed long-format CSV contract. Real lab exports often
have headers such as Batch, Sample, Condition, Repeat or Absorbance. The optional
`scripts/map_table.py` helper lets you rename these via a small, explicit mapping
rather than editing your source file or asking a model to guess.

## First time: test the included synthetic plate export

From the repository root, Python 3.11+:

```sh
python skills/assayguard/scripts/map_table.py examples/plate-export.tsv --mapping examples/plate-mapping.json --out-dir mapped-plate
python skills/assayguard/scripts/audit.py mapped-plate/mapped.csv
```

The first command creates a new directory with `mapped.csv` and `manifest.json`.
The second deliberately returns exit code 2 (independent experimental unit not
confirmed), with **four measurement records, one candidate sample per group**.
This example is synthetic. It does not establish a suitable sample size or support
any scientific conclusion. For a real study, separately confirm design and
provide a verified design JSON using the [audit schema](../skills/assayguard/references/schema.md).

## Map your own exported table

1. Keep the original workbook. Export just the relevant sheet as UTF-8 CSV or TSV
   (one observation per logical record, one header row). If the original has
   multiple tables, merged cells, or a wide plate grid, first make a separately
   documented long-form table. See [Data Carpentry's long-format explanation](https://lessons.datacarpentry.org/R-ecology-lesson/aio.html).
2. Copy the example JSON and explicitly connect target names to your source headers.
   Use `delimiter` = `"comma"`, `"tab"`, or `"semicolon"`. Header names are exact
   and case-sensitive; the script never infers a mapping.
3. If a batch, group, analyte, technical replicate number, or unit is genuinely
   constant across the table, declare that value explicitly under `constants`.
   Do not use constants to fabricate an experimental unit or repeat.
   `sample_id`, `value` and `pair_id` must come from actual source columns.
4. Run the map command with your file and mapping JSON. The output directory must
   be new. Review the manifest, then run the original auditor with your confirmed
   design spec. If you don't know the design, omit the spec and treat the result
   as provisional.
5. Match the auditor's CSV logical record number to `source_record` in
   `mapped.csv`. The helper preserves table order and never drops records. The
   source number identifies the exported record, not necessarily the original
   workbook row (record your sheet name and export methodology separately).

The helper copies source cell strings verbatim, including leading zeros, blanks
and invalid numeric strings, rather than interpreting or repairing them. Ragged
rows and duplicate/blank/padded headers fail explicitly. The local manifest
records source, mapping and output SHA-256 hashes and the mapping assumptions.

This is not an XLSX reader, automatic de-duplication tool, missing-value imputer,
longitudinal statistical model, or proof of scientific validity. Keep original
files, mapped files and reports private, since they can contain identifiers.
