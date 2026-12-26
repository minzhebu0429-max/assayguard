import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "assayguard" / "scripts" / "audit.py"
spec = importlib.util.spec_from_file_location("assayguard_audit", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
audit = module.audit
HEADER = "experiment_id,sample_id,group,technical_rep,analyte,value,unit,pair_id\n"
def raw(*rows):
    return (HEADER+"\n".join(rows)+"\n").encode()
def codes(r):
    return {f["code"] for f in r["findings"]}

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.confirm = {"experimental_unit_confirmed": True}
        self.rows = ("e,s1,c,1,x,1,AU,p1", "e,s1,c,2,x,2,AU,p1", "e,s2,t,1,x,3,AU,p1")
    def test_technical_repeats_not_independent(self):
        r=audit(raw(*self.rows),self.confirm)
        self.assertEqual(r["status"],"pass")
        self.assertEqual(r["group_summary"][0]["candidate_n"],1)
        self.assertEqual(r["group_summary"][0]["measurement_rows"],2)
    def test_unconfirmed_unit_blocks(self):
        self.assertIn("experimental_unit_unconfirmed",codes(audit(raw(*self.rows))))
    def test_duplicate_key(self):
        self.assertIn("duplicate_measurement",codes(audit(raw(*self.rows,self.rows[0]),self.confirm)))
    def test_units(self):
        self.assertIn("mixed_units",codes(audit(raw(self.rows[0],self.rows[2].replace("AU","mAU")),self.confirm)))
    def test_nonfinite(self):
        for value in ("NaN","Inf","-Infinity","missing","1_000"):
            self.assertIn("invalid_numeric_value",codes(audit(raw(f"e,s,c,1,x,{value},AU,p1"),self.confirm)))
    def test_missing_control(self):
        self.assertIn("missing_reference",codes(audit(raw(self.rows[2]),dict(self.confirm,reference_group="c"))))
    def test_pooled_groups_hide_batch_confound(self):
        data=raw("batch1,s1,c,1,x,1,AU,p1","batch2,s2,t,1,x,2,AU,p2")
        design=dict(self.confirm,expected_groups=["c","t"],reference_group="c")
        self.assertEqual(audit(data,design)["status"],"pass")
        r=audit(data,dict(design,require_groups_per_experiment=True))
        self.assertEqual(r["status"],"blocked")
        self.assertIn("missing_groups_in_experiment",codes(r))
        self.assertIn("missing_reference_in_experiment",codes(r))
    def test_balanced_batches(self):
        d=raw("e1,s1,c,1,x,1,AU,p1","e1,s2,t,1,x,2,AU,p1","e2,s1,c,1,x,3,AU,p2","e2,s2,t,1,x,4,AU,p2")
        result=audit(d,dict(self.confirm,expected_groups=["c","t"],reference_group="c",require_groups_per_experiment=True))
        self.assertEqual(result["status"],"pass")
        for bad in ({"require_groups_per_experiment":"true"},{"require_groups_per_experiment":True}):
            with self.assertRaises(ValueError): audit(d,bad)
    def test_missing_group(self):
        self.assertIn("missing_groups",codes(audit(raw(self.rows[2]),dict(self.confirm,expected_groups=["c","t"]))))
    def test_conflicting_treatment(self):
        self.assertIn("sample_group_conflict",codes(audit(raw(self.rows[0],self.rows[0].replace(",c,",",t,")),self.confirm)))
    def test_technical_plan(self):
        self.assertIn("unexpected_technical_repeats",codes(audit(raw(*self.rows),dict(self.confirm,expected_technical_reps=2))))
    def test_pair_present(self):
        self.assertEqual(audit(raw(*self.rows),dict(self.confirm,paired_groups=["c","t"]))["status"],"pass")
    def test_incomplete_pair(self):
        self.assertIn("incomplete_or_ambiguous_pair",codes(audit(raw(self.rows[0]),dict(self.confirm,paired_groups=["c","t"]))))
    def test_multiple_samples_per_pair(self):
        self.assertIn("incomplete_or_ambiguous_pair",codes(audit(raw(*self.rows,"e,s3,t,1,x,4,AU,p1"),dict(self.confirm,paired_groups=["c","t"]))))
    def test_same_sample_multiple_pairs(self):
        self.assertIn("sample_multiple_pairs",codes(audit(raw(*self.rows,self.rows[1].replace(",2,",",3,").replace("p1","p2")),dict(self.confirm,paired_groups=["c","t"]))))
    def test_n_minimum(self):
        self.assertIn("below_minimum_n",codes(audit(raw(*self.rows),dict(self.confirm,minimum_biological_n=2))))
    def test_malformed_header(self):
        with self.assertRaises(ValueError):
            audit(b"value,value\n1,2\n",self.confirm)
    def test_invalid_spec(self):
        for bad in ({"minimum_biological_n":True},{"expected_groups":["a","a"]},{"experimental_unit_confirmed":"yes"},{"unknown":1}):
            with self.assertRaises(ValueError):
                audit(raw(*self.rows),bad)
    def test_whitespace(self):
        self.assertIn("invalid_required_field",codes(audit(raw("e, s,c,1,x,1,AU,p1"),self.confirm)))
    def test_ragged_row(self):
        self.assertIn("row_length",codes(audit(raw("e,s,c"),self.confirm)))
    def test_hash_and_repeatability(self):
        b=raw(*self.rows)
        self.assertEqual(audit(b,self.confirm),audit(b,self.confirm))
        self.assertEqual(audit(b,self.confirm)["input_sha256"],hashlib.sha256(b).hexdigest())
    def test_examples_cli_and_no_overwrite(self):
        design=ROOT/"examples"/"design.json"
        for example,expected in [("clean.csv",0),("problem.csv",2)]:
            path=ROOT/"examples"/example
            original=path.read_bytes()
            with tempfile.TemporaryDirectory() as d:
                dest=Path(d)/"report.json"
                command=[sys.executable,str(SCRIPT),str(path),"--spec",str(design),"--out",str(dest)]
                self.assertEqual(subprocess.run(command,capture_output=True).returncode,expected)
                r=json.loads(dest.read_text())
                self.assertEqual(r["input_sha256"],hashlib.sha256(original).hexdigest())
                self.assertEqual(subprocess.run(command,capture_output=True).returncode,1)
                self.assertEqual(path.read_bytes(),original)
if __name__ == "__main__":
    unittest.main()
