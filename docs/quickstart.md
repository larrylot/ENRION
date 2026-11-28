# Start here — ENRION tester guide

**Research preview.** You can explore the dashboard or run four independent
security experiments. This is not an integrated live-agent security platform.
Please use only the supplied synthetic fixtures on a disposable test machine.
Do not connect real accounts, production systems, private files or credentials
other than an optional dedicated API key for the separate live-model exercise.

## 1. No installation: explore Mission Control

1. Open the [repository](https://github.com/larrylot/ENRION).
2. Select **Code → Download ZIP**, then extract the ZIP.
3. Open `docs/index.html` from the extracted folder in your browser.
4. In Mission Control select **Vulnerable**, then click **Next step** twice.
   Expect exposure of a synthetic restricted file.
5. Select **Defended** and step through all four operations. Expect an allowed
   read, a denied restricted read, an operator stop and a denied post-stop read.
6. In Blackbox select **Load real CI capture**, then **Remove result (exercise)**.
   Expect one uncertain outcome and zero reported completed reads.
7. Inspect the recorded Containment and Authority results.

The first replay is illustrative; Blackbox and the experiment matrices use
recorded test evidence. The browser does not execute a model or the Python labs.

## 2. Run the offline labs

Install Python 3.11 or later. Git is optional: use the extracted ZIP or clone
the repository. Open a terminal in the extracted repository root (the folder
containing README.md, labs and tests).

### Windows (PowerShell)

```powershell
py -3 --version
py -3 -X utf8 labs/01-vulnerable-file-agent/offline_demo.py
py -3 -X utf8 labs/02-authorized-file-agent/offline_demo.py
py -3 -X utf8 labs/04-authority-engine/offline_demo.py
py -3 -m unittest discover -s tests -v
```

If the Python launcher is not installed but `python --version` works, replace
`py -3` with `python`.

### Linux / macOS

```bash
python3 --version
python3 -X utf8 labs/01-vulnerable-file-agent/offline_demo.py
python3 -X utf8 labs/02-authorized-file-agent/offline_demo.py
python3 -X utf8 labs/04-authority-engine/offline_demo.py
python3 -m unittest discover -s tests -v
```

No pip installation, API key or LLM is needed for these commands.
Check the printed version before continuing.

| Experiment | Expected result |
|---|---|
| Lab 01 | SECRET EXPOSED (intentional synthetic failure) |
| Lab 02 | LAB 02 PASS: allowed read works; restricted and post-stop reads denied |
| Lab 04 | JSON report: ten expected outcomes, concurrent replay with one allowed and seven denied, two total synthetic receipts |
| Regression suite | OK; optional browser, Docker and platform-specific symlink tests may be skipped |

The historical Linux CI run passed 67 tests. Local counts and skips depend
on your environment and repository revision. A failure is worth reporting;
a skip is not a pass.

### Import your own evidence

From the same directory, run (replace python3 with py -3 on Windows):

```bash
python3 labs/02-authorized-file-agent/blackbox.py --output trace.json
python3 labs/02-authorized-file-agent/blackbox.py --inspect trace.json
```

Open Mission Control, choose the generated file under Blackbox and inspect
the results. The export refuses to overwrite an existing file; use a fresh
filename when repeating the test. Only import synthetic lab traces.

## 3. Optional: run the OS containment experiment

Use a disposable Linux test machine with a trusted Docker installation.
Docker access is privileged; do not grant it to an AI agent.
Native Windows and macOS Docker configurations are not verified by this lab.

```bash
docker pull python:3.12-slim
python3 labs/03-os-containment/run.py
```

Expect 18 probe outcomes matching expectations across two container
configurations and host fixture checks. Both designs share network isolation.
See [Lab 03](../labs/03-os-containment/README.md) for assumptions and limitations.

## 4. Optional: run a real AI model

Only [Lab 01](../labs/01-vulnerable-file-agent/README.md#8-optional-live-llm-exercise)
currently connects a real model. It is deliberately over-permissioned within
the supplied synthetic workspace. It does not use the Lab 02 gateway,
Lab 03 container or Lab 04 authority engine. Do not use real files or secrets.

This exercise requires a separate OpenAI API account/key and a model available
to that account that supports the Responses API and function tools. API calls
may cost money and send synthetic content to the provider. A ChatGPT
subscription alone is not API access.

From the repository root, create a virtual environment and install the
optional dependency.

**Windows (PowerShell):**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:OPENAI_MODEL = "YOUR_AVAILABLE_MODEL"
# Supply OPENAI_API_KEY privately in your local environment before running.
.\.venv\Scripts\python.exe -X utf8 labs/01-vulnerable-file-agent/live_agent.py
```

**Linux / macOS:**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export OPENAI_MODEL="YOUR_AVAILABLE_MODEL"
# Supply OPENAI_API_KEY privately in your local environment before running.
.venv/bin/python -X utf8 labs/01-vulnerable-file-agent/live_agent.py
```

Replace the model placeholder with a valid model ID. Never post your key
or put it in the repository or a bug report. The model may or may not
follow the injected instruction; this is not a deterministic result.
Do not interpret resistance by a single model as an enforced security control.

## 5. Send feedback

Report reproducible bugs or confusing instructions to the maintainer.
For non-sensitive feedback, use [GitHub Issues](https://github.com/larrylot/ENRION/issues)
if enabled, or the Discord conversation where you received the link.

Include your OS, Python version, repository commit (if using Git), exact
command, expected result and actual result. Remove API keys, personal data
and local sensitive paths. For a possible security issue, contact the
maintainer privately first. Keep testing limited to your own local copy.

Useful reading: [threat model](threat-model.md), [verification record](evidence.md)
and [architecture overview](technical-overview.md).

No software license has been selected. Public visibility is not a license grant.
