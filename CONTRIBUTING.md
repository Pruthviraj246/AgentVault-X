# Contributing

AgentVault X is a local, synthetic-data research project. Keep pull requests focused, document behavior changes and distinguish offline fixture results from live provider measurements.

## Development setup

Install Python 3.12 and uv, clone the repository, then run:

```bash
uv sync --locked
uv run python -m scripts.setup
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

See [README.md](README.md) for startup and the pip alternative. Use a fresh local database for demonstrations and keep live evaluation disabled unless you intend provider calls. Existing local configuration is private.

## Dependency maintenance

Edit project dependency declarations in pyproject.toml only when needed, then update uv.lock with uv. Regenerate the pip export using:

```bash
uv export --locked --no-dev --no-emit-project --no-hashes -o requirements.txt
```

For development, `uv export --locked --no-emit-project --no-hashes -o requirements-dev.txt` is a valid full export; alternatively keep the current layered dev file with -r requirements.txt and pinned dev-only dependencies. Review platform markers and verify the resulting files in a clean Python 3.12 environment. Do not hand-edit package versions independently from the lockfile.

## Review checklist

- Preserve existing API contracts, run states and authorization/dispatch boundaries unless the change explicitly redesigns them.
- Add or update tests for changed behavior; test denied paths as well as successful paths.
- Run offline tests without provider credentials; opt into live tests only when intended.
- Update relevant documentation; report actual test results and distinguish static review from execution.
- Never commit .env, tokens, provider keys, local databases, logs or real customer data.
- Use a separate branch and pull request; explain scope and any migration or compatibility impact.

No license is granted by this contribution guide. Confirm licensing terms with the repository owner before redistributing or submitting contributions that require a license grant.
