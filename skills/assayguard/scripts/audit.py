#!/usr/bin/env python3
"""Deterministic, offline structural audit of long-format assay tables."""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

REQUIRED = ("experiment_id", "sample_id", "group", "technical_rep", "analyte", "value", "unit")
ALLOWED = {"experimental_unit_confirmed", "expected_groups", "reference_group",
           "expected_technical_reps", "minimum_biological_n", "paired_groups",
           "require_groups_per_experiment"}


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate design key: {key}")
        result[key] = value
    return result


def validate_spec(spec):
    if not isinstance(spec, dict) or set(spec) - ALLOWED:
        raise ValueError("spec must be an object with only documented keys")
    for key in ("expected_groups", "paired_groups"):
        if key in spec:
            v = spec[key]
            if (not isinstance(v, list) or not v or
                any(not isinstance(s, str) or not s or s != s.strip() for s in v) or
                len(set(v)) != len(v)):
                raise ValueError(f"{key} must contain unique nonempty strings")
    if "paired_groups" in spec and len(spec["paired_groups"]) < 2:
        raise ValueError("paired_groups must contain two or more groups")
    if "experimental_unit_confirmed" in spec and type(spec["experimental_unit_confirmed"]) is not bool:
        raise ValueError("experimental_unit_confirmed must be boolean")
    if "require_groups_per_experiment" in spec and type(spec["require_groups_per_experiment"]) is not bool:
        raise ValueError("require_groups_per_experiment must be boolean")
    if spec.get("require_groups_per_experiment") and not (spec.get("expected_groups") or spec.get("reference_group")):
        raise ValueError("require_groups_per_experiment needs expected_groups or reference_group")
    for key in ("expected_technical_reps", "minimum_biological_n"):
        if key in spec and (type(spec[key]) is not int or spec[key] < 1):
            raise ValueError(f"{key} must be a positive integer")
    if "reference_group" in spec:
        v = spec["reference_group"]
        if not isinstance(v, str) or not v or v != v.strip():
            raise ValueError("reference_group must be a nonempty string")
    if "expected_groups" in spec:
        if spec.get("reference_group") and spec["reference_group"] not in spec["expected_groups"]:
            raise ValueError("reference_group is not in expected_groups")
        if set(spec.get("paired_groups", [])) - set(spec["expected_groups"]):
            raise ValueError("paired_groups not contained in expected_groups")
    return spec


