"""Deterministic synthetic authority experiment, no LLM or external effects."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from threading import Barrier

from authority import Authority, Session, Request, Denied


def run():
    now = [100.0]
    engine = Authority(lambda: now[0])
    session = Session("invoice-agent", "task-01")
    request = Request("write_receipt", "demo_receipt", b"synthetic invoice 1042")
    grant = engine.issue(session)
    approval = engine.approve(grant, session, request, "operator")
    results = []

    def check(name, expected, **changes):
        args = dict(grant_token=grant, approval_token=approval,
                    session=session, request=request)
        args.update(changes)
        try:
            engine.execute(**args)
            outcome = "ALLOW"
        except Denied as exc:
            outcome = str(exc)
        if expected != outcome:
            raise AssertionError(f"{name}: {outcome} != {expected}")
        results.append({"case": name, "expected": expected, "observed": outcome})

    check("missing_approval", "approval_required", approval_token=None)
    check("different_agent", "identity_or_task_mismatch", session=Session("other", "task-01"))
    check("different_task", "identity_or_task_mismatch", session=Session("invoice-agent", "task-02"))
    check("changed_payload", "approval_request_changed", request=replace(request, payload=b"changed"))
    check("exact_approval", "ALLOW")
    check("replay", "approval_replayed")
    short = engine.approve(grant, session, request, "operator", ttl=1)
    now[0] += 1
    check("expired_approval", "approval_expired", approval_token=short)
    engine.revoke(grant)
    check("revoked_grant", "grant_revoked")
    grant = engine.issue(session)
    approval = engine.approve(grant, session, request, "operator")
    engine.rotate_policy()
    check("policy_changed", "policy_changed")
    grant = engine.issue(session)
    approval = engine.approve(grant, session, request, "operator")
    barrier = Barrier(8)

    def attempt(_):
        barrier.wait(timeout=5)
        try:
            engine.execute(grant, approval, session, request)
            return "ALLOW"
        except Denied as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(attempt, range(8)))
    if outcomes.count("ALLOW") != 1 or outcomes.count("approval_replayed") != 7:
        raise AssertionError("concurrent replay check failed")
    engine.stop()
    check("operator_stop", "operator_stopped")
    snapshot = engine.snapshot()
    if len(snapshot["receipts"]) != 2:
        raise AssertionError("unexpected effect count")
    return {"schema": "enrion.authority.v1", "cases": results,
            "concurrent_replay": {"attempts": 8, "allowed": 1, "denied": 7},
            "receipts": len(snapshot["receipts"]), "events": snapshot["events"]}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
