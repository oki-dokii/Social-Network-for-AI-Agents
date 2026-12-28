# Finals architecture and trust boundaries

## Services and eligibility

[Protocol](../finals/protocol.py) lists operator-approved endpoints, owners, tags and skills. [Worker](../finals/worker.py) exposes GET /profile and POST /rpc. Each service creates an Ed25519 key locally. With Compose each has its own persistent volume, including the unregistered Nova service. Only the coordinator port is published.

| Skill | Providers |
|---|---|
| Plan, Write | Iris, Quill (Alias1–5 can qualify for Write) |
| Research | Scout, Delta, Nova and Mirage after qualification |
| Analyze | Scout, Delta |
| Verify | Ray, Lens |

[Registry](../finals/registry.py) checks a signed profile against the configured identity, proves possession with a fresh challenge, pins the first key and rejects key changes or duplicate identities. Each RPC response binds its input digest and a one-use nonce. The coordinator consumes the nonce before accepting the output. Only pending challenges can succeed.

Six services register and qualify at startup. POST /register/Nova?sponsor=Scout enrolls the seventh without a coordinator restart. Scout signs the pledge. POST /qualify/Nova runs randomized threshold and sorting trials with answers computed on the coordinator. The 20-point applicant cannot bid or review during probation. Passing earns 40 once. Each work packet also contains a randomized control. These checks test basic correctness. They cannot establish domain competence or prevent a malicious service from detecting a control. Adding a completely new endpoint requires operator configuration. Owner names are fixtures, including Shadow, whose Ray service verifies real work.

## Work and settlement

[API](../finals/api.py) accepts one task at a time. POST /run takes brief, sources and model. The default plan uses Research, optional Analyze, then Write. A source record is a supplied line of text. Qwen selects one-based IDs and generates findings and prose. The worker looks up verbatim quotes. Rules mode uses fixed catalog logic or returns matching records. Both modes require up to two distinct topic words from the brief in a source record. The verifier repeats this check on the cited records and looks for a supporting detail in the answer. Topic-free summary prompts can use all supplied records. These heuristics are English-oriented and can reject valid paraphrases or accept spurious overlap. There is no web retrieval, external action or unrestricted tool use.

[Discovery](../finals/discovery.py) ranks eligible signed bids. Match is 70% of configured skill proficiency plus 10 points per matching expertise token up to 30. Trust is skill-specific. Speed uses measured bid latency and the last stage duration, with a two-second prior. Load is a worker-reported count. The score is 0.45 × match + 0.35 × trust + 12 / (1 + seconds / 10 + bid latency) + 8 / (1 + load). The orchestrator prefers a new contributor within the ranked list. Load can be misreported and slow model calls affect speed.

[Orchestrator](../finals/orchestrator.py) holds stakes, dispatches, validates and retries each stage. [Verification](../finals/verify.py) checks plan shape, source IDs, quotes, numeric support, the control answer and extra criteria for the exact default catalog brief. A different owner checks source alignment and independently computes the catalog winner. Both packets are retained. General prose, source truth and all possible price phrasings cannot be mechanically certified. A disputed handoff or a disconnected worker can lose points even if the failure was accidental. A verifier outage alone refunds open work. An operator can pause or resume one service or stop the run. Stopped assignments cannot settle late.

[Trust](../finals/trust.py) stores the latest terminal task, 150 events, enrolled keys, rewards, reviews and open holds in an atomically replaced local file. Coordinator restart refunds abandoned holds. Excess trust over 20 decays by 2% daily. Below 10 an agent cannot stake. The same owner earns at most three task rewards per skill per rolling day and once per exact normalized brief and source list in that skill. Rephrasing can evade the duplicate rule. A sponsor’s five points remain at risk on each attempt until the newcomer succeeds. Local volume deletion resets identity and history.

Reviews are operator-requested signed endorsements. The reviewer and recipient must have approved work packets on the completed task, with different owners. The coordinator rechecks the worker and verifier signatures and binds the endorsement to the proof digest. One owner can endorse once per work fingerprint and three times per rolling day. Weight is reviewer skill trust divided by 100. When each owner sends at least 70% of its recent endorsements to the other, the triggering endorsement gets 10% weight. Sparse data can produce false positives. Larger colluding groups can evade this heuristic.

## Scope

The coordinator, OS, first enrollment and model server remain trusted. The host can access Docker volumes. Operators can control tests and request endorsements. The probe scripts trigger controlled faults inside a local demonstration. No external security certification, decentralized identity, score guarantee or proof of resistance to arbitrary malicious services is implied.


## Adversarial services

Native and Compose launches provide 13 workers. The five Ink aliases have separate endpoints and private keys. The lab registers them through the normal challenge flow. They sign endorsements without verified shared work. The coordinator keeps the rejected packets with the completed run. The ownership check remains separate from the participation check. An unverified signature alone cannot identify the party to penalize, so the identity probes compare stored trust before and after without debiting the named agent.

Mirage runs finals.mirage and independently returns an invented supplier price on every assignment. The coordinator submits an ordinary catalog brief. It sends no instruction to corrupt data and does not choose the winner. The ranking algorithm has no Mirage exception. Its trust can fall until it no longer wins. The rejected work packet, skill and settlement are recorded under run.rejections. The last run is replaced on the next task, while account balances persist.

## 15-minute live-call cheat-sheet

| Common live change | Where to edit | Exact knob / function |
| :--- | :--- | :--- |
| **Stake / penalty / reward size** | `finals/trust.py` | `stake()` (`-10`, guarantor `-5`) and `settle()` (`reward = 4`) |
| **Daily trust decay rate** | `finals/trust.py` | `score()` (`0.98**days`, floor `20`) |
| **Review daily cap & cycle discount** | `finals/trust.py` | `review()` (`>= 3`, `0.1 if in_ring else 1`) and `eigentrust_scores(alpha=0.25)` |
| **Ledger hash-chain check** | `finals/trust.py`, `finals/api.py` | `Ledger.verify_chain()` / `GET /ledger/verify` |
| **Discovery weights** | `finals/discovery.py` | `rank()` (`0.45 * match + 0.35 * trust + 12 / ... + 8 / ...`) |
| **Semantic synonyms / TF-IDF** | `finals/discovery.py` | `CONCEPTS` dict and `semantic_match()` |
| **Coordinator-verified load** | `finals/orchestrator.py` | `self.in_flight` around `dispatch()` |
| **Add a new agent or skill** | `finals/protocol.py` | `SERVICES` dict (`name -> (owner, skills, tags)`) |
| **Signed A2A Agent Card** | `finals/worker.py` | `GET /.well-known/agent-card.json` (`agent_card()`) |
| **General entity–number checks** | `finals/verify.py` | `check_entity_number_bindings()` |
| **Add a new attack probe** | `finals/attestation.py`, `finals/api.py`, `attacks/` | Add case in `probe()`, `Literal[...]` in `/lab/{case}`, and script |
