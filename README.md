# AgentTrust

A network of services that bid for work, sign their results and put reputation at risk. Qwen plans a brief, selects evidence from supplied records, compares options when needed and writes a response. A second owner checks each handoff. The coordinator can replace a worker without restarting the task.

[Watch the 2m 17s demo](submission/AgentTrust-demo.mp4) · [One-page summary](submission/AgentTrust.pdf) · [AI log](docs/AI-LOG.md) · [Architecture & live-call cheat-sheet](docs/FINALS.md)

## Attack scorecard (3 required + signed spoofing)

| Attack | What the bad agent tried | Network response | Reputation before → after | Honest caveat |
| :--- | :--- | :--- | :--- | :--- |
| **Impersonation** (`attacks/impersonate.py`) | Delta answers a challenge issued to Scout | Rejected (`Signature mismatch`) | Scout `Δ 0` · Delta `Δ 0` | Unverified packets alone cannot blame an alleged sender |
| **Signed spoofing** (`attacks/impersonate_signed.py`) | Delta signs a challenge for Scout using Delta's own key | Rejected + attributed to Delta's pinned key | **Delta −10** · Scout `Δ 0` | Only possible when the attacker signs with an enrolled key |
| **Fake reviews** (`attacks/reviews.py`) | Five Ink aliases (`Alias1–5`) endorse Ink's Quill without shared work | All 5 rejected (`Shared owner` / `No shared verified work`) | Quill **+0** (valid peer review `+0.64`) | 3-owner rings (`A→B→C→A`) are discounted 90% via cycle detection + EigenTrust-lite |
| **Bad work** (`attacks/bad.py`) | Mirage passes trials, then signs a false `INR 1` quote on a real task | Rejected (`Source text mismatch`) + backup agent finishes task | **Mirage 60 → 50** (`−10` stake lost) | Lexical + entity–number binding; subtle paraphrases still need human review |

## Key security & discovery upgrades

- **EigenTrust-lite & N-node collusion ring detection** (`finals/trust.py`): Detects 2-node, 3-node (`A→B→C→A`), and longer endorsement cycles in the recent review graph, discounting cyclic praise by 90% and logging global EigenTrust-lite scores (`α = 0.25`).
- **Tamper-evident SHA-256 audit chain** (`finals/trust.py`, `GET /ledger/verify`): Every event links to the previous entry's `sha256` hash (`prev_hash`). The dashboard shows a live `CHAIN VERIFIED ✓` badge.
- **Semantic TF-IDF discovery & A2A Agent Card** (`finals/discovery.py`, `finals/worker.py`): Pure-Python TF-IDF cosine similarity with concept expansion lets `"machine learning notebook"` match `"gpu laptop learning"`. Every worker exposes an Ed25519-signed `GET /.well-known/agent-card.json`.
- **Coordinator-verified load** (`finals/orchestrator.py`): Discovery computes `load = max(reported_load, coord_in_flight)` so workers cannot spoof zero load.
- **Generalized entity–number binding** (`finals/verify.py`): Checks `(entity, currency/unit, value)` claims across *any* brief, not just the built-in laptop catalog.

![Local Qwen result and signed handoffs](docs/images/finals.png)

## Start the finals network

With Docker Compose running, use the following command from the repository root.

```sh
docker compose up
```

