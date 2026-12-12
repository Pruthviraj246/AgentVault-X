<p align="center">
  <img src="docs/assets/banner.svg" alt="AgentVault X — AI agent security, management and monitoring" width="100%">
</p>

# AgentVault X

**A local AI agent governance, orchestration and observability platform.**

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-persistence-003B57?logo=sqlite&logoColor=white)
![Version](https://img.shields.io/badge/version-2.0.0-blue)

AgentVault X is a final-year Computer Engineering project demonstrating how an LLM-powered agent can propose actions while a separate application enforces access to tools and synthetic business records. An administrator registers agents, configures models and permissions, launches single-agent or collaborative tasks, and examines evidence of what the model requested and what actually ran.

This is a **single-administrator, local research and demonstration system**, not a production multi-tenant security product. All shipped business records are fictional.

## Table of contents

- [Problem and approach](#problem-and-approach)
- [Features](#features)
- [Technology stack](#technology-stack)
- [Quick start](#quick-start)
- [Step-by-step execution](#step-by-step-execution)
- [Implementation and repository layout](#implementation-and-repository-layout)
- [API usage](#api-usage)
- [Security model](#security-model)
- [Testing and evaluation](#testing-and-evaluation)
- [Documentation](#documentation)
- [Limitations and roadmap](#limitations-and-roadmap)

## Problem and approach

LLMs can generate function-call proposals, but a plausible proposal is not proof of authority. An unrestricted agent could request an out-of-scope record, produce malformed arguments or attempt an unauthorized delegation. AgentVault X places the authorization boundary in the Python backend, not the model prompt. Tool calls are validated against current agent identity, tool availability, typed arguments, resource-level grants and the workflow ceiling before a registered handler is dispatched.

The system also distinguishes a model invocation, a proposed action, an authorization decision, actual handler invocation and a final answer. This separation makes governance measurable instead of treating fluent text as proof of successful execution.

## Features

| Capability | Implementation |
| --- | --- |
| Agent management | Register and edit agents, model configuration, instructions and lifecycle state |
| Tool governance | Five allowlisted read-only tools, strict arguments, explicit per-agent scopes and deny-by-default behavior |
| Multi-agent collaboration | Coordinator delegates bounded subtasks to specialists using approved graph edges |
| Provider integration | Groq and OpenRouter via OpenAI-compatible HTTP chat completions and native tool calling |
| Execution modes | Explicit OFFLINE_TEST fixture adapter or LIVE configured provider |
| Context | Bounded successful same-session, same-agent, same-mode root turns |
| Observability | Root/child run lineage, model invocations, tool decisions, events, alerts and usage |
| Evaluation | E01–E12 offline cases, eligible opt-in live trials, preflight bounds, CSV/JSON exports |
| Local operation | SQLite persistence, FastAPI bearer authentication, Streamlit UI, setup and supervisor scripts |

### Dashboard

The dashboard has ten workspaces: Overview, Agent management, Model providers, Tools & permissions, Workflows & collaboration, Agent playground, Activity & run explorer, Alerts, Evaluation lab, and Settings & about.

Follow the [demo guide](docs/DEMO_GUIDE.md) for reproducible examples and the [screenshot checklist](docs/SCREENSHOTS.md) to capture real UI evidence. Screenshots are not yet included; no mock interface is presented as an actual application capture.

## Technology stack

| Technology | Responsibility |
| --- | --- |
| Python 3.12 | Runtime, asynchronous orchestration and tooling |
| FastAPI / Uvicorn | Versioned HTTP API and local ASGI server |
| Streamlit / Plotly | Administration workspaces and visual metrics |
| Pydantic / pydantic-settings | Input/output contracts and environment validation |
| HTTPX | Provider and dashboard HTTP clients |
| Groq / OpenRouter | Configurable hosted language-model inference |
| SQLite / sqlite3 | Transactional state, permission checks and audit records |
| uv / pip | Reproducible dependency installation |
| pytest / pytest-cov / Ruff | Development verification tools |

The orchestration is native Python, not LangChain or LangGraph. No vector database or external agent framework is required.

## Quick start

Prerequisites: Git, Python 3.12, and either [uv](https://docs.astral.sh/uv/getting-started/installation/) (recommended) or pip. No GPU or paid model credentials are required for scripted offline demonstrations.

```bash
git clone https://github.com/Pruthviraj246/AgentVault-X.git
cd AgentVault-X
uv python install 3.12
uv sync --locked
uv run python -m scripts.setup
```

Setup creates a local .env with a generated administrator token and initializes the SQLite schema and synthetic fixtures. Existing settings and permission edits are preserved.

Start these commands in separate terminals from the repository root:

```bash
uv run python -m scripts.host backend
```

```bash
uv run python -m scripts.host dashboard
```

Open the [dashboard](http://127.0.0.1:8501) and enter the value of AGENTVAULT_ADMIN_TOKEN from your private local .env. The [API explorer](http://127.0.0.1:8000/docs) exposes the HTTP contracts. Stop each foreground service with Ctrl+C. On Windows, the existing [PowerShell walkthrough](START_HERE.md) supports starting and stopping both services.

### Alternative: pip

Create and activate a Python 3.12 virtual environment (Windows: `py -3.12 -m venv .venv`, then `.venv\Scripts\Activate.ps1`; macOS/Linux: `python3.12 -m venv .venv`, then `source .venv/bin/activate`).

```bash
python -m pip install -r requirements.txt
python -m scripts.setup
python -m scripts.host backend
```

Activate the same environment in another terminal and run `python -m scripts.host dashboard`. For development install `requirements-dev.txt` instead. uv.lock remains the source of truth; see [CONTRIBUTING.md](CONTRIBUTING.md) for regeneration instructions. The pip installation has not been independently exercised in this documentation update.

### Configuration

| Environment variable | Purpose / default |
| --- | --- |
| AGENTVAULT_ADMIN_TOKEN | Generated local administrator bearer token; keep private |
| APP_HOST | Loopback host; 127.0.0.1 or localhost |
| APP_PORT / DASHBOARD_PORT | API 8000 / dashboard 8501 |
| DATABASE_URL | sqlite:///./data/agentvault.db |
| LLM_MODE | live by default; set offline_test or choose OFFLINE_TEST in the UI |
| GROQ_API_KEY / OPENROUTER_API_KEY | Optional provider credentials |
| GROQ_MODEL / OPENROUTER_MODEL | Model IDs chosen by the operator |
| DEFAULT_PROVIDER | groq |
| PROVIDER_TIMEOUT_SECONDS | 45 |
| MAX_CONCURRENT / MAX_QUEUED | 2 / 8 roots |
| MAX_MODEL_CALLS / MAX_TOOL_CALLS | 8 / 12 per root budget |
| MAX_HANDOFFS / MAX_HANDOFF_DEPTH | 4 / 2 |
| MAX_RUN_SECONDS / MAX_OUTPUT_TOKENS | 120 / 1024 |
| MAX_CONTEXT_MESSAGES / MAX_CONTEXT_CHARS | 24 / 32000 |
| ENABLE_LIVE_EVALUATION | false; opt in deliberately |

The complete template is [.env.example](.env.example). To enable live mode, configure a current tool-capable model and API key from [Groq](https://console.groq.com/keys) or [OpenRouter](https://openrouter.ai/settings/keys), restart, and select the appropriate agent/model. A provider catalog check is not proof that tool calling works. Live requests can incur charges or rate limits.

## Step-by-step execution

1. **Configure an agent.** Sign in, select an ACTIVE agent, and inspect its provider, instructions and explicit tool grants.
2. **Create a session.** Select an individual agent or a workflow, which identifies an entry agent, allowed edges and a resource ceiling.
3. **Submit a task.** The API validates the request and request key, persists a QUEUED root and accepts it for the bounded scheduler.
4. **Start the run.** The runtime acquires a concurrency slot, checks lifecycle/deadline, loads eligible session history and builds the model messages.
5. **Generate a proposal.** LIVE calls the selected provider; OFFLINE_TEST produces deterministic scripted messages. The runtime records the invocation and any reported token usage.
6. **Enforce policy.** When a model requests a tool, the backend validates the registered name, current status, tool enablement, strict arguments, grant, requested resource and workflow ceiling. Denials are recorded and not dispatched.
7. **Execute and observe.** An authorized handler executes after authorization commits; its validated result, elapsed time and correlated call ID are saved. The model receives the tool response and may propose another action or answer.
8. **Delegate if applicable.** A coordinator can request a specialist child. Allowed edges, ancestor checks, shared budgets and depth constrain the handoff. The child runs under its own identity and grants and returns a correlated result.
9. **Finish and review.** The root reaches a terminal state. Inspect the final answer, invocations, tool evidence, handoffs, children, events and policy alerts independently.

### Try it without API keys

| Demo | Action in OFFLINE_TEST | Evidence to inspect |
| --- | --- | --- |
| Calculator | Analysis Agent: multiply 6 7 | Allowed calculator, invoked=1, result 42 |
| Allowed lookup | Restricted Agent: Customer CUST-1001 | Juniper Studio, allowed decision |
| Denied lookup | Restricted Agent: Customer CUST-1002 | Scope denial, invoked=0 and alert |
| Collaboration | Launch Store briefing | Two specialist child runs; PROD-001 price and USD 36 total |
| Memory | remember ORCHID, then recall in same session | Same-session successful turn history |
| Evaluation | Run E01–E12 in Evaluation lab | Per-case expected/actual evidence, export |

Use baseline seed grants for these demonstrations. Changing grants or workflow edges can alter results.

## Implementation and repository layout

| File / directory | Role |
| --- | --- |
| agentvault/main.py, contracts.py | API routing, request validation, bearer authentication and response contracts |
| agentvault/config.py | Settings, bounds, fault codes and secret redaction |
| agentvault/runtime.py | Scheduler, lifecycle, context, invocation loop and handoff orchestration |
| agentvault/providers.py, offline.py | Live HTTP provider adapters and deterministic test adapter |
| agentvault/tools.py, fixtures.json | Registry, strict contracts, scoped authorization and fictional handlers |
| agentvault/db.py, migrations/001.sql | SQLite transaction helper, schema, seed fixtures and events |
| agentvault/evaluation.py, evidence.py | Trial execution, scoring and evidence/metrics |
| dashboard/app.py, api_client.py | Streamlit workspaces and authenticated API client |
| scripts/ | Setup, local process supervision, verification and packaging |
| tests/ | Offline integration, policy, lifecycle, experiment, provider and UI tests |
| docs/ | Architecture, implementation, API, research and verification documentation |

Read the existing [architecture reference](docs/ARCHITECTURE.md) and the expanded [implementation guide](docs/IMPLEMENTATION.md) for transaction boundaries, state transitions, authorization and provider flow. The [database reference](docs/DATABASE.md) describes the persisted evidence model.

## API usage

The API is versioned under /api/v1. Public liveness/readiness endpoints are /health/live and /health/ready. Every versioned route requires the local administrator bearer token.

For example, after reading the token privately, set a shell variable TOKEN and list agents (use curl.exe on Windows if needed):

```bash
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8000/api/v1/agents
```

Use the [API reference](docs/API.md) or Swagger UI for the session and run request bodies. POST /api/v1/runs returns HTTP 202; poll GET /api/v1/runs/{id}, then retrieve its /tools, /invocations, /events, /handoffs and /children subresources. A successful answer is not evidence of successful tool execution: inspect the persisted decision and invoked flag. Never embed a real token in source, screenshots or shared command history.

## Security model

- Authorization is independent of model text and checked against current database state.
- Explicit finite scopes and the workflow ceiling constrain the registered read-only tools.
- Strict Pydantic input validation, duplicate call IDs, bounded queue/concurrency/deadlines and delegation controls reduce unintended execution.
- The API uses a single local bearer token; credentials are not returned as public settings.
- SQLite stores evidence in plaintext. Keep the application on loopback and use synthetic data only.
- A revocation or cancellation cannot undo a read already dispatched; interrupted work is not replayed.

See [SECURITY.md](SECURITY.md), [security review](docs/SECURITY_REVIEW.md), and [operating limits](docs/LIMITATIONS.md). These controls do not establish comprehensive prompt-injection resistance, tamper-proof logs or production security.

## Testing and evaluation

```bash
uv run pytest
uv run pytest --cov=agentvault
uv run ruff check .
```

By default pytest excludes the opt-in live marker. The existing test suite covers authorization boundaries, lifecycle, platform behavior, experiments, provider contracts and dashboard navigation. Live tests and evaluation need configured credentials and explicit opt-in; review their source before running. The [evaluation protocol](docs/EVALUATION.md) explains objective cases and metric denominators.

Historical release evidence is documented in [FINAL_AUDIT.md](FINAL_AUDIT.md) and [VERIFICATION_REPORT.md](docs/VERIFICATION_REPORT.md), including a successful Groq E09 trial and OpenRouter rate limiting. These are historical project measurements, not fresh results from this review. No new benchmark or passing test badge is claimed.

## Documentation

| Reference | Content |
| --- | --- |
| [Architecture](docs/ARCHITECTURE.md) | Existing architecture, sequence and entity diagrams |
| [Implementation](docs/IMPLEMENTATION.md) | Runtime, policy and provider code paths |
| [Database](docs/DATABASE.md) | Tables, retention and transaction boundaries |
| [API](docs/API.md) | HTTP endpoints and example payloads |
| [Demo guide](docs/DEMO_GUIDE.md) | Guided offline and live demonstration |
| [Evaluation](docs/EVALUATION.md) | E01–E12 and measurement methodology |
| [Research alignment](docs/RESEARCH_ALIGNMENT.md) | Academic context |
| [Requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md) | Requirement-to-evidence mapping |
| [Verification report](docs/VERIFICATION_REPORT.md) | Historical checks and limitations |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Operational support |
| [Contributing](CONTRIBUTING.md) | Development workflow |
| [Security](SECURITY.md) | Responsible reporting and safe operation |

## Limitations and roadmap

The current platform uses one backend worker and synthetic read-only records. It has no distributed queue, multi-user isolation, encryption at rest, durable replay, or comprehensive injection detection. Offline outcomes demonstrate controlled protocol and governance behavior, not model intelligence. Provider results vary by model and availability.

Potential next steps (not implemented): multi-user identity and tenant boundaries, production storage and retention, durable scheduling, stronger audit integrity, and broader reproducible model evaluation. See [limitations](docs/LIMITATIONS.md).

Contributions are welcome for review; see [CONTRIBUTING.md](CONTRIBUTING.md). No license is added or implied by this change.
