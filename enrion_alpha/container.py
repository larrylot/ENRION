"""Trusted Docker controller. There is deliberately no local execution fallback."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

from .runtime import FIXTURE


class DockerRead:
    def __init__(self):
        if sys.platform != "linux" or not shutil.which("docker"):
            raise RuntimeError("Linux and a trusted Docker daemon are required; no unsafe fallback")
        image = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", "python:3.12-slim"],
                               check=True, capture_output=True, text=True, timeout=15).stdout.strip()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
            raise RuntimeError("invalid_image_id")
        self.image = image

    def read(self):
        name = "enrion-alpha-" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory(prefix="enrion-alpha-") as temp:
            root = Path(temp)
            # TemporaryDirectory defaults to 0700. Traverse only this synthetic folder.
            root.chmod(0o755)
            fixture = root / "invoice.txt"
            fixture.write_text(FIXTURE, encoding="utf-8")
            fixture.chmod(0o444)
            worker = Path(__file__).with_name("worker.py").resolve()
            args = ["docker", "run", "--rm", "--name", name, "--pull=never",
                    "--network=none", "--read-only", "--user=65534:65534", "--cap-drop=ALL",
                    "--security-opt=no-new-privileges=true", "--pids-limit=16", "--memory=64m",
                    "--cpus=0.5", "--log-driver=none",
                    "--mount", f"type=bind,source={worker},target=/worker.py,readonly",
                    "--mount", f"type=bind,source={fixture},target=/fixture/invoice.txt,readonly",
                    self.image, "python", "-I", "-B", "/worker.py"]
            try:
                completed = subprocess.run(args, check=True, capture_output=True, text=True,
                                           encoding="utf-8", timeout=20)
                data = json.loads(completed.stdout)
                if type(data) is not dict or set(data) != {"content"} or data["content"] != FIXTURE:
                    raise RuntimeError("invalid_worker_output")
                if fixture.read_text(encoding="utf-8") != FIXTURE:
                    raise RuntimeError("fixture_modified")
                return data["content"]
            finally:
                subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=10, check=False)
