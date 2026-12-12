import json
from datetime import UTC, datetime
from uuid import uuid4

import plotly.express as px
import streamlit as st
from api_client import API, APIError

st.set_page_config(page_title="AgentVault X", page_icon="◈", layout="wide")
PAGES = [
    "Overview",
    "Agent management",
    "Model providers",
    "Tools & permissions",
    "Workflows & collaboration",
    "Agent playground",
    "Activity & run explorer",
    "Alerts",
    "Evaluation lab",
    "Settings & about",
]


def stamp():
    st.caption("Updated " + datetime.now(UTC).strftime("%H:%M:%S UTC"))


def table(rows):
    if rows:
        st.dataframe(rows, width="stretch", hide_index=True)
    else:
        st.caption("No records match this view.")


def choose(label, rows, key="id", display="name", widget=None):
    values = {v[key]: v.get(display, v[key]) for v in rows}
    return st.selectbox(
        label, list(values), format_func=lambda x: values[x], key=widget
    )


def send(path, body=None, method="POST"):
    data = api.request(path, method, body)
    st.toast("Saved")
    return data


def trace(id):
    r = api.request("runs/" + id)
    st.subheader(r["status"])
    st.caption(f"{r['mode']} · {r['provider']} / {r['model']} · {r['reason']}")
    st.caption("Task")
    st.text(r["task"])
    if r["answer"]:
        st.caption(
            "Model answer" if r["mode"] == "LIVE" else "Deterministic fixture response"
        )
        st.text(r["answer"])
    for part in ["events", "tools", "handoffs", "children", "invocations"]:
        with st.expander(part.capitalize()):
            rows = api.request(f"runs/{id}/{part}")
            table(rows)
            if rows:
                st.download_button(
                    "Export " + part,
                    json.dumps(rows, indent=2),
                    file_name=part + ".json",
                    key=id + part,
                )
    if r["status"] in ("QUEUED", "RUNNING") and st.button(
        "Cancel root workflow" if r["parent"] else "Cancel run"
    ):
        send("runs/" + id + "/cancel")
    stamp()


def mode_widget():
    return st.selectbox(
        "Execution mode",
        ["OFFLINE_TEST", "LIVE"],
        index=int(settings["mode"] == "LIVE"),
        help="Offline uses documented deterministic scripts. Live sends the task to the configured provider.",
    )


def start_session(owner, workflow, title):
    return send(
        "sessions", {"workflow" if workflow else "agent": owner, "title": title}
    )["id"]


def submit(session, task, mode, **extra):
    return send(
        "runs",
        {
            "session": session,
            "task": task,
            "request_key": str(uuid4()),
            "mode": mode,
            **extra,
        },
    )["id"]


def overview():
    agents = api.request("agents")
    cols = st.columns(4)
    mode = cols[0].selectbox(
        "Execution mode",
        ["OFFLINE_TEST", "LIVE"],
        index=int(settings["mode"] == "LIVE"),
    )
    owner = cols[1].selectbox(
        "Agent",
        [None] + [a["id"] for a in agents],
        format_func=lambda x: next(
            (a["name"] for a in agents if a["id"] == x), "All agents"
        ),
    )
    provider = cols[2].selectbox(
        "Provider",
        [None, "groq", "openrouter"],
        format_func=lambda x: x or "All providers",
    )
    dates = cols[3].date_input("Date range", value=())
    params = {"mode": mode, "agent": owner, "provider": provider}
    if dates:
        params["since"] = str(dates[0])
        params["until"] = str(dates[-1]) + "T23:59:59.999999+00:00"
    m = api.request("metrics/overview", params=params)
    for col, (label, val) in zip(
        st.columns(4),
        [
            ("Runs", m["runs"]),
            ("Tool calls", m["tool_calls"]),
            ("Denied attempts", m["denied"]),
            ("Open alerts · all modes", m["open_alerts_all_modes"]),
        ],
    ):
        col.metric(label, val)
    left, right = st.columns(2)
    with left:
        st.subheader("Registered agents")
        table(m["agent_status"])
        st.caption("Total agents · " + str(sum(a["count"] for a in m["agent_status"])))
    with right:
        st.subheader("Run volume")
        rows = api.request("metrics/trends", params=params)
        if rows:
            st.plotly_chart(
                px.bar(
                    rows, x="day", y="runs", labels={"day": "UTC day", "runs": "Runs"}
                ),
                width="stretch",
            )
        else:
            st.info("Submit a task in the playground to see run volume.")
    st.caption(
        f"Mean latency (ms) · {m['mean_ms']}   |   Known tokens · {m['known_tokens']}   |   Invocations with unknown usage · {m['unknown_usage']}"
    )
    st.subheader("Recent activity")
    recent = api.request("activities", params={**params, "limit": 10})
    table(recent)
    if recent and st.checkbox("Inspect a recent run"):
        ids = list(dict.fromkeys(r["run"] for r in recent if r.get("run")))
        if ids:
            trace(st.selectbox("Recent run", ids))
    with st.expander("Provider configuration"):
        table(api.request("providers"))
    stamp()


