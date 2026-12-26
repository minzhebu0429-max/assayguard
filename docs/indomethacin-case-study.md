# Real-data example: 66 pharmacokinetic measurements are not 66 subjects

**Question:** How many independent candidate units are there before fitting a concentration–time curve?

R's built-in `Indometh` teaching dataset contains 66 plasma-drug concentration observations from six subjects following intravenous administration, with 11 sampled time points per subject. See the [R dataset documentation](https://stat.ethz.ch/R-manual/R-devel/RHOME/library/datasets/html/Indometh.html) and [original publication](https://doi.org/10.1007/BF01063617). This example concerns data structure, not medication, treatment, dose selection or pharmacokinetic model validation.

## Run the reproducible example

Get a local copy of the dataset using either:
- R: `write.csv(datasets::Indometh, "Indometh.csv", row.names = FALSE)` (in an R session).
- [Rdatasets mirror CSV](https://github.com/vincentarelbundock/Rdatasets/blob/master/csv/datasets/Indometh.csv) (download the raw file).

No original observations are redistributed in this repository. The transformation runs offline and retains the source row number in the mapped table.

From the repository root, with Python 3.11+:

```bash
python examples/prepare_indometh.py Indometh.csv pk_example
python skills/assayguard/scripts/audit.py pk_example/clean.csv --spec pk_example/design.json --out pk_example/clean-audit.json
python skills/assayguard/scripts/audit.py pk_example/deliberate_duplicate.csv --spec pk_example/design.json --out pk_example/fault-audit.json
```

The second audit intentionally exits with code 2. The output directory must not already exist, and the original file is never modified.

## Explicit mapping

| Input | AssayGuard field | Meaning |
|---|---|---|
| Subject | sample_id | Six identifiable subjects, not 66 independent observations |
| time | analyte suffix | Separate measurement stratum at every documented time; no binning |
| conc | value | Observed concentration, unchanged |
| — | group | All observations belong to the documented IV cohort |
| — | technical_rep | One recorded entry per subject/time point; this does not claim the underlying assay had no technical replicates |
| — | unit | ug/mL, corresponding to the documented concentration unit |

The expected count of six is specific to this complete dataset, not a recommended sample size. A single stratum has six candidate subject units. The same six subjects recur in each of the 11 strata. Do not add those counts across times or model the observations as independent. A longitudinal model must account for within-subject correlation. AssayGuard is not itself a longitudinal model.

## Observed audit results

Executed on the real Rdatasets mirror file on 2026-12-26 using the existing Python auditor. The first input is the documented table mapped without dropping any rows; the second intentionally appends one exact duplicate.

| Input | Rows read | Time strata | Candidate subjects per stratum | Blockers | Exit |
|---|---:|---:|---:|---:|---:|
| Original mapped table | 66 | 11 | 6 | 0 | 0 |
| One deliberately duplicated record | 67 | 11 | 6 | 1 (duplicate_measurement) | 2 |

No scientific conclusion, efficacy claim, clinical application, independent external validation, or external adoption is implied by this worked example. It demonstrates an actual data-integrity failure mode on a public teaching dataset.
