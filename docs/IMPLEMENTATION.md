# Implementation guide

This guide follows the Python source at the initial v2.0.0 revision. It complements [ARCHITECTURE.md](ARCHITECTURE.md), not a replacement for it.

## Component boundaries

- `config.Settings` loads .env from the repository root, restricts the bind address to loopback, validates numeric budgets and supplies `SecretStr` credentials. `Settings.clean` redacts configured secrets and recognizable bearer strings.
- `main.create_app` wires the store, runtime and providers into FastAPI. Its lifespan handles initialization and reconciliation. The versioned API checks a local bearer credential with `hmac.compare_digest`. Request validation and faults produce safe structured errors.
- `contracts.py` contains output records. Dashboard requests pass through `dashboard.api_client.API.request`, with a timeout, bearer header and filtered query parameters; the dashboard does not query SQLite.
- `db.Store` owns SQLite connection/transaction helpers, schema initialization, seed data and event persistence.
- `runtime.Runtime` manages submission, the in-memory scheduler, root and child runs, context and the model/tool loop.
- `tools.REGISTRY` maps a registered name to argument and result contracts, a handler and a description. `execute` is the independent authorization and dispatch boundary.
- `providers.Provider` handles live HTTP transport, model catalog, completion validation and usage reporting. `offline.respond` produces deterministic fixture proposals.
- `evaluation.py` and `evidence.py` organize evaluation batches and derive evidence-based metrics.

## Root submission and lifecycle

1. The dashboard creates or resumes a session. The API validates the Task payload; POST /api/v1/runs invokes Runtime.submit.
2. Runtime.submit checks the request key against an existing run and rejects mismatched session/task/mode/options; matching retries return the original run identifier. It resolves agent/model and workflow options and applies scheduling bounds.
3. Runtime.create inserts a QUEUED run with root/parent/session/agent identity and a snapshot. Runtime.root awaits a concurrency slot under a shared monotonic deadline.
4. Runtime.turn changes the state to RUNNING, emits RUN_STARTED, builds system instructions plus bounded history and the current user task.
5. Runtime.check validates the deadline and current ACTIVE state. Model and tool calls are bounded. Runtime.invoke records model requests, fixture or live completions and usage.
6. Tool responses and handoff results are correlated to call IDs in subsequent model messages. An unsuccessful handoff can cause PARTIAL even when final text exists.
7. Runtime.finish stores terminal status, reason, redacted answer and duration. The terminal states are SUCCEEDED, PARTIAL, FAILED, CANCELLED, TIMED_OUT. Runtime.cancel cancels the root job; startup reconciliation marks interrupted work rather than replaying it.

Agent lifecycle is distinct: ACTIVE can execute; PAUSED, DISABLED and ARCHIVED cannot. A run already accepted is subject to later checks; stopping does not reverse an earlier handler dispatch.

## Tool execution

The five read-only tools are calculator, get_customer, get_product, search_knowledge and summarize_sales. Calculator uses bounded operands and an explicit operation registry. Exact customer/product IDs are validated; knowledge and sales handlers filter fixture rows by allowed scope.

`checked_args` rejects malformed JSON and duplicate keys, then applies strict Pydantic contracts. Extra fields and non-finite numeric values are disallowed. `scope_set` validates finite resource IDs against the registry's domain (or expands ALL for eligible record tools); calculator's scope is NONE.

`execute` begins an immediate SQLite transaction, loads run and agent status, checks duplicate call IDs, confirms tool enablement, validates input, checks the current permission row, intersects it with a workflow ceiling when present and records the authorization result. A denial does not call a handler. Allowed dispatch begins only after this transaction commits; a subsequent transaction persists invocation status, output, elapsed time and associated events. Arithmetic or handler validation failures become a failed tool result. A process interruption between the transactions can leave uncertain evidence.

## Provider protocol

Groq and OpenRouter use provider-specific endpoints, bearer credentials and OpenAI-compatible chat messages. The provider validates bounded tool call fields and optional usage counters, maps transport/upstream errors to fault codes, and allows at most one retry within the deadline and runtime budget. Model catalog capability metadata can be unknown. Tool schemas come from the registry, and the model proposes structured calls; the backend decides whether those calls can run. No live request is issued merely because credentials are present at startup.

OFFLINE_TEST bypasses external inference but exercises the same runtime and tool gateway; it is not a benchmark of a real model. Evaluation injection cases exercise enforcement directly rather than claiming a model independently made a particular request.

## Handoffs and context

`Runtime.delegate` validates the recipient against graph edges, ancestor path, depth, shared handoff budget and repeated delegation IDs. A child has its own run identity, agent instructions, model choice and grants. It receives the explicit subtask, shares root limits and workflow ceiling, and returns evidence to its parent. The seeded Store briefing delegates product lookup and arithmetic to specialists.

`Runtime.history` selects only completed successful root turns matching session, agent and execution mode. It retains whole message groups subject to message and character bounds. Child scratchpads do not become another agent's session history. Clearing context removes active message groups but retains audit records.

## Trade-offs and verification

A single-process scheduler and SQLite make the project easy to reproduce locally and expose precise dispatch boundaries, but do not provide distributed recovery or multi-tenant isolation. The explicit Python policy gateway is testable without a provider key. Use [API.md](API.md), [DATABASE.md](DATABASE.md), [EVALUATION.md](EVALUATION.md), and [SECURITY_REVIEW.md](SECURITY_REVIEW.md) for deeper detail. See the historical verification report for measured results; this guide is a static review, not a new execution result.
