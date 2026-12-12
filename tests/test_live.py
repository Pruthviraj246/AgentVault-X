"""Operator-approved network smoke only. Never logs request headers or configuration."""

import pytest
from fastapi.testclient import TestClient
from test_platform import P, run, session

from agentvault.config import Settings
from agentvault.main import create_app


@pytest.mark.live
@pytest.mark.parametrize("provider", ["groq", "openrouter"])
def test_live_tool(provider, tmp_path):
    s = Settings()
    if not getattr(s, provider + "_api_key").get_secret_value() or not getattr(
        s, provider + "_model"
    ):
        pytest.skip("Provider key and model required")
    s.database_url = "sqlite:///" + str(tmp_path / "live.db")
    s.default_provider = provider
    with TestClient(
        create_app(s),
        headers={
            "Authorization": "Bearer " + s.agentvault_admin_token.get_secret_value()
        },
    ) as c:
        r = run(
            c,
            session(c, "Analysis"),
            "Use the calculator to multiply 6 by 7 and report the returned number.",
            "LIVE",
        )
        assert r["status"] == "SUCCEEDED" and "42" in r["answer"]
        calls = c.get(P + "/runs/" + r["id"] + "/tools").json()
        assert any(
            v["tool"] == "calculator"
            and v["status"] == "COMPLETED"
            and "42" in v["result"]
            for v in calls
        )
