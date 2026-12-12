import asyncio
import hmac
import json
import sqlite3
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, time
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import Field, model_validator

from . import contracts as out
from .config import Fault, Settings
from .db import Store, event, now, pack, uid
from .evaluation import CASES, Lab, Plan, csv_rows
from .providers import URL, Provider
from .runtime import Runtime
from .tools import REGISTRY, Strict, domain, scope_set

Name = Annotated[str, Field(min_length=1, max_length=100)]
ProviderName = Literal["groq", "openrouter"]
Mode = Literal["OFFLINE_TEST", "LIVE"]
Status = Literal["ACTIVE", "PAUSED", "DISABLED", "ARCHIVED"]


class Agent(Strict):
    name: Name
    role: Name
    description: str = Field("", max_length=1000)
    instructions: str = Field(min_length=1, max_length=3000)
    provider: ProviderName
    model: str = Field("", max_length=150)
    temperature: float = Field(0.1, ge=0, le=1)
    output_limit: int = Field(512, ge=32, le=8192)


class State(Strict):
    status: Status


class Enabled(Strict):
    enabled: bool


class Grant(Strict):
    tool: Name
    scope: list[Name] = Field(min_length=1, max_length=50)


class Workflow(Strict):
    name: Name
    entry: Name
    edges: list[list[Name]] = Field(max_length=20)
    ceiling: dict[str, list[str]]


class Session(Strict):
    agent: Name | None = None
    workflow: Name | None = None
    title: Name

    @model_validator(mode="after")
    def owner(self):
        if bool(self.agent) == bool(self.workflow):
            raise ValueError("Choose one owner")
        return self


class Task(Strict):
    session: Name
    task: str = Field(min_length=1, max_length=2000)
    mode: Mode
    request_key: Name
    provider: ProviderName | None = None
    model: str | None = Field(None, max_length=150)
    plain_chat: bool = False


class Note(Strict):
    note: str = Field("", max_length=500)


def utc_range(since, until):
    def parse(value, last):
        if not value:
            return None
        try:
            if len(value) == 10:
                dt = datetime.combine(
                    date.fromisoformat(value),
                    time.max if last else time.min,
                    tzinfo=UTC,
                )
            else:
                dt = datetime.fromisoformat(value)
                if dt.tzinfo is None:
                    raise ValueError()
            return dt.astimezone(UTC).isoformat()
        except (ValueError, OverflowError):
            raise Fault("INVALID_UTC_RANGE") from None

    start, end = parse(since, False), parse(until, True)
    if start and end and start > end:
        raise Fault("INVALID_UTC_RANGE")
    return start, end


