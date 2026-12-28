# Technical requirements
## Deployment boundary
Run one FastAPI worker on loopback with Python 3.11 or 3.12. Serve static HTML, CSS and JavaScript from the same origin. This removes a Node build and a separate frontend server from the demo. SQLite holds run snapshots and normal trust. Use local Qwen through Ollama only when selected. The deterministic path needs no inference service.

## Components
| Component | Contract | Failure handling |
|---|---|---|
| Browser | POST a brief, poll state every 650 ms | Keep the previous view and retry after network errors |
| Scheduler in app.py | Own the active task and sequential handoffs | Reject concurrent starts, cancel the coroutine, mark interrupted runs failed at restart |
| Registry in network.py | Hold fixed profiles and locally persisted key pairs | Refuse unknown senders and mismatched tools |
| Agent tools | Filter, compare and compose from prior results | Reject invalid catalog output before delegation |
| Inference adapter | Return only an enumerated choice | On HTTP error, timeout or malformed choice, log fallback and disable inference for the rest of that task |
| Storage | Commit events and score snapshots together | Use local writable disk. No distributed locking or backup service |

## Decision policy
Only exact skill matches in the current scenario with trust ≥30 and no prior rejection in this run qualify. Rank by 60 + 0.4 × skill trust. The 60 represents fixed exact-match and availability points. Break ties alphabetically. The orchestrator requests capabilities in order on behalf of agents. There is no peer-to-peer transport.

Scout classifies intended use and filters by inclusive integer ceiling. Offline keywords identify one goal or default to ML when no signal is found. In model mode the analyst proposes the field and policy enforces GPU memory descending for ML, mass ascending for travel and price ascending for value. Ties preserve fixture order. Scribe chooses a secondary comparison field. A controlled template computes differences from the verified rows. An unambiguous single keyword category takes precedence over model classification. Detected mixed or negative goals require explicit selection. Unrecognized requests rely on the model or the ML default. No model can authorize tools or award credit.

## Quality gates
Pass tests in docs/TESTING.md. With default pacing, target under ten seconds for a rules-based run on localhost. Stop must prevent further accepted output. Document model usage and failure, and keep all user text out of HTML interpolation. Do not expose this unauthenticated simulator on a network.
