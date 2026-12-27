# AgentTrust · working plan
The user selected a self-recovering AI-agent network with a fictional procurement example for Dumroo Hackathon 2. Preserve the emphasis on identity, autonomous discovery, delegation, reputation and human control. The linked repository was empty when cloned. This is a local build. No publication or submission is implied.

## Delivered
- [x] P1–P4 · registry, restricted tools, Ed25519 result verification, capability ranking, three-stage handoff, visible recommendation.
- [x] P5–P7 · isolated scenarios, trust changes, replacement and cancellation.
- [x] P8 · SQLite snapshots, reload latest run and fetch older runs by ID.
- [x] Optional constrained Qwen decisions and explicit fallback. Rules mode is the tested demo default.
- [x] Browser check at 1440 and 390 px, nine automated tests, docs and submission draft.

## Next session, in priority order
1. Confirm actual Qwen inference on a machine with adequate free memory. Require three Qwen choices and no fallback on a normal run. Record latency and the model version. The local cold start timed out.
2. Improve trust realism. Put repeated-owner reward limits and persisted identity ahead of new UI features. Add tests for repeated tasks and restart before claiming durable identity.
3. Give one worker multiple skills and show independent trust histories. Current fixtures have one skill each. Make bad-work recovery explain the incorrect and canonical values side by side.
4. Record a short walkthrough using docs/TESTING.md. Review the one-page draft and AI log with the team. Confirm repository publication and contest submission separately.

## Decisions to carry forward
One process, fixed tools, catalog as truth, no paid services. Static UI and polling replace the earlier Next.js and SSE proposal to keep setup short. A ledger snapshot replaces six normalized tables for this single-user build. No general messaging, owner verification or independent agent processes. Read AGENTS.md before changes and update this file after verification.
