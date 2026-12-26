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

Optional top-level object, accepted keys only:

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

Only set experimental_unit_confirmed after the researcher has established that (experiment_id, sample_id) is the right independent unit for the inference. It is an explicit assertion, not inferred from the file. expected_groups/reference_group are verified per analyte. Expected technical reps is an exact planned count per sample/analyte, not a license to discard measurements. Minimum n is a user-defined screening threshold, not a power analysis. Omit pairing for an unpaired or unknown design. If the researcher confirms every batch must include all conditions or its own control, set require_groups_per_experiment to true. This additionally checks each experiment/analyte combination and catches pooled group coverage that masks missing conditions or controls in an individual batch. It cannot identify an entire missing experiment or an unrecorded analyte; compare acquisition logs separately. The default is false because not every study uses within-batch controls. Unexpected treatment levels and missing planned groups block; unknown design or an unconfirmed unit also blocks downstream inference. Counts in an audit with blockers are provisional.

Exit 0: no blocking findings (warnings may remain). Exit 2: audit completed with blocked findings. Exit 1: invalid file, schema or spec, or output failure. Reports are JSON, contain identifiers and row numbers, and should be handled as research data. SHA-256 fingerprints bytes, not authenticity or authorship. No automatic normalization, deduplication, exclusion, p-values, or data upload.
