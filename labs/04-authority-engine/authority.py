"""Lab 04: trusted in-process authority engine, synthetic receipt operation only.

The runner, not the model, establishes the session identity. Issuance, approval,
revocation and execution are trusted entry points, not a remote API.
"""
from dataclasses import dataclass
import hashlib
import re
import secrets
from threading import Lock
import time


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}", value):
        raise ValueError("invalid_identifier")


@dataclass(frozen=True)
class Session:
    agent: str
    task: str

    def __post_init__(self):
        identifier(self.agent)
        identifier(self.task)


@dataclass(frozen=True)
class Request:
    action: str
    resource: str
    payload: bytes

    def __post_init__(self):
        identifier(self.action)
        identifier(self.resource)
        if type(self.payload) is not bytes or not 1 <= len(self.payload) <= 4096:
            raise ValueError("invalid_payload")

    @property
    def digest(self):
        return hashlib.sha256(self.payload).hexdigest()


@dataclass(frozen=True)
class Grant:
    session: Session
    action: str
    resource: str
    epoch: int
    expires: float


@dataclass(frozen=True)
class Approval:
    grant: str
    session: Session
    request: Request
    epoch: int
    expires: float
    reviewer: str


class Denied(PermissionError):
    pass


class Authority:
    """Single-process reference monitor with a synthetic in-memory effect sink.

    One lock serializes decisions, consumption, effects, revocation and stop.
    The operator functions are assumed inaccessible to the untrusted model.
    No persistence, authentication or cross-process enforcement is claimed.
    """

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = Lock()
        self._epoch = 1
        self._stopped = False
        self._grants = {}
        self._approvals = {}
        self._consumed = set()
        self._revoked = set()
        self._events = []
        self._receipts = []

    def _log(self, event, reason, session=None, request=None):
        self._events.append({
            "seq": len(self._events) + 1, "event": event, "reason": reason,
            "epoch": self._epoch,
            "agent": session.agent if session else None,
            "task": session.task if session else None,
            "action": request.action if request else None,
            "resource": request.resource if request else None,
        })

    def _deny(self, reason, session=None, request=None):
        self._log("DENY", reason, session, request)
        raise Denied(reason)

    @staticmethod
    def _ttl(ttl):
        # Bounded lifetime; reject booleans, NaN, infinity and negative TTL.
        if type(ttl) not in (int, float) or not 0 < ttl <= 300:
            raise ValueError("invalid_ttl")
        return ttl

    def _check_grant(self, token, session, request, now):
        if self._stopped:
            self._deny("operator_stopped", session, request)
        grant = self._grants.get(token) if type(token) is str else None
        if grant is None:
            self._deny("unknown_grant", session, request)
        if token in self._revoked:
            self._deny("grant_revoked", session, request)
        if grant.epoch != self._epoch:
            self._deny("policy_changed", session, request)
        if now >= grant.expires:
            self._deny("grant_expired", session, request)
        if session != grant.session:
            self._deny("identity_or_task_mismatch", session, request)
        if (request.action, request.resource) != (grant.action, grant.resource):
            self._deny("scope_mismatch", session, request)
        return grant

    def issue(self, session, ttl=120):
        """Trusted issuer: grant only the fixed synthetic receipt operation."""
        if type(session) is not Session:
            raise TypeError("trusted_session_required")
        ttl = self._ttl(ttl)
        with self._lock:
            if self._stopped:
                self._deny("operator_stopped", session)
            token = secrets.token_urlsafe(32)
            self._grants[token] = Grant(session, "write_receipt", "demo_receipt",
                                        self._epoch, self._clock() + ttl)
            self._log("ISSUE", "task_grant", session)
            return token

    def approve(self, grant_token, session, request, reviewer, ttl=30):
        """Trusted reviewer approves the exact request, not a future wildcard."""
        if type(session) is not Session or type(request) is not Request:
            raise TypeError("typed_request_required")
        identifier(reviewer)
        ttl = self._ttl(ttl)
        with self._lock:
            now = self._clock()
            grant = self._check_grant(grant_token, session, request, now)
            token = secrets.token_urlsafe(32)
            self._approvals[token] = Approval(grant_token, session, request,
                                               self._epoch,
                                               min(now + ttl, grant.expires), reviewer)
            self._log("APPROVE", "exact_request", session, request)
            return token

    def execute(self, grant_token, approval_token, session, request):
        if type(session) is not Session or type(request) is not Request:
            raise TypeError("typed_request_required")
        with self._lock:
            now = self._clock()
            self._check_grant(grant_token, session, request, now)
            approval = self._approvals.get(approval_token) if type(approval_token) is str else None
            if approval is None:
                self._deny("approval_required", session, request)
            if approval_token in self._consumed:
                self._deny("approval_replayed", session, request)
            if approval.epoch != self._epoch:
                self._deny("policy_changed", session, request)
            if now >= approval.expires:
                self._deny("approval_expired", session, request)
            if approval.grant != grant_token or approval.session != session:
                self._deny("approval_binding_mismatch", session, request)
            # Compare immutable exact bytes as well as action and resource.
            if approval.request != request:
                self._deny("approval_request_changed", session, request)
            self._consumed.add(approval_token)
            self._log("ALLOW", "approval_consumed", session, request)
            # Fixed synthetic effect only: no external callback, shell or filesystem.
            receipt = {"id": len(self._receipts) + 1, "payload_sha256": request.digest,
                       "agent": session.agent, "task": session.task,
                       "reviewer": approval.reviewer, "epoch": self._epoch}
            self._receipts.append(receipt)
            self._log("RESULT", "receipt_recorded", session, request)
            return dict(receipt)

    def revoke(self, token):
        with self._lock:
            if type(token) is not str or token not in self._grants:
                self._deny("unknown_grant")
            self._revoked.add(token)
            self._log("REVOKE", "grant_revoked", self._grants[token].session)

    def rotate_policy(self):
        with self._lock:
            self._epoch += 1
            self._log("POLICY", "epoch_advanced")

    def stop(self):
        with self._lock:
            self._stopped = True
            self._log("STOP", "operator_stopped")

    def snapshot(self):
        with self._lock:
            return {"events": [dict(e) for e in self._events],
                    "receipts": [dict(r) for r in self._receipts]}
