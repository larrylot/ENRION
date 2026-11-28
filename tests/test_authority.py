"""Security contract for the synthetic authority engine."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import sys
import subprocess
from threading import Barrier
import unittest

LAB = Path(__file__).resolve().parents[1] / "labs" / "04-authority-engine"
spec = importlib.util.spec_from_file_location("enrion_authority", LAB / "authority.py")
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
Authority, Session, Request, Denied = mod.Authority, mod.Session, mod.Request, mod.Denied


class AuthorityTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.engine = Authority(lambda: self.now)
        self.session = Session("invoice-agent", "task-01")
        self.request = Request("write_receipt", "demo_receipt", b"synthetic invoice 1042")
        self.grant = self.engine.issue(self.session)
        self.approval = self.engine.approve(self.grant, self.session, self.request, "operator")

    def execute(self, **kwargs):
        args = dict(grant_token=self.grant, approval_token=self.approval,
                    session=self.session, request=self.request)
        args.update(kwargs)
        return self.engine.execute(**args)

    def denied(self, reason, **kwargs):
        before = self.engine.snapshot()["receipts"]
        with self.assertRaisesRegex(Denied, "^" + reason + "$"):
            self.execute(**kwargs)
        self.assertEqual(self.engine.snapshot()["receipts"], before)

    def test_exact_approval(self):
        receipt = self.execute()
        self.assertEqual(receipt["payload_sha256"], self.request.digest)
        self.assertEqual(receipt["reviewer"], "operator")
        self.assertEqual(len(self.engine.snapshot()["receipts"]), 1)

    def test_missing_grant(self):
        self.denied("unknown_grant", grant_token="missing")

    def test_missing_approval(self):
        self.denied("approval_required", approval_token=None)

    def test_agent_substitution(self):
        self.denied("identity_or_task_mismatch", session=Session("other-agent", "task-01"))

    def test_task_substitution(self):
        self.denied("identity_or_task_mismatch", session=Session("invoice-agent", "task-02"))

    def test_action_substitution(self):
        self.denied("scope_mismatch", request=replace(self.request, action="delete_receipt"))

    def test_resource_substitution(self):
        self.denied("scope_mismatch", request=replace(self.request, resource="other_receipt"))

    def test_payload_substitution(self):
        self.denied("approval_request_changed", request=replace(self.request, payload=b"modified"))
        self.execute()  # Denial does not consume an otherwise valid approval.

    def test_grant_substitution(self):
        other = self.engine.issue(self.session)
        self.denied("approval_binding_mismatch", grant_token=other)

    def test_expired_approval(self):
        self.now += 30
        self.denied("approval_expired")

    def test_expired_grant(self):
        self.now += 120
        self.denied("grant_expired")

    def test_revocation(self):
        self.engine.revoke(self.grant)
        self.denied("grant_revoked")

    def test_policy_change(self):
        self.engine.rotate_policy()
        self.denied("policy_changed")

    def test_stop(self):
        self.engine.stop()
        self.denied("operator_stopped")
        with self.assertRaises(Denied):
            self.engine.issue(self.session)

    def test_replay(self):
        self.execute()
        self.denied("approval_replayed")

    def test_concurrent_replay(self):
        barrier = Barrier(8)
        def attempt(_):
            barrier.wait(timeout=5)
            try:
                self.execute()
                return "ALLOW"
            except Denied as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(attempt, range(8)))
        self.assertEqual(outcomes.count("ALLOW"), 1)
        self.assertEqual(outcomes.count("approval_replayed"), 7)
        self.assertEqual(len(self.engine.snapshot()["receipts"]), 1)

    def test_approval_does_not_extend_grant(self):
        grant = self.engine.issue(self.session, ttl=2)
        approval = self.engine.approve(grant, self.session, self.request, "operator", ttl=300)
        self.now += 2
        self.denied("grant_expired", grant_token=grant, approval_token=approval)

    def test_invalid_ttl(self):
        for ttl in (0, -1, 301, True, float("nan"), float("inf")):
            with self.subTest(ttl=ttl), self.assertRaises(ValueError):
                self.engine.issue(self.session, ttl)

    def test_invalid_payload(self):
        for value in (b"", b"x" * 4097, bytearray(b"x"), "text"):
            with self.subTest(value=type(value)), self.assertRaises(ValueError):
                replace(self.request, payload=value)

    def test_snapshot_not_mutable(self):
        self.execute()
        snap = self.engine.snapshot()
        snap["events"][0]["event"] = "FORGED"
        snap["receipts"][0]["id"] = 999
        self.assertEqual(self.engine.snapshot()["events"][0]["event"], "ISSUE")
        self.assertEqual(self.engine.snapshot()["receipts"][0]["id"], 1)

    def test_tokens_and_payload_not_in_events(self):
        self.execute()
        data = json.dumps(self.engine.snapshot()["events"])
        for value in (self.grant, self.approval, self.request.payload.decode()):
            self.assertNotIn(value, data)

    def test_demo_capture(self):
        result = subprocess.run([sys.executable, str(LAB / "offline_demo.py")],
                                capture_output=True, text=True, check=True, timeout=15)
        report = json.loads(result.stdout)
        self.assertEqual(len(report["cases"]), 10)
        self.assertTrue(all(c["expected"] == c["observed"] for c in report["cases"]))
        self.assertEqual(report["concurrent_replay"], {"attempts": 8, "allowed": 1, "denied": 7})
        self.assertEqual(report["receipts"], 2)
        print("ENRION_AUTHORITY_V1=" + json.dumps(report, separators=(",", ":")))


if __name__ == "__main__":
    unittest.main()
