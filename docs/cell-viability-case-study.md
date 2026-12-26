# AssayGuard case study: a published cell-viability dataset with unequal measurement repeats

**How many independent cultures are there?** A 24-hour wet-lab dataset contains 31 measurements, corresponding to 16 candidate culture units (four per pH group). AssayGuard separates the two counts and identifies an unequal number of technical measurements without claiming that the research is invalid.

## Source and experimental design

Arossa S, Alsolami SM, Klein SG et al. (2022). *A gas-only bioreactor system maintains stable culture environments and reveals that moderate pH deviations trigger transcriptome-wide responses in human cells cultured in physioxia and physiological buffers.* Life Medicine, 1(2), 236–240. [Paper DOI](https://doi.org/10.1093/lifemedi/lnac056), [accepted manuscript, Methods](https://repository.kaust.edu.sa/bitstreams/f3242011-af38-4da7-bff9-634c6057abcb/download#page=10). [Original deposited data and field descriptions](https://doi.org/10.5061/dryad.ngf1vhhwq). [Public Zenodo download and license](https://zenodo.org/records/6585143), dataset released under CC0; cite the authors and retain provenance.

The experiments used cultured GM12878 lymphoblastoid cells, not patient-record data. The paper's experimental design and Fig. 1A identify four independent trials per pH condition. Four treatment levels are 6.8, 7.0, 7.2 and 7.4; in each trial a different culture vessel receives each condition. The Methods state that cell density and viability were measured in duplicate using a Countess II automated cell counter (this is not a CCK-8 or SRB plate-reader assay). The source metadata distinguishes trial, bioreactor unit, sampling time and technical replicate. It also describes missing values as unavailable data.

The full published cell-performance CSV contains 95 rows covering 24, 48 and 72 hours. This case intentionally uses only the 24-hour viability endpoint so that repeated sampling from the same vessel does not become extra biological replicates. We explicitly adopt trial-by-vessel as the experimental-unit key at this endpoint. This is a design interpretation based on the paper and data dictionary, not an automatic determination of independence; a researcher must confirm the correct unit and statistical model for their own study. A pH comparison may also need to account for trial and hardware blocks, as the paper did. The audit does not fit that model or replicate the paper's inference.

## Reproduce offline

1. Download the unchanged original file `Arossa___Alsolami_et_al_Cell_performance_data.csv` from the [Zenodo record](https://zenodo.org/records/6585143) and save it as `source.csv`. The script checks the published MD5 and a verified SHA-256 fingerprint.
   - MD5: `5a6057f1989f49ec8e356f353b83157a`
   - SHA-256: `84e7d4cd5e240aef484adc94ff90861ca76cd05806a72ef00f41bd7c7333ccdf`
2. From the AssayGuard repository root, run with Python 3.11+. No original observations are redistributed in this repository. No network access or third-party package is needed by the script. Use a new output directory.

```sh
python examples/reproduce_cell_case.py --source source.csv \
    --auditor skills/assayguard/scripts/audit.py \
    --out-dir cell_case
```

The tested auditor's SHA-256 was `e7d4f80a32f30d1eb9e65683137d2641d52cae9c1836de1cd1936a6664e22aa5`. The script invokes the actual CLI three times and checks exit codes, findings and group counts. Output includes both mapped CSVs, the two design specifications, three JSON reports and a fingerprint/provenance manifest. No source file is modified; no row is imputed, repaired, dropped for quality, or silently deduplicated. Only timepoint and endpoint are selected.

### Explicit mapping

| Source field | Mapped field |
|---|---|
| Trial Number | experiment_id, prefixed by trial- |
| Bioreactor Unit | sample_id, prefixed by unit- (scoped within trial) |
| pH | group, prefixed by pH; source representation `7` displayed as `7.0` |
| Technical Replicate | technical_rep |
| Viability (%) | value, unchanged |
| Endpoint and measurement unit | constants cell_viability and percent |
| Source CSV record (header is record 1) | source_record, traceability only |
| Timepoint (hours) | filter selects only 24 h |
| Cell Count / ml | excluded (different endpoint) |

The additional `provenance` field distinguishes original mapped rows from the appended synthetic copy. AssayGuard ignores the two extra tracing fields; the script retains them for human inspection.

## Verified results

| pH | Independent/candidate cultures at 24 h | Measurement rows | Distinct repeats per culture |
|---|---:|---:|---|
| 6.8 | 4 | 8 | 2, 2, 2, 2 |
| 7.0 | 4 | 8 | 2, 2, 2, 2 |
| 7.2 | 4 | 7 | 1, 2, 2, 2 |
| 7.4 | 4 | 8 | 2, 2, 2, 2 |
| Total | 16 | 31 | |

Three tests, all using the same 24-hour unit definition and four expected groups:

| CLI input and design | Exit | Result |
|---|---:|---|
| Unmodified 24-hour observations, no exact repeat rule | 0 | pass, one `unequal_technical_repeats` warning |
| Same observations; exact two technical repeats requested | 2 | blocked; same warning plus one `unexpected_technical_repeats` blocker |
| Same observations with a distinctly labelled intentional copy, no exact repeat rule | 2 | blocked; same warning plus one `duplicate_measurement` blocker |

The observed 24-hour dataset has one recorded technical measurement, rather than two, for Trial 1, Bioreactor Unit 3 at pH 7.2. The first measurement is source CSV record 10; the strict report links to mapped record 10. The second reading is not present in the deposited file. Why it is missing cannot be inferred from this table, and this does **not** invalidate the original publication or its analyses. The strict screen is an optional user-declared rule, not a finding of scientific misconduct. A researcher can review whether a single observed measurement is acceptable in their analysis plan.

For the synthetic negative test, the script appends a copy of source record 2 (pH 7.4, Trial 1, Unit 4, technical replicate 1, 74 percent). It marks the extra row `synthetic_duplicate` and the audit reports mapped records 2 and 33. This deliberate copy is not an issue in the original dataset. Candidate n for pH 7.4 stays 4 even when measurement rows increase to 9; all counts in a blocked report are provisional.

## Scope and limits

This is a structural quality-screening example, not validation of the original scientific conclusions, measurement accuracy, missing-data mechanism, experimental independence in every contrast, or statistical power. An exact planned repeat count is a screening rule, not a universal scientific requirement. The unmodified input has no duplicate measurements at the selected endpoint. AssayGuard assesses observed records against explicitly chosen rules and cannot reconstruct absent values or determine why a measurement was not deposited.
