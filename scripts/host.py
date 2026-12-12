"""Local process supervisor. Only the parent holding child handles can stop them."""

import json
import multiprocessing as mp
import os
import socket
import sys
import threading
import time
from uuid import uuid4

import httpx

from agentvault.config import ROOT, Settings

OWN = ROOT / "data" / "supervisor.json"


def backend(stop=None):
    import uvicorn

    s = Settings()
    server = uvicorn.Server(
        uvicorn.Config(
            "agentvault.main:app",
            host=s.app_host,
            port=s.app_port,
            access_log=False,
            log_level=s.log_level.lower(),
        )
    )
    if stop:

        def watcher():
            stop.wait()
            server.should_exit = True

        threading.Thread(target=watcher, daemon=True).start()
    server.run()


def dashboard(stop=None):
    from streamlit.runtime import Runtime
    from streamlit.web import cli

    s = Settings()
    if stop:

        def watcher():
            stop.wait()
            if Runtime.exists():
                Runtime.instance().stop()

        threading.Thread(target=watcher, daemon=True).start()
    os.environ["APP_PORT"] = str(s.app_port)
    sys.argv = [
        "streamlit",
        "run",
        str(ROOT / "dashboard/app.py"),
        "--server.address",
        s.app_host,
        "--server.port",
        str(s.dashboard_port),
        "--server.headless",
        "true",
    ]
    cli.main()


def signal_file(owner):
    return OWN.parent / ("stop-" + owner["nonce"])


def ready(url):
    try:
        with httpx.Client(trust_env=False, timeout=1) as c:
            return c.get(url).is_success
    except httpx.HTTPError:
        return False


def supervise():
    s = Settings()
    OWN.parent.mkdir(exist_ok=True)
    for port in (s.app_port, s.dashboard_port):
        with socket.socket() as sock:
            sock.bind((s.app_host, port))
    if s.app_port == s.dashboard_port:
        raise SystemExit("Choose different API and dashboard ports.")
    owner = {"pid": os.getpid(), "nonce": uuid4().hex}
    with OWN.open("x") as f:
        json.dump(owner, f)
    stop = mp.Event()
    children = []
    try:
        for target, url in [
            (backend, f"http://{s.app_host}:{s.app_port}/health/ready"),
            (dashboard, f"http://{s.app_host}:{s.dashboard_port}/_stcore/health"),
        ]:
            child = mp.Process(target=target, args=(stop,))
            child.start()
            children.append(child)
            deadline = time.monotonic() + 35
            while not ready(url):
                if not child.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Service failed readiness")
                time.sleep(0.2)
        while all(c.is_alive() for c in children) and not signal_file(owner).exists():
            time.sleep(0.25)
    finally:
        stop.set()
        for child in children:
            child.join(6)
            if child.is_alive():
                child.terminate()
                child.join(4)
        signal_file(owner).unlink(missing_ok=True)
        OWN.unlink(missing_ok=True)


def stop_owned():
    if not OWN.exists():
        print("No managed services.")
        return
    owner = json.loads(OWN.read_text())
    if len(owner["nonce"]) != 32 or any(
        c not in "0123456789abcdef" for c in owner["nonce"]
    ):
        raise SystemExit("Invalid ownership record.")
    signal_file(owner).touch()
    deadline = time.monotonic() + 20
    while OWN.exists() and time.monotonic() < deadline:
        time.sleep(0.2)
    if OWN.exists():
        raise SystemExit(
            "Supervisor did not acknowledge stop. Inspect local logs and ownership record."
        )
    print("Managed services stopped.")


if __name__ == "__main__":
    os.chdir(ROOT)
    {"backend": backend, "dashboard": dashboard, "all": supervise, "stop": stop_owned}[
        sys.argv[1]
    ]()
