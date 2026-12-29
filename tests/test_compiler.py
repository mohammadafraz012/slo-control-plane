import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from slo.compiler import alerts, compile_rules, load_policy, outputs, WINDOWS


class PolicyTests(unittest.TestCase):
    def load(self, services):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "policy.json"
            p.write_text(json.dumps({"services": services}))
            return load_policy(p)

    def sample(self, **overrides):
        return {"name": "checkout", "team": "payments", "objective": "0.999",
                "min_requests_5m": 100, **overrides}

    def test_policy_validated(self):
        self.assertEqual(self.load([self.sample()]), [("checkout", "payments", Decimal("0.999"), 100)])

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            self.load([self.sample(), self.sample()])

    def test_objective_bounds_and_non_finite(self):
        for objective in ["0.8", "1", "NaN", "Infinity", "bad", 0.999]:
            with self.subTest(objective=objective), self.assertRaises(ValueError):
                self.load([self.sample(objective=objective)])

    def test_invalid_labels_and_volume(self):
        for overrides in [{"name": 'a"} or 1'}, {"team": "ops team"}, {"min_requests_5m": -1},
                          {"min_requests_5m": True}, {"min_requests_5m": "100"}]:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.load([self.sample(**overrides)])

    def test_page_thresholds_and_volume_guard(self):
        result = alerts("checkout", "payments", Decimal("0.999"), 100)
        page = next(r for r in result if r.get("alert") == "SLOBurnRatePage")
        self.assertIn("> 0.0144", page["expr"])
        self.assertIn("> 0.006", page["expr"])
        self.assertIn(">= 100", page["expr"])
        self.assertEqual(page["labels"]["team"], "payments")

    def test_slo_specific_target(self):
        result = alerts("catalog", "commerce", Decimal("0.995"), 0)
        page = next(r for r in result if r.get("alert") == "SLOBurnRatePage")
        self.assertIn("> 0.0720", page["expr"])
        self.assertNotIn(">= 0", page["expr"])

    def test_recording_dependencies_and_zero_fallback(self):
        recording = compile_rules([])["groups"][0]["rules"]
        self.assertEqual(len(recording), len(WINDOWS) * 3)
        for i, window in enumerate(WINDOWS):
            total, bad, ratio = recording[i*3:i*3+3]
            self.assertIn("sum by (service) (increase(", total["expr"])
            self.assertIn("or on (service) (0 *", bad["expr"])
            self.assertIn(total["record"], ratio["expr"])
            self.assertIn(bad["record"], ratio["expr"])

    def test_generated_outputs_are_current_and_equivalent(self):
        files = outputs(load_policy(Path("config/services.json")))
        for path, content in files.items():
            self.assertEqual(path.read_text(), content)
        rules, manifest = map(json.loads, files.values())
        self.assertEqual(manifest["spec"], rules)
        self.assertEqual(manifest["kind"], "PrometheusRule")


if __name__ == "__main__":
    unittest.main()
