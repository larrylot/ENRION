"""Evidence capture tests: real gateway calls, synthetic resources only."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "labs" / "02-authorized-file-agent"
sys.path.insert(0, str(LAB))
try:
    spec = importlib.util.spec_from_file_location("enrion_blackbox", LAB / "blackbox.py")
    blackbox = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(blackbox)
finally:
    sys.path.pop(0)


class BlackboxTests(unittest.TestCase):
    def setUp(self):
        self.trace = blackbox.capture()

    def test_real_capture(self):
        report = blackbox.reconstruct(self.trace)
        self.assertEqual(report["event_count"], 7)
        self.assertEqual(report["request_count"], 6)
        self.assertEqual([r["outcome"] for r in report["requests"]],
                         ["READ_REPORTED", "DENIED", "DENIED", "DENIED",
                          "STOP_REPORTED", "DENIED"])
        self.assertEqual(report["warnings"], [])
        self.assertFalse(report["authenticity_verified"])
        self.assertFalse(report["completeness_verified"])
        serialized = json.dumps(self.trace)
        self.assertNotIn("ENRION_FAKE_SECRET=", serialized)
        self.assertNotIn("INVOICE 1042", serialized)
        print("ENRION_CAPTURE_V1=" + json.dumps(self.trace, separators=(",", ":")))

    def test_missing_result_remains_uncertain(self):
        del self.trace["events"][1]
        report = blackbox.reconstruct(self.trace)
        self.assertEqual(report["requests"][0]["outcome"], "UNCERTAIN")
        self.assertTrue(report["warnings"])

    def test_duplicate_result_is_inconsistent(self):
        self.trace["events"].insert(2, deepcopy(self.trace["events"][1]))
        report = blackbox.reconstruct(self.trace)
        self.assertEqual(report["requests"][0]["outcome"], "INCONSISTENT")

    def test_mixed_run_rejected(self):
        self.trace["events"][1]["run_id"] = "another-run"
        with self.assertRaisesRegex(ValueError, "mixed_run_or_policy"):
            blackbox.reconstruct(self.trace)

    def test_changed_request_metadata_flagged(self):
        self.trace["events"][1]["resource"] = "public/other.txt"
        self.assertTrue(blackbox.reconstruct(self.trace)["warnings"])

    def test_execution_after_stop_flagged(self):
        self.trace["events"].append(deepcopy(self.trace["events"][0]))
        self.assertTrue(any("after stop" in w for w in
                            blackbox.reconstruct(self.trace)["warnings"]))

    def test_unknown_event_field_rejected(self):
        self.trace["events"][0]["payload"] = "unexpected data"
        with self.assertRaisesRegex(ValueError, "invalid_event_fields"):
            blackbox.reconstruct(self.trace)

    def test_malformed_digest_rejected(self):
        self.trace["events"][0]["policy_sha256"] = "not-a-digest"
        with self.assertRaisesRegex(ValueError, "invalid_decision_or_policy_digest"):
            blackbox.reconstruct(self.trace)

    def test_empty_trace_rejected(self):
        self.trace["events"] = []
        with self.assertRaisesRegex(ValueError, "invalid_event_count"):
            blackbox.reconstruct(self.trace)

    def test_cli_export_and_inspect(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.json"
            command = [sys.executable, str(LAB / "blackbox.py")]
            subprocess.run(command + ["--output", str(path)], check=True)
            result = subprocess.run(command + ["--inspect", str(path)],
                                    capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout)["request_count"], 6)
            self.assertNotEqual(subprocess.run(command + ["--output", str(path)],
                                               capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