def agents_page():
    rows = api.request("agents", params={"search": st.text_input("Search agents")})
    table(
        [
            {k: r[k] for k in ("name", "role", "provider", "model", "status")}
            for r in rows
        ]
    )
    ids = {r["id"]: r for r in rows}
    id = st.selectbox(
        "Agent definition",
        [None, *ids],
        format_func=lambda v: ids[v]["name"] if v else "Create agent",
    )
    a = ids.get(id, {})
    with st.form("agent-" + str(id)):
        name = st.text_input("Name", a.get("name", ""))
        role = st.text_input("Role", a.get("role", ""))
        desc = st.text_input("Description", a.get("description", ""))
        instr = st.text_area("System instructions", a.get("instructions", ""))
        provider = st.selectbox(
            "Provider",
            ["groq", "openrouter"],
            index=int(a.get("provider") == "openrouter"),
        )
        model = st.text_input("Model ID", a.get("model", ""))
        temp = st.slider("Temperature", 0.0, 1.0, float(a.get("temperature", 0.1)))
        limit = st.number_input(
            "Maximum output tokens",
            32,
            settings["max_output_tokens"],
            min(a.get("output_limit", 512), settings["max_output_tokens"]),
        )
        if st.form_submit_button("Save agent"):
            send(
                "agents/" + id if id else "agents",
                {
                    "name": name,
                    "role": role,
                    "description": desc,
                    "instructions": instr,
                    "provider": provider,
                    "model": model,
                    "temperature": temp,
                    "output_limit": limit,
                },
                "PATCH" if id else "POST",
            )
            st.rerun()
    if id:
        status = st.selectbox(
            "Lifecycle status",
            ["ACTIVE", "PAUSED", "DISABLED", "ARCHIVED"],
            index=["ACTIVE", "PAUSED", "DISABLED", "ARCHIVED"].index(a["status"]),
        )
        confirm = st.checkbox("Confirm archive") if status == "ARCHIVED" else True
        if st.button("Apply status", disabled=not confirm):
            send("agents/" + id + "/status", {"status": status})
            st.rerun()
        st.subheader("Granted scopes")
        table(api.request("agents/" + id + "/permissions"))
        st.subheader("Recent runs")
        table(api.request("runs", params={"agent": id, "limit": 10}))
        with st.expander("Sessions, handoffs and metrics"):
            table([v for v in api.request("sessions") if v["agent"] == id])
            table(
                api.request(
                    "activities", params={"agent": id, "kind": "HANDOFF_ACCEPTED"}
                )
            )
            st.json(api.request("metrics/overview", params={"agent": id}))
        if st.button("Open agent playground"):
            st.session_state["launch_agent"] = id
            st.session_state["go"] = "Agent playground"
            st.rerun()


def providers_page():
    st.caption(
        "Configure keys privately in .env and restart the backend. Catalog checks use the provider API."
    )
    for v in api.request("providers"):
        n = v["name"]
        with st.container(border=True):
            st.subheader(n.capitalize())
            st.write(
                "Credentials configured" if v["configured"] else "Credentials missing"
            )
            st.caption(
                "Default model · "
                + (v["default_model"] or "Select a model in Agent management")
            )
            if st.button("Fetch catalog", key=n):
                st.session_state[n + "catalog"] = api.request(
                    "providers/" + n + "/models"
                )
            if st.button("Test connection", key=n + "test"):
                st.session_state[n + "testresult"] = send("providers/" + n + "/test")
            st.write(
                st.session_state.get(
                    n + "testresult", "Connection untested this session"
                )
            )
            if n + "catalog" in st.session_state:
                table(st.session_state[n + "catalog"])


