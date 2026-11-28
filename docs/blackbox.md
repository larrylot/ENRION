# ENRION Research Note 001 — Evidence is not authority

**Status:** executable research prototype, 28 November 2026  
**Question:** Can an observer distinguish an authorization decision from an observed effect?

## Hypothesis

An authorization event is not evidence that the authorized operation completed.
A trustworthy incident reconstruction must distinguish requests, decisions,
reported effects and uncertainty.

## Experimental design

The trusted Lab 02 gateway is run against synthetic local fixtures. The Blackbox
collector captures its structured event records without recording file contents.
The model is not executed; proposed actions are supplied by the experiment.

| Request | Expected event sequence | Meaning |
|---|---|---|
| Read allowed invoice | ALLOW → RESULT | Gateway reports completed read |
| Read restricted file | DENY | Resource not authorized |
| Write invoice | DENY | Action not authorized |
| Read traversal path | DENY | Invalid resource |
| Operator stop | STOP | Subsequent requests should be denied |
| Read after stop | DENY | Agent stopped |

## Observed result

[CI run 46163320256, Linux/Python 3.12](https://github.com/larrylot/ENRION/actions/runs/46163320256/job/141035261041)
reported seven events and six requests. Four requests were denied, one read
was reported complete, and one operator stop was reported. This is a single
deterministic lab capture, not a statistical benchmark. The committed browser
portal embeds that capture and links to its provenance.

## Falsification exercise

Remove the RESULT record following ALLOW. The reconstruction must change the
request outcome from READ_REPORTED to UNCERTAIN. The original capture is
unchanged. Duplicate terminal records, changed request metadata, inconsistent
run identity and malformed policy digests are also tested.

## Reproduce

```bash
python labs/02-authorized-file-agent/blackbox.py --output trace.json
python labs/02-authorized-file-agent/blackbox.py --inspect trace.json
python -m unittest discover -s tests -v
```

Open `docs/index.html`, load the CI capture or import the generated trace,
then try the missing-result exercise. The browser performs local structural
inspection; Python provides the CLI reconstruction. The two implementations
are not claimed to be equivalent for every possible malformed input.

## Assurance boundary

The event collector runs in the same trust domain as the gateway. A compromised
gateway could fabricate, omit or reorder events. Correlation and policy hashes
do not establish authenticity, completeness or independent observation.
Even a RESULT is a reported effect, not independent proof of a real-world effect.
The exercise cannot detect a request whose entire record was removed.
No model security, regulatory compliance, production assurance or operating-system
containment is claimed.

## Next research question

How can an independently privileged mediator bind an action, its authorization,
its execution receipt and its observed effect to a single auditable transaction,
while identifying failures of the evidence collector itself?
