#!/usr/bin/env python3
"""Explicit 96-well matrix conversion. No statistical inference."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

ROWS = tuple("ABCDEFGH")
COLS = tuple(map(str, range(1, 13)))
WELLS = tuple(r + c for r in ROWS for c in COLS)
MAP_REQUIRED = {"well", "sample_id", "group", "technical_rep"}
MAP_OPTIONAL = {"pair_id", "exclude_reason"}

def records(raw, delimiter):
    return list(csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""),
                           delimiter=delimiter, strict=True))

def valid_id(value):
    return bool(value and value == value.strip())

def convert(matrix_raw, mapping_raw, experiment_id, analyte, unit, delimiter=","):
    for name, value in (("experiment_id", experiment_id), ("analyte", analyte), ("unit", unit)):
        if not valid_id(value):
            raise ValueError(f"{name} must be nonblank and unpadded")
    matrix = records(matrix_raw, delimiter)
    if len(matrix) != 9:
        raise ValueError("matrix must have exactly one header and eight labelled rows A-H")
    header = matrix[0]
    if len(header) != 13 or header[0] not in ("", "row") or set(header[1:]) != set(COLS):
        raise ValueError("matrix header must start with blank or row, then unique columns 1-12")
    cells = {}
    for number, row in enumerate(matrix[1:], 2):
        if len(row) != 13 or row[0] not in ROWS:
            raise ValueError(f"matrix record {number}: expected labelled row A-H with 12 values")
        for index, col in enumerate(header[1:], 1):
            well = row[0] + col
            if well in cells:
                raise ValueError(f"duplicate matrix row label {row[0]}")
            cells[well] = {"well": well, "source_record": number, "source_column": col,
                           "source_column_index": index + 1, "value": row[index]}
    if set(cells) != set(WELLS):
        raise ValueError("matrix does not contain every well exactly once")
    mapping = records(mapping_raw, ",")
    if not mapping:
        raise ValueError("mapping must have a header")
    mh = mapping[0]
    if len(mh) != len(set(mh)) or not MAP_REQUIRED <= set(mh) or set(mh) - (MAP_REQUIRED | MAP_OPTIONAL):
        raise ValueError("mapping headers must be unique: well,sample_id,group,technical_rep; optional pair_id,exclude_reason")
    mapped = {}
    for number, row in enumerate(mapping[1:], 2):
        if len(row) != len(mh):
            raise ValueError(f"mapping record {number}: wrong number of fields")
        d = dict(zip(mh, row))
        well = d["well"]
        if well not in cells:
            raise ValueError(f"mapping record {number}: unknown well {well!r}; use A1-H12")
        if well in mapped:
            raise ValueError(f"mapping record {number}: duplicate mapping for {well}")
        reason = d.get("exclude_reason", "")
        ids = [d[k] for k in ("sample_id", "group", "technical_rep")]
        if reason:
            if not valid_id(reason) or any(ids) or d.get("pair_id"):
                raise ValueError(f"{well}: excluded well requires an unpadded reason and empty mapping IDs")
        elif not all(valid_id(x) for x in ids) or (d.get("pair_id") and not valid_id(d["pair_id"])):
            raise ValueError(f"{well}: retained well needs explicit, nonblank, unpadded sample_id/group/technical_rep")
        mapped[well] = (number, d)
    output = []
    provenance = []
    unassigned = []
    for well in WELLS:
        cell = cells[well]
        original = cell["value"]
        trace = dict(cell)
        if well not in mapped:
            if original != "":
                unassigned.append(well)
            trace["status"] = "unplanned_blank"
        else:
            record, d = mapped[well]
            trace["mapping_record"] = record
            if d.get("exclude_reason"):
                trace["status"] = "excluded"
                trace["exclude_reason"] = d["exclude_reason"]
            else:
                trace["status"] = "retained"
                entry = {"experiment_id": experiment_id, "sample_id": d["sample_id"],
                         "group": d["group"], "technical_rep": d["technical_rep"],
                         "analyte": analyte, "value": original, "unit": unit}
                if "pair_id" in mh:
                    entry["pair_id"] = d["pair_id"]
                entry.update(well=well, source_record=cell["source_record"],
                             source_column=cell["source_column"])
                output.append(entry)
                trace["output_record"] = len(output) + 1
        provenance.append(trace)
    if unassigned:
        raise ValueError("nonblank wells need explicit mapping or exclusion: " + ", ".join(unassigned))
    if not output:
        raise ValueError("no retained wells; supply at least one explicit mapping")
    fields = ["experiment_id", "sample_id", "group", "technical_rep", "analyte", "value", "unit"]
    if "pair_id" in mh:
        fields.append("pair_id")
    fields += ["well", "source_record", "source_column"]
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(output)
    out_bytes = stream.getvalue().encode("utf-8")
    manifest = {"schema_version": 1, "matrix_sha256": hashlib.sha256(matrix_raw).hexdigest(),
                "mapping_sha256": hashlib.sha256(mapping_raw).hexdigest(),
                "mapped_sha256": hashlib.sha256(out_bytes).hexdigest(),
                "experiment_id": experiment_id, "analyte": analyte, "unit": unit,
                "matrix_delimiter": "tab" if delimiter == "\t" else "comma",
                "experimental_unit_confirmed": False, "total_wells": 96,
                "retained": len(output), "excluded": sum(t["status"] == "excluded" for t in provenance),
                "unplanned_blank": sum(t["status"] == "unplanned_blank" for t in provenance),
                "wells": provenance,
                "limitations": "Mapping only; verify independent units separately. Blank/invalid values retained as supplied. No statistical inference."}
    return out_bytes, manifest

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--analyte", required=True)
    parser.add_argument("--unit", required=True)
    parser.add_argument("--delimiter", choices=("comma", "tab"), default="comma")
    parser.add_argument("--out-dir", type=Path, required=True, help="new directory only")
    args = parser.parse_args(argv)
    try:
        output, manifest = convert(args.matrix.read_bytes(), args.mapping.read_bytes(),
                                   args.experiment_id, args.analyte, args.unit,
                                   "\t" if args.delimiter == "tab" else ",")
        args.out_dir.mkdir()
        with (args.out_dir / "mapped.csv").open("xb") as f:
            f.write(output)
        with (args.out_dir / "manifest.json").open("x", encoding="utf-8", newline="\n") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print(f"Mapped {manifest['retained']} wells; excluded {manifest['excluded']}; unplanned blank {manifest['unplanned_blank']}. Verify independent units before auditing.")
        return 0
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        print(f"map_plate96: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())

