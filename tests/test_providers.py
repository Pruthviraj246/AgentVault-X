import asyncio
import json
from time import monotonic

import httpx
import pytest
from fastapi.testclient import TestClient
from test_platform import P, run, session

from agentvault.config import Fault
from agentvault.main import create_app
from agentvault.providers import URL, Provider


@pytest.mark.parametrize("name", list(URL))
def test_protocol(settings, name):
    setattr(
        settings, name + "_api_key", type(settings.groq_api_key)("contract-test-key")
    )
    setattr(settings, name + "_model", "contract-model")
    settings.default_provider = name
    seen = []

    def transport(req):
        assert str(req.url) == URL[name] + "/chat/completions"
        assert req.headers["Authorization"] == "Bearer contract-test-key"
        body = json.loads(req.content)
        assert body["model"] == "contract-model" and "tools" in body
        seen.append(body)
        if len(seen) == 1:
            msg = {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call" + str(i),
                        "type": "function",
                        "function": {
                            "name": "calculator",
                            "arguments": json.dumps(
                                {"a": 1, "b": i, "operation": "add"}
                            ),
                        },
                    }
                    for i in [2, 3]
                ],
            }
        else:
            assert [m["tool_call_id"] for m in body["messages"][-2:]] == [
                "call2",
                "call3",
            ]
            assert json.loads(body["messages"][-1]["content"]) == {"value": 4}
            msg = {"role": "assistant", "content": "The sums are 3 and 4."}
        return httpx.Response(
            200,
            json={
                "choices": [{"message": msg, "finish_reason": "stop"}],
                "usage": None,
            },
        )

    with TestClient(
        create_app(settings, httpx.MockTransport(transport)),
        headers={"Authorization": "Bearer local-test-auth"},
    ) as c:
        assert c.get(P + "/providers").is_success and len(seen) == 0
        r = run(c, session(c, "Analysis"), "Calculate two sums", "LIVE")
        assert r["status"] == "SUCCEEDED" and len(seen) == 2
        assert len(c.get(P + "/runs/" + r["id"] + "/tools").json()) == 2


@pytest.mark.parametrize("name", list(URL))
@pytest.mark.parametrize(
    "status,code,attempts",
    [
        (401, "PROVIDER_AUTH", 1),
        (429, "RATE_LIMIT", 2),
        (503, "PROVIDER_UPSTREAM", 2),
        (400, "INVALID_MODEL_OR_OPTIONS", 1),
        (200, "INVALID_PROVIDER_RESPONSE", 1),
        (0, "PROVIDER_TIMEOUT", 2),
    ],
)
def test_errors(settings, name, status, code, attempts):
    setattr(
        settings, name + "_api_key", type(settings.groq_api_key)("secret-for-contract")
    )
    seen = []

    def transport(req):
        seen.append(req)
        if not status:
            raise httpx.ReadTimeout("sensitive upstream")
        return httpx.Response(status, text="sensitive upstream")

    async def check():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(transport)
        ) as client:
            p = Provider(name, settings, client)
            with pytest.raises(Fault) as err:
                await p.request("GET", "/models", monotonic() + 3)
            assert err.value.code == code and len(seen) == attempts

    asyncio.run(check())
