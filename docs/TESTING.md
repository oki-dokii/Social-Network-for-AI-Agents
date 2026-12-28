# Test and demo guide
Run the README setup. Tests use in-memory or disposable databases. Two use mocked model decisions. None require an inference server.

## Walkthrough for judges
1. Open Directory. Expand Analyst and Delta. Compare their owners, tools and trust. Return to Workspace and keep Qwen unchecked for reproducibility.
2. Run the default ₹80,000 ML brief. With fresh scores Analyst wins 94 to 92. Show the three agents, Vector Pro at ₹78,900, and the alternatives. Refresh to check persistence.
3. Select Impersonation and run. Point to the rejected signature and the debit to Mask. Analyst keeps its original score at the time of rejection.
4. Select Fake reviews and run. Confirm five rejected aliases, Mask at 50 and a signed review from Scribe raising Analyst from 90 to 91.
5. Select Bad work and run. Watch Mirage win first, then lose 25 points. Show Analyst replacing it and completing the same task. Check that the directory's normal ledger is unchanged by the simulation.
6. Run again and press Stop during selection. Wait five seconds. Confirm no later events. For a boundary case, try ₹54,899 and expect no result. Change the brief to travel at ₹80,000 and expect Luma Air.

## API reproduction
Start one task at a time. Substitute normal, impersonation, reviews or bad. Use the returned ID to inspect the run.

```sh
curl -s http://127.0.0.1:8156/api/tasks -H 'Content-Type: application/json' -d '{"brief":"ML","budget":80000,"scenario":"bad"}'
curl -s http://127.0.0.1:8156/api/state
```

Run Bad work twice in a fresh operator workspace. Restart and check Attack lab. Mirage should have two incidents and 48 remaining trust in the attacker record. Each simulation should still show 98 → 73.

## Optional browser regression
With Google Chrome installed, run `uv pip install playwright` and `.venv/bin/python check_ui.py`. The test starts a separate in-memory server on port 8157, opens Chrome headlessly, tests a normal task, profile and history dialogs, the four narrow layouts, all attack actions and cancellation across reload. It writes desktop and mobile screenshots to /tmp. No model is needed.

## Phase 4 regression
The restart test uses a disposable database in a separate process. It checks stable public keys, ignored repeated rewards, restrictive file modes, key replacement and loss. Other tests exercise the rolling limit, independent secondary skills, malformed responses and explicit preference resolution. The browser script also tests the conflict prompt, repeat feedback and Delta's profile. Never replace or remove live demo keys for these tests.

## Release verification
A clean Git export on macOS with Python 3.12.13 passed all 27 pytest cases using requirements.txt. With Playwright 1.66.1 and Chrome installed separately, check_ui.py passed at 1440 and 390 px. A disposable copy with Delta seeded at 95 selected Delta ahead of Analyst, 98 to 94. The submitted code retains the original seed of 80.

## Phase 6 regression
30 pytest cases passed. The new cases cover availability, blocked discovery, roster locking, run isolation and saved evidence across all three attacks. Chrome checks cover Delta's reassignment, restored availability, reload, historical review selection and mobile investigation layout. The original video predates this view.

## Phase 7 regression
37 pytest cases passed. The isolated Chrome test ran the original attacks separately and then the full suite. All seven suite runs recorded a block, including omission, reversal, duplication and ₹1 drift. Evidence counts cover the latest 50 runs, so three earlier individual verdicts plus the suite yielded ten recorded verdicts in that session. The test also stopped an in-progress suite and checked downloads, a correct receipt, edited content and an unrelated public key. The offline Python verifier rejected the same two classes of invalid input. These are controlled fixture results, not a general security rate.

## Phase 8 regression
46 automated cases passed, including an independent stock auditor, clean and mismatched counts, invalid work, bounded integer inputs, typed checks, receipt verification and explicit preference ordering. Chrome covered the seven original simulations plus four-worker and three-worker inventory runs, mobile width, reload and receipt visibility. The live model script ran separately using an in-memory ledger. The final development-set totals are in AI-LOG.md.

## Phase 9 release checks
Run the full Python suite and the browser script in each mode. The isolation test uses concurrent requests with independent cookies, different availability, separate run IDs, denied cross-session access to history and receipts, cancellation boundaries, model restrictions, expiry and capacity. The visitor browser check opens a second context with an empty ledger. The Docker allowlist was used to prepare a standalone runtime directory. Uvicorn served its health, index and state endpoints on loopback. The Docker daemon was unavailable, so image build and runtime remain unverified.