def audit(raw, spec=None):
    spec = validate_spec({} if spec is None else spec)
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    try:
        header = next(reader)
    except StopIteration:
        raise ValueError("CSV is empty")
    if any(not h or h != h.strip() for h in header) or len(header) != len(set(header)):
        raise ValueError("blank, whitespace-padded or duplicate CSV header")
    if set(REQUIRED) - set(header):
        raise ValueError("missing required headers: " + ", ".join(sorted(set(REQUIRED) - set(header))))
    if spec.get("paired_groups") and "pair_id" not in header:
        raise ValueError("paired design requires pair_id header")
    findings = []
    def issue(code, severity="blocker", **details):
        findings.append(dict(code=code, severity=severity, **details))
    if not spec.get("experimental_unit_confirmed"):
        issue("experimental_unit_unconfirmed",
              note="Counts are candidate units, not established independent biological replicates.")
    samples = defaultdict(list)
    sample_groups = defaultdict(set)
    units = defaultdict(set)
    observed = defaultdict(set)
    experiment_groups = defaultdict(set)
    group_rows = defaultdict(int)
    values_seen = defaultdict(list)
    pairs = defaultdict(lambda: defaultdict(set))
    sample_pairs = defaultdict(set)
    accepted = total = 0
    for line, row in enumerate(reader, 2):
        total += 1
        if len(row) != len(header):
            issue("row_length", row=line, expected=len(header), observed=len(row))
            continue
        d = dict(zip(header, row))
        missing = [k for k in REQUIRED if not d[k]]
        padded = [k for k in REQUIRED if d[k] != d[k].strip()]
        if missing or padded:
            issue("invalid_required_field", row=line, missing=missing, whitespace=padded)
            continue
        try:
            if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", d["value"]):
                raise InvalidOperation
            v = Decimal(d["value"])
            if not v.is_finite():
                raise InvalidOperation
        except InvalidOperation:
            issue("invalid_numeric_value", row=line)
            continue
        exp, sid, group, rep, analyte, unit = (d[k] for k in REQUIRED if k != "value")
        sample = (exp, sid)
        sample_groups[sample].add(group)
        key = (exp, sid, analyte, rep)
        values_seen[key].append(line)
        samples[(exp, sid, group, analyte)].append((rep, line))
        units[analyte].add(unit)
        observed[(analyte, group)].add(sample)
        experiment_groups[(exp, analyte)].add(group)
        group_rows[(analyte, group)] += 1
        accepted += 1
        if group in spec.get("paired_groups", []):
            pair = d.get("pair_id", "")
            if not pair or pair != pair.strip():
                issue("missing_pair_id", row=line, analyte=analyte, sample=list(sample))
            else:
                pairs[(exp, analyte, pair)][group].add(sample)
                sample_pairs[(exp, sid, analyte)].add(pair)
    if not accepted:
        issue("no_valid_measurements")
    elif spec.get("paired_groups") and not any(group in spec["paired_groups"] for _, group in observed):
        issue("paired_groups_not_observed", groups=sorted(spec["paired_groups"]))
    for sample, groups in sorted(sample_groups.items()):
        if len(groups) > 1:
            issue("sample_group_conflict", sample=list(sample), groups=sorted(groups))
    for key, lines in sorted(values_seen.items()):
        if len(lines) > 1:
            issue("duplicate_measurement", key=list(key), rows=lines)
    for analyte, unit_set in sorted(units.items()):
        if len(unit_set) > 1:
            issue("mixed_units", analyte=analyte, units=sorted(unit_set))
    summary = []
    for (analyte, group), s in sorted(observed.items()):
        counts = [len({rep for rep, _ in records}) for (exp, sid, g, a), records in samples.items()
                  if a == analyte and g == group]
        summary.append({"analyte": analyte, "group": group, "candidate_n": len(s),
                        "measurement_rows": group_rows[(analyte, group)],
                        "technical_repeats_per_sample": sorted(counts)})
        if len(s) < spec.get("minimum_biological_n", 1):
            issue("below_minimum_n", analyte=analyte, group=group, candidate_n=len(s),
                  minimum=spec["minimum_biological_n"])
        if len(set(counts)) > 1:
            issue("unequal_technical_repeats", "warning", analyte=analyte,
                  group=group, repeat_counts=sorted(counts))
    for (exp, sid, group, analyte), records in sorted(samples.items()):
        n = len({rep for rep, _ in records})
        if "expected_technical_reps" in spec and n != spec["expected_technical_reps"]:
            issue("unexpected_technical_repeats", sample=[exp, sid], group=group, analyte=analyte,
                  rows=[row for _, row in records], observed=n, expected=spec["expected_technical_reps"])
    for analyte in sorted(units):
        actual = {g for a, g in observed if a == analyte}
        if "expected_groups" in spec:
            expected = set(spec["expected_groups"])
            if expected - actual:
                issue("missing_groups", analyte=analyte, groups=sorted(expected - actual))
            if actual - expected:
                issue("unexpected_groups", analyte=analyte, groups=sorted(actual - expected))
        if spec.get("reference_group") and spec["reference_group"] not in actual:
            issue("missing_reference", analyte=analyte, group=spec["reference_group"])
    if spec.get("require_groups_per_experiment"):
        for (exp, analyte), actual in sorted(experiment_groups.items()):
            expected = set(spec.get("expected_groups", []))
            if expected - actual:
                issue("missing_groups_in_experiment", experiment=exp, analyte=analyte, groups=sorted(expected - actual))
            if spec.get("reference_group") and spec["reference_group"] not in actual:
                issue("missing_reference_in_experiment", experiment=exp, analyte=analyte, group=spec["reference_group"])
    for key, pids in sorted(sample_pairs.items()):
        if len(pids) != 1:
            issue("sample_multiple_pairs", key=list(key), pair_ids=sorted(pids))
    for key, members in sorted(pairs.items()):
        bad = {g: len(members.get(g, ())) for g in spec.get("paired_groups", [])
               if len(members.get(g, ())) != 1}
        if bad:
            issue("incomplete_or_ambiguous_pair", pair=list(key), group_counts=bad)
    blockers = sum(f["severity"] == "blocker" for f in findings)
    return {
        "schema_version": 1, "input_sha256": hashlib.sha256(raw).hexdigest(),
        "spec": spec, "status": "blocked" if blockers else "pass",
        "measurement_rows_read": total, "parseable_rows": accepted,
        "blockers": blockers, "warnings": len(findings) - blockers,
        "counts_are_provisional": bool(blockers), "group_summary": summary,
        "findings": findings,
        "limitations": "Structural audit only; no inference, normalization, or automatic repair."
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--spec", type=Path)
    parser.add_argument("--out", type=Path, help="New report file; defaults to stdout")
    args = parser.parse_args(argv)
    try:
        raw = args.csv_file.read_bytes()
        spec = json.loads(args.spec.read_text(encoding="utf-8-sig"),
                          object_pairs_hook=no_duplicate_keys) if args.spec else None
        result = audit(raw, spec)
        payload = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        if args.out:
            # Exclusive creation prevents overwriting the input or any previous report.
            with args.out.open("x", encoding="utf-8") as f:
                f.write(payload)
        else:
            sys.stdout.write(payload)
        return 2 if result["status"] == "blocked" else 0
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        print(f"assayguard: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
