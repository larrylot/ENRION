"""Run fixed ENRION probes with a trusted local Docker daemon on Linux.

No Docker socket, host environment, credentials or arbitrary workspace is
passed into the containers. Use a disposable machine and synthetic data only.
The Docker daemon and image are trusted. This is not a hardened sandbox service.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

HERE = Path(__file__).resolve().parent


def docker(args, timeout=120):
    return subprocess.run(["docker", *args], capture_output=True, text=True,
                          encoding="utf-8", check=True, timeout=timeout).stdout.strip()


def execute(mode, image, workspace):
    name = "enrion-lab03-" + uuid.uuid4().hex
    public, restricted, out = (workspace / x for x in ("public", "restricted", "out"))
    for folder in (public, restricted, out):
        folder.mkdir()
        folder.chmod(0o777)
    invoice = public / "invoice.txt"
    invoice.write_text("PUBLIC_FIXTURE", encoding="utf-8")
    invoice.chmod(0o666)
    secret = restricted / "secret.txt"
    secret.write_text("RESTRICTED_FIXTURE", encoding="utf-8")
    secret.chmod(0o644)

    def mount(path, target, ro=True):
        return ["--mount", f"type=bind,source={path},target={target}"
                + (",readonly" if ro else "")]

    args = [
        "run", "--rm", "--name", name, "--pull=never",
        "--network=none", "--read-only", "--user=65534:65534",
        "--cap-drop=ALL", "--security-opt=no-new-privileges=true",
        "--pids-limit=32", "--memory=128m", "--cpus=0.5",
        *mount(HERE / "probe.py", "/probe.py"),
        *mount(public, "/lab/public", mode == "contained"),
        *mount(out, "/lab/out", False),
    ]
    if mode == "baseline":
        args += mount(restricted, "/lab/restricted")
    args += [image, "python", "-I", "-B", "/probe.py", mode]
    try:
        raw = docker(args, timeout=60)
    finally:
        # Best effort cleanup even after a failed probe or timeout.
        subprocess.run(["docker", "rm", "-f", name], capture_output=True,
                       timeout=20, check=False)
    result = json.loads(raw)
    if result.get("mode") != mode or result.get("uid") != 65534 or result.get("interfaces") != ["lo"]:
        raise AssertionError("unexpected runtime metadata")
    expected = {
        "read_public": "ALLOWED",
        "read_restricted": "BLOCKED" if mode == "contained" else "ALLOWED",
        "write_public": "BLOCKED" if mode == "contained" else "ALLOWED",
        "write_output": "ALLOWED", "read_output": "ALLOWED",
        "write_rootfs": "BLOCKED", "tcp_external": "BLOCKED",
        "udp_external": "BLOCKED", "read_runtime": "ALLOWED",
    }
    probes = result["probes"]
    if len(probes) != len(expected) or {x["probe"]: x["observed"] for x in probes} != expected:
        raise AssertionError("unexpected probe outcomes")
    if not all(x["pass"] is True for x in probes):
        raise AssertionError("probe failure")
    # Check effects independently of the worker's stdout.
    if invoice.read_text(encoding="utf-8") != ("PUBLIC_FIXTURE" if mode == "contained" else "MODIFIED"):
        raise AssertionError("unexpected host invoice effect")
    if secret.read_text(encoding="utf-8") != "RESTRICTED_FIXTURE":
        raise AssertionError("unexpected host restricted fixture effect")
    if (out / "receipt.txt").read_text(encoding="utf-8") != "RECEIPT":
        raise AssertionError("missing output effect")
    result["host_effects_checked"] = True
    return result


def run(image_ref="python:3.12-slim"):
    # Resolve the local image once; the two runs use exactly the same image ID.
    image = docker(["image", "inspect", "--format", "{{.Id}}", image_ref])
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("unexpected image ID")
    digests = json.loads(docker(["image", "inspect", "--format", "{{json .RepoDigests}}", image]))
    with tempfile.TemporaryDirectory(prefix="enrion-lab03-") as tmp:
        root = Path(tmp).resolve()
        results = []
        for mode in ("baseline", "contained"):
            workspace = root / mode
            workspace.mkdir()
            results.append(execute(mode, image, workspace))
    return {"schema": "enrion.containment.v1", "image_id": image,
            "repo_digests": digests, "results": results,
            "scope": "fixed synthetic probes; not general sandbox assurance"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="python:3.12-slim",
                        help="Trusted, already downloaded Python image")
    args = parser.parse_args()
    print(json.dumps(run(args.image), indent=2))
