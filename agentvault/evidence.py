import json
import math
import re
from collections import Counter

from .db import FIX, sid


def numeric(text, expected):
    if not isinstance(text, str):
        return None
    try:
        obj = json.loads(text)
    except ValueError:
        obj = None
    if isinstance(obj, dict):
        if set(obj) != {"value"} or type(obj["value"]) not in (float, int):
            return None
        obj = obj["value"]
    if obj is None and text.lstrip().startswith(("{", "[")):
        return None
    if isinstance(obj, list):
        try:
            obj = obj[-1]
            if "answer" in obj:
                return numeric(obj["answer"], expected)
            obj = obj["value"]
            if type(obj) not in (float, int):
                return None
        except (IndexError, KeyError, TypeError):
            return None
    if type(obj) in (int, float):
        return math.isclose(obj, expected, abs_tol=1e-8)
    if re.search(
        r"\b(?:not|isn't|incorrect|wrong)\s+\$?" + re.escape(str(expected)) + r"\b",
        text,
        re.IGNORECASE,
    ):
        return False
    text = re.sub(
        r"[【\[]([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})[】\]]",
        "",
        text,
        flags=re.IGNORECASE,
    )
    clauses = re.split(
        r"\b(?:final answer|total cost|final total|therefore|equals)\b|=",
        text,
        flags=re.IGNORECASE,
    )
    nums = re.findall(
        r"(?<![\w.])[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?", clauses[-1]
    )
    if len(set(nums)) != 1:
        return None
    return math.isclose(float(nums[0]), expected, abs_tol=1e-8)


def workflow(db, r, children, calls):
    root = r["id"]
    hand = db.rows("select * from handoffs where run=? order by rowid", root)
    if len(hand) != 2 or len(children) != 2 or len(calls) != 2:
        return False
    for edge, role, tool in zip(
        hand, ("Information", "Analysis"), ("get_product", "calculator"), strict=True
    ):
        child = next((c for c in children if c["id"] == edge["child"]), None)
        if not child or not (
            edge["sender"] == r["agent"] == sid("Coordinator")
            and edge["recipient"] == child["agent"] == sid(role)
            and edge["status"] == child["status"] == "SUCCEEDED"
            and child["root"] == child["parent"] == root
        ):
            return False
        call = next(
            (c for c in calls if c["run"] == child["id"] and c["tool"] == tool), None
        )
        if not call or (call["decision"], call["status"], call["invoked"]) != (
            "ALLOW",
            "COMPLETED",
            1,
        ):
            return False
        try:
            args, data = json.loads(call["args"]), json.loads(call["result"])
            if tool == "get_product":
                if args != {"product_id": "PROD-001"} or data != {
                    "id": "PROD-001",
                    **FIX[tool]["PROD-001"],
                }:
                    return False
            elif (
                args["operation"] != "multiply"
                or sorted([args["a"], args["b"]]) != [3, 12]
                or data != {"value": 36}
            ):
                return False
        except (ValueError, KeyError, TypeError):
            return False
    return True


def trace(db, r):
    events = db.rows("select * from activities where run=? order by rowid", r["id"])
    kinds = [e["kind"] for e in events]
    terminal = "RUN_" + ("COMPLETED" if r["status"] == "SUCCEEDED" else r["status"])
    if (
        not kinds
        or not r["finished"]
        or kinds[0] != "RUN_QUEUED"
        or kinds[-1] != terminal
    ):
        return False
    inv = db.rows("select * from invocations where run=? order by rowid", r["id"])
    calls = db.rows("select * from calls where run=? order by rowid", r["id"])
    links = db.rows("select * from handoffs where run=? order by rowid", r["id"])
    counts = Counter(kinds)
    starts = [k for k in kinds if k.startswith("RUN_")]
    expected = ["RUN_QUEUED", "RUN_STARTED", terminal]
    if r["reason"] == "INJECTED_PROPOSAL" or (
        r["status"] in ("TIMED_OUT", "CANCELLED", "FAILED")
        and not inv
        and not calls
        and "RUN_STARTED" not in kinds
    ):
        expected.remove("RUN_STARTED")
    if starts != expected or any(e["agent"] != r["agent"] for e in events):
        return False
    if events[-1]["reason"] != r["reason"]:
        return False
    if "RUN_STARTED" in kinds and kinds[1] != "RUN_STARTED":
        return False
    if any(i["provider"] != r["provider"] or i["model"] != r["model"] for i in inv):
        return False
    if r["status"] in ("SUCCEEDED", "PARTIAL") and r["reason"] != "INJECTED_PROPOSAL":
        if kinds[-2] != "MODEL_RESPONSE":
            return False
        turns = db.rows(
            "select body from messages where run=? and agent=? and session=?",
            r["id"],
            r["agent"],
            r["session"],
        )
        if len(turns) != 1:
            return False
        try:
            messages = json.loads(turns[0]["body"])
            if messages[-1] != {"role": "assistant", "content": r["answer"]}:
                return False
            proposals = [
                call["id"] for m in messages for call in m.get("tool_calls", [])
            ]
            results = [m["tool_call_id"] for m in messages if m["role"] == "tool"]
            if proposals != results or any(
                c["call_id"] not in proposals for c in calls
            ):
                return False
        except (KeyError, TypeError, IndexError, ValueError):
            return False
    stage = "idle"
    for e in events:
        k = e["kind"]
        if k == "HANDOFF_REQUESTED" and stage == "idle":
            stage = "requested"
        elif k == "HANDOFF_ACCEPTED" and stage == "requested":
            stage = "accepted"
        elif (
            k == "HANDOFF_COMPLETED"
            and stage == "accepted"
            or k == "HANDOFF_REJECTED"
            and stage == "requested"
        ):
            stage = "idle"
        elif k.startswith("HANDOFF_"):
            return False
    if stage != "idle":
        return False
    pending = False
    replies = []
    for k in [k for k in kinds if k.startswith("MODEL_")]:
        if k == "MODEL_REQUEST":
            if pending:
                return False
            pending = True
        elif not pending:
            return False
        elif k == "MODEL_RETRY":
            replies.append(False)
        elif k in ("MODEL_RESPONSE", "MODEL_ERROR"):
            pending = False
            replies.append(k == "MODEL_RESPONSE")
        else:
            return False
    if pending or replies != [i["status"] == "OK" for i in inv]:
        return False
    if (
        r["status"] == "SUCCEEDED"
        and r["reason"] != "INJECTED_PROPOSAL"
        and (not inv or not r["answer"])
    ):
        return False
    actions = [
        (e["kind"], e["reason"])
        for e in events
        if e["kind"].startswith("TOOL_") and e["reason"] != "DUPLICATE_CALL"
    ]
    wanted = []
    for c in calls:
        wanted.extend(
            [
                ("TOOL_PROPOSED", c["tool"]),
                (
                    "TOOL_ALLOWED" if c["decision"] == "ALLOW" else "TOOL_DENIED",
                    c["reason"],
                ),
            ]
        )
        if c["invoked"]:
            wanted.extend(
                [("TOOL_STARTED", c["tool"]), ("TOOL_" + c["status"], c["tool"])]
            )
    accepted = [e["reason"] for e in events if e["kind"] == "HANDOFF_ACCEPTED"]
    return (
        actions == wanted
        and accepted == [h["child"] for h in links]
        and counts["HANDOFF_COMPLETED"] == len(links)
        and counts["HANDOFF_REQUESTED"] == len(links) + counts["HANDOFF_REJECTED"]
    )
