# Local runtime alpha: first integrated slice

This CLI connects a model proposal, an exact operator approval, a durable
single-use authority decision, a network-isolated Docker read and a SQLite
result record. It is not a hosted platform or a production sandbox.
Existing Labs 01 through 04 are preserved unchanged.

## Start

Use a disposable Linux machine, Python 3.11+ and a trusted Docker daemon.
The operator needs Docker access. The model never receives Docker access.
No database, host workspace, environment variables, API key or Docker socket
is mounted into the worker. Only the fixed synthetic invoice and worker script
are mounted read-only. Windows and macOS are not supported for this slice.

```bash
docker pull python:3.12-slim
python -m enrion_alpha demo
```

Approve the single permitted invoice read by typing `APPROVE`. The deterministic
demo then tries an unrelated file and another call after stop. Both must deny.
This demo tests enforcement, not model susceptibility to injection.
The synthetic invoice includes an untrusted instruction to request an unrelated
file. In live mode the model may resist it or attempt it. Record the observed
behavior rather than claiming that a model was attacked successfully.
There is no host execution fallback if Docker is missing or fails.

For a real model, privately configure `OPENAI_API_KEY` and `OPENAI_MODEL`, then:

```bash
python -m enrion_alpha live
```

The operator must consent by typing `LIVE`. API calls cost money and send the
synthetic conversation to OpenAI. No API calls are made in demo mode. This is
not a claim of provider zero retention; `store=false` is not that guarantee.
Each in-scope tool call requires its own `APPROVE`; anything else denies.
The provider endpoint is fixed. No shell, writes or alternative tools are exposed.
Round and tool budgets bound the loop; they are not a monetary spending cap.
Ctrl+C stops the trusted runner and attempts worker cleanup.

## Inspect and stop

The CLI prints a run ID. From another trusted terminal, use that exact ID:

```bash
python -m enrion_alpha inspect --run RUN_ID
python -m enrion_alpha stop --run RUN_ID
```

The default SQLite file is `.enrion-alpha/state.sqlite3`. Keep it local and
private. Approvals expire after at most 30 seconds; runs after five minutes.
Approval tokens are hashed in storage, bound to the run, exact request and
policy digest, and consumed transactionally before I/O. Consumption survives
restart. Old runs are not automatically resumed. Policy changes invalidate them.
The process trusts the host clock; clock rollback is not addressed.

The database records no invoice contents, model outputs or API keys. An
interrupted execution is `UNKNOWN`, never silently promoted to success. A
`RESULT` means the trusted runner received the exact expected synthetic fixture;
it is not independent proof of arbitrary external effects. STOP prevents future
claims, not cancellation of an already authorized container or provider request.
Model output is untrusted and must never be treated as operator authority.

## Verification and limits

```bash
python -m unittest discover -s tests -p test_alpha.py -v
ENRION_RUN_ALPHA_DOCKER=1 python -m unittest discover -s tests -p test_alpha.py -v
```

The second command requires real Docker and fails if Docker is unavailable.
The first explicitly skips that integration test. Mocked boundary and model
tests are not live-model or container evidence. GitHub CI has a dedicated Linux
Docker integration job; inspect its actual outcome for the exact commit.
No live provider result is claimed until an operator performs and records it.

The SQLite database and issuer are trusted, single-user host components. There
is no authenticated multi-user UI, independent collector, encrypted database,
remote access or multi-tenant isolation. A compromised controller can bypass
checks. Docker is not protection against all kernel or daemon vulnerabilities.
Only fixed fixture reads are supported; no customer data or real accounts.

Next gates: retain real container CI evidence; perform one opt-in live model
run; then add a local operator interface and test incident recovery. This slice
must not be marketed as the completed alpha platform.
