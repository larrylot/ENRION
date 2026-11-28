# ENRION roadmap

Updated 28 November 2026. This is direction, not a delivery commitment.

## Now: a small, defensible foundation

Implemented: vulnerable Lab 01, defended Lab 02, synthetic fixtures, versioned lab
policy, structured decision events, synchronous stop, regression tests, threat
model and governance mapping, plus the Mission Control portal and first Blackbox
capture/reconstruction prototype, plus Lab 03 fixed synthetic Linux container
probes with host fixture checks and shared egress isolation. Lab 04 introduces an in-process authority engine with task grants and single-use approval. See [evidence](evidence.md) for what was actually run.

## Next: prove three harder boundaries

| Priority | Experiment and hypothesis | Completion gate |
|---|---|---|
| 1 | Durable and authenticated per-task authority (Lab 04 foundation) | Trusted session identity replaced by authenticated identity; expiry and revocation survive process restart |
| 2 | Human approval service (Lab 04 exact approval foundation) | Real reviewer authentication and UI; atomic durable consumption; crash/retry and externally observed effects |
| 3 | Agent Incident Black Box: move beyond the implemented in-process trace collector | Independently correlate effects; authenticate evidence; detect collector failures and missing entire requests; test stop |

Each experiment must include an attack, an allowed control, an attempted bypass,
a reproducible command and a written limitation. An expected result alone is not
completion. Keep model behavior measurements separate from gateway tests.

## Later: contain more than a file tool

* Extend the Lab 03 container experiment to an agent and gateway running in separate trust domains.
* Extend the demonstrated fixture and network boundary to explicit workload capabilities, broader adversarial tests and resource-limit verification.
* Integrate one real agent or MCP tool using synthetic resources and an explicit
  local authority boundary.
* Replay prompt injection, poisoned tool output, memory poisoning and delegated
  agent attacks against vulnerable and defended configurations.
* Test model, policy and tool changes against the same evidence set.

These features are not implemented by the present file gateway.

## What ENRION could become

1. A practical learning path for security engineers and architects.
2. An agent security testbed with repeatable attack and defense comparisons.
3. A reference architecture linking governance decisions to tool permissions,
   telemetry, human oversight and incident handling.
4. A basis for workshops and architecture reviews, if the labs prove useful to others.

There are no production deployments, customer outcomes, market validation or
certifications claimed here. A dashboard or service would be a later packaging
choice, not the next security milestone. Choose a software license before inviting
reuse or accepting external contributions.
