# Static code quality and security review

Scope: initial main commit `496b4e8d9f9ff16330d50434d4affc0811b700df`; reviewed configuration, tool gateway, runtime excerpts, API routes/authentication, provider adapter, persistence schema, dashboard HTTP client, dependency declarations/lock and existing project documentation. This is a targeted static assessment, not a penetration test, full repository-wide secret scan, SBOM/CVE scan or fresh test execution.

## Controls observed

| Control | Source |
| --- | --- |
| Loopback host restriction and secret wrappers | agentvault/config.py |
| Constant-time bearer comparison | agentvault/main.py |
| Strict argument contracts and finite fixture scopes | agentvault/tools.py |
| Authorization before handler dispatch, separate completion | agentvault/tools.py |
| Parameterized SQLite queries in inspected paths; foreign keys/WAL | agentvault/db.py, migrations/001.sql |
| Bounded runtime, current agent status, context and delegation checks | agentvault/runtime.py |
| Provider timeouts, error mapping, bounded retries | agentvault/providers.py |
| Environment and local state exclusions | .gitignore |

## Findings and recommendations

| Priority | Finding | Recommendation |
| --- | --- | --- |
| High before public deployment | Single shared administrator token and loopback HTTP are designed for local use, not multi-user or internet-facing operation. | Keep loopback; design authentication, TLS, authorization, rate limits and tenant boundaries before deployment. |
| High for real data | SQLite messages, task text and audit history are plaintext; context clear is not erasure. | Use synthetic data; design encryption, retention, deletion and restricted filesystem access before real workloads. |
| Medium | Authorization commits before dispatch, while completion commits separately; interruption can leave uncertain execution evidence. | Preserve the current semantics; design reconciliation and durable scheduling if external writes are introduced. |
| Medium | Model prompts and provider results remain untrusted; a model can answer without tools. | Inspect actual tool evidence, maintain strict scopes, extend adversarial tests; do not claim comprehensive injection prevention. |
| Medium | Secret redaction handles configured tokens and a recognizable bearer pattern, not arbitrary sensitive inputs. | Never submit secrets or real personal information; review redaction/telemetry for future deployments. |
| Medium | Provider calls depend on third-party model behavior, availability and pricing. | Run explicit contract tests, report rate limiting and missing usage, set budgets. |
| Medium | Dependencies are pinned in uv.lock but have not been scanned for current advisories during this review. | Run an approved dependency audit in the development environment and review updates separately. |
| Low | The environment template omitted MAX_CONCURRENT and MAX_QUEUED although configuration already exposes them. | Added documented default values without changing runtime defaults. |
| Low | Dashboard request assembly included inline query filtering. | Extracted the query parameter mapping into a named local variable, retaining filtering semantics and the same client behavior. |

## Validation before merge

Run `uv sync --locked`, `uv run pytest`, `uv run ruff check .`, and `uv run ruff format --check .`. Verify a Python 3.12 pip environment installs the exported requirements. Reproduce allowed/denied tool cases, Store briefing, context clearing and E01–E12. Compare results against the existing suite and historical evidence; do not attribute old test passes to the new branch. Real UI captures should contain synthetic data and no credentials.

The new branch does not alter permission semantics, database schema, provider defaults, API paths or scheduler logic. No CI, license, deployment or architecture-diagram changes are included in this scope.
