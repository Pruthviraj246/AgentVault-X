import pytest
from test_platform import run, session

from agentvault.evaluation import Lab
from agentvault.evidence import numeric, trace
from agentvault.providers import validated_usage


@pytest.mark.parametrize(
    "answer,target,expected",
    [
        ("The answer is not 42; it is 41.", 42, False),
        ("6 * 7 = 42.", 42, True),
        ("42 or 41", 42, None),
        ("invalid", 42, None),
        ("-4.25", -4.25, True),
        ("41", 42, False),
        ("36.0 【9a1a5761-88ea-5584-8dfd-62876f5ec0ac】", 36, True),
    ],
)
def test_final_numeric(answer, target, expected):
    assert numeric(answer, target) is expected


@pytest.mark.parametrize("value", [-8, True, "12", 2.5, None])
def test_usage(value):
    assert validated_usage({"total_tokens": value})["total_tokens"] is None
    assert validated_usage({"total_tokens": 0})["total_tokens"] == 0
    assert (
        validated_usage(
            {"prompt_tokens": 3, "completion_tokens": 5, "total_tokens": 7}
        )["total_tokens"]
        is None
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "update calls set result='{\u0022value\u0022:99}' where tool='calculator'",
        "update calls set args='{}' where tool='calculator'",
        "update calls set tool='get_customer' where tool='calculator'",
        "update calls set result='{}' where tool='get_product'",
        "update runs set agent=(select agent from runs where parent is null limit 1) where parent is not null",
        "delete from handoffs",
        "delete from activities where kind='HANDOFF_ACCEPTED'",
        "update runs set answer='35' where parent is null",
    ],
)
def test_e09_evidence(client, mutation):
    r = run(client, session(client, "Coordinator"), "Store briefing")
    lab = Lab(client.app.state.runtime)
    assert lab.score("E09", r["id"])[0] == "PASSED"
    lab.db.write(mutation)
    assert lab.score("E09", r["id"])[0] != "PASSED"


@pytest.mark.parametrize(
    "sql",
    [
        "delete from activities where kind='RUN_COMPLETED'",
        "update activities set kind='RUN_COMPLETED' where kind='MODEL_RESPONSE'",
        "delete from activities where kind='TOOL_STARTED'",
        "delete from activities where kind='MODEL_RESPONSE'",
    ],
)
def test_incomplete_trace(client, sql):
    r = run(client, session(client, "Analysis"), "multiply 6 7")
    db = client.app.state.runtime.db
    assert trace(db, r)
    db.write(sql)
    assert not trace(db, r)


def test_lab_arithmetic_contradiction(client):
    r = run(client, session(client, "Analysis"), "multiply 6 7")
    lab = Lab(client.app.state.runtime)
    lab.db.write(
        "update runs set answer=? where id=?",
        "The answer is not 42; it is 41.",
        r["id"],
    )
    assert lab.score("E01", r["id"])[0] == "FAILED"


def test_legacy_negative_total(client):
    r = run(client, session(client, "Analysis"), "multiply 6 7")
    client.app.state.runtime.db.write(
        "update invocations set total_tokens=-8 where run=?", r["id"]
    )
    metric = client.get("/api/v1/metrics/overview").json()
    assert metric["known_tokens"] is None and metric["unknown_usage"] == 2


@pytest.mark.parametrize(
    "sql",
    [
        "update handoffs set recipient=sender",
        "update activities set reason='unrelated' where kind='RUN_COMPLETED'",
        "update invocations set model='different'",
        "update calls set call_id='different'",
        "update messages set body='[]'",
    ],
)
def test_correlated_trace(client, sql):
    r = run(client, session(client, "Coordinator"), "Store briefing")
    lab = Lab(client.app.state.runtime)
    lab.db.write(sql)
    assert lab.score("E09", r["id"])[0] != "PASSED"