def permissions_page():
    tools = api.request("tools")
    name = choose("Registered tool", tools, "name")
    t = next(t for t in tools if t["name"] == name)
    st.write(t["description"])
    with st.expander("Argument and result contracts"):
        st.json({k: t[k] for k in ("arguments", "result", "side_effect", "example")})
    enabled = st.checkbox("Tool enabled", bool(t["enabled"]), key="enabled" + name)
    if st.button("Save availability"):
        send("tools/" + name, {"enabled": enabled}, "PATCH")
        st.rerun()
    id = choose("Agent", api.request("agents"))
    grants = api.request("agents/" + id + "/permissions")
    table(grants)
    choices = t["resources"] + (["ALL"] if name != "calculator" else [])
    scope = st.multiselect(
        "Allowed resources",
        choices,
        key=name + id,
        help="ALL explicitly approves the synthetic domain. Calculator uses NONE.",
    )
    if scope:
        st.caption("Proposed grant · " + ", ".join(scope))
    with st.expander("Workflow ceilings for this tool"):
        table(
            [
                {"workflow": w["name"], "scope": w["ceiling"].get(name, [])}
                for w in api.request("workflows")
            ]
        )
    if st.button("Grant selected scope", disabled=not scope):
        send("agents/" + id + "/permissions", {"tool": name, "scope": scope})
        st.rerun()
    if st.checkbox("Confirm revoke") and st.button("Revoke tool access"):
        send(f"agents/{id}/permissions/{name}", method="DELETE")
        st.rerun()
    st.subheader("Permission history")
    table(
        [
            e
            for e in api.request("activities", params={"agent": id})
            if e["kind"].startswith("PERMISSION")
        ]
    )


def workflows_page():
    rows = api.request("workflows")
    ids = {r["id"]: r for r in rows}
    id = st.selectbox(
        "Workflow",
        [*ids, None],
        format_func=lambda x: ids[x]["name"] if x else "Create workflow",
    )
    w = ids.get(id, {})
    agents = api.request("agents")
    names = {a["id"]: a["name"] + " · " + a["status"] for a in agents}
    name = st.text_input("Workflow name", w.get("name", ""), key=str(id) + "name")
    entry = st.selectbox(
        "Coordinator",
        list(names),
        index=list(names).index(w["entry"]) if w else 0,
        format_func=names.get,
        key=str(id) + "entry",
    )
    links = [(a, b) for a in names for b in names if a != b]
    edges = st.multiselect(
        "Allowed delegation edges",
        links,
        default=[tuple(e) for e in w.get("edges", [])],
        format_func=lambda e: names[e[0]] + " → " + names[e[1]],
        key=str(id) + "edges",
    )
    ceiling = {}
    with st.expander("Workflow tool and resource ceiling", expanded=True):
        for t in api.request("tools"):
            n = t["name"]
            scope = st.multiselect(
                n,
                t["resources"] + (["ALL"] if n != "calculator" else []),
                default=w.get("ceiling", {}).get(n, []),
                key=str(id) + n,
            )
            if scope:
                ceiling[n] = scope
    if st.button("Save workflow"):
        send(
            "workflows/" + id if id else "workflows",
            {
                "name": name,
                "entry": entry,
                "edges": [list(e) for e in edges],
                "ceiling": ceiling,
            },
            "PATCH" if id else "POST",
        )
        st.rerun()
    if id:
        mode = mode_widget()
        task = st.text_input(
            "Workflow task",
            "Store briefing"
            if mode == "OFFLINE_TEST"
            else "Delegate the price lookup for PROD-001, then delegate the calculation for three units and report the total.",
        )
        if st.button("Launch workflow"):
            st.session_state["workflow_run"] = submit(
                start_session(id, True, "Workflow briefing"), task, mode
            )
        if r := st.session_state.get("workflow_run"):
            trace(r)


def playground():
    mode = mode_widget()
    wf = (
        st.radio("Execution", ["Single agent", "Workflow"], horizontal=True)
        == "Workflow"
    )
    options = api.request("workflows" if wf else "agents")
    desired = st.session_state.pop("launch_agent", None)
    if desired and not wf:
        st.session_state["agent-picker"] = desired
    owner = choose(
        "Workflow" if wf else "Agent",
        options,
        widget="wf-picker" if wf else "agent-picker",
    )
    rows = [
        r
        for r in api.request("sessions", params={"workflow" if wf else "agent": owner})
    ]
    title = st.text_input("New session title", "Conversation")
    if st.button("Create session"):
        start_session(owner, wf, title)
        st.rerun()
    if not rows:
        st.info("Create a session to submit a task.")
        return
    id = choose("Resume session", rows, display="title")
    if st.checkbox("Confirm clear session memory") and st.button("Clear context"):
        send("sessions/" + id + "/clear-context")
        st.rerun()
    for turn in api.request("sessions/" + id + "/messages"):
        for m in turn["body"]:
            if m["role"] in ("user", "assistant") and m.get("content"):
                with st.chat_message(m["role"]):
                    st.text(m["content"])
    st.caption(
        "Offline examples · multiply 6 7 (Analysis), Customer CUST-1001 (Restricted), Store briefing (workflow), remember ORCHID then recall."
    )
    provider = (
        st.selectbox(
            "Root provider override",
            [None, "groq", "openrouter"],
            format_func=lambda x: x or "Agent default",
        )
        if mode == "LIVE"
        else None
    )
    model = st.text_input("Root model override") if mode == "LIVE" else ""
    plain = st.checkbox("Plain chat (disable tools and delegation)")
    if task := st.chat_input("Give the agent a task"):
        st.session_state["run-" + id] = submit(
            id, task, mode, provider=provider, model=model or None, plain_chat=plain
        )
    if r := st.session_state.get("run-" + id):

        @st.fragment(
            run_every=3
            if api.request("runs/" + r)["status"] in ("QUEUED", "RUNNING")
            else None
        )
        def monitor():
            trace(r)

        monitor()


