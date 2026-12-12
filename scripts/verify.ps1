$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
uv run --locked ruff check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
uv run --locked ruff format --check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
uv run --locked pytest --cov=agentvault --cov-report=term-missing
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
uv run --locked python -m compileall -q agentvault dashboard scripts
exit $LASTEXITCODE
