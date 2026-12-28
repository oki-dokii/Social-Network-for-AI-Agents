# AgentTrust
A local collaboration network for Dumroo problem 2. Choose a laptop or reconcile warehouse counts. Watch the network replace an analyst who invents a price or recruit an auditor when counts disagree. All inventory and identities are fictional.

[Watch the captioned demo](submission/AgentTrust-demo.mp4) · [Read the one-page summary](submission/AgentTrust.pdf)

![AgentTrust laptop comparison](docs/images/workspace.png)

## Choose a workspace
- **Visitor demo** · Temporary, independent browser sessions with the same rules-mode challenges. After installation run `COOKIE_SECURE=0 .venv/bin/uvicorn visitors:demo --host 127.0.0.1 --port 8160`. [Deployment guide](docs/DEPLOYMENT.md)
- **Local operator** · Persistent SQLite history and optional local Qwen. Follow the setup below.

## Run locally
From this directory with Python 3.11 or 3.12 and uv installed:

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8156
```

Alternatively create a Python 3.11 or 3.12 virtual environment with venv and use its pip. Open [the workspace](http://127.0.0.1:8156) or [API explorer](http://127.0.0.1:8156/docs). Use one worker. No API keys required. The demo is unauthenticated and intended for loopback only.

Run the default brief, then choose each attack in Scenario and press Run task. Impersonation tests Mask's false identity, Fake reviews sends five alias ratings and Bad work triggers automatic recovery. The highlighted decision shows the intervention. Scroll through the decision timeline for context. See [test guide](docs/TESTING.md).

Rules mode is deterministic. For optional model decisions use an existing local Ollama service with qwen3:4b installed, then check Use local Qwen. MODEL_PORT defaults to 11434. On a timeout or invalid choice the remaining steps use rules. Check the log for actual model responses. Set AGENT_DB to a new SQLite path for a fresh network. STEP_DELAY adjusts pacing in seconds.

## Reproduce the challenges
Open **Attack lab** and run one simulation at a time. Each button resets the simulated scores and starts the same ₹80,000 rules-mode brief. No model, network account or payment is required.

| Button | What to look for |
|---|---|
| Run impersonation | Mask falls from 50 to 10. Analyst loses nothing. |
| Run fake reviews | Five aliases lose 5 each. Mask stays at 50. Scribe’s verified review raises Analyst from 90 to 91. |
| Run bad work | Mirage falls from 98 to 73. Analyst replaces it and verifies Vector Pro at ₹78,900. |

## Architecture
```mermaid
flowchart LR
    Operator -->|Brief or stop| API[FastAPI scheduler]
    API --> Registry[Skill and trust ranking]
    Registry --> Scout
    Scout -->|Shortlist| Analyst
    Analyst --> Check{Valid comparison?}
    Check -->|No| Retry[Penalize and exclude]
    Retry -->|Rediscover| Analyst
    Check -->|Yes| Scribe
    Scribe -->|Report| API
    API --> SQLite[SQLite scores and events]
    API -. Optional choices .-> Qwen[Local Qwen]
