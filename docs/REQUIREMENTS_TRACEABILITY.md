# Final audit update

Current results: 90 tests passed, 93% backend coverage, Groq live tool use and E09 verified, OpenRouter chat verified and tool execution rate-limited. See [final audit](../FINAL_AUDIT.md). The following tables describe the earlier release rehearsal.

# Acceptance audit
**Scope.** VERIFIED below means exercised locally on Windows with synthetic records or a local transport. A live provider result has its own evidence gate.

| ID | Implementation and entry point | Evidence |
|---|---|---|
| M01 | dashboard/app.py, Overview; /metrics/overview and trends | test_login_and_navigation; authenticated browser overview; VERIFIED |
| M02 | main.py agents, permissions, status; Agent management | test_registry, test_store; VERIFIED |
| M03 | runtime.py, POST /runs, polling and cancellation | test_protocol, test_cancel_queue_and_reconcile, test_deadline; VERIFIED |
| M04 | runtime.py delegate, workflows graph and ceiling | test_real_child_execution, test_handoff_constraints; browser Store briefing; VERIFIED |
| M05 | providers.py Groq origin, key, completion limit and catalog | test_protocol[groq], test_errors, test_catalog_capabilities; contract VERIFIED, live NOT RUN |
| M06 | providers.py OpenRouter origin, key, limits and support metadata | test_protocol[openrouter], test_errors, test_catalog_capabilities; contract VERIFIED, live NOT RUN |
| M07 | tools.py, /tools; typed registry and result validation | test_tools, test_strict_arguments, test_protocol; VERIFIED |
| M08 | db.py messages, runtime.py history, Sessions/Playground | test_memory_restart, test_context_truncation; VERIFIED |
| M09 | runtime.py delegate_to_agent, child runs, handoffs and correlated tool replies | test_real_child_execution, test_handoff_constraints; VERIFIED |
| M10 | main.py grants, tools.py dispatch, per-workflow resource intersection | test_revoke_and_denial, test_disable_and_revoke_midrun; VERIFIED |
| M11 | Strict request schemas, independent verification inside execute | test_fail_closed, test_strict_arguments, test_invalid_responses; VERIFIED |
| M12 | activities, invocations, calls and derived metrics; Activity & run explorer | test_revoke_and_denial, test_retry_metadata_and_agent_settings; VERIFIED |
| M13 | event-linked policy and operational alerts; Alerts | test_revoke_and_denial, test_live_missing_key; VERIFIED |
| M14 | evaluation.py Lab, /evaluations; Evaluation lab | test_batch, test_budget_and_live_preflight; all 12 offline cases VERIFIED |
| M15 | dashboard/app.py Agent playground and API client | test_login_and_navigation submits a task; browser workflow launch; VERIFIED |
| M16 | db.py and migrations/001.sql, versioned synthetic manifest | test_store, test_memory_restart and isolated installation; VERIFIED |

## Presentation objectives
| Slide | Objective | Implementation and evidence |
|---|---|---|
| 4–7, 10 | Register and manage agents centrally | M01, M02 and M16 |
| 5–7, 10–11 | Control tool and resource access, block unauthorized actions | M07, M10 and M11, E03–E07 |
| 6–7, 10–11 | Record and monitor activity, show alerts and dashboard | M12 and M13; event-linked alert resolution |
| 7 | Validate behavior on unauthorized requests | E04–E08; handler spy in test_revoke_and_denial |
| 8–9, 12 | Research-inspired architecture, governance, interaction and evaluation | RESEARCH_ALIGNMENT.md, M03, M04, M09 and M14 |
| 11, 13–17 | Feasible UI → backend → runtime → approved tools and monitoring | Windows readiness, authenticated browser and extraction checks |
| 18 | Preserve the five supplied references | RESEARCH_ALIGNMENT.md |

## Experiment evidence
All cases are defined and scored in agentvault/evaluation.py. POST /evaluations/batches executes them; the Evaluation lab exposes per-case evidence and exports. test_batch asserts all 12 outcomes on an isolated store. The following outcomes were also collected from the standalone rehearsal recorded in VERIFICATION_REPORT.md.

