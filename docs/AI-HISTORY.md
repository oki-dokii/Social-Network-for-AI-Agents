# Simulator development history
Codex interpreted the brief, proposed the laptop scenario, wrote the architecture, implementation, UX and tests, and inspected browser results. The user chose the direction.

| Issue or proposal | Decision and evidence |
|---|---|
| Initial plan proposed Next.js, SSE and a separate frontend toolchain | Simplified to a same-origin static dashboard with polling so the demo starts with one application command. |
| Initial scoring example used a fixed penalty for suspected fake reviews | Rejected automatic blame of a target. A rating does not prove the target controlled the reviewer. Zero credit is observable. |
| Local Qwen requests exceeded the timeout, and the first implementation retried every stage | Changed to one failure per run before switching to rules. Tested fallback and an incorrect model metric with mocked responses. Later live results are recorded below. |
| Browser review showed the critical rejection could scroll below the visible log | Added a separate rejection summary above the history. |

Qwen is optional at runtime. It can classify intent, propose a ranking metric and select a secondary comparison field. Calculations, authentication, validation and score changes stay in code. Do not describe a fallback run as model-generated.

## Phase 2
Codex tested local qwen3:4b through Ollama with CPU inference, a smaller context and short structured responses. The initial chat prompt returned ML even for carrying a laptop between lectures. Reordering the labels changed the prediction on a fixed brief. Replaced it with examples and added a check for single-category keywords. When a category or field is corrected, the raw model choice remains visible. Keyword matching is imperfect for negation and competing goals. Scribe now picks a secondary comparison field. Prices, deltas and remaining budget come from verified records.
The final three-brief test used nine live calls with no transport fallback. Scout proposed ML for all three. The explicit intent check corrected travel and value, and ranking policy corrected the travel field. Price took 17.73 seconds. This verifies integration and final behavior, not general classification accuracy.

## Phase 3
Codex built the dashboard and a headless Chrome regression test. Mobile inspection showed the attack buttons returned users to the form before the network. Changed the scroll target to the live network. Added structured credits and timestamps rather than inferring missing details from historical text.

## Phase 4
Codex implemented identity persistence, reward accounting and the priority selector. Review found that the old rejection branch indexed the first row even when a worker might return no rows. It now handles malformed results and rediscovery without assuming a particular output shape. Regression cases include empty data, null, unknown records and non-record entries. Qwen accuracy was not retrained or remeasured in this phase.

## Phase 5
Codex prepared the judge walkthrough, one-page summary and test setup. Chrome recorded a real local rules-mode session with explanatory captions and focus outlines. The recording uses fictional fixtures and an in-memory ledger. A separate copy tested the live seed change. No model inference is depicted in the recording.

## Phase 6
Codex added discovery explanations, operator availability controls and a saved investigation view. The review found the original network map replaced the failed analyst, leaving the rejection visible only in event text. Structured attempts now retain the failure and successful replacement. Older timelines were kept intact without inferring missing checks.

## Phase 7
Codex implemented the seven-scenario lab and two receipt verification paths. Review distinguished rejecting a submission from completing recovery. These are counted separately. A negative control in pytest substitutes correct work for the faulty fixture to check that an unblocked scenario is counted as missed. Receipt verification uses a trusted key provided separately from the receipt.

## Phase 8
Codex extended the app to reconcile a fictional warehouse ledger. Qwen's revised goal prompt requires a cue found in the brief. The first integrated rerun got three priorities right but proposed GPU memory for travel. The final version also asks the ranking agent to identify a cue in its normalized goal. The original three laptop briefs then yielded 3/3 raw priorities, 3/3 applied priorities and 3/3 proposed fields, with no fallback. These are repeated development examples, not a held-out accuracy estimate. Inventory uses deterministic arithmetic and a conditional auditor. No model change or retraining occurred.

## Phase 9
Codex prepared a separate visitor service, session tests, an updated PDF and an 82-second Chrome walkthrough with captions. The first recording and summary covered only the laptop task. The new recording adds inspection, receipt download controls, inventory reconciliation and operator cancellation. The browser ran in rules mode. The deployment configuration was checked with a direct Uvicorn launch because no Docker daemon was available.

## Submission corrections
Codex fixed Python 3.11 parsing, added a separate penalty history and replaced an empty review participant list with verified assignments. A signed review from the writer now tests acceptance alongside five rejected aliases. The checks use rules. No new model evaluation was performed. The revised one-pager discloses the owner filter, shared host and collusion risk.

The updated 88-second walkthrough shows the accepted review, the separate attacker record and the audit bonus. The final regression suite passed 52 tests on both Python 3.11 and 3.12.
