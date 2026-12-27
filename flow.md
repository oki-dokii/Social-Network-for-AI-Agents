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

The orchestrator makes discovery calls for the current agent. Identity and review challenges run before the normal pipeline. Bad work enters through the same analysis interface as normal work. See docs/THREAT-MODEL.md.

## State transitions
Idle → running → completed, failed or cancelled. Only running accepts a stop. Failure covers empty inventory, no eligible agent and unexpected errors. A failed attempt can be retried while the run is still running. Terminal records stay readable. Restart marks any interrupted run failed. No automatic resumption or rollback of already verified steps.
