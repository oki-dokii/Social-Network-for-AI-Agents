# AgentTrust · working plan
The user selected a self-recovering AI-agent network with a fictional procurement example for Dumroo Hackathon 2. Preserve the emphasis on identity, autonomous discovery, delegation, reputation and human control. The linked repository was empty when cloned. This is a local build. User authorized GitHub push to origin/main during Phase 2. No contest submission requested.

## Delivered
- [x] P1–P4 · registry, restricted tools, Ed25519 result verification, capability ranking, three-stage handoff, visible recommendation.
- [x] P5–P7 · isolated scenarios, trust changes, replacement and cancellation.
- [x] P8 · SQLite snapshots, reload latest run and fetch older runs by ID.
- [x] Optional constrained Qwen decisions and explicit fallback. Rules mode is the tested demo default.
- [x] Browser check at 1440 and 390 px, nine automated tests, docs and submission draft.

## Phase 2 verification
- 16 pytest cases passed including cancellation during inference and report arithmetic.
- Local Ollama qwen3:4b, CPU at 1,024 context. Three live choices on the ML task in 26.50s with no fallback. Travel took 28.66s and required policy overrides. Timings vary under memory pressure. See check_model.py and docs/AI-LOG.md.
- Scribe compares two dimensions and remaining budget. Bad-work events include both the quoted and canonical prices. Rules remain the default.

## Decisions to carry forward
One process, fixed tools, catalog as truth, no paid services. Static UI and polling replace the earlier Next.js and SSE proposal to keep setup short. A ledger snapshot replaces six normalized tables for this single-user build. No general messaging, owner verification or independent agent processes. Read AGENTS.md before changes and update this file after verification.

## Phase 3 delivery
Four responsive views, interactive role and agent cards, animated handoffs, timestamped decisions, replayable history dialogs, normal trust charts and isolated attack launchers. History covers the newest 50 snapshots. Earlier records retain sequence numbers and lack structured credits. Verified 17 pytest cases plus check_ui.py at 1440 and 390 px. Reload open browser tabs to pick up changed static assets.

## Phase 4 delivery
File-backed identities persist from first enrollment. Existing runs remain, new reward limits start now. Repeat rewards are blocked by owner, skill, goal and shortlist, plus a two-per-day rolling limit. Delta supports Analysis and Writing. Invalid comparisons trigger safe rejection and a new candidate. Mixed and negated signals request a ranking priority. Verified 27 pytest cases plus isolated desktop and mobile Chrome checks.

## Next session · Phase 5
1. Run a clean install, tests and demonstration from a separate local database. Include the rules path and document Qwen limitations.
2. Prepare the short walkthrough, one-page submission and accurate AI log. Review the README for judges.
3. Practice a live policy change and inspect repository contents for accidental local files. Contest submission requires separate authorization.
