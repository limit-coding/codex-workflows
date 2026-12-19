"""Black-box checks for the paired evaluation CLI. No runs or artifacts needed."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/compare.py"
COMMAND = [sys.executable, "-B", str(SCRIPT)]


class CompareTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = json.loads(subprocess.check_output([*COMMAND, "--example"], timeout=10))

    def setUp(self):
        self.data = deepcopy(self.example)
        self.rows = self.data["rows"]

    def check(self, code=0, raw=None):
        process = subprocess.run(COMMAND, input=json.dumps(self.data) if raw is None else raw,
                                 capture_output=True, text=True, timeout=10)
        self.assertEqual(process.returncode, code, (process.stdout, process.stderr))
        self.assertEqual(process.stderr, "")
        result = json.loads(process.stdout)
        self.assertEqual(result["status"], {0: "comparable", 1: "invalid", 3: "incomplete"}[code])
        if code:
            self.assertNotIn("pairs", result)
            self.assertNotIn("mean_delta", result)
        return result

    def test_example_paired_by_seed_independent_of_row_order(self):
        result = self.check()
        self.rows.reverse()
        self.assertEqual(self.check(), result)
        self.assertEqual(result["ablation"], self.data["ablation"])
        self.assertEqual(result["coverage"], dict(expected_pairs=2, valid_pairs=2, missing=[], failed=[]))
        self.assertEqual([(p["seed"], p["delta"]) for p in result["pairs"]], [(0, .25), (1, -.125)])
        self.assertEqual(result["mean_delta"], .0625)

    def test_unfavorable_result_comparable_without_ablation(self):
        del self.data["ablation"]
        self.data["direction"] = "minimize"
        result = self.check()
        self.assertEqual(result["mean_delta"], .0625)
        self.assertEqual(result["direction"], "minimize")
        self.assertTrue({"ablation", "winner", "significant", "promote"}.isdisjoint(result))

    def test_missing_and_failed_have_no_subset_estimate(self):
        self.rows.pop()
        self.rows[-1].update(valid=False, evaluated_checkpoint_sha256=None, value=None)
        self.assertEqual(self.check(3)["coverage"], dict(
            expected_pairs=2, valid_pairs=1, missing=[dict(arm="candidate", seed=1)],
            failed=[dict(arm="baseline", seed=1, run_id="baseline-1")]))
        self.rows.clear()
        self.assertEqual(len(self.check(3)["coverage"]["missing"]), 4)

    def test_false_validity_excludes_even_a_finite_score(self):
        self.rows[0]["valid"] = False
        self.assertEqual(self.check(3)["coverage"]["valid_pairs"], 1)
        self.rows[-1]["protocol_sha256"] = "b" * 64
        self.assertIn("protocol", self.check(1)["error"])

    def test_strict_header_and_single_factor(self):
        for field, values in [
            ("version", [True, 1.0, 2]), ("expected_seeds", [[], [0, 0], [0, True], [0, 1.0], {}]),
            ("metric", [" ", None]), ("direction", ["higher"]), ("protocol_sha256", ["x"]),
            ("rows", [{}]), ("extra", [True]),
            ("ablation", [None, dict(factor="x", baseline="a", candidate="a"),
                          dict(factor=["x", "y"], baseline="a", candidate="b"),
                          dict(self.example["ablation"], second_factor="y")]),
        ]:
            for value in values:
                with self.subTest(field=field, value=value):
                    self.data = dict(self.example, **{field: value})
                    self.check(1)

    def test_duplicate_pair_and_run_or_unexpected_seed(self):
        self.rows.append(dict(self.rows[0], run_id="different"))
        self.check(1)
        self.rows.pop()
        self.rows[0]["run_id"] = self.rows[1]["run_id"]
        self.check(1)
        self.rows[0].update(run_id="unique", seed=2)
        self.check(1)

    def test_strict_evidence_and_fallback(self):
        for field, values in [
            ("arm", ["other", []]), ("seed", [False, 0.0]), ("valid", [1, None]),
            ("run_id", ["", " run "]), ("evaluated_checkpoint_sha256", [None, "f" * 64]),
            ("intended_checkpoint_sha256", [""]), ("protocol_sha256", ["b" * 64]),
            ("value", [True, "1", None, float("nan"), float("inf"), -float("inf")]),
        ]:
            for value in values:
                with self.subTest(field=field, value=value):
                    self.rows[0] = dict(self.example["rows"][0], **{field: value})
                    self.check(1)
        self.rows[0].pop("value")
        self.check(1)

    def test_duplicate_key_malformed_json_and_overflow(self):
        self.check(1, raw='{"version": 1, ' + json.dumps(self.data)[1:])
        self.check(1, raw="{")
        self.rows[0]["value"], self.rows[1]["value"] = -1e308, 1e308
        self.check(1)


if __name__ == "__main__":
    unittest.main()
