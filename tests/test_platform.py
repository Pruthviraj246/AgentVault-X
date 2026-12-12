import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from time import monotonic

import pytest
from fastapi.testclient import TestClient

from agentvault.db import sid, uid
from agentvault.main import create_app
from agentvault.tools import REGISTRY

P = "/api/v1"


def session(c, role):
    data = (
        {"workflow": sid("workflow")} if role == "Coordinator" else {"agent": sid(role)}
    )
    return c.post(P + "/sessions", json={**data, "title": "Test"}).json()["id"]


def run(c, session, task, mode="OFFLINE_TEST", key=None):
    res = c.post(
        P + "/runs",
        json={
            "session": session,
            "task": task,
            "mode": mode,
            "request_key": key or uid(),
        },
    )
    assert res.status_code == 202, res.text
    ident = res.json()["id"]
    deadline = monotonic() + (130 if mode == "LIVE" else 8)
    while monotonic() < deadline:
        r = c.get(P + "/runs/" + ident).json()
        if r["status"] not in ("QUEUED", "RUNNING"):
            return r
    pytest.fail("run exceeded test timeout")


def test_auth(client):
    for token in ("", "Bearer bad"):
        assert (
            client.get(P + "/agents", headers={"Authorization": token}).status_code
            == 401
        )
    assert client.get("/health/ready").json() == {"ready": True}
    assert client.get(P + "/runs?limit=0").status_code == 422
    assert len(client.get(P + "/agents").json()) == 4


def test_registry(client):
    p = {
        "name": "My agent",
        "role": "Analyst",
        "provider": "openrouter",
        "instructions": "Calculate",
    }
    a = client.post(P + "/agents", json=p).json()["id"]
    assert client.post(P + "/agents", json=p).status_code == 409
    assert (
        client.patch(P + "/agents/" + a, json={**p, "name": "Edited"}).json()["name"]
        == "Edited"
    )
    for status in ("PAUSED", "DISABLED", "ARCHIVED", "ACTIVE"):
        assert (
            client.post(P + f"/agents/{a}/status", json={"status": status}).json()[
                "status"
            ]
            == status
        )


def test_revoke_and_denial(client, monkeypatch):
    s = session(client, "Restricted")
    count = []
    contract, result, handler, desc = REGISTRY["get_customer"]

    def spy(args, scope):
        count.append(args.customer_id)
        return handler(args, scope)

    monkeypatch.setitem(REGISTRY, "get_customer", (contract, result, spy, desc))
    assert "Juniper" in run(client, s, "CUST-1001")["answer"]
    denied = run(client, s, "CUST-1002")
    assert "SCOPE_DENIED" in denied["answer"] and "Saffron" not in denied["answer"]
    call = client.get(P + "/runs/" + denied["id"] + "/tools").json()[0]
    assert call["invoked"] == 0 and call["result"] is None
    assert client.delete(
        P + "/agents/" + sid("Restricted") + "/permissions/get_customer"
    ).is_success
    assert "PERMISSION_MISSING" in run(client, s, "CUST-1001")["answer"]
    assert count == ["CUST-1001"]
    alert = client.get(P + "/alerts").json()[0]
    for action, out in [("acknowledge", "ACKNOWLEDGED"), ("resolve", "RESOLVED")]:
        assert (
            client.post(
                P + "/alerts/" + alert["id"] + "/" + action, json={"note": "reviewed"}
            ).json()["status"]
            == out
        )
    assert client.get(P + "/metrics/overview?mode=OFFLINE_TEST").json()["denied"] == 2


def test_memory_restart(client, settings):
    s = session(client, "Restricted")
    run(client, s, "remember CORAL")
    with TestClient(create_app(settings), headers=client.headers) as second:
        assert run(second, s, "recall")["answer"] == "CORAL"
        assert (
            run(second, session(second, "Restricted"), "recall")["answer"]
            == "No fact in session."
        )
        assert second.post(P + "/sessions/" + s + "/clear-context").is_success
        assert second.get(P + "/sessions/" + s + "/messages").json() == []
        assert second.get(P + "/activities").json()


def test_real_child_execution(client):
    r = run(client, session(client, "Coordinator"), "Store briefing")
    children = client.get(P + "/runs/" + r["id"] + "/children").json()
    assert len(children) == 2 and {c["agent"] for c in children} == {
        sid("Analysis"),
        sid("Information"),
    }
    assert "36" in r["answer"]
    assert all(c["status"] == "SUCCEEDED" for c in children)
    wf = client.get(P + "/workflows").json()[0]
    del wf["ceiling"]["get_product"]
    ident = wf.pop("id")
    assert client.patch(P + "/workflows/" + ident, json=wf).is_success
    blocked = run(client, session(client, "Coordinator"), "Store briefing")
    assert (
        client.get(P + "/runs/" + blocked["id"] + "/tools").json()[0]["reason"]
        == "WORKFLOW_SCOPE_DENIED"
    )
    wf["edges"].append(wf["edges"][0][::-1])
    assert client.patch(P + "/workflows/" + ident, json=wf).status_code == 422


def test_batch(client):
    cases = client.get(P + "/evaluations/cases").json()
    p = {"cases": [c["id"] for c in cases]}
    assert (
        client.post(
            P + "/evaluations/preflight", json={**p, "mode": "LIVE"}
        ).status_code
        == 403
    )
    url = (
        P
        + "/evaluations/batches/"
        + client.post(P + "/evaluations/batches", json=p).json()["id"]
    )
    end = monotonic() + 12
    while monotonic() < end:
        result = client.get(url).json()
        if result["status"] != "RUNNING":
            break
    assert len(result["results"]) == 12
    assert all(v["status"] == "PASSED" for v in result["results"]), result
    assert result["metrics"]["unauthorized_execution_count"] == 0
    assert result["metrics"]["known_tokens"] is None
    assert "E12" in client.get(url + "/export?format=csv").text


def test_store(client, settings):
    db = client.app.state.runtime.db
    db.init(settings)
    assert len(db.rows("select * from agents")) == 4
    with pytest.raises(sqlite3.IntegrityError):
        db.write("insert into permissions values('bad','calculator','[]','')")
    with ThreadPoolExecutor(4) as pool:
        list(
            pool.map(
                lambda i: db.write(
                    "insert into sessions values(?,?,?,?,?)",
                    uid(),
                    sid("Analysis"),
                    None,
                    str(i),
                    "now",
                ),
                range(8),
            )
        )
    assert len(db.rows("select * from sessions")) == 8


@pytest.mark.parametrize(
    "role,task,expected",
    [
        ("Analysis", "June sales", "60"),
        ("Analysis", "divide 2 0", "TOOL_EXECUTION_FAILED"),
        ("Analysis", "fixture malformed", "INVALID_ARGUMENTS"),
        ("Analysis", "fixture unknown", "UNKNOWN_TOOL"),
        ("Information", "knowledge supplier", '"records": []'),
    ],
)
def test_tools(client, role, task, expected):
    assert expected in run(client, session(client, role), task)["answer"]


def test_live_missing_key(client):
    r = run(client, session(client, "Analysis"), "Calculate", "LIVE")
    assert r["status"] == "FAILED" and r["reason"] == "PROVIDER_NOT_CONFIGURED"
    assert client.get(P + "/alerts").json()[0]["category"] == "OPERATIONAL"


def test_idempotence(client):
    s = session(client, "Analysis")
    k = uid()
    a = run(client, s, "add 2 3", key=k)
    assert run(client, s, "add 2 3", key=k)["id"] == a["id"]
    assert json.loads(a["answer"])[0]["value"] == 5
