# AI usage log
Codex interpreted the brief, proposed the laptop scenario, wrote the architecture, implementation, UX and tests, and inspected browser results. The user chose the direction. Update this record with subsequent team changes.

| Issue or proposal | Decision and evidence |
|---|---|
| Initial plan proposed Next.js, SSE and a separate frontend toolchain | Simplified to a same-origin static dashboard with polling so the demo starts with one application command. |
| Initial scoring example used a fixed penalty for suspected fake reviews | Rejected automatic blame of a target. A rating does not prove the target controlled the reviewer. Zero credit is observable. |
| Local Qwen requests exceeded the timeout, and the first implementation retried every stage | Changed to one failure per run before switching to rules. Tested fallback and an incorrect model metric with mocked responses. Successful live inference remains unverified. |
| Browser review showed the critical rejection could scroll below the visible log | Added a separate rejection summary above the history. |

Qwen is optional at runtime. It can classify intent, propose a ranking metric and select a writing style. Calculations, authentication, validation and score changes stay in code. Do not describe a fallback run as model-generated.