Open [the local dashboard](http://127.0.0.1:8310). Wait for six eligible agents. **Rules** runs without a model and uses a fixed plan. Select it for repeatable fault tests. **Local model** requires a reachable Ollama installation with `qwen3:4b` already installed. Compose uses `http://host.docker.internal:11434` by default. Override `OLLAMA_URL` and `MODEL` if needed. No silent fallback, automatic model download or cloud API. Model failure can leave the task without a valid result.

Keep this single-operator demo on loopback. It has no operator login. Use fictional input. The local ledger, latest task and keys persist in Docker volumes. After editing code, run `docker compose up --build`.

### Native alternative

With Python 3.11 or 3.12, install the requirements in a virtual environment. This also provides the CLI dependencies for the test scripts.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m finals.launch
```

Open [the native dashboard](http://127.0.0.1:8300). Thirteen worker processes use ports 8301–8308 and 8321–8325. Six enroll on startup. The others wait for registration. Native keys are separate files under `.finals/` and share a local OS account. Compose isolates the files in per-service volumes.

## Try a live handoff

1. Run the fictional laptop task with Qwen. Inspect the selected evidence, bid factors, signatures and verification owner. Sign an endorsement after completion. Replace the brief and sources for a different source-based task.
2. Under **Agents**, register Nova with Scout as guarantor. Nova starts on probation at 20. Run three trials to qualify at 60. In a fresh network the GPU brief favors Nova’s expertise.
3. In **Attack lab**, run Fake review after a task with Quill. Five accounts owned by Ink sign endorsements for their own owner’s contributor. Check that Quill earns zero. Then run Bad work. Mirage registers and competes for a catalog task. Its own service always returns a false quote. If it wins, it loses 10 and another bidder takes over. The loss persists.
4. Suspend a worker in **Agents** or stop the whole task. To reproduce a hard process failure automatically, run the integration test below. It kills only a worker it launched on disposable test ports.

### Reproduce the checks outside the lab

- Register an Ink account with `POST /register/Alias1` through `/register/Alias5`. After a task involving Quill, call `POST /reviews/Alias1/Quill`. The signed submission is retained under `run.rejected_reviews` in `GET /state`. The five isolated services have distinct keys. Arbitrary third-party addresses remain disabled.
- Register and qualify Mirage with `POST /register/Mirage` and `POST /qualify/Mirage`. In Workspace, select Rules, keep the default records and enter “Compare GPU memory and supplier prices in the catalog.” The [dishonest service](finals/mirage.py) competes on the same terms as every other researcher. Inspect the signed quote and before/after scores in `run.rejections`. After repeated losses it can be outbid. The lab reports when the rejection was not observed.
- Ask “What is the capital of France?” with only “Bananas are yellow.” The API rejects insufficient evidence before reserving trust. Replace the source with “Paris is the capital of France.” to see a supported case. English keyword matching can miss paraphrases and accept misleading statements.

### Bonus · Trust escrow

A task stake adapts reputation staking, security deposits and loan guarantees. Verified work returns 10 and can earn 4. A guarantor adds 5 at risk per attempt until the newcomer succeeds. Operator cancellation refunds outstanding stakes. The score is bounded and decays. [Rules, assumptions and limitations](docs/FINALS.md)

## Regression and negative controls

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q test_finals.py::test_live_network
.venv/bin/python attacks/impersonate.py --compose
.venv/bin/python attacks/impersonate_signed.py --compose
.venv/bin/python attacks/replay.py --compose
.venv/bin/python attacks/tamper.py --compose
.venv/bin/python attacks/result.py --compose
.venv/bin/python attacks/bad.py --compose
.venv/bin/python attacks/reviews.py --compose
```

Omit `--compose` for the native service. The review test needs a completed task with Quill. These scripts invoke fixed local probes. Each probe uses real service responses and the usual checks. A failure exits nonzero. The bad-work probe deliberately changes demo trust. CI runs tests on both Python versions, Ruff on the finals modules, JavaScript syntax and Compose configuration.

<details>
<summary>Legacy simulator (kept separate from the finals network)</summary>

The root-level prototype files (`app.py`, `network.py`, `visitors.py`, `workflows.py`, `identity.py`, `receipt.py`, `static/`, `test_app.py`, `test_visitors.py`) remain available for historical receipts, visitor sessions, and inventory checks. Their single-process identity and isolated lab scores are separate from `finals/`. See [docs/SIMULATOR.md](docs/SIMULATOR.md).

</details>
