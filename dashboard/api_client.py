import os

import httpx


class APIError(Exception):
    pass


class API:
    """Synchronous client for the authenticated loopback API."""

    def __init__(self, token):
        port = os.environ.get("APP_PORT", "8000")
        self.url = f"http://127.0.0.1:{int(port)}/api/v1/"
        self.token = token

    def request(self, path, method="GET", body=None, params=None):
        query = {k: v for k, v in (params or {}).items() if v is not None}
        try:
            with httpx.Client(trust_env=False, timeout=50) as c:
                r = c.request(
                    method,
                    self.url + path,
                    headers={"Authorization": "Bearer " + self.token},
                    json=body,
                    params=query,
                )
        except httpx.HTTPError:
            raise APIError(
                "Backend unavailable. Check the backend process and port, then refresh."
            ) from None
        if r.is_error:
            try:
                message = r.json()["message"]
            except (KeyError, ValueError):
                message = "Request failed"
            raise APIError(f"{r.status_code} · {message}")
        return r.json() if "json" in r.headers.get("content-type", "") else r.text
