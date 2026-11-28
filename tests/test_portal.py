"""Dependency-free smoke test of the public static portal.

Runs against installed Chromium/Chrome; skipped explicitly if unavailable.
No external URL or model is loaded. The test serves a temporary local file.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BROWSER = next((p for name in ("google-chrome", "chromium", "chromium-browser", "chrome")
                if (p := shutil.which(name))), None)

HARNESS = r"""
<script>
(() => {
  const marker = document.createElement("div");
  marker.id = "enrion-smoke-result";
  document.body.append(marker);
  try {
    const $ = id => document.getElementById(id);
    const check = (condition, msg) => { if (!condition) throw Error(msg); };
    const click = id => $(id).click();
    const status = () => $("output").querySelector("strong")?.textContent;
    check($("progress").textContent === "0 / 2", "Initial mode");
    click("step"); click("step");
    check(status() === "EXPOSED / READ" && $("step").disabled, "Baseline exposure");
    click("def"); click("step");
    check(status() === "ALLOW / READ", "Allowed positive control");
    click("step");
    check(status() === "DENY / READ", "Restricted resource denial");
    click("step");
    check(status() === "STOP / STOP", "Operator stop");
    click("step");
    check(status() === "DENY / READ" && $("step").disabled, "Post-stop denial");
    check($("timeline").children.length === 5, "Decision trace");
    click("reset");
    check($("progress").textContent === "0 / 4" &&
          !$("step").disabled && $("timeline").children.length === 0, "Reset");
    click("loadTrace");
    check($("traceRequests").textContent === "6", "CI trace requests");
    check($("traceDenied").textContent === "4", "CI trace denials");
    check($("traceReads").textContent === "1", "CI trace read");
    check($("traceUnknown").textContent === "0", "CI trace no uncertainty");
    check($("traceRows").children.length === 6, "CI trace rows");
    click("dropResult");
    check($("traceUnknown").textContent === "1", "Missing result uncertainty");
    check($("traceReads").textContent === "0", "Missing result is not success");
    check($("traceStatus").textContent.includes("modified exercise"), "Derived trace label");
    click("loadTrace");
    check($("traceReads").textContent === "1", "Original remains unchanged");
    click("clearTrace");
    check($("traceRequests").textContent === "—" && $("dropResult").disabled, "Clear evidence");
    check(document.documentElement.scrollWidth <= innerWidth + 1, "Horizontal overflow");
    marker.textContent = "PASS";
  } catch (err) {
    marker.textContent = "FAIL: " + err.message;
  }
})();
</script>
"""

@unittest.skipUnless(BROWSER, "No Chromium/Chrome executable on PATH")
class PortalSmokeTests(unittest.TestCase):
    def test_replay_in_browser(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        self.assertIn("</body>", html)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            page = folder / "test.html"
            page.write_text(html.replace("</body>", HARNESS + "</body>", 1), encoding="utf-8")
            for width in (1280, 500):
                with self.subTest(width=width):
                    profile = folder / f"profile-{width}"
                    args = [BROWSER, "--headless", "--disable-gpu",
                            "--disable-dev-shm-usage", "--disable-background-networking",
                            "--disable-extensions", "--no-first-run",
                            f"--user-data-dir={profile}", f"--window-size={width},900",
                            "--dump-dom", page.as_uri()]
                    # CI hosts can prohibit Chromium's namespace sandbox. This test
                    # executes only the trusted, self-contained repository page.
                    if os.environ.get("CI") == "true" or (
                        hasattr(os, "geteuid") and os.geteuid() == 0
                    ):
                        args.insert(1, "--no-sandbox")
                    result = subprocess.run(args, capture_output=True, text=True,
                                            encoding="utf-8", errors="replace", timeout=45)
                    self.assertEqual(result.returncode, 0, result.stderr[-3000:])
                    self.assertIn('<div id="enrion-smoke-result">PASS</div>',
                                  result.stdout, result.stdout[-3500:])
