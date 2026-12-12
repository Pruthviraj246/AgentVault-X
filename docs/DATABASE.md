# Database and evidence reference

The versioned schema is [migrations/001.sql](../migrations/001.sql). `Store.init` creates the database, enables WAL, applies schema version 1 and seeds once. Store transactions enable foreign keys with a five-second SQLite connection timeout. IDs are application-generated; fixture agents have deterministic IDs.

| Table | Role |
| --- | --- |
| seed | Records seed version |
| agents | Role, instructions, provider/model, lifecycle |
| tools | Registered tool enablement |
| permissions | Agent/tool composite key; serialized resource scope |
| workflows | Entry agent, edge list and ceiling |
| sessions | Agent or workflow association |
| runs | Root/parent lineage, state, mode, task, answer, request key and snapshot |
| messages | Ordered conversation groups linked to run/session/agent |
| calls | Proposed tool, raw redacted arguments, effective scope, decision, invoked flag, output and timing |
| handoffs | Sender/recipient, child run, subtask and status |
| activities | Correlated operational and policy events |
| alerts | Unique activity-linked review record |
| invocations | Provider/model latency, token counts, finish and status |
| batches | Evaluation configuration and status |
| results | Per-trial case, expected and actual evidence, linked run |

Important relationships: an agent has many permissions and runs; each permission references a tool. A workflow has an entry agent and can bound multiple runs. A root can have child runs, and each run can own invocations, tool calls, handoffs and events. An activity can have at most one alert. A batch contains trial results. See the existing entity diagram in [ARCHITECTURE.md](ARCHITECTURE.md).

`runs.request_key` is unique, and `calls(run,call_id)` is unique. Indexes support root lineage, session/agent lookup, message ordering and run-event inspection.

Authorization and start evidence are committed before the registered handler executes; completion is recorded separately. This is intentional, not an exactly-once or tamper-proof guarantee. Do not treat an AUTHORIZED record without completion evidence as proof that a handler did or did not run. Use SQLite-aware backups, stop services before copying a local database where practical, and never commit database or WAL files.

Messages, task text and audit records are not encrypted. Context clearing is not full data erasure. A local operator must manage retention, backups and disposal. The database contains synthetic records and runtime evidence only when the operator follows the demo's synthetic-input boundary.
