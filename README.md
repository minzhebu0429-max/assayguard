# AssayGuard

[![Tests](https://github.com/minzhebu0429-max/assayguard/actions/workflows/tests.yml/badge.svg)](https://github.com/minzhebu0429-max/assayguard/actions/workflows/tests.yml) · [中文说明](README.zh-CN.md) · [Example data](examples/clean.csv)

**Catch experimental-data errors before they become misleading plots.** A free, MIT-licensed Agent Skill, local browser interface and zero-dependency Python auditor for quantitative assay data.

**Problem:** Mistaking technical replicate rows or repeated instrument readings for independent biological samples creates a risk of pseudoreplication in biostatistics. Mixed units, duplicated wells, missing controls and incomplete matched sets also undermine analyses before any statistics are run.

AssayGuard asks for the actual experimental unit, then checks long-form CSVs deterministically and writes an evidence-oriented JSON report with source fingerprint, blockers, warnings and candidate sample counts. It never silently cleans or transforms values and it does not calculate p-values.

![Actual audit result: 66 records are not 66 independent subjects](docs/assayguard-proof.svg)

## See it in 30 seconds

- **Try without installing Python:** [Open the online English demo](https://minzhebu0429-max.github.io/assayguard/) · [在线中文演示](https://minzhebu0429-max.github.io/assayguard/quick-demo.zh-CN.html). No sign-in, installation or data upload. It replays verified audits of bundled synthetic tables, not your own data. Both live links work in desktop Chrome; the exact published HTML also passed Chromium touch and small-screen emulation. Physical phones have not been tested.
  Offline option: download the [English HTML](docs/quick-demo.html) or [中文版 HTML](docs/quick-demo.zh-CN.html) using GitHub's Download raw file button and open it in your browser.
- **Use in Codex:** install the complete skill folder:

```sh
npx skills add minzhebu0429-max/assayguard --skill assayguard
```

Then ask: **"$assayguard Check this Excel/CSV table before I make a plot or run ANOVA. Don't count technical repeats as independent biological samples. Flag duplicate wells, mixed units, missing controls and incomplete matched groups."** Review any column mapping and confirm the actual independent unit before inference. The agent exports an appropriate sheet to CSV; the deterministic auditor itself takes CSV, not native Excel workbooks.

- **Use without an AI agent:** choose the local browser app below. Python 3.11+; no credentials or paid dependencies.

## Run locally — no coding required

1. [Download the project ZIP](https://github.com/minzhebu0429-max/assayguard/archive/refs/heads/main.zip) and extract the entire ZIP. Install [Python 3.11 or newer](https://www.python.org/downloads/) if needed (on Windows, enable the Python launcher or add Python to PATH). No additional packages, API key or external network required after installation.
2. Windows: double-click `start-windows.bat`. macOS/Linux: run `python3 web/serve.py` from the project directory.
3. The terminal prints the local URL (normally http://127.0.0.1:8766). If the browser does not open automatically, open that address manually. Load the faulty synthetic example, then click **Audit data**. For your own research, use the provided [CSV schema](skills/assayguard/references/schema.md), confirm the experimental unit separately, review findings, then download the JSON report.

If port 8766 is already in use, close the previous AssayGuard window or open a terminal in the extracted project folder and try `start-windows.bat --port 8767` on Windows (Command Prompt), or `python3 web/serve.py --port 8767` on macOS/Linux. Open the exact URL printed in the terminal. Keep that terminal running while using the app.

The data stays with the local loopback server; no cloud upload, tracking or automatic repair. Reports may contain identifiers, so keep them private. Stop the server with Ctrl-C. The interface accepts UTF-8 CSV/TSV exports up to 8 MB. For nonstandard headers, enable **Map my original table to the audit schema**, choose the delimiter, read the source headers, and explicitly select a source column or confirmed constant for each field. Confirm and apply the mapping; download the mapped CSV and provenance manifest if needed, then separately confirm the actual experimental unit and audit the mapped bytes. The source file remains unchanged. Click **Try guided TSV mapping (synthetic)** to load the bundled [sample TSV](examples/plate-export.tsv) and its [documented mapping](examples/plate-mapping.json); review the suggested fields and confirm the mapping yourself. Sample independence remains unconfirmed until you explicitly confirm it. If you prefer a terminal, use the original CLI.

## Bring your own Excel-exported CSV or TSV

Use [the explicit column-mapping helper](docs/map-table.md) to map your existing Batch/Sample/Condition/Repeat columns to the audit schema. It preserves cell strings, source record numbers and a local SHA-256 manifest, refuses ambiguous mappings and creates a separate output. No native workbook reader, silent imputation, or guessed sample independence.

## Standard 96-well matrix export

[Download the bilingual Excel starter workbook](examples/AssayGuard-96well-pilot.xlsx) with separate synthetic examples and empty matrix/map sheets. Save each data sheet separately as UTF-8 comma-delimited CSV; the auditor does not directly read XLSX. The example was round-tripped through LibreOffice CSV export and reproduced the expected 8 retained, 1 excluded and 87 unplanned wells. Independence still requires confirmation.

[Convert an 8 × 12 plate-reader matrix](docs/map-plate96.md) with a separate confirmed well-to-sample map. Raw values, mapped missing readings, exclusions and all 96 source coordinates remain traceable; nonempty wells must be mapped or explicitly excluded. The separate CLI never assumes every well is an independent sample. Try the included synthetic example in the local browser's **Optional: convert a 96-well plate matrix** panel. Select the two CSV/TSV files, confirm the real identifiers and well map, convert, inspect the manifest, then manually load the downloaded long CSV into the separate audit. No automatic sample-independence confirmation; the converter is also available via CLI.

## Command-line usage

CI targets Python 3.11–3.13.

```bash
python skills/assayguard/scripts/audit.py examples/clean.csv --spec examples/design.json
python skills/assayguard/scripts/audit.py examples/problem.csv --spec examples/design.json
python -m unittest discover -s tests -v
```

Exit 0 means structurally clear; 2 means blockers in the completed audit; 1 means invalid input/output. See [schema and limits](skills/assayguard/references/schema.md). All bundled CSV examples are synthetic; real-data case studies use separately obtained public datasets. The default with no design file abstains from inference rather than presuming independence.

## Use the Agent Skill

Copy `skills/assayguard` to your Codex skills directory or use a supported [Agent Skills](https://agentskills.io/) installation workflow. For the open `skills` CLI (Node.js 22.20+), run `npx skills add minzhebu0429-max/assayguard --skill assayguard` in your project after reviewing source. Invoke `$assayguard` with a long-format assay table, explicitly state the independent experimental unit and planned conditions. The skill uses the bundled script before plotting and statistics.

## Optional: compare against an independent acquisition plan

[Exact measurement coverage](docs/check-plan.md) is a separate CLI check when a complete expected list was established independently of the observed table. It catches an entirely missing batch or a replaced sample even when group counts and technical-repeat counts appear valid. It compares exact identities and groups, not data values; run the structural audit separately. Three bundled synthetic cases show both matches and blockers. No automatic plan reconstruction or data modification.

## Study-design walkthrough

[Seven reproducible synthetic scenarios](docs/synthetic-challenge.md) show why identical table bytes can pass or be blocked under different explicitly declared study designs; compare technical repeats, unconfirmed independence, repeated timepoints and incomplete pairs. These are self-authored scenario checks, not a real-world accuracy benchmark.

## Worked example: why pooled groups can hide a batch problem

[Read the synthetic batch-confounding example](docs/batch-confounding.md) and [actual audit report](docs/batch-audit.json). When the planned design requires both groups in every batch, explicitly opt into `require_groups_per_experiment` to identify missing within-batch controls; it does not assume every study uses that design.

## Real-data case study: pharmacokinetics

[Try the Indomethacin example](docs/indomethacin-case-study.md): 66 concentration records from six subjects at 11 time points, then an intentionally duplicated record. The original passes the structural audit; the duplicate is blocked without inflating the candidate subject count. No raw clinical records are hosted here.

## Real-data case study: cell viability

[Reproduce the published cell-viability example](docs/cell-viability-case-study.md): 31 measurements at 24 h from 16 candidate culture units, four per pH group. The optional two-repeats rule identifies one culture with only a single recorded measurement; a separately labelled injected duplicate is detected without increasing candidate n. Raw observations are downloaded from the CC0 source; no claims about scientific validity or missingness cause.

## Project status

Early-stage prototype; 73 Python tests (including 96-well conversion and local HTTP interface checks) and 58 JavaScript UI regression assertions cover structured data integrity rather than clinical or biological validity. [Contributions](CONTRIBUTING.md) with small synthetic failing CSVs and reproducible bug reports are welcome. [Share trial feedback or report an issue](https://github.com/minzhebu0429-max/assayguard/issues/new/choose). The project is AI-assisted; artifacts and software tests should be assessed directly. No claim of external adoption or independent scientific validation.
