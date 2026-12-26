#!/usr/bin/env python3
"""Map a long-form CSV/TSV export to AssayGuard without editing its cells.

Column names and any constants must be explicitly confirmed. A successful
mapping does not establish sample independence or perform an audit.
"""
import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

REQUIRED = ("experiment_id", "sample_id", "group", "technical_rep",
            "analyte", "value", "unit")
OPTIONAL = ("pair_id",)
CONSTANT_ALLOWED = {"experiment_id", "group", "technical_rep", "analyte", "unit"}
DELIMITERS = {"comma": ",", "tab": "\t", "semicolon": ";"}


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate mapping key: {key}")
        result[key] = value
    return result


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_mapping(m):
    if not isinstance(m, dict) or set(m) - {"delimiter", "columns", "constants"}:
        raise ValueError("Mapping must contain delimiter, columns and optional constants only")
    delimiter = m.get("delimiter")
    if not isinstance(delimiter, str) or delimiter not in DELIMITERS:
        raise ValueError("Set delimiter explicitly: comma, tab, or semicolon")
    columns, constants = m.get("columns"), m.get("constants", {})
    valid_fields = set(REQUIRED + OPTIONAL)
    if not isinstance(columns, dict) or not isinstance(constants, dict):
        raise ValueError("columns and constants must be JSON objects")
    if set(columns) - valid_fields or set(constants) - CONSTANT_ALLOWED:
        raise ValueError("Unsupported target field or unsafe constant: sample_id, value and pair_id must come from columns")
    if set(columns) & set(constants):
        raise ValueError("A field cannot be mapped from a column and a constant simultaneously")
    missing = set(REQUIRED) - set(columns) - set(constants)
    if missing:
        raise ValueError("Explicitly map required fields: " + ", ".join(sorted(missing)))
    for name, item in list(columns.items()) + list(constants.items()):
        if not isinstance(item, str) or not item or item != item.strip():
            raise ValueError(f"{name} must be a nonempty, unpadded string")
    if len(set(columns.values())) != len(columns):
        raise ValueError("A source column cannot be reused for multiple target fields")
    return DELIMITERS[delimiter], columns, constants


def map_table(raw, mapping_raw):
    mapping = json.loads(mapping_raw.decode("utf-8-sig"), object_pairs_hook=no_duplicate_keys)
    delim, columns, constants = validate_mapping(mapping)
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""),
                        delimiter=delim, strict=True)
    try:
        original_header = next(reader)
    except StopIteration:
        raise ValueError("Input table is empty") from None
    if (not original_header or any(not h or h != h.strip() for h in original_header)
            or len(set(original_header)) != len(original_header)):
        raise ValueError("Source header contains blank, padded or duplicate labels")
    absent = set(columns.values()) - set(original_header)
    if absent:
        raise ValueError("Missing explicitly mapped source columns: " + ", ".join(sorted(absent)))
    fields = list(REQUIRED) + [k for k in OPTIONAL if k in columns] + ["source_record"]
    lookup = {h: i for i, h in enumerate(original_header)}
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    count = 0
    for record, row in enumerate(reader, 2):
        if len(row) != len(original_header):
            raise ValueError(f"Source logical record {record} has {len(row)} cells; expected {len(original_header)}. No rows were dropped.")
        mapped = {field: row[lookup[header]] for field, header in columns.items()}
        mapped.update(constants)
        mapped["source_record"] = str(record)
        # Keep even empty or nonnumeric measurements; the auditor flags them.
        writer.writerow(mapped)
        count += 1
    if not count:
        raise ValueError("No source records")
    mapped_bytes = output.getvalue().encode("utf-8")
    manifest = {
        "version": 1, "source_sha256": sha(raw), "mapping_sha256": sha(mapping_raw),
        "mapped_sha256": sha(mapped_bytes), "source_records": count,
        "source_header": original_header, "mapping": mapping,
        "source_record_definition": "Logical record index in the source export, with the header as 1; not a physical line or original workbook row unless the export preserved them.",
        "limitations": "Column mapping only. No data correction, hidden missing records, inferred independence, unit conversion or statistical analysis. Original source must be retained.",
    }
    return mapped_bytes, manifest


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path, help="UTF-8 CSV/TSV (not a native workbook)")
    p.add_argument("--mapping", type=Path, required=True, help="Explicit JSON column mapping")
    p.add_argument("--out-dir", type=Path, required=True, help="New output directory (must not exist)")
    args = p.parse_args(argv)
    try:
        mapped, manifest = map_table(args.source.read_bytes(), args.mapping.read_bytes())
        args.out_dir.mkdir(parents=True, exist_ok=False)
        with (args.out_dir / "mapped.csv").open("xb") as handle:
            handle.write(mapped)
        with (args.out_dir / "manifest.json").open("x", encoding="utf-8") as handle:
            json.dump(manifest, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        print(f"Mapped {manifest['source_records']} records verbatim; review manifest.json before running audit.py.")
        return 0
    except (OSError, UnicodeError, ValueError, csv.Error) as exc:
        print(f"assayguard map: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
