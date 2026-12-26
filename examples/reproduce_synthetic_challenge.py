#!/usr/bin/env python3
"""Reproduce the declared synthetic challenges against the pinned AssayGuard CLI."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

def sha256(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-script", type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=Path(__file__).with_name("synthetic_challenge_plan.json"))
    args=parser.parse_args()
    script=args.audit_script.resolve()
    raw_plan=args.plan.read_bytes()
    plan=json.loads(raw_plan)
    raw_script=script.read_bytes()
    blob=hashlib.sha1(f"blob {len(raw_script)}\0".encode()+raw_script).hexdigest()
    if blob != plan["audit_git_blob_sha1"]:
        raise SystemExit("Core does not match pinned plan; do not silently replace expectations.")
    fixtures={}
    for name,rows in plan["datasets"].items():
        stream=io.StringIO(newline="")
        writer=csv.writer(stream,lineterminator="\n")
        writer.writerow(plan["header"])
        writer.writerows(rows)
        fixtures[name]=stream.getvalue().encode("utf-8")
    results=[]
    with tempfile.TemporaryDirectory(prefix="assayguard-challenge-") as d:
        d=Path(d)
        for case in plan["cases"]:
            raw=fixtures[case["dataset"]]
            file=d/"source.csv"
            file.write_bytes(raw)
            spec=d/"design.json"
            spec.write_text(json.dumps(case["design"],ensure_ascii=False)+"\n",encoding="utf-8")
            p=subprocess.run([sys.executable,str(script),str(file),"--spec",str(spec)],
                             capture_output=True,text=True,encoding="utf-8",timeout=15)
            r=json.loads(p.stdout)
            expected=case["expected"]
            observed={k:r[k] for k in ("status","measurement_rows_read","parseable_rows","counts_are_provisional","group_summary")}
            observed["exit_code"]=p.returncode
            observed["findings"]=[[f["code"],f["severity"]] for f in r["findings"]]
            exact=observed==expected and r["input_sha256"]==sha256(raw) and r["spec"]==case["design"]
            results.append({"id":case["id"],"dataset":case["dataset"],"input_sha256":sha256(raw),
                            "interpretation":case["interpretation"],"match":exact,"expected":expected,"observed":observed})
    report={"plan_sha256":sha256(raw_plan),"source_commit":plan["source_commit"],
            "audit_git_blob_sha1":blob,"scope":plan["scope"],"cases":results,
            "all_match":all(x["match"] for x in results)}
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return 0 if report["all_match"] else 2

if __name__=="__main__":
    raise SystemExit(main())
