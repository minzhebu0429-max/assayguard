#!/usr/bin/env python3
"""Compare exact measurement identities against a separately declared acquisition plan."""
import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path
import sys

KEY = ("experiment_id", "sample_id", "analyte", "technical_rep")
PLAN = (*KEY, "group")
OBSERVED = (*PLAN, "value", "unit")


def records(raw, required, *, exact=False):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader, None)
    if not header or any(not h or h != h.strip() for h in header) or len(header) != len(set(header)):
        raise ValueError("missing, empty, whitespace-padded or duplicate header")
    if set(required) - set(header) or (exact and set(required) != set(header)):
        raise ValueError("incorrect required headers: " + ", ".join(required))
    for number, row in enumerate(reader, 2):
        if len(row) != len(header):
            yield number, None
        else:
            yield number, dict(zip(header, row))


def identity(row):
    if row is None or any(not row[k] or row[k] != row[k].strip() or "\x00" in row[k] for k in PLAN):
        return None
    return tuple(row[k] for k in KEY)


def compare(plan_raw, observed_raw):
    expected = {}
    sample_groups = {}
    for line, data in records(plan_raw, PLAN, exact=True):
        key = identity(data)
        if key is None:
            raise ValueError(f"Invalid plan record {line}")
        if key in expected:
            raise ValueError(f"Duplicate planned identity at record {line}")
        group = data["group"]
        if key[:2] in sample_groups and sample_groups[key[:2]] != group:
            raise ValueError(f"Conflicting planned group for sample at record {line}")
        sample_groups[key[:2]] = group
        expected[key] = (line, group)
    if not expected:
        raise ValueError("Plan must explicitly list at least one measurement")
    observed = defaultdict(list)
    findings = []
    rows_read = 0
    for line, data in records(observed_raw, OBSERVED):
        rows_read += 1
        key = identity(data)
        if key is None:
            findings.append({"code": "invalid_observed_identity", "row": line})
            continue
        observed[key].append((line, data["group"]))
    for key in sorted(expected.keys() - observed.keys()):
        findings.append({"code": "missing_planned_identity", "key": list(key), "plan_row": expected[key][0]})
    for key in sorted(observed):
        actual = observed[key]
        if key not in expected:
            findings.append({"code": "unexpected_observed_identity", "key": list(key), "rows": [line for line, _ in actual]})
        else:
            plan_row, group = expected[key]
            for line, actual_group in actual:
                if actual_group != group:
                    findings.append({"code": "planned_group_mismatch", "key": list(key), "row": line,
                                     "plan_row": plan_row, "expected_group": group, "observed_group": actual_group})
        if len(actual) > 1:
            findings.append({"code": "duplicate_observed_identity", "key": list(key), "rows": [line for line, _ in actual]})
    return {
        "schema_version": 1, "plan_sha256": hashlib.sha256(plan_raw).hexdigest(),
        "observed_sha256": hashlib.sha256(observed_raw).hexdigest(),
        "status": "blocked" if findings else "identities_match",
        "planned_identities": len(expected), "observed_rows_read": rows_read,
        "observed_distinct_identities": len(observed),
        "planned_identities_present": len(expected.keys() & observed.keys()),
        "blockers": len(findings), "findings": findings,
        "key_fields": list(KEY), "group_compared_separately": True,
        "limitations": "Identity coverage only. Does not validate measurement values, units, pairing, independence or plan authenticity; run the separate structural audit. No data changes."
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path, help="Observed assay CSV")
    parser.add_argument("--plan", required=True, type=Path, help="Independent, exact planned-measurement CSV")
    parser.add_argument("--out", type=Path, help="New JSON report path; defaults to stdout")
    args = parser.parse_args(argv)
    try:
        result = compare(args.plan.read_bytes(), args.csv_file.read_bytes())
        payload = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="\n") as output:
                output.write(payload)
        else:
            print(payload, end="")
        return 2 if result["blockers"] else 0
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
