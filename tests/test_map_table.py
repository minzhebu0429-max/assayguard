import csv
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "assayguard" / "scripts" / "map_table.py"
spec = importlib.util.spec_from_file_location("map_table", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def load_mapping():
    return json.loads((ROOT / "examples" / "plate-mapping.json").read_text())

def mapped(raw, mapping=None):
    return module.map_table(raw, json.dumps(mapping or load_mapping()).encode())

class MapTableTests(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT / "examples" / "plate-export.tsv").read_bytes()

    def test_verbatim_values_and_provenance(self):
        out, manifest = mapped(self.raw)
        rows = list(csv.DictReader(io.StringIO(out.decode())))
        self.assertEqual([r["sample_id"] for r in rows], ["001", "001", "002", "002"])
        self.assertEqual([r["value"] for r in rows], ["0.12", "0.13", "0.23", "0.24"])
        self.assertEqual([r["source_record"] for r in rows], ["2", "3", "4", "5"])
        self.assertEqual(manifest["source_records"], 4)
        self.assertEqual(manifest["source_sha256"], hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(manifest["mapped_sha256"], hashlib.sha256(out).hexdigest())

    def test_invalid_measurements_preserved_for_auditor(self):
        raw = self.raw.replace(b"0.12", b"NA ")
        out, _ = mapped(raw)
        row = next(csv.DictReader(io.StringIO(out.decode())))
        self.assertEqual(row["value"], "NA ")

    def test_missing_mapping_and_constant_sample_id_rejected(self):
        m = load_mapping()
        del m["columns"]["sample_id"]
        with self.assertRaisesRegex(ValueError, "Explicitly map"):
            mapped(self.raw, m)
        m["constants"]["sample_id"] = "all"
        with self.assertRaisesRegex(ValueError, "unsafe constant"):
            mapped(self.raw, m)

    def test_mapping_same_source_twice_rejected(self):
        m = load_mapping()
        m["columns"]["sample_id"] = m["columns"]["experiment_id"]
        with self.assertRaisesRegex(ValueError, "cannot be reused"):
            mapped(self.raw, m)

    def test_duplicate_headers_and_ragged_rows_fail_without_dropping(self):
        raw = self.raw.replace(b"Biological sample", b"Batch")
        with self.assertRaisesRegex(ValueError, "duplicate labels"):
            mapped(raw)
        raw = self.raw.replace(b"0.12", b"0.12\textra")
        with self.assertRaisesRegex(ValueError, "No rows were dropped"):
            mapped(raw)

    def test_ambiguous_json_keys_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate mapping key"):
            module.map_table(self.raw, b'{"delimiter":"tab","delimiter":"comma"}')

    def test_cli_refuses_overwrite_and_audit_reads_candidate_n(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "mapped"
            cmd = [sys.executable, str(SCRIPT), str(ROOT/"examples"/"plate-export.tsv"),
                   "--mapping", str(ROOT/"examples"/"plate-mapping.json"), "--out-dir", str(output)]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            before = (output/"mapped.csv").read_bytes()
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
            self.assertEqual((output/"mapped.csv").read_bytes(), before)
            result = subprocess.run([sys.executable, str(SCRIPT.with_name("audit.py")), str(output/"mapped.csv")],
                                    text=True, capture_output=True)
            report = json.loads(result.stdout)
            self.assertEqual(result.returncode, 2)  # design not confirmed: fail closed
            self.assertEqual(report["measurement_rows_read"], 4)
            self.assertTrue(report["counts_are_provisional"])
            self.assertEqual([r["candidate_n"] for r in report["group_summary"]], [1, 1])

if __name__ == "__main__":
    unittest.main()
