import asyncio
import json
from time import monotonic

import httpx
import pytest
from fastapi.testclient import TestClient
from test_platform import P, run, session

from agentvault.config import Fault
from agentvault.db import sid
from agentvault.main import create_app
from agentvault.providers import URL, Provider


def test_date_filters(client):
    assert client.get(P + "/metrics/trends?since=invalid").status_code == 422
    assert (
        client.get(P + "/activities?since=2026-12-10&until=2026-12-09").status_code
        == 422
    )
    assert client.get(P + "/runs?status=invalid").status_code == 422


@pytest.mark.parametrize("provider", list(URL))
def test_retry_metadata_and_agent_settings(settings, provider):
    setattr(
        settings, provider + "_api_key", type(settings.groq_api_key)("fixture-only")
    )
    seen = []

    def responder(req):
        payload = json.loads(req.content)
        seen.append(payload)
        if len(seen) == 1:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Actual transport fixture.",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 12,
                    "completion_tokens": 4,
                    "total_tokens": 16,
                },
            },
        )

    with TestClient(
        create_app(settings, httpx.MockTransport(responder)),
        headers={"Authorization": "Bearer local-test-auth"},
    ) as c:
        p = {
            "name": "Test call",
            "role": "Test",
            "instructions": "Give a short response",
            "model": "fixture-model",
            "provider": provider,
            "output_limit": 64,
            "temperature": 0.3,
        }
        assert c.patch(P + "/agents/" + sid("Analysis"), json=p).is_success
        r = run(c, session(c, "Analysis"), "test", "LIVE")
        assert r["status"] == "SUCCEEDED"
        calls = c.get(P + "/runs/" + r["id"] + "/invocations").json()
        assert [v["status"] for v in calls] == ["PROVIDER_UPSTREAM", "OK"]
        assert calls[0]["total_tokens"] is None and calls[1]["total_tokens"] == 16
        assert seen[0]["temperature"] == 0.3 and seen[0]["model"] == "fixture-model"
        assert (
            seen[0]["max_completion_tokens" if provider == "groq" else "max_tokens"]
            == 64
        )


@pytest.mark.parametrize("name", list(URL))
@pytest.mark.parametrize(
    "message,reason",
    [
        ({"role": "assistant", "content": ""}, "EMPTY_ANSWER"),
        (
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "a",
                        "type": "function",
                        "function": {"name": "calculator", "arguments": "{"},
                    }
                ],
            },
            "INVALID_ARGUMENTS",
        ),
        (
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [{"type": "function"}],
            },
            "INVALID_PROVIDER_RESPONSE",
        ),
    ],
)
def test_invalid_responses(settings, name, message, reason):
    setattr(settings, name + "_api_key", type(settings.groq_api_key)("contract-secret"))
    setattr(settings, name + "_model", "fixture")
    settings.default_provider = name

    def responder(req):
        last = json.loads(req.content)["messages"][-1]
        msg = (
            {"role": "assistant", "content": last["content"]}
            if last["role"] == "tool"
            else message
        )
        return httpx.Response(
            200, json={"choices": [{"message": msg, "finish_reason": "stop"}]}
        )

    with TestClient(
        create_app(settings, httpx.MockTransport(responder)),
        headers={"Authorization": "Bearer local-test-auth"},
    ) as c:
        r = run(c, session(c, "Analysis"), "test", "LIVE")
        assert reason in (r["reason"] + r["answer"])
        assert all(
            v["invoked"] == 0 for v in c.get(P + "/runs/" + r["id"] + "/tools").json()
        )


def test_empty_configuration(settings):
    settings.agentvault_admin_token = type(settings.agentvault_admin_token)("")
    with TestClient(create_app(settings)) as c:
        assert c.get(P + "/agents").status_code == 401

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req: pytest.fail("unexpected network"))
        ) as client:
            p = Provider("groq", settings, client)
            with pytest.raises(Fault, match="PROVIDER_NOT_CONFIGURED"):
                await p.catalog()
            settings.groq_api_key = type(settings.groq_api_key)("fixture-key")
            with pytest.raises(Fault, match="MODEL_NOT_CONFIGURED"):
                await p.complete({"model": ""}, [], [], monotonic() + 1)

    asyncio.run(exercise())
