# AgentTrust · live walkthrough

## Opening
“A reliable identity does not guarantee reliable work. Watch what happens when our highest-ranked analyst signs a false price.”

## Demo script
1. **Workspace** · Keep rules mode on and use the default ML task. “The budget is ₹80,000. Scout filters four fictional records to three. Analyst wins its assignment with 94 points against Delta’s 92. Scribe explains the trade-off.”
2. **Compare laptops** · “Vector Pro costs ₹78,900. It has 4 GB more GPU memory than Orbit S and costs ₹9,000 more.”
3. **Reputation** · “Analysis and writing are separate skills. A repeat of this work will still produce an answer, with no additional reward.”
4. **Attack lab → Impersonation** · “Mask signs a claim as Analyst. The signature fails, so Mask drops from 50 to 10. Analyst loses nothing.”
5. **Fake reviews** · “Five aliases try to endorse Mask. None completed a task. All five reviews are rejected. We do not punish the target just because someone sent a rating.”
6. **Bad work** · “Mirage legitimately wins discovery. Its signature is valid. Its ₹1 quote is false. The verifier rejects it, deducts 25 points and repeats discovery under the same task ID. Analyst replaces Mirage.”
7. **Stop task** · Start a new task and stop during assignment. “Cancellation prevents later handoffs. Previously verified decisions remain visible.”

## Questions to rehearse
| Question | Answer and code location |
|---|---|
| Is the team hardcoded? | The stages are fixed. The registry ranks workers at runtime. See network.discover and app.execute. Only Scout currently offers research. |
| Why 94? | A full capability match and availability contribute 60. Analyst starts at 85 trust, giving 60 + 0.4 × 85. Candidates below 30 are excluded. |
| How is identity established? | Local enrollment pins an Ed25519 public key. Signatures bind run, actor, tool and result. The verifier checks the expected tuple once. The host is trusted. See identity.load_keys and network.verify. |
| What prevents farming? | app.reward_limit counts the effective priority and affordable products, independent of phrasing. Each owner and skill can earn twice in a rolling day, never twice for the same scope in one ledger. Distinct-owner collusion is still possible. |
| Where is AI used? | Optional Qwen proposes the goal, ranking field and comparison dimension. Rules enforce user choices and calculate facts. During testing Scout misclassified two of three briefs. Rules corrected both. The recording uses rules throughout. |
| What happens if the model is unavailable? | The first invalid response or timeout logs the switch. Subsequent decisions use rules. |
| Can the system judge arbitrary prose? | No. The verifier relies on a closed catalog and controlled report template. A broader domain would require new evidence and validation rules. |

## 15-minute finalist call
Allow 2 minutes for the task and architecture, 4 for the attacks, 4 for questions, 4 for the change below and 1 for limitations.

### Rehearsed change
In a disposable checkout, edit Delta's Analysis score in network.py from 80 to 95. Start a fresh ledger so saved scores do not mask the edit.

```sh
AGENT_DB=:memory: .venv/bin/uvicorn app:app --host 127.0.0.1 --port 8160
```

Run the standard task. Delta now wins 98 to 94. Scout and Scribe still participate and the winning laptop stays the same. Explain why Delta cannot fill both roles. Stop the disposable process. This was verified in an isolated copy. The submitted seed remains 80.

## Optional Phase 6 live segment
After Bad work, open Investigate. Compare the passed signature check to the failed output check, then show why the second discovery excluded Mirage. For an interactive change without editing code, toggle Analyst offline under Agents, select Normal run and show Delta winning. Restore Analyst before the next demo.

## Phase 7 extension
Run Price drift to show that even a ₹1 error matters. Inspect the rejected ₹78,899 quote against ₹78,900. Download the receipt and verify it locally using the saved issuer key. Explain the distinction between a verified completion and the rejected work recorded inside it. The seven-test suite is optional during the live call.

## Show adaptive planning
Choose Inventory reconciliation, leave counts at 38, 18 and 13, then watch Audit join the team. Explain that a worker cannot verify its own comparison. Repeat with 40, 18 and 12 and show the shorter three-agent plan. No physical stock is changed. This is a deterministic second domain that uses the same agent registry, trust ledger and receipt issuer.

## Final-round setup
Open the visitor service in a new browser profile for a clean evaluation. Keep the operator service separate for a code edit or optional Qwen check. The demo video uses deterministic rules throughout. Session state survives a reload but ends on visitor-server restart. Carry the ZIP, one-page PDF, MP4 and a working local installation.

| Approximate video position | What to point out |
|---|---|
| 0:00 | The normal three-agent task, ranking and trust |
| 0:18 | False identity and rejection without penalizing the victim |
| 0:30 | Five false reviews |
| 0:41 | Signed false price and automatic reassignment |
| 0:54 | Decision evidence and receipt download |
| 1:04 | A fourth worker joins the inventory workflow |
| 1:16 | Operator cancellation |

If asked about deployment, show the separate browser ledgers and clarify that the host, worker identities and issuer are shared. If asked about model quality, distinguish the original one correct choice from the final three correct choices on the same three development examples.
