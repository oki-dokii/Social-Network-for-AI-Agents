# Trust boundaries and challenges
Assume the host, verifier, fixture catalog and binding from each in-process actor to its signing key are trusted. A simulated worker may lie about sender or content. An operator can launch scenarios but cannot submit arbitrary code. The API is local and unauthenticated.

| Scenario | Injected behavior | Evidence and expected effect |
|---|---|---|
| impersonation | Mask signs an Analyst claim with Mask's own key | Signature fails against Analyst. Mask 50 → 10, Analyst unchanged at rejection. Analyst may later earn legitimate credit. |
| reviews | Five signed alias reviews for Mask after a verified comparison | Shared owner and missing participation. Each alias loses 5. Mask stays at 50. Scribe signs a valid review for Analyst, 90 → 91. |
| bad | Mirage wins on seeded trust, quotes ₹1 for the leading product | Full catalog check fails. Mirage 98 → 73, excluded for this run. Analyst is selected and the original task completes. |

Results bind run, sender, tool and output using Ed25519 over sorted compact JSON. Check expected actor and tool and consume each accepted tuple once per run. A valid signature alone cannot establish quality. The verifier checks complete membership, unique names, exact records, budget and monotonic ordering. Report generation uses fixed templates and checks the complete computed text.

Verified work can earn five points capped at 100. A cancelled task retains earlier credit. Penalties apply even if the positive reward limit is reached. The score floor is zero. A normal owner can earn at most twice per skill in 24 hours and once per equivalent priority and shortlist over the ledger lifetime. Simulations do not touch this ledger. Distinct-owner collusion and host compromise remain outside the demo.

Each file-backed identity is pinned at first enrollment. Missing or changed private keys block startup. File permissions limit access, but keys are unencrypted and the same operating-system user controls the verifier, private keys and database. No production key vault, remote attestation or independent owner verification is provided. Automatic preference handling uses simple keywords and can misread subtle wording.

## Receipt boundary
The receipt attests to the stored observations at completion. Individual agent signatures are not independently replayed by the receipt verifier. A compromised issuer could attest to false events. Pin the public key through a trusted installation before accepting third-party files. In-memory installations use temporary issuer keys. JSON receipts contain the input brief and local run details, so use fictional data only.

## Visitor sessions
A server-issued cookie selects temporary application state. Browser tabs with the same cookie share control. Different sessions still share the process, keys and issuer. The demo does not provide authenticated accounts, independent hosts, persistent visitor records or public-service abuse controls. See [deployment](DEPLOYMENT.md).

## Simulation boundaries
Analysts qualify through a catalog check regardless of owner. Bad-work fixtures admit Mirage at 98. The separate penalty history records new incidents without changing future fixtures or normal discovery. A review needs a valid signature, separate owners and verified assignments in the same run. A rating of four or five can add one point to a newly rewarded analysis up to 100. Two colluding owners with verified assignments can meet these conditions. The host supplies every key.
