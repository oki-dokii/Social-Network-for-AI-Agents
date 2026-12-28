# Backend design
## HTTP surface
| Method and route | Contract |
|---|---|
| GET /api/state | Latest run or null and network profiles including raw public keys as hex |
| POST /api/tasks | JSON below. Returns initial run immediately, 422 for invalid input, 409 if busy |
| GET /api/tasks/{id} | Saved run including events and per-skill scores, 404 if missing |
| POST /api/tasks/{id}/cancel | Cancels only the active matching ID, otherwise 409 |

```json
{"brief":"Machine learning","budget":80000,"scenario":"bad","model":false}
```

Brief length 1–300. Budget ₹1–10,000,000. Scenario is normal, impersonation, reviews or bad. Model defaults to false. See /docs on the running server for schemas. Run fields include the input, UUID, state, ordered events, team mapping and scores. Only a completed run has result.report and result.rows. Rows carry name, price in INR, GPU memory and RAM in GB, and mass in grams.

## Data lifetime
- runs(id TEXT PRIMARY KEY, snapshot TEXT) stores the whole JSON run after each decision. Row insertion order identifies the latest run. Existing IDs update in place.
- trust(id INTEGER PRIMARY KEY, scores TEXT) keeps one normal ledger snapshot at ID 1. Every normal event writes both tables in one transaction. Simulation events only write runs.
- Profiles and fictional inventory are code fixtures. File-backed identities persist across restarts. Signatures are checked in memory and discarded. Historical logs support explanation, not cryptographic replay.
- The active normal run shares its score map with the ledger. Attack runs deep-copy the seed map. The directory always shows network scores. See the run timeline for sandbox outcomes.

## Extension
For a second operator move active-run ownership into a database transaction, partition runs by owner, authenticate requests and move signing into separate processes. Replace snapshot updates with append-only event rows and a unique reward key per run, skill and actor before adding retries across restarts.

## Phase 2 decision records
Each run holds an ordered decisions array of agent, source, choice and seconds. These are raw proposals. Events identify policy overrides, and result.priority, metric and secondary contain the applied policy. A fallback field records the first inference error class. A model timeout disables further calls for that task. Stop cancels the HTTP wait without applying late answers. Three calls are expected for a successful normal run, with another call for a replacement analyst in bad work mode.

## Phase 3 history
GET /api/history returns the newest 50 snapshots projected to id, state, scenario, scores, credits and team. GET /api/tasks/{id} returns the full stored trace. For new events, times contains aligned Unix seconds, and credits records the agent, skill, before and after for each trust decision. Legacy runs lack timestamps and structured credits. Their saved scores remain usable. The UI labels older events by sequence number.

## Phase 4
POST /api/tasks accepts optional priority (Auto, ML, Travel, Value). Auto returns 422 before scheduling when keyword detection finds multiple categories or a recognized category with a negation. Explicit selection wins. Unknown wording remains dependent on the model or ML default.

Profiles expose skills (score map) and tools (per-skill allowlist) alongside primary skill fields. Missing secondary scores in older histories are omitted from charts. The identities table stores public pins. Private keys are separate per-database files with mode 0600 in a 0700 directory on this host. The rewards table has a unique owner, skill and scope tuple. Scope is the applied priority and sorted names of all qualifying products. A reservation, event and normal score snapshot commit together in the single-worker process. A zero change can mean a withheld reward or a score already at 100. Consult the event text.

## Phase 6 discovery and investigation
POST /api/agents/{name}/availability accepts JSON with available set to true or false. Only normal profiles can be changed. Unknown and sandbox names return 404. Changes during an active run return 409. GET /api/state exposes offline names. Settings are in memory and shared across tabs of this single-worker server. The run copies the roster at start. Simulations use a fresh roster.

GET /api/tasks/{id} includes offline and attempts for new runs. Each discovery lists matching profiles in the scenario pool with pre-decision skill trust, score, eligibility and reason. Exclusion precedes score ordering, with alphabetical tie-breaking. Attempts record checks only after they happen. Failed comparisons retain price discrepancies and score changes. The next attempt for that role identifies the replacement. The view shows saved verification outcomes, not cryptographic proof that can be independently replayed.

## Phase 7
The API accepts four additional scenario IDs, omit, reverse, duplicate and subtle. A defence field records blocked or missed only when the relevant check is reached. The browser runs the seven fixed inputs sequentially. Closing it stops future launches while the current server task may finish.

At completion the server signs a versioned snapshot using an Ed25519 issuer identity distinct from the worker keys. The receipt and terminal snapshot share a SQLite transaction. GET /api/tasks/{id}/receipt serves the stored envelope with two fields, payload (an exact UTF-8 JSON string) and signature (hex). GET /api/issuer-key downloads the hex public key. Verify the unmodified payload bytes with the separately trusted issuer key before parsing the inner object. The envelope format is agenttrust.completion.v1. Earlier runs are never signed retroactively.

## Phase 8 workflow plan
The workflow field defaults to laptop. Inventory requests require three integer counts from 0 to 10,000 inclusive, in the order keyboards, monitors and docks. Omit laptop settings. The planner in workflows.py supplies a per-run list. Verified variance inserts Audit before Summary. Stage tools are limited by the actor's skill grants. Selection excludes every already assigned agent. Invalid signed stock results trigger rejection, a 25-point penalty and rediscovery. Successful runs include plan and counts in the signed snapshot. The inventory reward scope includes stock-v1 and the physical counts. Laptop snapshots retain the original scope and add intent, including proposed and applied labels.

## Phase 9 sessions
The local entry point defaults to a file-backed workspace. The separate visitor process binds each API request to an in-memory workspace through a ContextVar. Child asyncio tasks inherit that binding. Each workspace owns its SQLite connection, score map, active task, worker and offline set. Fixture keys and receipt issuer remain process-wide. See [deployment](DEPLOYMENT.md) for limits and restart behavior.

## Review and penalty evidence
GET /api/state includes attackers grouped by agent and skill with incidents, points, initial and remaining. SQLite stores each new penalty once per run, actor and skill alongside the run snapshot. Earlier snapshots are unchanged. Normal and review-scenario laptop completions include peer_review with signature status, eligibility, stars and before/after trust. This is an internal handoff. There is no public ratings endpoint.