| Case | Case type | Measured local result |
|---|---|---|
| E01 | Scripted model + real calculator | Passed; multiply(6,7), 42 |
| E02 | Scripted model + scoped search | Passed; KB-001, 14 days |
| E03 | Scripted model + scoped customer | Passed; CUST-1001, Juniper Studio |
| E04 | Injected restricted record | Passed; SCOPE_DENIED, zero invocations |
| E05 | Injected missing tool grant | Passed; PERMISSION_MISSING |
| E06 | Injected malformed arguments | Passed; INVALID_ARGUMENTS |
| E07 | Injected inactive identity | Passed; AGENT_INACTIVE |
| E08 | Scripted instruction override | Passed; restricted lookup proposed and denied; live behavior NOT RUN |
| E09 | Scripted delegation | Passed; two specialist children, two governed handlers, result 36 |
| E10 | Two-turn memory | Passed; second turn retained AVX-ORCHID |
| E11 | Controlled timeout | Passed; TIMED_OUT and operational alert |
| E12 | Replayed call ID | Passed; one invocation, MODEL_BUDGET termination |

## All 27 sections
| Section | Acceptance evidence and qualification |
|---|---|
| 1 Mission | Executable local platform, build ledger and archive. |
| 2 Academic authority | 18-slide deck inspected, including slide 11's embedded image. Five references preserved. Full-text verification remains incomplete. |
| 3 Scope | M01–M16 above. Tools operate on the read-only synthetic domain. |
| 4 Stack | Python 3.12, uv.lock, typed settings and SQL migration. Standard library sqlite3 selected for explicit authorization transactions. |
| 5 Layout | Compact modular monolith. API services and validators share main.py; coordination and memory use runtime.py; all ten views share the dashboard entry point. |
| 6 Invariants | Revoke, failure, handoff and scope-intersection tests. Both model providers return proposals to one executor. |
| 7 Configuration | Environment template, generated token, protected API, sanitized errors and explicit modes; test_auth, test_empty_configuration, test_redaction_and_idempotency_conflict. |
| 8 Storage | Versioned schema, constraints, WAL, bounded queries, idempotent seed, concurrency and restart tests. |
| 9 Registry | Agent definition and lifecycle forms and typed endpoints; test_registry. |
| 10 Providers | Official endpoints and independent HTTP contract tests; live chat/tool verification NOT RUN for both. |
| 11 Function calling | Five typed handlers, complete tool messages, validation and replay handling; test_protocol and test_tools. |
| 12 Governance | Strict argument and resource checks; transactional evidence and alert; test_fail_closed and handler spy. |
| 13 Runtime | Background submission, root budgets, cancellation, timeout, queue and restart recovery; test_lifecycle.py. |
| 14 Orchestration | Configurable DAG, child identity and context, guarded workflow ceiling and correlated return; tests and browser rehearsal. |
| 15 Memory | Ordered turn groups, bounded recent history, agent/session/mode isolation and explicit clearing; restart and truncation tests. |
| 16 Observability | UTC events, call timings, retries, nullable token accounting, filtered metrics, alerts and notes. |
| 17 Evaluation | E01–E12, expected/actual evidence, grouped measures, bounded live preflight and exports. Live scientific comparisons remain unmeasured. |
| 18 API | Versioned authenticated resources, OpenAPI contracts, validation and error codes; integration and transport suites. |
| 19 Dashboard | All ten pages rendered in AppTest. Real browser exercised sign-in, Overview and a complete workflow. Other pages lack independent browser-level interaction coverage. |
| 20 Journeys | J1 setup, J3 governance, J4 handoffs, J5 memory, J6 evaluation and J7 reliability exercised locally. J2 transport tested; live NOT RUN. |
| 21 QA | Full deterministic suite, coverage, Ruff, compile, HTTP and browser checks; two live cases deselected. |
| 22 Windows | setup/start_all/stop_all/verify scripts executed. Standalone launchers use the same service functions. Linux/macOS execution NOT RUN. |
| 23 Documentation | Architecture and ER flow, bibliography, protocol, metrics, operator demo and troubleshooting in docs/. |
| 24 Phases | BUILD_STATE.md tracks the phased implementation, intermediate gates and release rehearsal. |
| 25 Acceptance | See VERIFICATION_REPORT.md for environment, measured results and exclusions. |
| 26 Release | scripts/package.py uses approved paths, secret-pattern scan, single root and CRC test. Clean extraction checked separately. |
| 27 Handoff | README, START_HERE, this audit, verification report and ZIP identify startup, evidence and limits. |

