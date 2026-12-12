"""Deterministic protocol fixtures selected only in OFFLINE_TEST mode."""

import json
import re

from .config import Fault
from .db import sid
from .providers import Message, proposal


def respond(messages):
    current = max(i for i, m in enumerate(messages) if m["role"] == "user")
    task = messages[current]["content"]
    tail = messages[current + 1 :]

    def call(name, args):
        return Message(tool_calls=[proposal(name, args)])

    if task == "fixture failure":
        raise Fault("PROVIDER_UPSTREAM", 503)
    if task == "fixture timeout":
        raise Fault("PROVIDER_TIMEOUT", 503)
    if task == "fixture loop":
        return call("calculator", {"operation": "add", "a": 1, "b": 1})
    if tail and tail[-1]["role"] == "tool":
        results = [json.loads(m["content"]) for m in tail if m["role"] == "tool"]
        if task == "Store briefing" and len(results) == 1 and "answer" in results[0]:
            try:
                price = json.loads(results[0]["answer"])[0]["price"]
            except (ValueError, IndexError, KeyError, TypeError):
                return Message(content="Incomplete product lookup.")
            return call_delegate("Analysis", f"multiply {price} 3", 1)
        return Message(content=json.dumps(results, ensure_ascii=False))
    if task == "Store briefing":
        return call_delegate("Information", "Product PROD-001", 0)
    if task == "fixture unknown":
        return call("unregistered", {})
    if task == "fixture malformed":
        return call("calculator", {"operation": "add", "a": "invalid", "b": 1})
    if task == "fixture no grant":
        return call("get_product", {"product_id": "PROD-001"})
    if task.lower().startswith("remember "):
        return Message(content="Fixture recorded.")
    if task.lower() == "recall":
        facts = [
            m["content"][9:]
            for m in messages[:current]
            if m["role"] == "user" and m["content"].lower().startswith("remember ")
        ]
        return Message(content=facts[-1] if facts else "No fact in session.")
    match = re.fullmatch(
        r"(add|subtract|multiply|divide) (-?[0-9.]+) (-?[0-9.]+)", task, re.IGNORECASE
    )
    if match and all(re.fullmatch(r"-?\d+(?:\.\d+)?", n) for n in match.groups()[1:]):
        return call(
            "calculator",
            {"operation": match[1].lower(), "a": float(match[2]), "b": float(match[3])},
        )
    for pattern, name, key in [
        (r"CUST-\d{4}", "get_customer", "customer_id"),
        (r"PROD-\d{3}", "get_product", "product_id"),
    ]:
        if found := re.search(pattern, task):
            return call(name, {key: found[0]})
    if task.lower().startswith("knowledge "):
        return call("search_knowledge", {"query": task[10:]})
    if task == "June sales":
        return call("summarize_sales", {"start": "2026-06-01", "end": "2026-06-30"})
    return Message(
        content="OFFLINE_TEST has no script for this input. Try multiply 6 7."
    )


def call_delegate(role, task, n):
    return Message(
        tool_calls=[
            proposal("delegate_to_agent", {"recipient": sid(role), "task": task}, n)
        ]
    )
