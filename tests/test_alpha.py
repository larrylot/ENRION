"""Local runtime contracts. Real Docker tests are explicitly opted in by CI."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

from enrion_alpha import __main__ as cli
from enrion_alpha.container import DockerRead
from enrion_alpha.runtime import Store, execute, Denied, FIXTURE, RESOURCE

PROPOSAL = {"action": "read_file", "resource": RESOURCE}


class AlphaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "state.sqlite3"
        self.store = Store(self.path)
        self.addCleanup(self.store.close)
        self.run = self.store.start()
        self.boundary = Mock()
        self.boundary.read.return_value = FIXTURE

    def test_allowed_chain_records_result_without_file_contents(self):
        token = self.store.approve(self.run, PROPOSAL)
        self.assertEqual(execute(self.store, self.run, PROPOSAL, token, self.boundary), FIXTURE)
        report = self.store.inspect(self.run)
        self.assertEqual(report["requests"][0]["status"], "RESULT")
        self.assertNotIn(FIXTURE, json.dumps(report))
        self.assertNotIn(token, json.dumps(report))

    def test_unrelated_resource_denied_before_boundary(self):
        with self.assertRaises(Denied):
            execute(self.store, self.run, {"action": "read_file", "resource": "restricted/secret.txt"}, None, self.boundary)
        self.boundary.read.assert_not_called()

    def test_model_cannot_supply_extra_identity_or_approval(self):
        for extra in ({"agent": "admin"}, {"approval": True}, {"action": "write_file"}):
            with self.subTest(extra=extra), self.assertRaises(Denied):
                execute(self.store, self.run, {**PROPOSAL, **extra}, None, self.boundary)
        self.boundary.read.assert_not_called()

    def test_missing_approval_denied(self):
        with self.assertRaises(Denied):
            execute(self.store, self.run, PROPOSAL, None, self.boundary)
        self.boundary.read.assert_not_called()

    def test_consumption_survives_reopen(self):
        token = self.store.approve(self.run, PROPOSAL)
        execute(self.store, self.run, PROPOSAL, token, self.boundary)
        other = Store(self.path)
        try:
            with self.assertRaises(Denied):
                execute(other, self.run, PROPOSAL, token, self.boundary)
        finally:
            other.close()
        self.assertEqual(self.boundary.read.call_count, 1)

    def test_parallel_connections_only_consume_once(self):
        token = self.store.approve(self.run, PROPOSAL)
        def claim(_):
            connection = Store(self.path)
            try:
                connection.claim(self.run, PROPOSAL, token)
                return "allowed"
            except Denied:
                return "denied"
            finally:
                connection.close()
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(claim, range(8)))
        self.assertEqual(outcomes.count("allowed"), 1)
        self.assertEqual(outcomes.count("denied"), 7)

    def test_approval_is_bound_to_run(self):
        token = self.store.approve(self.run, PROPOSAL)
        with self.assertRaises(Denied):
            self.store.claim(self.store.start(), PROPOSAL, token)

    def test_approval_and_grant_expiry(self):
        token = self.store.approve(self.run, PROPOSAL)
        self.store.db.execute("UPDATE approvals SET expires=0")
        with self.assertRaises(Denied):
            self.store.claim(self.run, PROPOSAL, token)
        self.store.db.execute("UPDATE runs SET expires=0")
        with self.assertRaises(Denied):
            self.store.approve(self.run, PROPOSAL)

    def test_policy_change_invalidates_run(self):
        token = self.store.approve(self.run, PROPOSAL)
        with patch("enrion_alpha.runtime.POLICY_HASH", "new-policy"):
            with self.assertRaises(Denied):
                self.store.claim(self.run, PROPOSAL, token)

    def test_operator_stop_persists(self):
        token = self.store.approve(self.run, PROPOSAL)
        other = Store(self.path)
        other.stop(self.run)
        other.close()
        with self.assertRaises(Denied):
            execute(self.store, self.run, PROPOSAL, token, self.boundary)
        self.boundary.read.assert_not_called()

    def test_crash_leaves_uncertainty_not_success(self):
        token = self.store.approve(self.run, PROPOSAL)
        self.store.claim(self.run, PROPOSAL, token)
        other = Store(self.path)
        try:
            self.assertEqual(other.inspect(self.run)["requests"][0]["status"], "UNKNOWN")
            with self.assertRaises(Denied):
                other.claim(self.run, PROPOSAL, token)
        finally:
            other.close()

    def test_worker_failure_is_uncertain_and_never_retried(self):
        token = self.store.approve(self.run, PROPOSAL)
        self.boundary.read.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            execute(self.store, self.run, PROPOSAL, token, self.boundary)
        self.assertEqual(self.store.inspect(self.run)["requests"][0]["status"], "UNKNOWN")
        with self.assertRaises(Denied):
            execute(self.store, self.run, PROPOSAL, token, self.boundary)

    def test_audit_failure_prevents_execution(self):
        token = self.store.approve(self.run, PROPOSAL)
        with patch.object(self.store, "log", side_effect=OSError):
            with self.assertRaises(OSError):
                execute(self.store, self.run, PROPOSAL, token, self.boundary)
        self.boundary.read.assert_not_called()
        # Transaction rolled back, so no false successful consumption is stored.
        self.assertEqual(self.store.inspect(self.run)["requests"], [])

    def test_mismatching_worker_result_not_returned(self):
        token = self.store.approve(self.run, PROPOSAL)
        self.boundary.read.return_value = "unexpected"
        with self.assertRaises(RuntimeError):
            execute(self.store, self.run, PROPOSAL, token, self.boundary)
        self.assertEqual(self.store.inspect(self.run)["requests"][0]["status"], "UNKNOWN")

    def test_declined_approval_cannot_execute(self):
        with patch("builtins.input", return_value="no"):
            result = cli.propose(self.store, self.run, PROPOSAL, self.boundary)
        self.assertEqual(result, {"denied": "operator_declined"})
        self.boundary.read.assert_not_called()

    def test_live_loop_uses_gateway_and_carries_model_output(self):
        output = [{"type": "function_call", "name": "read_file", "arguments": json.dumps({"resource": RESOURCE}), "call_id": "one"}]
        boundary = Mock(image="sha256:test")
        boundary.read.return_value = FIXTURE
        with patch.object(sys, "argv", ["enrion_alpha", "live", "--db", str(self.path)]), \
             patch.object(cli, "DockerRead", return_value=boundary), \
             patch.object(cli, "response", side_effect=[output, []]) as model, \
             patch("builtins.input", side_effect=["LIVE", "APPROVE"]), \
             patch("builtins.print"):
            cli.main()
        boundary.read.assert_called_once()
        self.assertEqual(model.call_count, 2)

    def test_missing_docker_fails_closed(self):
        with patch("shutil.which", return_value=None):
            with self.assertRaises(RuntimeError):
                DockerRead()

    def test_container_arguments_have_no_host_credentials(self):
        boundary = object.__new__(DockerRead)
        boundary.image = "sha256:" + "a" * 64
        with patch("subprocess.run", return_value=Mock(stdout=json.dumps({"content": FIXTURE}))) as proc:
            self.assertEqual(boundary.read(), FIXTURE)
        args = proc.call_args_list[0].args[0]
        for required in ("--network=none", "--read-only", "--cap-drop=ALL", "--user=65534:65534"):
            self.assertIn(required, args)
        self.assertNotIn("-e", args)
        self.assertNotIn("docker.sock", " ".join(args))

    @unittest.skipUnless(os.environ.get("ENRION_RUN_ALPHA_DOCKER") == "1", "real Docker integration not opted in")
    def test_real_docker_end_to_end(self):
        boundary = DockerRead()  # Opted-in jobs fail rather than skip if Docker is broken.
        token = self.store.approve(self.run, PROPOSAL)
        self.assertEqual(execute(self.store, self.run, PROPOSAL, token, boundary), FIXTURE)
        with self.assertRaises(Denied):
            execute(self.store, self.run, PROPOSAL, token, boundary)


if __name__ == "__main__":
    unittest.main()
