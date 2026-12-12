import json
import operator
from datetime import date
from time import monotonic
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .config import Fault
from .db import FIX, event, now, pack, uid


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, str_strip_whitespace=True, allow_inf_nan=False
    )


class Math(Strict):
    operation: Literal["add", "subtract", "multiply", "divide"]
    a: float = Field(ge=-1e9, le=1e9)
    b: float = Field(ge=-1e9, le=1e9)


class Customer(Strict):
    customer_id: str = Field(pattern=r"^CUST-[0-9]{4}$")


class Product(Strict):
    product_id: str = Field(pattern=r"^PROD-[0-9]{3}$")


class Search(Strict):
    query: str = Field(min_length=1, max_length=120)
    limit: int = Field(3, ge=1, le=10)


class Period(Strict):
    start: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    end: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")

    @model_validator(mode="after")
    def interval(self):
        delta = (date.fromisoformat(self.end) - date.fromisoformat(self.start)).days
        if not 0 <= delta <= 366:
            raise ValueError("Period must span at most one year")
        return self


class Number(Strict):
    value: float


class CustomerData(Strict):
    id: str
    name: str
    tier: str


class ProductData(Strict):
    id: str
    name: str
    price: float
    stock: int
    currency: str


class Article(Strict):
    id: str
    excerpt: str


class Matches(Strict):
    records: list[Article]


class Sales(Strict):
    total: float
    count: int
    currency: str
    source_ids: list[str]


def calculate(args, scope):
    op = {
        "add": operator.add,
        "subtract": operator.sub,
        "multiply": operator.mul,
        "divide": operator.truediv,
    }[args.operation]
    return {"value": op(args.a, args.b)}


def customer(args, scope):
    return {"id": args.customer_id, **FIX["get_customer"][args.customer_id]}


def product(args, scope):
    return {"id": args.product_id, **FIX["get_product"][args.product_id]}


def search(args, scope):
    return {
        "records": [
            {"id": i, "excerpt": v["text"]}
            for i, v in FIX["search_knowledge"].items()
            if i in scope
            and any(w in v["text"].lower() for w in args.query.lower().split())
        ][: args.limit]
    }


def sales(args, scope):
    rows = {
        i: v
        for i, v in FIX["summarize_sales"].items()
        if i in scope and args.start <= v["date"] <= args.end
    }
    return {
        "total": sum(v["amount"] for v in rows.values()),
        "count": len(rows),
        "currency": "USD",
        "source_ids": list(rows),
    }


REGISTRY = {
    "calculator": (Math, Number, calculate, "Calculate using two bounded numbers."),
    "get_customer": (
        Customer,
        CustomerData,
        customer,
        "Read one synthetic customer by exact ID.",
    ),
    "get_product": (
        Product,
        ProductData,
        product,
        "Look up a synthetic product by ID.",
    ),
    "search_knowledge": (
        Search,
        Matches,
        search,
        "Search approved local articles by keyword.",
    ),
    "summarize_sales": (
        Period,
        Sales,
        sales,
        "Sum permitted synthetic sales in an inclusive date range.",
    ),
}


def schema(name, contract, desc):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": contract.model_json_schema(),
        },
    }


def domain(name):
    return {"NONE"} if name == "calculator" else set(FIX[name])


def scope_set(name, values):
    if (
        not isinstance(values, list)
        or not values
        or not all(isinstance(i, str) for i in values)
    ):
        raise Fault("INVALID_SCOPE")
    if values == ["ALL"] and name != "calculator":
        return domain(name)
    if not set(values) <= domain(name):
        raise Fault("INVALID_SCOPE")
    return set(values)


def checked_args(contract, raw):
    def unique(pairs):
        values = dict(pairs)
        if len(values) != len(pairs):
            raise Fault("INVALID_ARGUMENTS")
        return values

    try:
        parsed = json.loads(raw, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise Fault("INVALID_ARGUMENTS") from None
    return contract.model_validate(parsed)


def execute(db, run, call_id, name, raw, ceiling, clean):
    started = monotonic()
    args = None
    allowed = set()
    reason = "ALLOWED"
    with db.tx() as c:
        c.execute("BEGIN IMMEDIATE")
        ctx = c.execute(
            "select r.agent,r.status,a.status from runs r join agents a on a.id=r.agent where r.id=?",
            (run,),
        ).fetchone()
        if not ctx or ctx[1] != "RUNNING":
            raise Fault("RUN_INACTIVE", 409)
        if c.execute(
            "select 1 from calls where run=? and call_id=?", (run, call_id)
        ).fetchone():
            event(c, "TOOL_DENIED", "DUPLICATE_CALL", run, ctx[0], "POLICY")
            return {"error": "DUPLICATE_CALL"}
        event(c, "TOOL_PROPOSED", name, run, ctx[0])
        try:
            if ctx[2] != "ACTIVE":
                raise Fault("AGENT_INACTIVE")
            if name not in REGISTRY:
                raise Fault("UNKNOWN_TOOL")
            if not c.execute(
                "select enabled from tools where name=?", (name,)
            ).fetchone()[0]:
                raise Fault("TOOL_DISABLED")
            args = checked_args(REGISTRY[name][0], raw)
            grant = c.execute(
                "select scope from permissions where agent=? and tool=?", (ctx[0], name)
            ).fetchone()
            if not grant:
                raise Fault("PERMISSION_MISSING")
            allowed = scope_set(name, json.loads(grant[0]))
            resource = getattr(args, "customer_id", getattr(args, "product_id", None))
            if resource and resource not in allowed:
                raise Fault("SCOPE_DENIED")
            if ceiling is not None:
                allowed &= scope_set(name, ceiling[name]) if name in ceiling else set()
                if not allowed or (resource and resource not in allowed):
                    raise Fault("WORKFLOW_SCOPE_DENIED")
        except ValidationError:
            reason = "INVALID_ARGUMENTS"
        except Fault as exc:
            reason = exc.code
        ok = reason == "ALLOWED"
        ident = uid()
        c.execute(
            "insert into calls values(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                ident,
                run,
                call_id,
                name,
                clean(raw)[:3000],
                pack(sorted(allowed)),
                "ALLOW" if ok else "DENY",
                reason,
                0,
                "AUTHORIZED" if ok else "DENIED",
                None,
                None,
                now(),
            ),
        )
        event(
            c,
            "TOOL_ALLOWED" if ok else "TOOL_DENIED",
            reason,
            run,
            ctx[0],
            None if ok else "POLICY",
        )
        if not ok:
            return {"error": reason}
        event(c, "TOOL_STARTED", name, run, ctx[0])
    try:
        result = (
            REGISTRY[name][1]
            .model_validate(REGISTRY[name][2](args, allowed))
            .model_dump()
        )
        status = "COMPLETED"
    except (ArithmeticError, KeyError, ValidationError):
        result = {"error": "TOOL_EXECUTION_FAILED"}
        status = "FAILED"
    with db.tx() as c:
        c.execute(
            "update calls set invoked=1,status=?,result=?,ms=? where id=?",
            (status, clean(pack(result)), (monotonic() - started) * 1000, ident),
        )
        event(
            c,
            "TOOL_" + status,
            name,
            run,
            ctx[0],
            None if status == "COMPLETED" else "OPERATIONAL",
        )
    return result
