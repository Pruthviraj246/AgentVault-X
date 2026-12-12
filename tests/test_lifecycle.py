import asyncio

import httpx
import pytest

from agentvault.config import Fault
from agentvault.db import sid, uid
from agentvault.main import create_app


def test_cancel_queue_and_reconcile(settings):
    settings.max_concurrent = 1
    settings.max_queued = 1
    settings.groq_api_key = type(settings.groq_api_key)("fixture-key")
    settings.groq_model = "test"

    async def check():
        started = asyncio.Event()

        async def wait(req):
            started.set()
            await asyncio.Future()

        app = create_app(settings, httpx.MockTransport(wait))
        async with app.router.lifespan_context(app):
            rt = app.state.runtime

            def submit():
                s = uid()
                rt.db.write(
                    "insert into sessions values(?,?,?,?,?)",
                    s,
                    sid("Analysis"),
                    None,
                    "Queue test",
                    "now",
                )
                return rt.submit(s, "calculate", "LIVE", uid())

            first = submit()
            await asyncio.wait_for(started.wait(), 2)
            queued = submit()
            with pytest.raises(Fault, match="QUEUE_FULL"):
                submit()
            rt.cancel(queued)
            rt.cancel(first)
            await asyncio.gather(*rt.jobs.values(), return_exceptions=True)
            for id in [first, queued]:
                assert (
                    rt.db.one("select status from runs where id=?", id)["status"]
                    == "CANCELLED"
                )
            rt.db.write("update runs set status='RUNNING' where id=?", first)
            rt.reconcile()
            assert (
                rt.db.one("select reason from runs where id=?", first)["reason"]
                == "INTERRUPTED"
            )

    asyncio.run(check())


def test_deadline(settings):
    settings.max_run_seconds = 0.25
    settings.groq_api_key = type(settings.groq_api_key)("fixture-key")
    settings.groq_model = "test"

    async def check():
        async def wait(req):
            await asyncio.Future()

        app = create_app(settings, httpx.MockTransport(wait))
        async with app.router.lifespan_context(app):
            rt = app.state.runtime
            s = uid()
            rt.db.write(
                "insert into sessions values(?,?,?,?,?)",
                s,
                sid("Analysis"),
                None,
                "Timeout test",
                "now",
            )
            id = rt.submit(s, "calculate", "LIVE", uid())
            await asyncio.wait_for(rt.jobs[id], 2)
            assert (
                rt.db.one("select status from runs where id=?", id)["status"]
                == "TIMED_OUT"
            )

    asyncio.run(check())