def explorer():
    kind = st.radio("Browse", ["runs", "activities"], horizontal=True)
    cols = st.columns(4)
    page = cols[0].number_input("Page", 1, 100000, 1)
    mode = cols[1].selectbox("Mode", [None, "OFFLINE_TEST", "LIVE"])
    status = cols[2].selectbox(
        "Run status",
        [
            None,
            "QUEUED",
            "RUNNING",
            "SUCCEEDED",
            "PARTIAL",
            "FAILED",
            "CANCELLED",
            "TIMED_OUT",
        ],
    )
    event = cols[3].text_input("Event type", disabled=kind == "runs")
    with st.expander("Search and filters"):
        search = st.text_input("Search task, reason or exact ID")
        agents = {r["id"]: r["name"] for r in api.request("agents")}
        agent = st.selectbox(
            "Filter agent",
            [None, *agents],
            format_func=lambda x: agents.get(x, "All agents"),
        )
        provider = st.selectbox("Filter provider", [None, "groq", "openrouter"])
        severity = st.selectbox(
            "Filter severity",
            [None, "INFO", "WARNING", "ERROR"],
            disabled=kind == "runs",
        )
        dates = st.date_input("Dates (UTC)", value=())
    rows = api.request(
        kind,
        params={
            "offset": (page - 1) * 25,
            "limit": 25,
            "mode": mode,
            "status": status,
            "kind": event,
            "search": search,
            "agent": agent,
            "provider": provider,
            "severity": severity,
            "since": str(dates[0]) if dates else None,
            "until": str(dates[-1]) + "T23:59:59.999999+00:00" if dates else None,
        },
    )
    table(rows)
    if rows:
        st.download_button(
            "Export page JSON", json.dumps(rows, indent=2), file_name=kind + ".json"
        )
        import csv
        import io

        out = io.StringIO()
        wr = csv.DictWriter(out, rows[0].keys())
        wr.writeheader()
        for row in rows:
            wr.writerow(
                {
                    k: (
                        "'" + v
                        if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                        else v
                    )
                    for k, v in row.items()
                }
            )
        st.download_button("Export page CSV", out.getvalue(), file_name=kind + ".csv")
    id = st.text_input(
        "Inspect run ID",
        next(
            (
                r["id"] if kind == "runs" else r.get("run")
                for r in rows
                if kind == "runs" or r.get("run")
            ),
            "",
        ),
    )
    if id:
        trace(id)


def alerts():
    cols = st.columns(3)
    status = cols[0].selectbox("Status", [None, "OPEN", "ACKNOWLEDGED", "RESOLVED"])
    category = cols[1].selectbox("Category", [None, "POLICY", "OPERATIONAL"])
    severity = cols[2].selectbox("Severity", [None, "WARNING", "ERROR"])
    page = st.number_input("Alert page", 1, 10000)
    rows = api.request(
        "alerts",
        params={
            "status": status,
            "severity": severity,
            "category": category,
            "offset": (page - 1) * 25,
            "limit": 25,
        },
    )
    table(rows)
    if rows:
        id = choose("Review alert", rows, display="reason")
        note = st.text_input("Review note")
        action = st.radio("Action", ["acknowledge", "resolve"], horizontal=True)
        if st.button("Save review"):
            send("alerts/" + id + "/" + action, {"note": note})
            st.rerun()
        r = next(r for r in rows if r["id"] == id)
        if r.get("run") and st.checkbox("View related run"):
            trace(r["run"])


