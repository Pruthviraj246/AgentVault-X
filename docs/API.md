# HTTP API
Open http://127.0.0.1:8000/docs for request and response contracts. Public liveness and readiness use /health/live and /health/ready. Supply the locally generated bearer token for every /api/v1 route. Never put credentials in query strings.

| Resource under /api/v1 | Operations |
|---|---|
| settings/public, providers | Read sanitized configuration |
| providers/{name}/models, providers/{name}/test | Explicit model catalog GET and connectivity POST |
| agents, agents/{id}, agents/{id}/status | List, create, retrieve, update full editable definition, change lifecycle |
| tools, tools/{name} | Read schemas, PATCH enabled state |
| agents/{id}/permissions | List or POST a tool and explicit scope; DELETE /{name} to revoke |
| workflows, workflows/{id} | Create/update named graph, entry agent, allowed edges and ceiling |
| sessions, sessions/{id}/messages, sessions/{id}/clear-context | Create/resume, inspect turns, clear memory |
| runs, runs/{id}, runs/{id}/cancel | Submit, poll, cancel |
| runs/{id}/{events,tools,invocations,handoffs,children} | Inspect persisted execution evidence |
| activities, alerts | Filter and paginate lists; GET by ID |
| alerts/{id}/{acknowledge,resolve} | POST a review note |
| metrics/{overview,trends} | Filter by mode, date, agent and provider |
| evaluations/cases, evaluations/preflight | Get case definitions and calculate prospective bounds |
| evaluations/batches, evaluations/batches/{id} | Start/list, progress and scored evidence |
| evaluations/batches/{id}/{cancel,export} | Cancel or export JSON/CSV |

Example session POST body (use an ID returned by GET /agents):

```json
{"agent":"<analysis-agent-id>","title":"Arithmetic trial"}
```

Submit a run with the returned session ID:

```json
{"session":"<session-id>","task":"multiply 6 7","mode":"OFFLINE_TEST","request_key":"trial-001"}
```

HTTP 202 returns the persisted run ID and current state. Poll GET /runs/{id} until terminal. Each model invocation and tool decision has its own evidence. The calculator call reports ALLOW, COMPLETED, invoked=1 and value 42. A protected lookup can produce a successful explanatory answer while its tool row says DENY and invoked=0.

The run list accepts limit (1–200), offset, since/until UTC text, agent, provider, mode and status. Activities additionally accept kind and severity, alerts support category and review status. Newest first. Generate a fresh idempotency key for each new submission. Errors include code, safe message and correlation_id. Common statuses include 401 for token failure, 403 for disabled live evaluation, 404 for unknown records, 409 for conflicts, 422 for invalid inputs, 429 for a full queue and 503 for unavailable dependencies. A downstream failure after queue acceptance appears in the run record.

Provider transport follows the respective chat completions APIs. Catalog support metadata may be unknown. The connection test reads the catalog. Actual function calling requires a user-initiated tool task. [Groq tool use](https://console.groq.com/docs/tool-use) · [OpenRouter tool calling](https://openrouter.ai/docs/guides/features/tool-calling)
