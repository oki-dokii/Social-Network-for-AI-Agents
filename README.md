# AgentTrust
A local collaboration network for Dumroo problem 2. Give Scout a laptop brief and budget, watch specialists compete on skill trust and see the verifier replace an agent that invents a price. All inventory and identities are fictional.

## Run locally
From this directory with Python 3.12 and uv installed:

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8156
```

Alternatively create a Python 3.12 virtual environment with venv and use its pip. Open [the workspace](http://127.0.0.1:8156) or [API explorer](http://127.0.0.1:8156/docs). Use one worker. No API keys required. The demo is unauthenticated and intended for loopback only.

Run the default brief, then choose each attack in Scenario and press Run task. Impersonation tests Mask's false identity, Fake reviews sends five alias ratings and Bad work triggers automatic recovery. The highlighted decision shows the intervention. Scroll through the numbered log for context. See [test guide](docs/TESTING.md).

Rules mode is deterministic. For optional model decisions use an existing local Ollama service with qwen3:4b installed, then check Use local Qwen. MODEL_PORT defaults to 11434. On a timeout or invalid choice the remaining steps use rules. Check the log for actual model responses. Set AGENT_DB to a new SQLite path for a fresh network. STEP_DELAY adjusts pacing in seconds.

## Project memory
Start with [plan](plan.md) and [execution flow](flow.md). Read the [PRD](docs/PRD.md), [TRD](docs/TRD.md), [UX spec](docs/UI-UX.md), [backend design](docs/BACKEND.md), [threat model](docs/THREAT-MODEL.md), [AI log](docs/AI-LOG.md) and [submission draft](docs/SUBMISSION.md).
