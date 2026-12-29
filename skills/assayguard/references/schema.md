# Data contract

UTF-8 CSV, one measurement per row. Required headers (exact case):
- experiment_id: experiment or batch identifier.
- sample_id: candidate independent experimental unit within experiment_id. If the same physical unit spans batches, resolve this upstream; never count it twice.
- group: assigned condition, case-sensitive. One group per sample within an experiment.
- technical_rep: technical measurement identifier within sample/analyte. It is not an independent sample.
- analyte: measurement identity (use distinct names for distinct measurement types).
- value: finite decimal number, no units, thousands separators, or censoring text. Censored or missing values need an explicit analysis plan and are flagged, not imputed.
- unit: literal unit (e.g., absorbance, ng/mL). Different spellings are flagged as mixed units; no implicit conversions.
- pair_id: optional matched-set ID, required when paired_groups is specified. Pairing is within experiment_id and analyte; each pair must contain exactly one candidate sample per requested group.

Extra columns are preserved in the source but ignored by this version. Empty IDs, leading/trailing whitespace and duplicate headers are blocked. Row numbers are CSV logical record numbers including the header. Input encoding is UTF-8 with optional BOM. No spreadsheet execution, network or dependency installation.

## JSON design

Optional top-level object, accepted keys only. Duplicate JSON keys are rejected rather than silently taking the last value:

```json
{
  "experimental_unit_confirmed": true,
  "expected_groups": ["control", "treated"],
  "reference_group": "control",
  "expected_technical_reps": 2,
  "minimum_biological_n": 3,
  "paired_groups": ["control", "treated"],
  "require_groups_per_experiment": true
}
```

Only set experimental_unit_confirmed after the researcher has established that (experiment_id, sample_id) is the right independent unit for the inference. It is an explicit assertion, not inferred from the file. expected_groups/reference_group are verified per analyte. Expected technical reps is an exact planned count per sample/analyte, not a license to discard measurements. Minimum n is a user-defined screening threshold, not a power analysis. Omit pairing for an unpaired or unknown design. If paired_groups are declared but no valid measurement from any of those groups appears in the table, the audit blocks; unrelated analytes/groups are not forced to pair unless other declared design rules require them. If the researcher confirms every batch must include all conditions or its own control, set require_groups_per_experiment to true. This additionally checks each experiment/analyte combination and catches pooled group coverage that masks missing conditions or controls in an individual batch. It cannot identify an entire missing experiment or an unrecorded analyte; compare acquisition logs separately. The default is false because not every study uses within-batch controls. Unexpected treatment levels and missing planned groups block; unknown design or an unconfirmed unit also blocks downstream inference. Counts in an audit with blockers are provisional.

Exit 0: no blocking findings (warnings may remain). Exit 2: audit completed with blocked findings. Exit 1: invalid file, schema or spec, or output failure. Reports are JSON, contain identifiers and row numbers, and should be handled as research data. SHA-256 fingerprints bytes, not authenticity or authorship. No automatic normalization, deduplication, exclusion, p-values, or data upload.

## Explicit column mapping

Optional `scripts/map_table.py` accepts a UTF-8 long-format CSV or TSV and explicitly maps source headings without editing source values. `--mapping` JSON has `delimiter` (`comma`, `tab`, or `semicolon`), `columns` (target field → exact source header), and optional `constants` (only confirmed `experiment_id`, `group`, `technical_rep`, `analyte`, `unit`). Every required field must be declared, `sample_id` and `value` must come from source columns, and no source column can supply multiple target fields. `pair_id` is optional and must also come from a source column.

Example: `python scripts/map_table.py source.tsv --mapping map.json --out-dir mapped` creates `mapped.csv` and `manifest.json` in a new directory. The extra `source_record` field maps back to the logical **exported** CSV/TSV record number, not necessarily the original workbook row. The manifest fingerprints source, mapping and mapped file. It does not confirm experimental independence; the audit still checks design and values independently. No native XLSX reading or spreadsheet formula execution.

## Explicit 96-well matrix mapping

For one measurement endpoint and one experiment, `scripts/map_plate96.py` accepts a UTF-8 CSV or TSV with exactly a header (`row` or blank, then 1 through 12) and eight rows labelled A through H. Labels may be shuffled; use their exact values. The separate UTF-8 comma-separated well map has `well,sample_id,group,technical_rep`, optional `pair_id,exclude_reason`. Require a confirmed mapping for every nonempty well or a separate explicit exclusion reason with empty mapping IDs. Mapped blank readings are preserved; unlisted exactly blank wells are recorded as unplanned. Do not exclude based on outcomes, guess independent units or infer sample IDs from well positions.

`python scripts/map_plate96.py plate.csv --mapping well-map.csv --experiment-id EXP --analyte TYPE --unit UNIT --out-dir mapped-plate` (use `--delimiter tab` for TSV). The output contains one retained reading per row, source well and record/column labels, and a SHA-256 manifest tracing all 96 wells. It refuses overwriting, silently unmapped nonblank wells, duplicated/ambiguous labels, or missing required mapping IDs. Inspect every exclusion and unplanned blank. Manifest is not the audit spec; independence stays unconfirmed. Run `python scripts/audit.py mapped-plate/mapped.csv` for a provisional audit; set a separately confirmed design only when established. The tool cannot infer the original workbook layout or a missing undisclosed planned well. Treat CSV strings as raw untrusted data, especially in spreadsheet software.

## Exact measurement identity coverage

Optional `scripts/check_plan.py` compares a separately prepared complete UTF-8 CSV plan with the mapped observed assay CSV. Plan headers must be exactly `experiment_id,sample_id,analyte,technical_rep,group` (any order). The first four fields form an exact case-sensitive identity; group is compared separately. An empty plan, duplicate planned identity or conflicting planned sample group is invalid. No matching by counts, trimming or inference. The plan must come from a finalized independent acquisition record, not the observed table under review; document legitimate amendments separately.

`python scripts/check_plan.py observed.csv --plan plan.csv --out coverage-001.json` (use a new filename). Exit 0 / `identities_match` only indicates exact coverage and group matching; exit 2 / `blocked` reports missing, unexpected or duplicate observed identities, group mismatches, and invalid observed identity rows; exit 1 denotes invalid input or output failure. Blank or invalid measurements may have valid identities. This is not a replacement for `audit.py`, cannot establish plan authenticity or experimental-unit independence, and never edits or imputes data. Keep the identity-containing reports private.
