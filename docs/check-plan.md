# Exact measurement identity coverage (optional CLI)

This is a separate, dependency-free preflight check for a *known complete expected acquisition list*. It compares a separately prepared plan with an already mapped long-format assay CSV. It does not alter either file or replace the structural auditor.

Prepare the expected plan from an independent source, such as a finalized sample/measurement schedule or instrument acquisition log, before inspecting the observed data. Do not generate the plan from the observed data being checked; that would hide missing entries. Include every intended measurement and only intended measurements. If the acquisition plan legitimately changes, keep the original and document any separately approved revision. Unplanned empty wells, recorded exclusions, and unrecorded intended readings are different things.

The UTF-8 CSV plan has exactly five headers (any order): `experiment_id,sample_id,analyte,technical_rep,group`. Each of the first four fields forms an exact measurement identity, with group compared separately. The same key must not appear twice in the plan; within an experiment, a sample may not have conflicting planned groups. IDs are case-sensitive literal strings; no trimming, normalization or inferred identities. The plan must not be empty. One replicate label denotes a planned measurement, not an independent sample. The observed CSV uses the existing assay data contract, with additional source columns permitted.

```sh
python skills/assayguard/scripts/check_plan.py examples/coverage-complete.csv --plan examples/coverage-plan.csv --out coverage-report.json
python skills/assayguard/scripts/audit.py examples/coverage-complete.csv --spec examples/coverage-design.json
```

Use a new report filename. The plan check returns 0 / `identities_match` when all declared keys appear exactly once and all corresponding groups match, 2 / `blocked` for missing, unexpected or duplicated observed identities, group mismatches or malformed observed identities; 1 for an invalid plan/file/header/CSV syntax or output error. Exit 0 does **not** mean data pass the assay audit. Empty, censored or invalid values can still have the correct identity. The normal audit checks values, units, groups, repeats and explicit design separately. Logical CSV row numbers include the header (not necessarily original spreadsheet row). Reports contain sample IDs, group labels and file fingerprints; keep them private as needed.

The three included synthetic observed CSVs illustrate distinct outcomes against one 16-measurement plan:
- Complete: both identity check and structural auditor exit 0.
- Missing batch: eight planned measurements absent; check exits 2 while the original count/design audit exits 0, because the remaining batch satisfies the declared minimum.
- Replaced sample: same number of measurements and same aggregate group counts; four missing and four unexpected measurement identities, check exits 2 while the original structural audit exits 0.

These examples demonstrate only matching to a supplied plan. It does not authenticate the plan, verify actual sample labels, confirm independence, check pair assignments, validate values or units, determine scientific validity, discover omitted experiments if the plan itself omitted them, infer intended wells, or identify or repair source instrument errors. It does not impute or delete readings. A coverage audit may find a missing acquisition even if the remaining dataset is structurally valid; investigate the source before deciding what to do.

Tests: `python -m unittest discover -s tests -p test_check_plan.py`. No integrations, UI, raw acquisition format support, new dependencies, or external requests.
