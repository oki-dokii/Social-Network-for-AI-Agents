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

## Next session, in priority order
1. Improve semantic accuracy on mixed or negated requests. Compare raw proposals and final results separately. Add a visible user priority selector if ambiguity persists.
2. Improve trust realism. Put repeated-owner reward limits and persisted identity ahead of new UI features. Add tests for repeated tasks and restart before claiming durable identity.
3. Give one worker multiple skills and show independent trust histories. Current fixtures have one skill each. Make bad-work recovery explain the incorrect and canonical values side by side.
4. Record a short walkthrough using docs/TESTING.md. Review the one-page draft and AI log with the team. Contest submission remains separate from GitHub publication.

## Decisions to carry forward
One process, fixed tools, catalog as truth, no paid services. Static UI and polling replace the earlier Next.js and SSE proposal to keep setup short. A ledger snapshot replaces six normalized tables for this single-user build. No general messaging, owner verification or independent agent processes. Read AGENTS.md before changes and update this file after verification.

## Phase 3 delivery
Four responsive views, interactive role and agent cards, animated handoffs, timestamped decisions, replayable history dialogs, normal trust charts and isolated attack launchers. History covers the newest 50 snapshots. Earlier records retain sequence numbers and lack structured credits. Verified 17 pytest cases plus check_ui.py at 1440 and 390 px. Reload open browser tabs to pick up changed static assets.

Phase 4 should prioritize repeated-owner reward limits, stable key storage with restart tests, and clearer handling of conflicting priorities. Do not treat the current simulator as a hardened multi-user service.
