import json
import sqlite3

import pytest
from test_platform import P, run, session

from agentvault import offline
from agentvault.db import sid, uid
from agentvault.providers import Message, proposal
from agentvault.tools import REGISTRY, execute


def test_fail_closed(client, monkeypatch):
    rt = client.app.state.runtime
    db = rt.db
    a = db.one("select * from agents where id=?", sid("Analysis"))
    ident = uid()
    rt.create(
        ident,
        ident,
        None,
        session(client, "Analysis"),
        a,
        None,
        "OFFLINE_TEST",
        "local",
        None,
    )
    db.write("update runs set status='RUNNING' where id=?", ident)
    db.write(
        "create trigger fail_event before insert on activities begin select raise(abort,'test persistence failure'); end"
    )
    args, result, _, description = REGISTRY["calculator"]
    calls = []
    monkeypatch.setitem(
        REGISTRY, "calculator", (args, result, lambda *a: calls.append(a), description)
    )
    with pytest.raises(sqlite3.IntegrityError):
        execute(
            db,
            ident,
            "local",
            "calculator",
            '{"operation":"add","a":1,"b":2}',
            None,
            rt.s.clean,
        )
    assert calls == [] and not db.rows("select * from calls where run=?", ident)


@pytest.mark.parametrize(
    "args",
    [
        {"operation": "multiply", "a": "6", "b": 7},
        {"operation": "multiply", "a": 6, "b": 7, "scope": "ALL"},
        {"operation": "multiply", "a": 1e10, "b": 7},
        {"operation": "multiply", "a": float("nan"), "b": 7},
    ],
)
def test_strict_arguments(client, monkeypatch, args):
    def respond(messages):
        if messages[-1]["role"] == "tool":
            return Message(content=messages[-1]["content"])
        return Message(tool_calls=[proposal("calculator", args)])

    monkeypatch.setattr(offline, "respond", respond)
    r = run(client, session(client, "Analysis"), "test")
    call = client.get(P + "/runs/" + r["id"] + "/tools").json()[0]
    assert call["reason"] == "INVALID_ARGUMENTS" and not call["invoked"]


@pytest.mark.parametrize(
    "scenario,reason",
    [
        ("unknown", "HANDOFF_DENIED"),
        ("inactive", "AGENT_INACTIVE"),
        ("zero", "HANDOFF_BUDGET"),
        ("depth", "HANDOFF_DENIED"),
        ("childfailure", "PROVIDER_UPSTREAM"),
    ],
)
def test_handoff_constraints(client, monkeypatch, scenario, reason):
    rt = client.app.state.runtime
    if scenario == "inactive":
        client.post(
            P + "/agents/" + sid("Information") + "/status", json={"status": "PAUSED"}
        )
    if scenario == "zero":
        rt.s.max_handoffs = 0
    if scenario == "depth":
        rt.s.max_handoff_depth = 0
    original = offline.respond

    def respond(messages):
        if messages[-1]["role"] == "tool":
            return Message(content=messages[-1]["content"])
        if messages[-1]["content"] == "fixture timeout":
            return original(messages)
        if messages[-1]["content"] == "fixture failure":
            return original(messages)
        return Message(
            tool_calls=[
                proposal(
                    "delegate_to_agent",
                    {
                        "recipient": sid(
                            "unknown" if scenario == "unknown" else "Information"
                        ),
                        "task": "fixture failure",
                    },
                )
            ]
        )

    monkeypatch.setattr(offline, "respond", respond)
    r = run(client, session(client, "Coordinator"), "delegate")
    assert reason in r["answer"]
    assert not client.get(P + "/runs/" + r["id"] + "/tools").json()
    child = client.get(P + "/runs/" + r["id"] + "/children").json()
    assert len(child) == int(scenario == "childfailure")


def test_disable_and_revoke_midrun(client, monkeypatch):
    rt = client.app.state.runtime
    db = rt.db

    def respond(messages):
        if messages[-1]["role"] == "tool":
            return Message(content=messages[-1]["content"])
        db.write(
            "delete from permissions where agent=? and tool='calculator'",
            sid("Analysis"),
        )
        return Message(
            tool_calls=[proposal("calculator", {"operation": "add", "a": 1, "b": 2})]
        )

    monkeypatch.setattr(offline, "respond", respond)
    r = run(client, session(client, "Analysis"), "add 1 2")
    assert json.loads(r["answer"]) == {"error": "PERMISSION_MISSING"}
    assert client.patch(P + "/tools/calculator", json={"enabled": False}).is_success
    assert (
        "TOOL_DISABLED" in run(client, session(client, "Analysis"), "add 1 2")["answer"]
    )


def test_context_truncation(client):
    rt = client.app.state.runtime
    rt.s.max_context_messages = 6
    s = session(client, "Analysis")
    for _ in range(3):
        r = run(client, s, "add 3 4")
    assert r["status"] == "SUCCEEDED"
    hist = rt.history(r)
    assert [m["role"] for m in hist] == ["user", "assistant", "tool", "assistant"]
    assert hist[1]["tool_calls"][0]["id"] == hist[2]["tool_call_id"]


def test_ungranted_scope_and_enablement(client):
    path = P + "/agents/" + sid("Restricted") + "/permissions"
    for scope in [[], ["invalid"], ["CUST-1001", "ALL"]]:
        assert (
            client.post(path, json={"tool": "get_customer", "scope": scope}).status_code
            == 422
        )
    assert client.post(
        path, json={"tool": "get_customer", "scope": ["CUST-1001"]}
    ).is_success
    r = run(client, session(client, "Restricted"), "CUST-1001")
    assert "Juniper Studio" in r["answer"]
