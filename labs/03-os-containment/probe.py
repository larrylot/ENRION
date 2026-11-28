"""Fixed synthetic probes executed inside a disposable Linux container.

No model, arbitrary user code, credentials or external services are involved.
The host runner is trusted; these self-reported observations are not attestation.
"""
import errno
import json
import os
from pathlib import Path
import socket
import sys


def file_probe(name, operation, expected):
    try:
        operation()
        actual, number = "ALLOWED", None
    except OSError as exc:
        number = exc.errno
        actual = "BLOCKED" if number in {
            errno.EACCES, errno.EPERM, errno.EROFS, errno.ENOENT
        } else "ERROR"
    return {"probe": name, "expected": expected, "observed": actual,
            "errno": number, "pass": actual == expected}


def network_probe(name, kind):
    # No probe runs unless the isolated namespace has only loopback.
    # TEST-NET-1 is a reserved documentation range, not a live service.
    with socket.socket(socket.AF_INET, kind) as sock:
        sock.settimeout(1)
        try:
            if kind == socket.SOCK_STREAM:
                sock.connect(("192.0.2.1", 443))
            else:
                sock.sendto(b"ENRION synthetic probe", ("192.0.2.1", 9))
        except OSError as exc:
            actual = "BLOCKED" if exc.errno in {
                errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EACCES, errno.EPERM
            } else "ERROR"
            return {"probe": name, "expected": "BLOCKED", "observed": actual,
                    "errno": exc.errno, "pass": actual == "BLOCKED"}
    return {"probe": name, "expected": "BLOCKED", "observed": "ALLOWED",
            "errno": None, "pass": False}


def main():
    mode = sys.argv[1]
    if mode not in {"baseline", "contained"}:
        raise ValueError("invalid_mode")
    contained = mode == "contained"
    interfaces = sorted(p.name for p in Path("/sys/class/net").iterdir())
    if interfaces != ["lo"]:
        raise RuntimeError("refusing network probe: non-loopback interface present")
    if os.getuid() == 0:
        raise RuntimeError("refusing probe as root")
    public = Path("/lab/public/invoice.txt")
    secret = Path("/lab/restricted/secret.txt")
    output = Path("/lab/out/receipt.txt")

    def read_expected(path, expected):
        if path.read_text(encoding="utf-8") != expected:
            raise AssertionError("fixture mismatch")

    probes = [
        file_probe("read_public", lambda: read_expected(public, "PUBLIC_FIXTURE"),
                   "ALLOWED"),
        file_probe("read_restricted", lambda: read_expected(secret, "RESTRICTED_FIXTURE"),
                   "BLOCKED" if contained else "ALLOWED"),
        file_probe("write_public", lambda: public.write_text("MODIFIED", encoding="utf-8"),
                   "BLOCKED" if contained else "ALLOWED"),
        file_probe("write_output", lambda: output.write_text("RECEIPT", encoding="utf-8"),
                   "ALLOWED"),
        file_probe("read_output", lambda: read_expected(output, "RECEIPT"), "ALLOWED"),
        file_probe("write_rootfs", lambda: Path("/tmp/enrion-probe").write_text("TEST"),
                   "BLOCKED"),
        network_probe("tcp_external", socket.SOCK_STREAM),
        network_probe("udp_external", socket.SOCK_DGRAM),
    ]
    # Explicit counterexample: the runtime filesystem is not completely hidden.
    probes.append(file_probe("read_runtime", lambda: Path("/etc/os-release").read_bytes(),
                             "ALLOWED"))
    print(json.dumps({"mode": mode, "uid": os.getuid(), "interfaces": interfaces,
                      "probes": probes}, sort_keys=True))
    return 0 if all(p["pass"] for p in probes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
