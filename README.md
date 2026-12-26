# AssayGuard

A small open-source Agent Skill and zero-dependency Python command-line auditor for quantitative assay data.

**Problem:** Technical replicate rows or repeated instrument readings are easily mistaken for independent biological samples. Mixed units, duplicated wells, missing controls and incomplete matched sets also undermine analyses before any statistics are run.

AssayGuard asks for the actual experimental unit, then checks long-form CSVs deterministically and writes an evidence-oriented JSON report with source fingerprint, blockers, warnings and candidate sample counts. It never silently cleans or transforms values and it does not calculate p-values.

## Run locally

Python 3.11+ recommended; CI targets Python 3.11–3.13. No package installation, API key or network required.

```bash
python skills/assayguard/scripts/audit.py examples/clean.csv --spec examples/design.json
python skills/assayguard/scripts/audit.py examples/problem.csv --spec examples/design.json
python -m unittest discover -s tests -v
```

Exit 0 means structurally clear; 2 means blockers in the completed audit; 1 means invalid input/output. See [schema and limits](skills/assayguard/references/schema.md). All example data is synthetic. The default with no design file abstains from inference rather than presuming independence.

## Use the Agent Skill

Copy `skills/assayguard` to your Codex skills directory or use your agent's supported Agent Skills installation workflow. Invoke `$assayguard` with a long-format assay table, explicitly state the independent experimental unit and planned conditions. The skill uses the bundled script before plotting and statistics.

## Project status

Initial prototype; tests cover structured data integrity rather than clinical or biological validity. Contributions with small synthetic failing CSVs and reproducible bug reports are welcome. The project is AI-assisted; artifacts and software tests should be assessed directly. No claim of external adoption or independent scientific validation.
