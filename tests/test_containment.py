"""Linux container integration test; fixed synthetic fixture probes only."""
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "labs" / "03-os-containment"
RUN_DOCKER = platform.system() == "Linux" and (
    os.environ.get("CI") == "true" or os.environ.get("ENRION_TEST_DOCKER") == "1"
)


@unittest.skipUnless(RUN_DOCKER, "Docker integration requires Linux CI or ENRION_TEST_DOCKER=1")
class ContainmentTests(unittest.TestCase):
    def test_filesystem_and_egress_boundary(self):
        if os.environ.get("CI") == "true":
            subprocess.run(["docker", "pull", "python:3.12-slim"], check=True,
                           timeout=120, capture_output=True)
        result = subprocess.run([sys.executable, str(LAB / "run.py")],
                                check=True, capture_output=True, text=True,
                                timeout=180)
        report = json.loads(result.stdout)
        self.assertEqual(report["schema"], "enrion.containment.v1")
        self.assertEqual([r["mode"] for r in report["results"]], ["baseline", "contained"])
        self.assertEqual(sum(len(r["probes"]) for r in report["results"]), 18)
        for r in report["results"]:
            self.assertTrue(r["host_effects_checked"])
            self.assertEqual(r["interfaces"], ["lo"])
            self.assertTrue(all(p["pass"] for p in r["probes"]))
        print("ENRION_CONTAINMENT_V1=" + json.dumps(report, separators=(",", ":")))
