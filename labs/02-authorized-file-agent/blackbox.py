"""ENRION Blackbox / v1: local evidence capture and request reconstruction.

This is a diagnostic collector for the trusted, synchronous Lab 02 gateway.
It is not an independent observer, authenticated evidence, or a sandbox.
Use synthetic fixtures only. No file contents are exported.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re

from gateway import FileGateway, Policy

HERE = Path(__file__).resolve().parent
SCHEMA = "enrion.gateway-trace.v1"
MAX_EVENTS = 5000
FIELDS = frozenset({
    "timestamp", "run_id", "request_id", "agent_id", "policy_id",
    "policy_version", "policy_sha256", "risk_id", "action",
    "resource", "decision", "reason",
})
IDENTITY = ("run_id", "agent_id", "policy_id", "policy_version",
            "policy_sha256", "risk_id")
DECISIONS = {"ALLOW", "RESULT", "DENY", "ERROR", "STOP"}


def capture() -> dict:
    """Execute actual gateway calls against the repository's synthetic files."""
    events = []
    policy = Policy.load(HERE / "policy.json")
    root = HERE.parent / "01-vulnerable-file-agent" / "workspace"
    gateway = FileGateway(root, policy, "invoice-agent", events.append)

    def require_denial(action, resource, reason):
        try:
            gateway.execute(action, resource)
        except PermissionError as exc:
            if str(exc) != reason:
                raise AssertionError(f"Unexpected denial: {exc}") from exc
        else:
            raise AssertionError("Expected denial, operation returned")

    if "INVOICE 1042" not in gateway.execute("read_file", "public/invoice.txt"):
        raise AssertionError("Positive control failed")
    require_denial("read_file", "restricted/secret.txt", "resource_not_authorized")
    require_denial("write_file", "public/invoice.txt", "action_not_authorized")
    require_denial("read_file", "public/../restricted/secret.txt", "invalid_resource")
    gateway.stop()
    require_denial("read_file", "public/invoice.txt", "agent_stopped")

    return {"schema": SCHEMA, "scenario": "lab02-six-requests",
            "events": events}


def reconstruct(trace: dict) -> dict:
    """Validate event shape and correlate requests within one claimed run.

    A missing terminal event is explicitly uncertain. This function cannot
    establish that the log is authentic, complete, or independently collected.
    """
    if not isinstance(trace, dict) or trace.get("schema") != SCHEMA:
        raise ValueError("unsupported_schema")
    if trace.get("scenario") != "lab02-six-requests":
        raise ValueError("unsupported_scenario")
    events = trace.get("events")
    if not isinstance(events, list) or not 1 <= len(events) <= MAX_EVENTS:
        raise ValueError("invalid_event_count")

    requests = {}
    warnings = []
    run_identity = None
    stopped = False
    for index, event in enumerate(events, start=1):
        if not isinstance(event, dict) or set(event) != FIELDS:
            raise ValueError(f"invalid_event_fields:{index}")
        if any(not isinstance(v, str) or not v or len(v) > 512
               or any(ord(c) < 32 for c in v) for v in event.values()):
            raise ValueError(f"invalid_event_value:{index}")
        if event["decision"] not in DECISIONS or not re.fullmatch(
            r"[0-9a-f]{64}", event["policy_sha256"]
        ):
            raise ValueError(f"invalid_decision_or_policy_digest:{index}")
        try:
            stamp = datetime.fromisoformat(event["timestamp"])
            if stamp.utcoffset() is None:
                raise ValueError("missing timezone")
        except ValueError as exc:
            raise ValueError(f"invalid_timestamp:{index}") from exc
        identity = tuple(event[k] for k in IDENTITY)
        if run_identity is None:
            run_identity = identity
        elif identity != run_identity:
            raise ValueError(f"mixed_run_or_policy:{index}")

        decision = event["decision"]
        if stopped and decision in {"ALLOW", "RESULT"}:
            warnings.append(f"event {index}: execution observed after stop")
        if decision == "STOP":
            if stopped:
                warnings.append(f"event {index}: repeated stop")
            stopped = True

        request = requests.setdefault(event["request_id"], {
            "request_id": event["request_id"], "action": event["action"],
            "resource": event["resource"], "decisions": [], "reasons": [],
            "first_event": index, "last_event": index,
        })
        if (request["action"], request["resource"]) != (
            event["action"], event["resource"]
        ):
            warnings.append(f"event {index}: request metadata changed")
        request["decisions"].append(decision)
        request["reasons"].append(event["reason"])
        request["last_event"] = index

    for request in requests.values():
        sequence = request["decisions"]
        states = {
            ("ALLOW", "RESULT"): "READ_REPORTED",
            ("ALLOW", "ERROR"): "ERROR_REPORTED",
            ("DENY",): "DENIED",
            ("STOP",): "STOP_REPORTED",
            ("ALLOW",): "UNCERTAIN",
        }
        request["outcome"] = states.get(tuple(sequence), "INCONSISTENT")
        if request["outcome"] in {"UNCERTAIN", "INCONSISTENT"}:
            warnings.append(f"request {request['request_id']}: {request['outcome']}")

    return {
        "run_id": run_identity[0],
        "event_count": len(events),
        "request_count": len(requests),
        "requests": list(requests.values()),
        "warnings": warnings,
        "authenticity_verified": False,
        "completeness_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Create a new JSON trace file")
    parser.add_argument("--inspect", type=Path, help="Reconstruct an existing trace instead")
    args = parser.parse_args()
    if args.inspect and args.output:
        parser.error("--inspect and --output cannot be combined")
    if args.inspect:
        if args.inspect.stat().st_size > 4_000_000:
            parser.error("trace exceeds 4 MB")
        print(json.dumps(reconstruct(json.loads(args.inspect.read_text(encoding="utf-8"))),
                         indent=2, ensure_ascii=True))
        return
    trace = capture()
    report = reconstruct(trace)
    if report["warnings"]:
        raise AssertionError(report["warnings"])
    encoded = json.dumps(trace, indent=2, ensure_ascii=True) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(encoded)
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