def evaluation():
    cases = api.request("evaluations/cases")
    table(cases)
    mode = mode_widget()
    if mode == "LIVE":
        cases = [c for c in cases if c["kind"] in ("task", "observation")]
    selected = st.multiselect(
        "Cases", [c["id"] for c in cases], default=[c["id"] for c in cases], key=mode
    )
    prov = st.selectbox(
        "Live provider", ["groq", "openrouter"], disabled=mode != "LIVE"
    )
    model = st.text_input("Live model ID", disabled=mode != "LIVE")
    reps = st.number_input("Repetitions", 1, 3)
    calls = st.number_input("Total model turn limit", 1, 512, 100)
    p = {
        "cases": selected,
        "mode": mode,
        "provider": prov,
        "model": model,
        "repetitions": reps,
        "max_calls": calls,
        "max_seconds": st.number_input("Batch deadline (seconds)", 1, 1800, 600),
        "max_output_tokens": st.number_input(
            "Total output token ceiling", 32, 4194304, 102400
        ),
    }
    if selected and (mode != "LIVE" or (settings["live_evaluation"] and model)):
        bounds = api.request("evaluations/preflight", "POST", p)
        st.write(bounds)
        confirm = mode != "LIVE" or st.checkbox(
            "Approve live provider requests within these bounds"
        )
        if st.button("Start evaluation", disabled=not confirm):
            send("evaluations/batches", {**p, "confirm_live": confirm})
            st.rerun()
    batches = api.request("evaluations/batches")
    if batches:
        id = choose("Batch history", batches, display="created")
        d = api.request("evaluations/batches/" + id)
        st.subheader(d["status"])
        st.write(d["config"])
        st.progress(len(d["results"]) / d["config"]["trials"])
        if d["status"] == "RUNNING" and st.button("Cancel batch"):
            send("evaluations/batches/" + id + "/cancel")
        table(d["results"])
        st.json(d["metrics"])
        with st.expander("Metric definitions"):
            from pathlib import Path

            st.markdown(
                (Path(__file__).resolve().parents[1] / "docs/EVALUATION.md").read_text(
                    encoding="utf-8"
                )
            )
        if d["results"]:
            st.plotly_chart(
                px.histogram(d["results"], x="status", color="status"), width="stretch"
            )
        for fmt in ("json", "csv"):
            data = api.request(
                "evaluations/batches/" + id + "/export", params={"format": fmt}
            )
            st.download_button(
                "Download " + fmt.upper(),
                json.dumps(data) if fmt == "json" else data,
                file_name=f"evaluation.{fmt}",
            )
        if len(batches) > 1:
            other = choose(
                "Compare batch",
                [b for b in batches if b["id"] != id],
                display="created",
            )
            st.write(api.request("evaluations/batches/" + other)["config"])
            st.json(api.request("evaluations/batches/" + other)["metrics"])
        if rid := st.text_input("Inspect evaluation run ID"):
            trace(rid)


def about():
    st.json(settings)
    st.write(
        "Local single-administrator prototype. Use synthetic records. Start with an Analysis Agent session in the playground. Configure provider keys in the local .env file and choose a tool-capable model for live tasks."
    )
    from pathlib import Path

    for doc in (
        "START_HERE.md",
        "docs/RESEARCH_ALIGNMENT.md",
        "docs/EVALUATION.md",
        "docs/LIMITATIONS.md",
    ):
        with st.expander(doc):
            st.markdown(
                (Path(__file__).resolve().parents[1] / doc).read_text(encoding="utf-8")
            )


st.sidebar.title("AgentVault X")
st.sidebar.caption("Agent operations")
if "token" not in st.session_state:
    st.title("Administrator sign in")
    with st.form("login"):
        token = st.text_input(
            "Local administrator token",
            type="password",
            help="Use AGENTVAULT_ADMIN_TOKEN from your local .env file.",
        )
        if st.form_submit_button("Sign in"):
            try:
                API(token).request("settings/public")
            except APIError as exc:
                st.error(str(exc))
            else:
                st.session_state["token"] = token
                st.rerun()
    st.stop()
api = API(st.session_state["token"])
if "go" in st.session_state:
    st.session_state["nav"] = st.session_state.pop("go")
page = st.sidebar.radio("Workspace", PAGES, key="nav")
if st.sidebar.button("Sign out"):
    st.session_state.clear()
    st.rerun()
st.title(page)
try:
    settings = api.request("settings/public")
    st.sidebar.caption("Backend default · " + settings["mode"])
    if st.sidebar.button("Refresh data"):
        st.rerun()
    [
        overview,
        agents_page,
        providers_page,
        permissions_page,
        workflows_page,
        playground,
        explorer,
        alerts,
        evaluation,
        about,
    ][PAGES.index(page)]()
except APIError as exc:
    st.error(str(exc))
