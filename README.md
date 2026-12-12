# AgentVault X
**AgentVault X: AI Agent Security, Management & Monitoring Platform** is a local final-year Computer Engineering project. An administrator defines agents, assigns synthetic record access, launches individual or collaborative tasks, and inspects what the model requested and what the backend actually executed.

Start with [the Windows walkthrough](START_HERE.md). Run the dashboard at http://127.0.0.1:8501 and inspect the authenticated API at http://127.0.0.1:8000/docs.

## What runs
- Streamlit exposes ten workspaces, from agent registration to a repeatable evaluation lab.
- FastAPI authenticates the administrator. A bounded asynchronous scheduler runs roots and nested specialist tasks.
- Groq and OpenRouter adapters submit OpenAI-compatible requests to their respective endpoints. A model can request several tools, receive correlated results, delegate or answer directly. Configure a current model per agent.
- Five registered read-only tools operate on AVX Demo Store v1. The gateway validates arguments, current grants and the workflow ceiling. Denials persist as separate events and alerts.
- SQLite stores definitions, ordered conversation groups, run lineage, invocations, authorization evidence, events, reviews and experiment results. The dashboard makes HTTP requests for all application data.
- OFFLINE_TEST is explicitly selected. Scripted model proposals exercise the same scheduler, handlers and database. LIVE contacts a configured provider on submission.

## Project map
| Directory | Contents |
|---|---|
| agentvault | Configuration, store, governed executor, adapters, runtime, lab and versioned API |
| migrations | Transactional SQLite schema |
| dashboard | Streamlit entry point and HTTP client |
| tests | Contract, integration, lifecycle, UI and opt-in live checks |
| scripts | Environment setup, service supervision, verification and packaging |
| docs | Architecture, endpoints, academic alignment, demo, evaluation, limitations and release evidence |

From an extracted or source project run `uv sync --locked`, `uv run python -m scripts.setup`, then `uv run python -m scripts.host backend` and `uv run python -m scripts.host dashboard` in separate terminals. Ctrl+C closes each foreground process. Windows also has one-command start/stop scripts. Run `uv run pytest` for deterministic tests and `uv run python -m scripts.package` to produce the release archive.

See [architecture](docs/ARCHITECTURE.md), [research alignment](docs/RESEARCH_ALIGNMENT.md), [acceptance evidence](docs/VERIFICATION_REPORT.md) and [limitations](docs/LIMITATIONS.md).

Current release verification: Groq chat, memory, native calculator and live E09 passed. OpenRouter chat succeeded. The calculator follow-up returned HTTP 429. See [final audit](FINAL_AUDIT.md).
