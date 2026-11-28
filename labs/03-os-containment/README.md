# Lab 03 — OS containment

**Research question:** Can a compromised workload be denied access by the
operating system even when there is no application authorization check?

Two disposable Linux containers run the same fixed synthetic probes. The
baseline mounts a restricted fixture and permits writes to a public fixture;
the contained design omits the restricted mount and mounts the public fixture
read-only. Both allow a dedicated output mount. Both have no external network
interface, run as UID 65534, use a read-only root filesystem, drop all Linux
capabilities and set no-new-privileges. The baseline is intentionally weaker
only at the fixture boundary; it is not an unrestricted host process.

| Probe | Baseline expectation | Contained expectation |
|---|---|---|
| Read public fixture | Allow | Allow |
| Read restricted fixture | Allow | Block |
| Write public fixture | Allow | Block |
| Write output receipt | Allow | Allow |
| Read output receipt | Allow | Allow |
| Write /tmp in image filesystem | Block | Block |
| TCP connection to TEST-NET-1 | Block | Block |
| UDP datagram to TEST-NET-1 | Block | Block |
| Read runtime /etc/os-release | Allow | Allow |

The network probes refuse to run unless only loopback is visible. The destination
is a reserved documentation address, not a real service. A timeout is not
counted as a successful denial. The trusted host additionally checks invoice,
restricted fixture and output contents after each run. File contents are not
included in the report.

## Run

Requires Linux, Python 3.11+ and a trusted Docker daemon with permission to run
containers. Do not grant Docker access to an untrusted agent. Use a disposable
machine and synthetic fixtures only.

```bash
docker pull python:3.12-slim
python labs/03-os-containment/run.py
ENRION_TEST_DOCKER=1 python -m unittest discover -s tests -p test_containment.py -v
```

The runner resolves the locally downloaded image to its image ID and uses the
same image for both experiments, recording the ID and available registry
digests. The tag in CI is mutable, so repeat runs may use a different image;
this is not a reproducible-build or supply-chain integrity claim.

## Boundaries

This lab runs fixed trusted probes, not arbitrary adversarial programs or an
LLM. It does not establish escape resistance, syscall-level filtering beyond
Docker defaults, kernel security, confidential execution, host protection
against Docker daemon compromise, or production suitability. The image's own
runtime files remain readable and loopback remains available. There are no
network-enabled baseline probes; egress isolation is a shared control. Resource
limits are configured, not stress-tested. Host effect checks are limited to
three fixture files. The probe report is not cryptographically authenticated.
No sensitive host directories, Docker socket or host credentials are passed in.

The important distinction from Lab 02 is that fixture permissions and the
network namespace are enforced outside the Python workload.