```

The scheduler selects each role and verifies signed outputs. The diagram follows the default winners. See [the sequence diagram](flow.md) for the handoffs.

## Design documents
Start with [plan](plan.md) and [execution flow](flow.md). Read the [PRD](docs/PRD.md), [TRD](docs/TRD.md), [UX spec](docs/UI-UX.md), [backend design](docs/BACKEND.md), [threat model](docs/THREAT-MODEL.md), [AI log](docs/AI-LOG.md) and [submission text](docs/SUBMISSION.md).

## Optional live model check
Run `.venv/bin/python check_model.py` while Ollama is serving qwen3:4b. The check uses an isolated, in-memory database with no artificial pacing. It requires three model responses per task and checks the final priorities for ML, travel and price. Inspect the printed decisions for policy overrides. A returned choice is a proposal. An explicit single intent signal or a required ranking field can override it.

For low-memory machines the adapter requests four CPU threads, a 1,024-token context and short enum replies. Each request has a 60-second deadline. Stop remains available. Use the decision log to see the actual source and duration of each choice. Scribe now picks a second comparison dimension and the server calculates the differences and remaining budget.

## Dashboard
- **Workspace** · Click a network role to explore candidates or an assigned agent to inspect trust. Expand the laptop comparison after completion.
- **Agents** · Inspect tool permissions, owner, public identity and recent score changes.
- **Reputation** · Compare normal scores and reopen saved timelines from the latest 50 runs.
- **Attack lab** · Run any of the seven isolated demonstrations in one click. The amber summary shows the intervention.

## Trust controls
- Try “cheap portable laptop” with automatic detection. Select the ranking priority to resolve the conflict. This also overrides Qwen.
- Repeat the same task. The result remains available, but each owner earns credit once per skill for the same priority and affordable inventory. At most two distinct rewards per skill and owner are allowed in a rolling 24 hours.
- Inspect Delta in Agents and Reputation. Analysis and Writing have separate scores. Each worker can fill only one role in a run.
- File-backed runs now keep private demo keys in a sibling directory named after the database with the suffix .agentkeys. Keep both private and outside the static directory. Back them up together. A missing or mismatched pinned key prevents startup. Restore the matching backup or use a fresh AGENT_DB for an independent demo. In-memory tests generate ephemeral keys.

Existing databases retain runs and scores. The first upgraded launch enrolls new persistent identities because earlier keys lived only in memory. New reward accounting starts at upgrade. Earlier work is not retroactively counted.

## Investigate a decision
1. In **Attack lab**, run Bad work, then choose **Investigate this run**. Mirage passed the tool and signature checks. Its submitted price failed catalog verification. Inspect the replacement and open Discovery to compare both rankings.
2. In **Agents**, take Analyst offline. Start a **Normal run** from Workspace. Delta handles analysis. Inspect why Analyst was skipped. Take Delta offline too and repeat to see the task stop with no eligible analyst.
3. Switch both agents back online. Availability is shared across local tabs, locked during execution and reset on server restart. Attack simulations ignore these settings.
4. In **Investigate**, select a previous run. The evidence reflects that run's roster and scores. Older runs without structured evidence show their original timeline.

![Rejection evidence and recovery](docs/images/investigation.png)

## Extended attack lab and signed receipts
![Attack lab](docs/images/lab.png)

Select **Run all 7 tests** in Attack lab. Keep the tab open while it starts each isolated run. Stop task ends the sequence. The first three scenarios follow the brief. Four more test missing inventory, reversed ranking, duplicate entries and a ₹1 price difference. The dashboard reports observed verdicts across the latest 50 runs, including individual simulations. A block and a completed task are separate outcomes.

For a newly completed run, open **Investigate → Download signed receipt**. This exports the task brief, recorded checks, trust changes, result and decision history. Download the issuer public key from a trusted session separately and retain it. For future receipts from this installation, use that saved key. A public key supplied only by a receipt sender cannot establish their identity.

In **Investigate → Verify a receipt locally**, select the downloaded JSON and trusted .pub file. Neither is uploaded. Alternatively, copy receipt.py, the receipt and trusted key to a machine with Python and cryptography installed. No running server or private key is required.

```sh
.venv/bin/python receipt.py agenttrust-RUNID.json --key agenttrust.pub
```

Substitute the actual downloaded filename. Exit status 0 indicates a valid signed completion. A failed check returns status 1. A valid signature authenticates what this local issuer recorded. It cannot establish the accuracy of the model, independence of the operator, or real-world truth of the fictional data. Legacy, failed and cancelled runs have no downloadable completion receipt.

## What the lab demonstrates
Normal runs exclude the known Shadow owner. The bad-work fixtures admit Mirage with 98 starting trust. Eligible workers rank by skill trust, and only Scout does research. These scripted challenges test specific checks. They cannot establish detection of unknown attackers. The host controls all signing keys and runs fixed tools. Optional Qwen makes bounded choices.

Each lab run resets its scores. **Attack lab → Attacker record** totals new penalties separately without affecting discovery. Two bad-work runs show Mirage at 48 cumulatively, while each run shows 98 → 73. Operator history survives restarts. Visitor history expires with the session.

On normal laptop tasks and in the review challenge, the writer checks the comparison and signs a rating. Both agents need verified work on the same task and different owners. A high rating adds at most one point when the analysis earned fresh credit. Two participating owners could still collude.

## Bonus · Inventory reconciliation
The idea came from warehouse recounts. Bring in a second checker only when the first count disagrees with the books.

In **Workspace → Task type**, select **Inventory reconciliation**. The fictional warehouse has 40 keyboards, 18 monitors and 12 docks on its books. Try these physical counts in that order.

| Counts | Expected behavior |
|---|---|
| 38, 18, 13 | Two keyboards short, one dock over. An independent agent checks the discrepancies before the summary. |
| 40, 18, 12 | Everything balances. Intake, reconciliation and summary suffice. |

Intake matches products to the ledger. Reconciliation computes opening stock plus receipts minus issues. The verifier calculates expected balances from the original records. Only a verified mismatch adds an Audit step. The worker handling reconciliation cannot audit its own output. If no independent auditor is available, the task stops. The report recommends a physical recount and never changes stock. This workflow uses local rules, normal trust, the same discovery and signing services, and a separate skill score per role. The seven Attack lab fixtures remain laptop-specific.

Example request to POST /api/tasks:

```json
{"workflow":"inventory","brief":"Reconcile warehouse counts","counts":[38,18,13]}
```

![Inventory audit](docs/images/inventory.png)

## Laptop preference interpretation
Try “I prefer portability over GPU power”. A single stated preference takes precedence. A mixed brief without clear ordering, or a recognized goal with negation, prompts for a manual choice. For live Qwen, the classifier must return a cue present in the input and choose among controlled attributes. The report shows the proposed goal and the applied decision. This is a limited set of preferences and a small model smoke test.
