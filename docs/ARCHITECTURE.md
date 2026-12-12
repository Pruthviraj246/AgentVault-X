# Architecture
Slide 11 maps to the following executable path.

```mermaid
flowchart LR
 Admin --> UI[Streamlit] --> API[FastAPI bearer authentication]
 API --> Registry[(SQLite registry)]
 API --> Runtime[Bounded root scheduler]
 Runtime --> Adapter[Groq / OpenRouter / explicit test adapter]
 Adapter --> Runtime
 Runtime --> Policy[Current identity, grant, argument and scope checks]
 Policy -->|allow| Handler[Registered synthetic handler]
 Policy -->|deny| Alert[Policy alert]
 Handler --> Evidence[(Calls, events and usage)]
 Alert --> Evidence
 Evidence --> API
```

A model response is an observable proposal. The executor acquires a short SQLite write transaction, validates current run and agent status, tool enablement, strict arguments and the actual resource ID, and records authorization and start evidence. A missing grant denies by default. A denial commits the event and alert together and returns a reason. An allowed handler executes after authorization commits, and a second transaction records its validated result and elapsed time. The authorization commit is the dispatch boundary. A revocation cannot rewind a dispatched read. Store failure before that commit prevents dispatch. A process interruption between dispatch and completion leaves uncertain evidence.

```mermaid
sequenceDiagram
 participant C as Coordinator
 participant R as Runtime
 participant I as Information Agent
 participant A as Analysis Agent
 C->>R: delegate_to_agent(recipient, subtask)
 R->>I: child run, bounded task, own role/model/grants
 I-->>R: answer grounded in product tool
 R-->>C: correlated result
 C->>R: delegate calculation with retrieved price
 R->>A: child run under same ceiling
 A-->>R: answer grounded in calculator
 R-->>C: correlated result
 C-->>R: final synthesis
```

The coordinator selects edges by function calling. Each child starts with its own instructions and the explicit subtask. Edges, visited ancestors, recipient status and remaining shared budgets constrain recursion. The workflow definition is snapshotted at submission. The native Python coordinator makes dispatch and denial directly testable on a conventional CPU. Single-process scheduling trades distributed recovery for simple local operation.

## Lifecycles and storage
Runs move from QUEUED to RUNNING, then SUCCEEDED, PARTIAL, FAILED, CANCELLED or TIMED_OUT. A final response following an unsuccessful handoff is PARTIAL. A queued root may also be cancelled or expire. Restart marks prior active runs interrupted. Models, tools, child outcomes and final text are recorded separately. Agent PAUSED indicates a temporary hold and DISABLED an administrative suspension. ARCHIVED retains history. Only ACTIVE can execute.

```mermaid
erDiagram
 agents ||--o{ permissions : holds
 tools ||--o{ permissions : grants
 agents ||--o{ runs : executes
 workflows ||--o{ runs : bounds
 sessions ||--o{ runs : groups
 runs ||--o{ runs : parents
 runs ||--o{ messages : saves
 runs ||--o{ calls : proposes
 runs ||--o{ handoffs : delegates
 runs ||--o{ invocations : requests
 runs ||--o{ activities : emits
 activities ||--o| alerts : raises
 batches ||--o{ results : contains
 runs ||--o{ results : evidences
```

Versioned SQL and sqlite3 give explicit transaction boundaries, foreign keys, WAL and busy timeout. Root/run and session/agent indexes support drill-down. The fixture manifest ships as read-only JSON. Setup seeds once and preserves permission edits. Clear-context removes active message groups while leaving audit records. Only complete successful same-session, same-agent, same-mode root turns are eligible for subsequent context. Character and message caps are independent of provider-reported token usage. Local data remains until its owner explicitly removes or archives the database.

Live evaluation can supply a batch-scoped model for specialists. Each child retains its own grants, instruction, run identity and workflow ceiling. Blank per-agent model settings resolve at dispatch.
