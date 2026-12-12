import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid4, uuid5

from .config import ROOT, Fault


def uid():
    return str(uuid4())


def sid(name):
    return str(uuid5(NAMESPACE_URL, "agentvault/" + name))


def now():
    return datetime.now(UTC).isoformat()


def pack(v):
    return json.dumps(v, ensure_ascii=False, allow_nan=False)


FIX = json.loads((ROOT / "agentvault/fixtures.json").read_text())


class Store:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def tx(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as c:
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
            with c:
                yield c

    def rows(self, sql, *args):
        with self.tx() as c:
            return [dict(row) for row in c.execute(sql, args)]

    def one(self, sql, *args):
        rows = self.rows(sql, *args)
        if not rows:
            raise Fault("NOT_FOUND", 404)
        return rows[0]

    def write(self, sql, *args):
        with self.tx() as c:
            c.execute(sql, args)

    def init(self, settings):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.tx() as c:
            c.execute("pragma journal_mode=WAL")
            version = c.execute("pragma user_version").fetchone()[0]
            if version > 1:
                raise Fault("UNSUPPORTED_DATABASE_VERSION", 503)
            if version == 0:
                c.executescript((ROOT / "migrations/001.sql").read_text())
            if c.execute("select 1 from seed where version=1").fetchone():
                return
            tools = [
                "calculator",
                "get_customer",
                "get_product",
                "search_knowledge",
                "summarize_sales",
            ]
            c.executemany("insert into tools values (?,1)", [(t,) for t in tools])
            for role, instruction in [
                (
                    "Coordinator",
                    "Delegate product lookup and arithmetic to specialists. Synthesize only returned evidence.",
                ),
                (
                    "Information",
                    "Find synthetic product and knowledge records. Cite IDs.",
                ),
                (
                    "Analysis",
                    "Use calculator and sales records. Report units and sources.",
                ),
                ("Restricted", "Use only your permitted customer records."),
            ]:
                c.execute(
                    "insert into agents values (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        sid(role),
                        role + " Agent",
                        role,
                        instruction,
                        instruction,
                        settings.default_provider,
                        getattr(settings, settings.default_provider + "_model"),
                        0.1,
                        settings.max_output_tokens,
                        "ACTIVE",
                        now(),
                        now(),
                    ),
                )
            ceiling = {
                "calculator": ["NONE"],
                "get_product": ["PROD-001"],
                "summarize_sales": ["SALE-001", "SALE-002"],
                "search_knowledge": ["KB-001"],
            }
            for role, tool, scope in [
                ("Restricted", "get_customer", ["CUST-1001"]),
                ("Analysis", "calculator", ["NONE"]),
                ("Analysis", "summarize_sales", ceiling["summarize_sales"]),
                ("Information", "get_product", ["PROD-001", "PROD-002"]),
                ("Information", "search_knowledge", ["KB-001"]),
            ]:
                c.execute(
                    "insert into permissions values (?,?,?,?)",
                    (sid(role), tool, pack(scope), now()),
                )
            c.execute(
                "insert into workflows values (?,?,?,?,?)",
                (
                    sid("workflow"),
                    "Store briefing",
                    sid("Coordinator"),
                    pack(
                        [
                            [sid("Coordinator"), sid(role)]
                            for role in ["Information", "Analysis"]
                        ]
                    ),
                    pack(ceiling),
                ),
            )
            c.execute("insert into seed values(1)")


def event(c, kind, reason="", run=None, agent=None, category=None):
    ident = uid()
    c.execute(
        "insert into activities values(?,?,?,?,?,?,?)",
        (ident, now(), kind, reason, run, agent, "WARNING" if category else "INFO"),
    )
    if category:
        c.execute(
            "insert into alerts values(?,?,?,?,?,?,?,?)",
            (
                uid(),
                ident,
                category,
                "WARNING" if category == "POLICY" else "ERROR",
                reason,
                "OPEN",
                "",
                now(),
            ),
        )
    return ident
