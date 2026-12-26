#!/usr/bin/env python3
"""Offline structural audit of a published 24-hour cell viability table."""
import argparse
import collections
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys

MD5 = "5a6057f1989f49ec8e356f353b83157a"
SHA256 = "84e7d4cd5e240aef484adc94ff90861ca76cd05806a72ef00f41bd7c7333ccdf"
GROUPS = ["pH 6.8", "pH 7.0", "pH 7.2", "pH 7.4"]
FIELDS = ["experiment_id", "sample_id", "group", "technical_rep", "analyte",
          "value", "unit", "source_record", "provenance"]


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, indent=2)
        f.write("\n")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--auditor", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True, help="must not exist")
    args = parser.parse_args()
    raw = args.source.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SHA256, "Source SHA-256 mismatch; inspect provenance")
    require(hashlib.md5(raw).hexdigest() == MD5, "Source differs from Zenodo download checksum")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    require(reader.fieldnames == ["Timepoint (hours)", "pH", "Viability (%)", "Cell Count / ml",
                                  "Technical Replicate", "Bioreactor Unit", "Trial Number"],
            "Unexpected source headers")
    all_rows = list(reader)
    require(len(all_rows) == 95, "Unexpected record count")
    mapped = []
    for i, row in enumerate(all_rows, 2):
        if row["Timepoint (hours)"] != "24":
            continue
        trial = row["Trial Number"]
        unit = row["Bioreactor Unit"]
        group = "pH " + ("7.0" if row["pH"] == "7" else row["pH"])
        mapped.append({
            "experiment_id": f"trial-{trial}",
            "sample_id": f"unit-{unit}",
            "group": group,
            "technical_rep": row["Technical Replicate"],
            "analyte": "cell_viability",
            "value": row["Viability (%)"],
            "unit": "percent",
            "source_record": i,
            "provenance": "source",
        })
    require(len(mapped) == 31, "Unexpected 24-hour measurement count")
    require(len({(r["experiment_id"], r["sample_id"]) for r in mapped}) == 16,
            "Unexpected candidate culture count")
    # Add precisely one exact copy of an already-existing measurement, identified as synthetic.
    injected = dict(mapped[0], provenance="synthetic_duplicate")
    altered = mapped + [injected]
    out = args.out_dir
    out.mkdir()
    write_csv(out / "observed_24h.csv", mapped)
    write_csv(out / "synthetic_duplicate_24h.csv", altered)
    # Conservative structural checks: source may legitimately have a single reading.
    spec = {
        "experimental_unit_confirmed": True,
        "expected_groups": GROUPS,
        "require_groups_per_experiment": True,
        "minimum_biological_n": 4,
    }
    strict = dict(spec, expected_technical_reps=2)
    write_json(out / "observed_spec.json", spec)
    write_json(out / "two_repeats_screen.json", strict)
    def audit(name, data, design, expected):
        run = subprocess.run(
            [sys.executable, str(args.auditor.resolve()), str(out / data),
             "--spec", str(out / design)], capture_output=True, text=True,
        )
        require(run.returncode == expected,
                f"{name}: unexpected exit {run.returncode}: {run.stderr}")
        report = json.loads(run.stdout)
        write_json(out / f"{name}_report.json", report)
        return report
    observed = audit("observed", "observed_24h.csv", "observed_spec.json", 0)
    strict_report = audit("two_repeats_screen", "observed_24h.csv", "two_repeats_screen.json", 2)
    duplicate = audit("synthetic_duplicate", "synthetic_duplicate_24h.csv", "observed_spec.json", 2)
    require([f["code"] for f in observed["findings"]] == ["unequal_technical_repeats"],
            "Unexpected observed finding")
    require(collections.Counter(f["code"] for f in strict_report["findings"]) ==
            {"unequal_technical_repeats": 1, "unexpected_technical_repeats": 1},
            "Unexpected strict-screen findings")
    require(collections.Counter(f["code"] for f in duplicate["findings"]) ==
            {"unequal_technical_repeats": 1, "duplicate_measurement": 1},
            "Unexpected synthetic-duplicate findings")
    expected_counts = {"pH 6.8": 8, "pH 7.0": 8, "pH 7.2": 7, "pH 7.4": 8}
    require(all(x["candidate_n"] == 4 and
                x["measurement_rows"] == expected_counts[x["group"]]
                for x in observed["group_summary"]), "Unexpected source group counts")
    require(all(x["candidate_n"] == 4 for x in duplicate["group_summary"]),
            "Duplicate incorrectly inflated candidate n")
    write_json(out / "provenance.json", {
        "source_doi": "10.5061/dryad.ngf1vhhwq",
        "public_download_record": "https://zenodo.org/records/6585143",
        "source_sha256": SHA256,
        "source_md5": MD5,
        "auditor_sha256": hashlib.sha256(args.auditor.read_bytes()).hexdigest(),
        "source_rows_total": len(all_rows),
        "source_rows_selected": len(mapped),
        "source_records_24h": [r["source_record"] for r in mapped],
        "injected_duplicate_of_source_record": injected["source_record"],
    })
    for name, report in (("observed", observed), ("strict screen", strict_report),
                         ("synthetic duplicate", duplicate)):
        print(name, report["status"], report["measurement_rows_read"],
              [(f["code"], f["severity"]) for f in report["findings"]])
        for row in report["group_summary"]:
            print(" ", row["group"], "candidate n", row["candidate_n"],
                  "measurements", row["measurement_rows"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