def create_app(settings=None, transport=None):
    s = settings or Settings()
    db = Store(s.path)
    client = httpx.AsyncClient(transport=transport, trust_env=False)
    providers = {n: Provider(n, s, client) for n in URL}
    rt = Runtime(db, s, providers)
    lab = Lab(rt)

    @asynccontextmanager
    async def life(app):
        db.init(s)
        rt.reconcile()
        yield
        for b in list(lab.jobs):
            lab.cancel(b)
        for ident in list(rt.jobs):
            rt.cancel(ident)
        await asyncio.gather(
            *rt.jobs.values(), *lab.jobs.values(), return_exceptions=True
        )
        await client.aclose()

    app = FastAPI(title="AgentVault X", version="2.0.0", lifespan=life)
    app.state.runtime = rt

    @app.exception_handler(Fault)
    async def fault(req, exc):
        return JSONResponse(
            {
                "code": exc.code,
                "message": exc.code.replace("_", " ").capitalize(),
                "correlation_id": uid(),
            },
            status_code=exc.status,
        )

    @app.exception_handler(RequestValidationError)
    async def validation(req, exc):
        return await fault(req, Fault("INVALID_INPUT"))

    @app.exception_handler(sqlite3.IntegrityError)
    async def conflict(req, exc):
        return await fault(req, Fault("CONFLICT_OR_INVALID_REFERENCE", 409))

    @app.exception_handler(sqlite3.OperationalError)
    async def unavailable(req, exc):
        return await fault(req, Fault("STORE_UNAVAILABLE", 503))

    async def auth(request: Request, authorization: str = Header("")):
        token = s.agentvault_admin_token.get_secret_value()
        if not token or not hmac.compare_digest(
            authorization.encode(), ("Bearer " + token).encode()
        ):
            raise Fault("UNAUTHENTICATED", 401)
        if request.method in ("POST", "PATCH", "PUT"):
            body = (await request.body()).decode("utf-8", errors="replace")
            if len(body) > 64000:
                raise Fault("INPUT_TOO_LARGE", 413)
            if s.clean(body) != body:
                raise Fault("SENSITIVE_INPUT")

    api = APIRouter(prefix="/api/v1", dependencies=[Depends(auth)])

    @app.get("/health/live")
    def live():
        return {"live": True}

    @app.get("/health/ready")
    def ready():
        return {"ready": bool(db.one("select version from seed"))}

    @api.get("/settings/public")
    def settings_public():
        return {
            "version": "2.0.0",
            "mode": s.llm_mode.upper(),
            "live_evaluation": s.enable_live_evaluation,
            "max_calls": s.max_model_calls,
            "data_file": s.path.name,
            "max_output_tokens": s.max_output_tokens,
        }

    @api.get("/providers", response_model=list[out.PublicProvider])
    def configured():
        return [
            {
                "name": k,
                "configured": bool(v.key),
                "default_model": getattr(s, k + "_model"),
            }
            for k, v in providers.items()
        ]

    @api.get("/providers/{name}/models", response_model=list[out.ModelRecord])
    async def models(name: ProviderName):
        return await providers[name].catalog()

    @api.post("/providers/{name}/test")
    async def probe(name: ProviderName):
        return {
            "status": "CATALOG_REACHABLE",
            "models": len(await providers[name].catalog()),
        }

    def get(table, id):
        return db.one(f"select * from {table} where id=?", id)

    def saved_agent(id, p, new):
        values = p.model_dump()
        if values["output_limit"] > s.max_output_tokens:
            raise Fault("OUTPUT_LIMIT")
        values = {k: s.clean(v) if isinstance(v, str) else v for k, v in values.items()}
        with db.tx() as c:
            if new:
                c.execute(
                    "insert into agents values(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (id, *values.values(), "ACTIVE", now(), now()),
                )
            else:
                get("agents", id)
                c.execute(
                    "update agents set "
                    + ",".join(k + "=?" for k in values)
                    + ",updated=? where id=?",
                    (*values.values(), now(), id),
                )
            event(c, "AGENT_CREATED" if new else "AGENT_UPDATED", agent=id)
        return get("agents", id)

    @api.get("/agents", response_model=list[out.AgentRecord])
    def agents(
        search: str = "",
        status: Status | None = None,
        limit: int = Query(100, ge=1, le=200),
        offset: int = Query(0, ge=0),
    ):
        return db.rows(
            "select * from agents where name like ? and (? is null or status=?) order by name limit ? offset ?",
            "%" + search + "%",
            status,
            status,
            limit,
            offset,
        )

    @api.post("/agents", status_code=201, response_model=out.AgentRecord)
    def add_agent(p: Agent):
        return saved_agent(uid(), p, True)

    @api.patch("/agents/{id}", response_model=out.AgentRecord)
    def edit_agent(id: str, p: Agent):
        return saved_agent(id, p, False)

    @api.get("/agents/{id}", response_model=out.AgentRecord)
    def agent(id: str):
        return get("agents", id)

    @api.post("/agents/{id}/status", response_model=out.AgentRecord)
    def status(id: str, p: State):
        get("agents", id)
        with db.tx() as c:
            c.execute(
                "update agents set status=?,updated=? where id=?", (p.status, now(), id)
            )
            event(c, "AGENT_STATUS_CHANGED", p.status, agent=id)
        return get("agents", id)

    def tool(name):
        if name not in REGISTRY:
            raise Fault("UNKNOWN_TOOL", 404)
        args, result, _, desc = REGISTRY[name]
        return {
            **db.one("select * from tools where name=?", name),
            "description": desc,
            "arguments": args.model_json_schema(),
            "result": result.model_json_schema(),
            "resources": sorted(domain(name)),
            "side_effect": "read-only",
            "example": {
                "calculator": {"operation": "multiply", "a": 6, "b": 7},
                "get_customer": {"customer_id": "CUST-1001"},
                "get_product": {"product_id": "PROD-001"},
                "search_knowledge": {"query": "returns"},
                "summarize_sales": {"start": "2026-06-01", "end": "2026-06-30"},
            }[name],
        }

    @api.get("/tools", response_model=list[out.ToolRecord])
    def tools():
        return [tool(n) for n in REGISTRY]

    @api.get("/tools/{name}", response_model=out.ToolRecord)
    def detail_tool(name: str):
        return tool(name)

    @api.patch("/tools/{name}", response_model=out.ToolRecord)
    def enable(name: str, p: Enabled):
        tool(name)
        with db.tx() as c:
            c.execute("update tools set enabled=? where name=?", (p.enabled, name))
            event(c, "TOOL_UPDATED", name)
        return tool(name)

    @api.get("/agents/{id}/permissions", response_model=list[out.PermissionRecord])
    def permissions(id: str):
        get("agents", id)
        return [
            {**r, "scope": json.loads(r["scope"])}
            for r in db.rows(
                "select * from permissions where agent=? order by tool", id
            )
        ]

    @api.post("/agents/{id}/permissions", response_model=list[out.PermissionRecord])
    def grant(id: str, p: Grant):
        tool(p.tool)
        scope_set(p.tool, p.scope)
        with db.tx() as c:
            c.execute(
                "insert into permissions values(?,?,?,?) on conflict(agent,tool) do update set scope=excluded.scope,updated=excluded.updated",
                (id, p.tool, pack(p.scope), now()),
            )
            event(c, "PERMISSION_GRANTED", p.tool + " " + pack(p.scope), agent=id)
        return permissions(id)

    @api.delete(
        "/agents/{id}/permissions/{name}", response_model=list[out.PermissionRecord]
    )
    def revoke(id: str, name: str):
        with db.tx() as c:
            if not c.execute(
                "delete from permissions where agent=? and tool=?", (id, name)
            ).rowcount:
                raise Fault("NOT_FOUND", 404)
            event(c, "PERMISSION_REVOKED", name, agent=id)
        return permissions(id)

    def workflow(id):
        r = get("workflows", id)
        return {
            **r,
            "edges": json.loads(r["edges"]),
            "ceiling": json.loads(r["ceiling"]),
        }

    def save_workflow(id, p, new):
        known = {
            v["id"] for v in db.rows("select id from agents where status!='ARCHIVED'")
        }
        if p.entry not in known or any(
            len(e) != 2 or not set(e) <= known for e in p.edges
        ):
            raise Fault("INVALID_GRAPH")
        graph = {}
        for src, dst in p.edges:
            graph.setdefault(src, set()).add(dst)

        def walk(src, path):
            if src in path:
                raise Fault("CYCLIC_GRAPH")
            return {src}.union(*(walk(dst, path | {src}) for dst in graph.get(src, [])))

        if not set(graph) <= walk(p.entry, set()):
            raise Fault("DISCONNECTED_GRAPH")
        for n, v in p.ceiling.items():
            tool(n)
            scope_set(n, v)
        if not new:
            get("workflows", id)
        db.write(
            "insert into workflows values(?,?,?,?,?) on conflict(id) do update set name=excluded.name,entry=excluded.entry,edges=excluded.edges,ceiling=excluded.ceiling",
            id,
            s.clean(p.name),
            p.entry,
            pack(p.edges),
            pack(p.ceiling),
        )
        return workflow(id)

    @api.get("/workflows", response_model=list[out.WorkflowRecord])
    def workflows():
        return [
            workflow(r["id"]) for r in db.rows("select id from workflows order by name")
        ]

    @api.get("/workflows/{id}", response_model=out.WorkflowRecord)
    def wf(id: str):
        return workflow(id)

    @api.post("/workflows", response_model=out.WorkflowRecord)
    def add_workflow(p: Workflow):
        return save_workflow(uid(), p, True)

    @api.patch("/workflows/{id}", response_model=out.WorkflowRecord)
    def edit_workflow(id: str, p: Workflow):
        return save_workflow(id, p, False)

    @api.get("/sessions", response_model=list[out.SessionRecord])
    def sessions(
        agent: str | None = None,
        workflow: str | None = None,
        limit: int = Query(200, ge=1, le=200),
        offset: int = Query(0, ge=0),
    ):
        return db.rows(
            "select * from sessions where (? is null or agent=?) and (? is null or workflow=?) order by created desc limit ? offset ?",
            agent,
            agent,
            workflow,
            workflow,
            limit,
            offset,
        )

    @api.post("/sessions", response_model=out.SessionRecord)
    def new_session(p: Session):
        id = uid()
        db.write(
            "insert into sessions values(?,?,?,?,?)",
            id,
            p.agent,
            p.workflow,
            s.clean(p.title),
            now(),
        )
        return get("sessions", id)

    @api.get("/sessions/{id}/messages", response_model=list[out.TurnRecord])
    def memory(id: str):
        get("sessions", id)
        return [
            {**r, "body": json.loads(r["body"])}
            for r in db.rows(
                "select * from (select * from messages where session=? order by seq desc limit 100) order by seq",
                id,
            )
        ]

    @api.post("/sessions/{id}/clear-context")
    def clear(id: str):
        get("sessions", id)
        with db.tx() as c:
            c.execute("begin immediate")
            if c.execute(
                "select 1 from runs where session=? and status in ('QUEUED','RUNNING')",
                (id,),
            ).fetchone():
                raise Fault("SESSION_BUSY", 409)
            c.execute("delete from messages where session=?", (id,))
        return {"cleared": True}

    @api.post("/runs", status_code=202, response_model=out.RunRecord)
    async def submit(p: Task):
        id = rt.submit(
            p.session, p.task, p.mode, p.request_key, p.provider, p.model, p.plain_chat
        )
        return get("runs", id)

    @api.get("/runs/{id}", response_model=out.RunRecord)
    def run(id: str):
        return get("runs", id)

    @api.post("/runs/{id}/cancel", response_model=out.RunRecord)
    async def cancel(id: str):
        get("runs", id)
        rt.cancel(id)
        return get("runs", id)

    @api.get("/runs/{id}/{part}")
    def evidence(
        id: str, part: Literal["events", "tools", "handoffs", "invocations", "children"]
    ):
        get("runs", id)
        if part == "children":
            return db.rows(
                "select * from runs where root=? and parent is not null order by created",
                id,
            )
        table = {
            "events": "activities",
            "tools": "calls",
            "handoffs": "handoffs",
            "invocations": "invocations",
        }[part]
        return db.rows(
            f"select t.* from {table} t join runs r on r.id=t.run where r.root=? or r.id=? order by t.created",
            id,
            id,
        )

    @api.get("/runs", response_model=list[out.RunRecord])
    @api.get("/activities", response_model=list[out.ActivityRecord])
    @api.get("/alerts", response_model=list[out.AlertRecord])
    def browse(
        request: Request,
        search: str = Query("", max_length=160),
        limit: int = Query(50, ge=1, le=200),
        offset: int = Query(0, ge=0),
        agent: str | None = None,
        provider: ProviderName | None = None,
        mode: Mode | None = None,
        status: Literal[
            "QUEUED",
            "RUNNING",
            "SUCCEEDED",
            "PARTIAL",
            "FAILED",
            "CANCELLED",
            "TIMED_OUT",
            "OPEN",
            "ACKNOWLEDGED",
            "RESOLVED",
        ]
        | None = None,
        kind: str | None = None,
        severity: str | None = None,
        category: str | None = None,
        since: str | None = None,
        until: str | None = None,
    ):
        since, until = utc_range(since, until)
        table = request.url.path.rsplit("/", 1)[1]
        if table == "runs":
            src = "runs r"
            alias = "r"
            owner = "r.agent"
            stamp = "r.created"
        elif table == "activities":
            src = "activities e left join runs r on r.id=e.run"
            alias = "e"
            owner = "e.agent"
            stamp = "e.created"
        else:
            src = "alerts a join activities e on e.id=a.event left join runs r on r.id=e.run"
            alias = "a"
            owner = "e.agent"
            stamp = "e.created"
        filters = [
            (owner, agent),
            ("r.mode", mode),
            ("r.provider", provider),
            (("a" if table == "alerts" else "r") + ".status", status),
        ]
        if table != "runs":
            filters.extend([("e.kind", kind), (alias + ".severity", severity)])
        if table == "alerts":
            filters.append(("a.category", category))
        cond = [col + "=?" for col, val in filters if val]
        vals = [val for _, val in filters if val]
        if search:
            col = {"runs": "r.task", "activities": "e.reason", "alerts": "a.reason"}[
                table
            ]
            cond.append("(" + col + " like ? or " + alias + ".id=?)")
            vals.extend(["%" + search + "%", search])
        for op, val in [(">=", since), ("<=", until)]:
            if val:
                cond.append(stamp + op + "?")
                vals.append(val)
        cols = alias + ".*" + (",e.run,e.agent" if table == "alerts" else "")
        return db.rows(
            "select "
            + cols
            + " from "
            + src
            + " where "
            + (" and ".join(cond) or "1")
            + " order by "
            + stamp
            + " desc limit ? offset ?",
            *vals,
            limit,
            offset,
        )

    @api.get("/activities/{id}", response_model=out.ActivityRecord)
    def activity(id: str):
        return get("activities", id)

    @api.get("/alerts/{id}", response_model=out.AlertRecord)
    def alert(id: str):
        return get("alerts", id)

    @api.post("/alerts/{id}/{action}")
    def update_alert(id: str, action: Literal["acknowledge", "resolve"], p: Note):
        get("alerts", id)
        with db.tx() as c:
            if not c.execute(
                "update alerts set status=?,note=?,updated=? where id=? and status!='RESOLVED'",
                (
                    "RESOLVED" if action == "resolve" else "ACKNOWLEDGED",
                    s.clean(p.note),
                    now(),
                    id,
                ),
            ).rowcount:
                raise Fault("ALREADY_RESOLVED", 409)
        return get("alerts", id)

    @api.get("/metrics/{view}")
    def metrics(
        view: Literal["overview", "trends"],
        mode: Mode | None = None,
        agent: str | None = None,
        provider: ProviderName | None = None,
        since: str = "",
        until: str = "",
    ):
        where = " where r.created between ? and ? and (? is null or r.mode=?) and (? is null or r.agent=?) and (? is null or r.provider=?)"
        since, until = utc_range(since, until)
        args = (
            since or "",
            until or "9999",
            mode,
            mode,
            agent,
            agent,
            provider,
            provider,
        )
        if view == "trends":
            return db.rows(
                "select substr(r.created,1,10) day,count(*) runs from runs r"
                + where
                + " group by day order by day",
                *args,
            )
        return {
            **db.one(
                "select count(*) runs,avg(r.ms) mean_ms from runs r" + where, *args
            ),
            **db.one(
                "select count(*) tool_calls,count(case when decision='DENY' then 1 end) denied from calls c join runs r on r.id=c.run"
                + where,
                *args,
            ),
            **db.one(
                "select sum(case when typeof(i.total_tokens)='integer' and i.total_tokens>=0 then i.total_tokens end) known_tokens,count(case when typeof(i.total_tokens)!='integer' or i.total_tokens<0 then 1 end) unknown_usage from invocations i join runs r on r.id=i.run"
                + where,
                *args,
            ),
            "open_alerts_all_modes": db.one(
                "select count(*) n from alerts where status='OPEN'"
            )["n"],
            "agent_status": db.rows(
                "select status,count(*) count from agents group by status"
            ),
        }

    @api.get("/evaluations/cases")
    def cases():
        return [
            {"id": k, "role": v[0], "task": v[1], "expected": v[3], "kind": v[4]}
            for k, v in CASES.items()
        ]

    @api.post("/evaluations/preflight")
    def preflight(p: Plan):
        return lab.preflight(p)

    @api.post("/evaluations/batches", status_code=202)
    async def batch(p: Plan):
        return {"id": lab.start(p)}

    @api.get("/evaluations/batches", response_model=list[out.BatchSummary])
    def batches():
        return db.rows("select * from batches order by created desc limit 100")

    @api.get("/evaluations/batches/{id}", response_model=out.BatchRecord)
    def batch_detail(id: str):
        return lab.detail(id)

    @api.post("/evaluations/batches/{id}/cancel")
    async def stop_batch(id: str):
        get("batches", id)
        lab.cancel(id)
        return {"cancel_requested": True}

    @api.get("/evaluations/batches/{id}/export")
    def export(id: str, format: Literal["json", "csv"] = "json"):
        data = lab.detail(id)
        return (
            PlainTextResponse(csv_rows(data["results"]), media_type="text/csv")
            if format == "csv"
            else data
        )

    app.include_router(api)
    return app


app = create_app()
