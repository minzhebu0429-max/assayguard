"""Prepare a documented public PK teaching dataset for a structural audit.

This is a purpose-specific example, not a general longitudinal data converter.
Supply a local copy of R's Indometh dataset (Subject,time,conc columns).
No download, model fit, identifier disclosure, or automatic data repair.
"""
import argparse
import csv
import json
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDS = ("experiment_id", "sample_id", "group", "technical_rep",
          "analyte", "value", "unit", "source_row")
SPEC = {"experimental_unit_confirmed": True, "expected_groups": ["iv"],
        "expected_technical_reps": 1, "minimum_biological_n": 6}


def prepare(source: Path, output: Path):
    with source.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not {"Subject", "time", "conc"} <= set(reader.fieldnames):
            raise ValueError("Expected the documented Indometh headers: Subject,time,conc")
        rows = []
        pairs = Counter()
        for line, row in enumerate(reader, 2):
            subject, raw_time, concentration = (row.get(k, "") for k in ("Subject", "time", "conc"))
            if not subject or subject != subject.strip():
                raise ValueError(f"Unusable subject identifier at row {line}")
            try:
                time = Decimal(raw_time)
                value = Decimal(concentration)
                if not time.is_finite() or not value.is_finite():
                    raise InvalidOperation
            except (InvalidOperation, TypeError):
                raise ValueError(f"Unusable number at row {line}") from None
            time_label = format(time.normalize(), "f")
            pairs[(subject, time_label)] += 1
            rows.append(dict(experiment_id="Indometh", sample_id=subject,
                             group="iv", technical_rep="1",
                             analyte=f"plasma_conc_at_{time_label}h", value=concentration,
                             unit="ug/mL", source_row=str(line)))
    subjects = {s for s, _ in pairs}
    times = {t for _, t in pairs}
    if len(rows) != 66 or len(subjects) != 6 or len(times) != 11 or set(pairs.values()) != {1}:
        raise ValueError("Source differs from the documented complete 6-subject, 11-timepoint example")

    # A new directory prevents overwriting an input, report, or prior run.
    output.mkdir(parents=True, exist_ok=False)
    for path, records in ((output / "clean.csv", rows),
                          (output / "deliberate_duplicate.csv", rows + [dict(rows[0])])):
        with path.open("x", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(records)
    (output / "design.json").write_text(json.dumps(SPEC, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("new_output_directory", type=Path)
    arguments = p.parse_args()
    prepare(arguments.source, arguments.new_output_directory)
