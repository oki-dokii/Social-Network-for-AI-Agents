# Trust boundaries and challenges
Assume the host, verifier, fixture catalog and binding from each in-process actor to its signing key are trusted. A simulated worker may lie about sender or content. An operator can launch scenarios but cannot submit arbitrary code. The API is local and unauthenticated.

| Scenario | Injected behavior | Evidence and expected effect |
|---|---|---|
| impersonation | Mask signs an Analyst claim with Mask's own key | Signature fails against Analyst. Mask 50 → 10, Analyst unchanged at rejection. Analyst may later earn legitimate credit. |
| reviews | Five signed alias reviews for Mask before any completion | Shared owner and missing participation. Five rejected, Mask 50 → 50. Reviews have no scoring path. |
| bad | Mirage wins on seeded trust, quotes ₹1 for the leading product | Full catalog check fails. Mirage 98 → 73, excluded for this run. Analyst is selected and the original task completes. |

Results bind run, sender, tool and output using Ed25519 over sorted compact JSON. Check expected actor and tool and consume each accepted tuple once per run. A valid signature alone cannot establish quality. The verifier checks complete membership, unique names, exact records, budget and monotonic ordering. Report generation uses fixed templates and checks the complete computed text.

Verified work earns five points capped at 100. A cancelled task retains earlier credit. No score below zero. Repeated normal tasks can farm credit. Distinct-owner collusion, stolen keys, host compromise, persistent identity, malicious model classification and general prose quality are outside this demo. Future priorities are independent owner enrollment, reward limits per owner pair and saved validation evidence.
