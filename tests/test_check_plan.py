import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/assayguard/scripts/check_plan.py"
sys.path.insert(0, str(SCRIPT.parent))
from check_plan import compare, KEY, PLAN, OBSERVED


def encode(header, rows, bom=False):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(header)
    writer.writerows(rows)
    return output.getvalue().encode("utf-8-sig" if bom else "utf-8")


A = ("batch-1", "culture-1", "viability", "1", "control")
B = ("batch-2", "culture-1", "viability", "1", "control")
def plan(*rows):
    return encode(PLAN, rows)
def observed(*rows):
    return encode(OBSERVED, [(*r, "0.1", "AU") for r in rows])
def codes(report):
    return [f["code"] for f in report["findings"]]


class TestPlan(unittest.TestCase):
    def test_clean_order_bom_and_extra_provenance(self):
        self.assertEqual(compare(encode(PLAN[::-1], [B[::-1], A[::-1]], True),
                                 encode((*OBSERVED, "source_well"), [(*A, "0.1", "AU", "A1"), (*B, "0.2", "AU", "B1")], True))["status"], "identities_match")

    def test_missing_entire_batch(self):
        report = compare(plan(A, B), observed(A))
        self.assertEqual(codes(report), ["missing_planned_identity"])
        self.assertEqual(report["findings"][0]["key"], list(B[:4]))
        self.assertEqual(report["findings"][0]["plan_row"], 3)

    def test_replacement_same_count(self):
        replacement = ("batch-2", "culture-other", "viability", "1", "control")
        report = compare(plan(A, B), observed(A, replacement))
        self.assertEqual(codes(report), ["missing_planned_identity", "unexpected_observed_identity"])
        self.assertEqual(report["planned_identities_present"], 1)

    def test_wrong_group_is_not_missing_or_extra(self):
        report = compare(plan(A), observed((*A[:4], "treated")))
        self.assertEqual(codes(report), ["planned_group_mismatch"])
        self.assertEqual(report["planned_identities_present"], 1)

    def test_duplicate_with_group_mismatch(self):
        report = compare(plan(A), observed(A, (*A[:4], "treated")))
        self.assertEqual(codes(report), ["planned_group_mismatch", "duplicate_observed_identity"])
        self.assertEqual(report["findings"][1]["rows"], [2, 3])

    def test_unknown_duplicate(self):
        report = compare(plan(A), observed(A, B, B))
        self.assertEqual(codes(report), ["unexpected_observed_identity", "duplicate_observed_identity"])

    def test_blank_values_still_identity_present(self):
        report = compare(plan(A), encode(OBSERVED, [(*A, "", "")]))
        self.assertEqual(report["status"], "identities_match")
        self.assertIn("Does not validate measurement values", report["limitations"])

    def test_invalid_observed_whitespace_and_malformed_rows(self):
        report = compare(plan(A), encode(OBSERVED, [(*A[:4], " control", "0.1", "AU"), A]))
        self.assertEqual(codes(report), ["invalid_observed_identity", "invalid_observed_identity", "missing_planned_identity"])

    def test_header_only_data(self):
        self.assertEqual(codes(compare(plan(A), observed())), ["missing_planned_identity"])

    def test_exact_string_keys_no_normalization(self):
        self.assertEqual(codes(compare(plan(A), observed((*A[:3], "01", A[4])))), ["missing_planned_identity", "unexpected_observed_identity"])

    def test_plan_invalid(self):
        cases = [plan(), plan(A, A), plan(A, (*A[:3], "2", "treated")),
                 plan((*A[:3], " ", A[4])), encode((*PLAN, "value"), [(*A, "0.1")]),
                 encode((*PLAN, "group"), [(*A, "control")]), plan((*A[:3], "1", "con\x00trol"))]
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                compare(raw, observed(A))

    def test_observed_invalid_header_or_csv(self):
        for raw in [encode(OBSERVED[:-1], []), encode((*OBSERVED, "unit"), []),
                    observed(A) + b'"unterminated', b"\xff"]:
            with self.subTest(raw=raw), self.assertRaises((ValueError, UnicodeError, csv.Error)):
                compare(plan(A), raw)

    def test_cli_reports_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            pa, da, out = p / "plan.csv", p / "data.csv", p / "report.json"
            def invoke(*extra):
                return subprocess.run([sys.executable, str(SCRIPT), str(da), "--plan", str(pa), *map(str, extra)], capture_output=True)
            pa.write_bytes(plan(A, B))
            da.write_bytes(observed(A, B))
            result = invoke()
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)["status"], "identities_match")
            da.write_bytes(observed(A))
            result = invoke("--out", out)
            self.assertEqual(result.returncode, 2)
            original = out.read_bytes()
            self.assertEqual(codes(json.loads(original)), ["missing_planned_identity"])
            self.assertEqual(invoke("--out", out).returncode, 1)
            self.assertEqual(out.read_bytes(), original)
            self.assertEqual(invoke("--out", da).returncode, 1)
            self.assertEqual(da.read_bytes(), observed(A))
            pa.write_bytes(plan(A, A))
            result = invoke("--out", p/"invalid.json")
            self.assertEqual(result.returncode, 1)
            self.assertFalse((p/"invalid.json").exists())
            self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
