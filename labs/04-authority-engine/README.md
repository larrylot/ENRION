# Lab 04 — Authority Engine

**Research question:** Can a compromised agent reuse, change or transfer a
previously approved consequential action?

This lab implements a trusted, single-process reference monitor. The synthetic
operation records a receipt in memory; it never writes to an external service
or filesystem. The trusted runner supplies a session with agent and task
identity. Issuer and reviewer functions are assumed outside the model's reach.

## Authority contract

1. An issuer grants one agent/task the exact operation and resource, with a
   bounded monotonic lifetime and current policy epoch.
2. A reviewer approves the exact immutable request, including payload bytes,
   bound to the grant and session. Approval expiry cannot exceed grant expiry.
3. Execution checks stop, grant validity, scope, policy epoch and approval
   binding before consuming the approval and recording the synthetic effect.
4. A single lock serializes consumption, effects, revocation and stop. An
   already committed effect is not undone by revocation.

The event stream does not contain approval tokens or payload contents.
The synthetic receipt contains a payload digest, not an external effect proof.

## Reproduce

```bash
python labs/04-authority-engine/offline_demo.py
python -m unittest discover -s tests -p test_authority.py -v
```

The test suite checks missing authority, different identity or task, action,
resource, payload and grant substitution, expiry, policy invalidation,
revocation, stop, and eight simultaneous requests using the same approval.
The expected concurrency outcome is one allowed execution and seven denials.
See [verification record](../../docs/evidence.md) for observed results.

## Assurance boundary

The session and reviewer identity are trusted inputs, not authenticated users.
There is no network service, independent trust domain, signed policy or
delegation chain. A compromised Python process can bypass its own checks.
The in-memory lock provides concurrency control only within one engine
instance. It is not distributed exactly-once execution, crash recovery,
transactional external effects, durable replay prevention or independent audit.
Grants can be issued only for the one fixed synthetic action. Memory growth
and denial-of-service are not bounded in this short-lived lab. The demo uses
an injected clock to make expiry tests deterministic.

A later service must establish authenticated caller identity outside the model,
persist consumption atomically, bind an external execution receipt, and test
crash/retry behavior. A real human approval UI is not implemented here.
