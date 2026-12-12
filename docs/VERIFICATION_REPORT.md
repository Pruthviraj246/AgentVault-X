# Final audit update

Current results: 90 tests passed, 93% backend coverage, Groq live tool use and E09 verified, OpenRouter chat verified and tool execution rate-limited. See [final audit](../FINAL_AUDIT.md). The following tables describe the earlier release rehearsal.

# Release verification · 12 December 2026
**Classification: VERIFIED LOCAL PROTOTYPE.** Groq and OpenRouter live chat and live tool calls are NOT RUN. Neither provider key was available in the project environment. Contract coverage uses HTTPX MockTransport at the network boundary.

## Environment and commands
Windows NT 10.0.26300, PowerShell, x86-64, uv 0.13.0, managed CPython 3.12.15, SQLite 3.53.1. Locked versions include FastAPI 0.168.0, Uvicorn 0.56.0, Streamlit 1.68.0, Pydantic 2.14.4, pydantic-settings 2.16.4, HTTPX 0.29.0, Plotly 7.2.0, pytest 9.2.0, pytest-cov 7.1.0 and Ruff 0.17.7. uv.lock contains the full resolution.

| Check | Actual result |
|---|---|
| uv sync; scripts/setup.ps1 (uv sync --locked) | Exit 0. Created project environment, initialized version 1, generated local token, preserved existing configuration on rerun. |
| scripts/start_all.ps1 | Exit 0. Both API readiness and Streamlit health responded on loopback. |
| Authenticated HTTP smoke | Listed 4 seeded agents, 5 registered tools and 12 case definitions. |
| Browser | Actual sign-in screen, authenticated Overview and OFFLINE_TEST Store briefing. Browser displayed SUCCEEDED, product price 12.0 and computed total 36.0. Used a separate disposable database and test login. |
| scripts/stop_all.ps1 | Exit 0. Supervisor stopped managed children, including the isolated browser rehearsal. |
| uv run --locked ruff check . | Exit 0. All checks passed. |
| uv run --locked ruff format --check . | Exit 0. 37 files already formatted. |
| uv run --locked pytest --cov=agentvault --cov-report=term-missing | Exit 0. **59 passed, 2 deselected**, one upstream TestClient deprecation warning, 18.84 seconds. |
| uv run --locked python -m compileall -q agentvault dashboard scripts | Exit 0. Windows verify.ps1 completed successfully. |
| Placeholder scan | No TODO, FIXME or NotImplemented markers in application, scripts or tests. |

Backend line coverage was **93%**. Runtime including orchestration 92%, tool gateway 96%, provider adapter 91%, evaluation 91%, API 91%. Gaps include rare transport responses, exceptional input combinations, interrupted operations and several configuration branches. UI smoke is separate from backend coverage. AppTest authenticated, visited all ten pages, created a session, submitted a task, signed out and checked backend-disconnected feedback.

## Isolated offline evaluation
At 11:24:33 UTC, batch b6739b2f-9c2c-4fba-ba0f-e454ee8be14e ran all 12 cases, once each, against a fresh temporary database. **12 passed, 0 skipped.** The five objective task trials passed. Three tool-selection trials matched. Five policy decisions matched, with zero false allows, false denies or unauthorized invocations. Both accepted child handoffs completed. All twelve runs met the implemented trace criterion. Wall-clock mean 53.42 ms, p50 39 ms, nearest-rank p95 250 ms across the mixed local fixture cases. These timings describe one Windows execution. All 20 fixture model invocations had unknown token usage; consistency requires repeated trials. E09 root c5477e0c-f1aa-4345-86ef-dff4bc7fb47a had two governed tool records. Identifiers above belong to the temporary rehearsal; new installations start with empty operational history.

## Provider verification
| Provider | Endpoint, auth, options and correlated tool loop | Actual live chat | Actual live tool call |
|---|---|---|---|
| Groq | PASS, including multiple proposals in one response | NOT RUN | NOT RUN |
| OpenRouter | PASS, including multiple proposals in one response | NOT RUN | NOT RUN |

After configuring keys and models locally and explicitly authorizing the network calls, run `uv run pytest -m live tests/test_live.py -k groq` or replace the selector with openrouter. These opt-in tests make a real tool request and check that the calculator actually completed. Plain-chat verification can be performed in the playground with Plain chat enabled.

## Repairs and limits
The first sandboxed uv interpreter lookup could not persist its cache. Normal reviewed uv access found the installed managed Python. The Windows startup check initially treated a transient HTTP readiness timeout as fatal. The script now retries within its deadline and handles a stale ownership record without killing unrelated processes. Review also added whole-turn eviction during tool continuation, per-attempt retry accounting, batch output/deadline bounds, terminal handoff failure labeling and strict duplicate JSON key validation. The suite was rerun after repairs.

No GPU, remote deployment or external agent tools were used. No all-model or cross-platform claims are made. UI browser coverage was selective. Full-text academic verification remains incomplete. See REQUIREMENTS_TRACEABILITY.md for the 27-section audit.

## Clean extraction and package gate
The release rehearsal extracted all 53 entries under agent-vaultx/ into a fresh temporary path containing spaces. CRC, path containment and runtime-artifact exclusions passed. The extracted project ran uv sync --locked --offline using cached packages, installed 54 packages into a fresh environment, and initialized a fresh database and token via setup.ps1. Its full default suite passed again: 59 passed, 2 opt-in live cases deselected, 1 dependency warning in 27.66 seconds. start_all.ps1 reported both loopback services ready on separate test ports; stop_all.ps1 confirmed shutdown. Every extraction command exited 0. Only this verification report and the build ledger were updated after the rehearsal. The final ZIP was repacked and checked against the workspace byte for byte.
