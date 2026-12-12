# Security policy

## Supported scope

AgentVault X v2.0.0 is intended for single-administrator local demonstrations using fictional records. It is not a production security boundary for arbitrary plugins, real customer data or multi-tenant workloads. Do not bind it to a public network or expose the administrator token.

## Reporting vulnerabilities

Use GitHub's private vulnerability reporting feature if enabled on the repository. Otherwise contact the maintainer privately through an agreed channel. Do not post credentials, exploit payloads involving real data or sensitive logs in public issues. Include the revision, reproduction using synthetic records, affected component, expected/actual behavior and suggested remediation. No response-time guarantee is implied.

## Safe operation

- Keep .env and provider keys private; setup generates the local admin token.
- Restrict database and backup access. SQLite evidence is unencrypted; clear-context does not delete all audit records.
- Keep default loopback binding, bounded execution limits and explicit tool grants.
- Use OFFLINE_TEST for deterministic demonstrations. Live requests transmit task context to the selected provider and may incur cost.
- Review actual permission decisions and invoked flags rather than relying on final model text.
- If a credential is exposed, rotate/revoke it at the provider, replace the local token as needed and restart; review any exposed history.

See [SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) and [LIMITATIONS.md](docs/LIMITATIONS.md) for current constraints and recommended improvements.
