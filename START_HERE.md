# First run on Windows
1. Extract the ZIP and open PowerShell in the agent-vaultx directory containing pyproject.toml. Install uv if needed using its [installation guide](https://docs.astral.sh/uv/getting-started/installation/).
2. Run the following commands.

```powershell
uv python install 3.12
.\scripts\setup.ps1
.\scripts\start_all.ps1
```

3. Open http://127.0.0.1:8501. Read AGENTVAULT_ADMIN_TOKEN privately from the local .env and enter it on the sign-in screen. Setup preserves existing keys and settings.
4. Open Agent playground, choose OFFLINE_TEST and Analysis Agent, create a session and submit `multiply 6 7`. Inspect Tools for the actual calculator result and Invocations for the two fixture turns.
5. For live execution, put your key and chosen model ID in the relevant provider settings in .env. Restart the services. Existing agents preserve their stored model choices. Set their provider/model using Agent management or specify the root override in the playground. Model providers offers an explicit catalog fetch and connection check. Use a tool-capable model and request “Use the calculator to multiply 6 by 7.” Inspect Tools and the final answer. Provider capabilities and charges depend on the chosen model. [Groq console](https://console.groq.com/keys) · [OpenRouter keys](https://openrouter.ai/settings/keys)
6. For collaboration, use Workflows & collaboration → Store briefing → OFFLINE_TEST → Launch workflow. Open handoffs and children to inspect both specialist runs. For policy and memory, follow the [demo guide](docs/DEMO_GUIDE.md). The Evaluation lab accepts selected cases and exports individual evidence.
7. Stop services with `.\scripts\stop_all.ps1`. Run `.\scripts\verify.ps1` for local checks. Where script execution is restricted, use the manual Python module commands in README.md. No administrator rights are needed.

Provider keys stay in the backend process configuration. The login token is a local secret. The dashboard uses HTTP on loopback. Use synthetic inputs only.

Execution mode follows LLM_MODE. Choose OFFLINE_TEST explicitly for the scripted examples. Existing agents with an empty model use the selected provider's environment model; set a custom ID in Agent management to override it.
