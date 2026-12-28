# Execution and recovery
```mermaid
sequenceDiagram
    participant H as Operator
    participant N as Registry and verifier
    participant S as Scout
    participant A as Selected analyst
    participant W as Selected writer
    H->>N: Brief, ceiling and optional scenario
    N->>S: Assign research
    S->>N: Signed priority and affordable IDs
    N->>N: Verify, log, rank eligible analysis agents
    N->>A: Delegate verified shortlist
    A->>N: Signed comparison
    alt Invalid comparison
        N->>N: Reject, debit, exclude, rank again
        N->>A: Retry with replacement
        A->>N: Corrected comparison
    end
    N->>W: Delegate verified ranking
    W->>N: Signed recommendation
    N->>H: Verified result and decision trail
```

The orchestrator makes discovery calls for the current agent. Impersonation runs before the pipeline. After verified laptop work in normal and review runs, the writer signs a rating. The review challenge also tests five aliases against the same verified team. Lab penalties accumulate separately from discovery scores. Bad work enters through the same analysis interface as normal work. See docs/THREAT-MODEL.md.

## State transitions
Idle → running → completed, failed or cancelled. Only running accepts a stop. Failure covers empty inventory, no eligible agent and unexpected errors. A failed attempt can be retried while the run is still running. Terminal records stay readable. Restart marks any interrupted run failed. No automatic resumption or rollback of already verified steps.

## Phase 4 policy checks
Resolve conflicting goals before opening the run. Discovery excludes workers already assigned to another stage. On successful verification, check equivalent work and the rolling owner limit. Log a withheld reward without suppressing the verified result. Invalid analyst responses always incur the penalty and trigger rediscovery, independent of reward limits. Simulation scores and normal reward reservations are isolated.

## Phase 6 investigation
Normal run → freeze current availability → filter matching candidates → record every decision → dispatch → check permissions, signature and output → record trust. A rejected analyst stays in the evidence, is removed from the active team and cannot be selected again in that run. With no eligible worker, record the exclusions and stop. Attack simulations always use their own roster.

## Phase 7 completion
The challenge records a verdict when evaluated. The task may subsequently recover, fail or be cancelled. Only successful completion issues a receipt. The issuer signs the completed snapshot before the SQLite transaction commits. The verifier checks the signature against an independently saved issuer public key and checks the payload format and completion state.

## Phase 8 · stock reconciliation
```mermaid
flowchart LR
    A[Physical counts] --> B[Intake]
    B --> C[Reconcile ledger]
    C --> D{Verified difference?}
    D -->|Yes| E[Discover independent auditor]
    D -->|No| F[Summary]
    E -->|No eligible agent| G[Stop and record exclusion]
    E -->|Verified| F
    F --> H[Signed report]
```

A rejected output is excluded and the same stage is offered to another eligible worker. No stock adjustments are performed.

## Finals service network
```mermaid
flowchart LR
    N[New service] --> C[Challenge and key pin]
    C --> T[Probation and trials]
    T --> B[Signed bids]
    Q[Qwen plan] --> B
    B --> E[Hold stake and guarantee]
    E --> W[Signed work]
    W --> V{Source checks and second owner}
    V -->|Fail| L[Forfeit and exclude]
    L --> B
    V -->|Pass| R[Release stake and apply reward cap]
    R -->|Next skill| B
    R -->|Complete| P[Signed peer endorsement]
    E -->|Operator stop| F[Refund pending hold]
```

See [the finals architecture](docs/FINALS.md) for the live worker flow. The earlier diagrams describe the simulator.
