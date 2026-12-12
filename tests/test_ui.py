from streamlit.testing.v1 import AppTest

from agentvault.config import ROOT


def test_login_and_navigation(client, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "dashboard"))
    import api_client

    def request(self, path, method="GET", body=None, params=None):
        res = client.request(
            method,
            "/api/v1/" + path,
            json=body,
            params={k: v for k, v in (params or {}).items() if v is not None},
            headers={"Authorization": "Bearer " + self.token},
        )
        if not res.is_success:
            raise api_client.APIError(res.json()["message"])
        return res.json() if "json" in res.headers["content-type"] else res.text

    monkeypatch.setattr(api_client.API, "request", request)
    at = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=15).run()
    at.text_input[0].set_value("bad")
    at.button[0].click().run()
    assert at.error
    at.text_input[0].set_value("local-test-auth")
    at.button[0].click().run()
    assert any(t.value == "Overview" for t in at.title)
    nav = at.sidebar.radio[0]
    for page in nav.options:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception and not at.error, page
        assert any(t.value == page for t in at.title)
        if page == "Agent playground":
            next(b for b in at.button if b.label == "Create session").click().run()
            assert at.chat_input
            at.chat_input[0].set_value("multiply 6 7").run()
            assert not at.exception and not at.error
    assert len(client.get("/api/v1/runs").json()) == 1
    next(b for b in at.button if b.label == "Sign out").click().run()
    assert at.title[0].value == "Administrator sign in"


def test_disconnected(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "dashboard"))
    import api_client

    def offline(*args, **kwargs):
        raise api_client.APIError("Backend unavailable")

    monkeypatch.setattr(api_client.API, "request", offline)
    at = AppTest.from_file(str(ROOT / "dashboard/app.py")).run()
    at.text_input[0].set_value("unavailable")
    at.button[0].click().run()
    assert "unavailable" in at.error[0].value
