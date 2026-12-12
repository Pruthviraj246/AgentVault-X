import asyncio
import json
from time import monotonic

import httpx
import pytest
from test_platform import P, session

from agentvault.config import Fault
from agentvault.db import uid
from agentvault.evaluation import Lab, Plan
from agentvault.main import create_app
from agentvault.providers import URL, Provider


@pytest.mark.parametrize("name", list(URL))
def test_catalog_capabilities(settings, name):
    setattr(
        settings, name + "_api_key", type(settings.groq_api_key)("test-catalog-key")
    )

    async def exercise():
        def respond(req):
            assert req.method == "GET" and str(req.url) == URL[name] + "/models"
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "chat", "supported_parameters": ["temperature"]},
                        {"id": "functions", "supported_parameters": ["tools"]},
                        {"id": "unknown"},
                    ]
                },
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            p = Provider(name, settings, client)
            catalog = await p.catalog()
            assert [v["tools"] for v in catalog] == [
                "unsupported",
                "supported",
                "unknown",
            ]
            with pytest.raises(Fault, match="MODEL_TOOLS_UNSUPPORTED"):
                await p.complete(
                    {"model": "chat", "temperature": 0, "output_limit": 32},
                    [],
                    [{}],
                    monotonic() + 2,
                )

    asyncio.run(exercise())


def test_budget_and_live_preflight(settings):
    settings.enable_live_evaluation = True
    settings.groq_api_key = type(settings.groq_api_key)("test-budget-key")

    async def exercise():
        app = create_app(settings, httpx.MockTransport(lambda req: httpx.Response(401)))
        async with app.router.lifespan_context(app):
            lab = Lab(app.state.runtime)
            plan = Plan(
                cases=["E01"],
                mode="LIVE",
                model="test",
                max_calls=4,
                max_output_tokens=settings.max_output_tokens,
            )
            assert lab.preflight(plan)["http_attempt_bound"] == 1
            with pytest.raises(Fault, match="CONFIRM_LIVE"):
                lab.start(plan)
            plan = Plan(cases=["E01", "E03"], max_calls=1, repetitions=2)
            id = lab.start(plan)
            await lab.jobs[id]
            d = lab.detail(id)
            assert [r["status"] for r in d["results"]] == [
                "FAILED",
                "SKIPPED",
                "SKIPPED",
                "SKIPPED",
            ]
            assert d["metrics"]["task_success_rate"] == 0
            id = lab.start(Plan(cases=["E01", "E03"]))
            lab.cancel(id)
            await lab.jobs[id]
            assert lab.detail(id)["status"] == "CANCELLED"
            assert lab.detail(id)["metrics"]["task_success_rate"] is None

    asyncio.run(exercise())


def test_redaction_and_idempotency_conflict(client):
    s = session(client, "Analysis")
    req = {
        "session": s,
        "task": "local-test-auth",
        "mode": "OFFLINE_TEST",
        "request_key": uid(),
    }
    assert client.post(P + "/runs", json=req).status_code == 422
    req["task"] = "add 2 3"
    assert client.post(P + "/runs", json=req).status_code == 202
    assert client.post(P + "/runs", json={**req, "plain_chat": True}).status_code == 409
    assert "local-test-auth" not in json.dumps(client.get(P + "/runs").json())
