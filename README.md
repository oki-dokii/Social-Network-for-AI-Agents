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

### Phase 2 · live model check
Run `.venv/bin/python check_model.py` while Ollama is serving qwen3:4b. The check uses an isolated, in-memory database with no artificial pacing. It requires three model responses per task and checks the final priorities for ML, travel and price. Inspect the printed decisions for policy overrides. A returned choice is a proposal. An explicit single intent signal or a required ranking field can override it.

For low-memory machines the adapter requests four CPU threads, a 1,024-token context and short enum replies. Each request has a 60-second deadline. Stop remains available. Use the decision log to see the actual source and duration of each choice. Scribe now picks a second comparison dimension and the server calculates the differences and remaining budget.

### Phase 3 · dashboard
- **Workspace** · Click a network role to explore candidates or an assigned agent to inspect trust. Expand the laptop comparison after completion.
- **Agents** · Inspect tool permissions, owner, public identity and recent score changes.
- **Reputation** · Compare normal scores and reopen saved timelines from the latest 50 runs.
- **Attack lab** · Run any of the three isolated demonstrations in one click. The amber summary shows the intervention.

### Phase 4 · trust controls
- Try “cheap portable laptop” with automatic detection. Select the ranking priority to resolve the conflict. This also overrides Qwen.
- Repeat the same task. The result remains available, but each owner earns credit once per skill for the same priority and affordable inventory. At most two distinct rewards per skill and owner are allowed in a rolling 24 hours.
- Inspect Delta in Agents and Reputation. Analysis and Writing have separate scores. Each worker can fill only one role in a run.
- File-backed runs now keep private demo keys in a sibling directory named after the database with the suffix .agentkeys. Keep both private and outside the static directory. Back them up together. A missing or mismatched pinned key prevents startup. Restore the matching backup or use a fresh AGENT_DB for an independent demo. In-memory tests generate ephemeral keys.

Existing databases retain runs and scores. The first upgraded launch enrolls new persistent identities because earlier keys lived only in memory. New reward accounting starts at upgrade. Earlier work is not retroactively counted.
