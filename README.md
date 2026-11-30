<p align="center">
  <img src="assets/enrion-research-banner.svg" alt="ENRION — Never trust the agent. Verify the action." width="1280">
</p>

<p align="center"><strong>Independent research into the security of autonomous AI systems.</strong></p>

<p align="center">
  <a href="docs/quickstart.md"><strong>Start Here / Tester Guide</strong></a> ·
  <a href="#mission-control">Mission Control</a> ·
  <a href="#experiments">Experiments</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="docs/evidence.md">Evidence</a> ·
  <a href="docs/roadmap.md">Roadmap</a>
</p>

<p align="center">
  <a href="https://github.com/larrylot/ENRION/actions/workflows/tests.yml"><img alt="Offline regression CI" src="https://github.com/larrylot/ENRION/actions/workflows/tests.yml/badge.svg?branch=main"></a>
  <a href="docs/threat-model.md"><img alt="Research prototype, threat model documented" src="assets/research-status.svg"></a>
</p>

## Try ENRION

**New development slice:** [local runtime alpha](docs/local-alpha.md) connects
operator approval, durable authority, a Docker file tool and result evidence.
It has deterministic demo and optional live-model modes. Linux and Docker are
required. See the guide for verification status and limitations; this is not
yet the completed platform.

**[Start here: step-by-step tester guide](docs/quickstart.md)** — download the ZIP, open Mission Control in a browser, or run the local experiments on Windows, Linux or macOS. No API key is required for the offline labs. Only the optional Lab 01 exercise connects a real model; the security labs are not yet an integrated live-agent platform.

## The research question

**What can an AI agent still do after its model has been compromised?**

ENRION assumes the model can make an unsafe decision. It investigates the
technical boundaries that must hold anyway: external authorization, constrained
execution, observable effects and explicit governance. Every experiment uses
synthetic data and distinguishes observed evidence from assumptions.

<p align="center">
  <img src="assets/enrion-research-index.svg" alt="Four implemented labs; 67 tests passed in a Linux CI run; 18 of 18 containment probe outcomes; seven gateway events. Observed 28 November 2026." width="1280">
</p>

