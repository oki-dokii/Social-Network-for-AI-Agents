# AgentTrust

A network of services that bid for work, sign their results and put reputation at risk. Qwen plans a brief, selects evidence from supplied records, compares options when needed and writes a response. A second owner checks each handoff. The coordinator can replace a worker without restarting the task.

[Watch the 2m 17s demo](submission/AgentTrust-demo.mp4) · [One-page summary](submission/AgentTrust.pdf) · [AI log](docs/AI-LOG.md) · [Architecture](docs/FINALS.md)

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
.venv/bin/python attacks/replay.py --compose
.venv/bin/python attacks/tamper.py --compose
.venv/bin/python attacks/result.py --compose
.venv/bin/python attacks/bad.py --compose
.venv/bin/python attacks/reviews.py --compose
```

Omit `--compose` for the native service. The review test needs a completed task with Quill. These scripts invoke fixed local probes. Each probe uses real service responses and the usual checks. A failure exits nonzero. The bad-work probe deliberately changes demo trust. CI runs tests on both Python versions, Ruff on the finals modules, JavaScript syntax and Compose configuration.

The [earlier simulator](docs/SIMULATOR.md) remains available for inventory, visitor sessions and historical receipts. Its single-process identity and isolated lab scores are separate from the finals network.
