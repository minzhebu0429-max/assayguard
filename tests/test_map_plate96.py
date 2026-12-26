import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/assayguard/scripts/map_plate96.py"
AUDITOR = ROOT / "skills/assayguard/scripts/audit.py"
spec = importlib.util.spec_from_file_location("map_plate96", SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def matrix(values=None, rows=m.ROWS, cols=m.COLS, delimiter=","):
    w = io.StringIO(newline="")
    writer = csv.writer(w, delimiter=delimiter)
    writer.writerow(["row", *cols])
    for row in rows:
        writer.writerow([row, *[(values or {}).get(row + c, "") for c in cols]])
    return w.getvalue().encode()

def mapping(*rows, header=("well", "sample_id", "group", "technical_rep", "exclude_reason")):
    w = io.StringIO(newline="")
    writer = csv.writer(w)
    writer.writerow(header)
    writer.writerows(rows)
    return w.getvalue().encode()

def convert(mat, mp, delim=","):
    return m.convert(mat, mp, "experiment", "viability", "percent", delim)

def parse(raw):
    return list(csv.DictReader(io.StringIO(raw.decode(), newline="")))

class Plate96(unittest.TestCase):
    def test_labels_not_positions_and_source_trace(self):
        mp = mapping(("H12","s2","treated","1",""),("A1","s1","control","1",""))
        mat = matrix({"H12":"99.5","A1":"01.250"}, rows=m.ROWS[::-1], cols=m.COLS[::-1], delimiter="\t")
        raw, meta = convert(mat, mp, "\t")
        data = parse(raw)
        self.assertEqual([(r["well"],r["value"],r["source_record"],r["source_column"]) for r in data],
                         [("A1","01.250","9","1"),("H12","99.5","2","12")])
        self.assertEqual((meta["retained"],meta["excluded"],meta["unplanned_blank"]), (2,0,94))
        self.assertFalse(meta["experimental_unit_confirmed"])
        self.assertEqual(meta["matrix_sha256"],hashlib.sha256(mat).hexdigest())
        self.assertEqual(meta["mapping_sha256"],hashlib.sha256(mp).hexdigest())
        self.assertEqual(meta["mapped_sha256"],hashlib.sha256(raw).hexdigest())

    def test_mapped_blank_and_invalid_values_not_modified(self):
        mp = mapping(("A1","s","control","1",""),("A2","s","control","2",""),
                     ("A3","s","control","3",""))
        raw,_ = convert(matrix({"A2":" NA ","A3":"line1\rline2"}),mp)
        self.assertEqual([r["value"] for r in parse(raw)],[""," NA ","line1\rline2"])

    def test_nonblank_unassigned_including_whitespace_fails(self):
        mp=mapping(("A1","s","a","1",""))
        for val in ("3","NA"," "):
            with self.subTest(val=val), self.assertRaisesRegex(ValueError,"H12"):
                convert(matrix({"A1":"1","H12":val}),mp)

    def test_exclusions_explicit_and_traced(self):
        mp=mapping(("A1","s","control","1",""),("H12","","","","instrument blank"))
        raw,meta=convert(matrix({"A1":"3","H12":"2"}),mp)
        self.assertEqual(len(parse(raw)),1)
        self.assertEqual(meta["excluded"],1)
        self.assertEqual(meta["unplanned_blank"],94)
        self.assertEqual(meta["wells"][-1]["exclude_reason"],"instrument blank")
        self.assertEqual(meta["wells"][-1]["value"],"2")

    def test_ambiguous_map_fails(self):
        row=("A1","s","control","1","")
        for mp in (mapping(row,row),mapping(("H13","s","control","1","")),
                   mapping(("A1","s","control","1","exclude")),
                   mapping(("A1","","control","1","")),
                   mapping(row,header=("well","sample_id","group","technical_rep","well"))):
            with self.subTest(mp=mp),self.assertRaises(ValueError):
                convert(matrix({"A1":"3"}),mp)

    def test_ambiguous_matrix_fails(self):
        mp=mapping(("A1","s","control","1",""))
        for mat in (matrix(rows=tuple("AABCDEFG")),matrix(cols=(*m.COLS[:-1],"1")),matrix(rows=m.ROWS[:-1])):
            with self.subTest(mat=mat),self.assertRaises(ValueError):
                convert(mat,mp)

    def test_pair_id_and_missing_planned_pair_left_to_auditor(self):
        raw,_=convert(matrix({"A1":"1"}),mapping(("A1","s","a","1","p1"),
                       header=("well","sample_id","group","technical_rep","pair_id")))
        self.assertEqual(parse(raw)[0]["pair_id"],"p1")

    def test_cli_reproducible_no_overwrite_and_auditor(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            (d/"plate.csv").write_bytes(matrix({"A1":"1","A2":"2","H12":"3"}))
            (d/"maps.csv").write_bytes(mapping(("A1","s1","control","1",""),
                         ("A2","s1","control","2",""),("H12","s2","treated","1","")))
            args=[sys.executable,str(SCRIPT),str(d/"plate.csv"),"--mapping",str(d/"maps.csv"),
                  "--experiment-id","e","--analyte","viability","--unit","percent","--out-dir"]
            for name in ("out1","out2"):
                r=subprocess.run(args+[str(d/name)],capture_output=True,text=True)
                self.assertEqual(r.returncode,0,r.stderr)
            for name in ("mapped.csv","manifest.json"):
                self.assertEqual((d/"out1"/name).read_bytes(),(d/"out2"/name).read_bytes())
            r=subprocess.run(args+[str(d/"out1")],capture_output=True,text=True)
            self.assertEqual(r.returncode,1)
            self.assertEqual((d/"out1"/"mapped.csv").read_bytes(),(d/"out2"/"mapped.csv").read_bytes())
            result=subprocess.run([sys.executable,str(AUDITOR),str(d/"out1"/"mapped.csv")],
                                  capture_output=True,text=True)
            self.assertEqual(result.returncode,2,result.stderr)
            report=json.loads(result.stdout)
            self.assertIn("experimental_unit_unconfirmed",{f["code"] for f in report["findings"]})
            self.assertEqual({g["group"]:g["candidate_n"] for g in report["group_summary"]},
                             {"control":1,"treated":1})
            # Mapped blank remains visible to the existing auditor.
            (d/"plate.csv").write_bytes(matrix({"A2":"2","H12":"3"}))
            r=subprocess.run(args+[str(d/"blank")],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            result=subprocess.run([sys.executable,str(AUDITOR),str(d/"blank"/"mapped.csv")],
                                  capture_output=True,text=True)
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertIn("invalid_required_field",{f["code"] for f in json.loads(result.stdout)["findings"]})

if __name__=="__main__": unittest.main()