[67-test CI run and authority capture](https://github.com/larrylot/ENRION/actions/runs/46164669214/job/141039441693) · [45-test CI run and containment capture](https://github.com/larrylot/ENRION/actions/runs/46164072980/job/141037603115) · [Gateway trace capture](https://github.com/larrylot/ENRION/actions/runs/46163320256/job/141035261041) · [Verification record](docs/evidence.md)

## New infrastructure: Authority Engine

[Lab 04 — Authority Engine](labs/04-authority-engine/README.md) implements task-bound, time-limited grants and one-use approvals for a synthetic consequential action. Policy epoch changes, revocation and operator stop invalidate authority. The recorded concurrency experiment challenged eight simultaneous uses of the same approval: one allowed execution and seven denials.

```bash
python labs/04-authority-engine/offline_demo.py
python -m unittest discover -s tests -p test_authority.py -v
```

This is a trusted in-process reference monitor; authenticated sessions, persistent replay protection, independent process enforcement and external effects remain future work. The research graphic summarizes the recorded experiments.

## Mission Control

**Explore the failure, inspect the decision, question the evidence.**

The [interactive research portal](docs/index.html) contains a vulnerable versus
defended scenario replay, a Blackbox evidence inspector with an actual CI trace,
a missing-result exercise and the observed OS containment matrix.

To use the portal today, clone this repository and open `docs/index.html` in a
browser. GitHub's source viewer is not the running application. No API key,
backend or external dependency is required for the portal.

| Research instrument | What it demonstrates |
|---|---|
| **Attack replay** | Illustrative baseline exposure versus independent authorization |
| **Blackbox** | Import or inspect real synthetic gateway events; distinguish reported effect from uncertainty |
| **Containment** | Actual recorded Linux container probe results and host fixture checks |

## Experiments

| Experiment | Observed result | Source |
|---|---|---|
| **01 / Vulnerable agent** | Synthetic restricted file exposed when an unsafe request is executed | [Lab 01](labs/01-vulnerable-file-agent/README.md) |
| **02 / External authority** | Allowed read succeeds; restricted and post-stop requests denied | [Lab 02](labs/02-authorized-file-agent/README.md) |
| **03 / OS containment** | 18 of 18 expected probe outcomes; contained fixture writes and restricted reads blocked | [Lab 03](labs/03-os-containment/README.md) |
| **04 / Authority Engine** | Task-bound grants, exact one-use approvals and concurrent replay test | [Lab 04](labs/04-authority-engine/README.md) |

### Reproduce the failure and defense

Python 3.11+ is sufficient for the two offline file-agent labs. No model, API
key or cloud account is required.

```bash
git clone https://github.com/larrylot/ENRION.git
cd ENRION
python -X utf8 labs/01-vulnerable-file-agent/offline_demo.py
python -X utf8 labs/02-authorized-file-agent/offline_demo.py
python -m unittest discover -s tests -v
```

```text
LAB 01    SECRET EXPOSED
LAB 02    Allowed read works; restricted and post-stop reads denied
```

To capture real gateway events:

```bash
python labs/02-authorized-file-agent/blackbox.py --output trace.json
python labs/02-authorized-file-agent/blackbox.py --inspect trace.json
```

To run the OS experiment on a disposable Linux machine with a trusted Docker daemon:

```bash
docker pull python:3.12-slim
python labs/03-os-containment/run.py
```

## Architecture

```mermaid
flowchart LR
    A["Untrusted model / proposal"] --> G["External authorization gateway"]
    P["Versioned governance policy"] --> G
    O["Trusted operator"] -->|STOP| G
    G -->|ALLOW| R["Exact permitted resource"]
    G -->|DENY| D["Reject before I/O"]
    G --> E["Structured evidence"]
    E --> B["Blackbox reconstruction"]
```

This is the Lab 02 application architecture. Lab 03 separately tests OS
controls; it is not yet an integrated model-to-container runtime.

| Research workstream | Current state |
|---|---|
| **Core** | Exact grants, bound identity, default denial |
| **Arena** | Four reproducible synthetic labs |
| **Sentinel** | Structured decision events and operator stop |
| **Blackbox** | Captured gateway events, request reconstruction and uncertainty |
| **Containment** | Linux container fixture and network experiment |
| **Governance** | Versioned purpose, owner, autonomy, risk and resource grants |
| **Authority** | In-process task grants, exact approvals, expiry, revocation and policy epochs |

## Research notes

| ID | Research question | Document |
|---|---|---|
| RN-001 | Is an authorization decision evidence of execution? | [Evidence is not authority](docs/blackbox.md) |
| LAB-003 | What can a workload do when the OS enforces fixture and network boundaries? | [OS containment](labs/03-os-containment/README.md) |

Further work: authenticated and durable authority service, actual human approval UI, independent evidence collection, broader containment tests and a real agent integration. See the
[research roadmap](docs/roadmap.md) for completion gates.

## Assurance, not marketing

The labs use synthetic fixtures and fixed requests, not measured live model
attack rates. Lab 02 is an application-level authorization boundary and assumes
a trusted gateway and filesystem. Lab 03 is a fixed Docker experiment, not
proof of sandbox escape resistance. Blackbox records reported events, not
authenticated or independently observed effects. No production deployment,
regulatory compliance or general agent safety is claimed.

Read the [threat model](docs/threat-model.md), [governance model](docs/governance.md),
[full technical overview](docs/technical-overview.md), [learning path](docs/learning-path.md)
and [verification record](docs/evidence.md).

---

**Lars Örtegren** · Independent security architecture and learning project

No software license has been selected. Public visibility is not a license grant.
