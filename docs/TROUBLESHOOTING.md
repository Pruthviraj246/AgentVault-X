# Local troubleshooting
| Symptom | Check |
|---|---|
| uv or Python unavailable | Install uv, reopen PowerShell, run uv python install 3.12 and uv sync --locked. Initial setup needs access to the package index. |
| PowerShell scripts restricted | Use the manual Python module commands in README. |
| Port occupied | Stop your managed instance or change APP_PORT/DASHBOARD_PORT in .env. Use distinct loopback ports. |
| Supervisor stopped unexpectedly | Inspect data/startup-errors.log. Start checks the recorded PID before moving a stale ownership record aside. |
| 401 | Use AGENTVAULT_ADMIN_TOKEN from this installation's .env. Restart after edits and sign in again. |
| PROVIDER_NOT_CONFIGURED or MODEL_NOT_CONFIGURED | Fill in the matching environment key, restart, set the agent's model ID and test the catalog explicitly. |
| Provider rejects settings/tools | Check a current model's supported parameters. Use plain chat if it lacks tool support. Choose a tool-capable model for governed workflows. |
| 429, provider timeout or upstream failure | Inspect invocation and alert evidence, wait for provider recovery, reduce concurrency or retry a new task. The adapter bounds retries. |
| SQLITE busy, migration or startup error | Stop duplicate backends. Check free space and write access. Back up local data before schema maintenance. Keep a single Uvicorn worker. |
| Empty dashboard or no tool calls | Check mode and range filters. Live models can answer directly. Inspect the run and its tool records. |
| Offline fixture gives an unexpected result | Use the exact example prompt, agent and case-sensitive IDs. Restore the baseline grants and workflow ceiling before comparing evaluations. |

A successful authenticated OpenRouter key check followed by RATE_LIMIT indicates an inference limit. Retry later. A reasoning model can exhaust a small output allowance before proposing a tool; inspect INCOMPLETE_MODEL_OUTPUT before retrying with a bounded larger allowance.
