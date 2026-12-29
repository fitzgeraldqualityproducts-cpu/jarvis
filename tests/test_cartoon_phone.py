"""The cartoon page on Connor's phone (builder/phone.py): only that page, only from his own devices."""
import gzip
import http.client
import json
import threading

import pytest

import display
from builder import db, phone

HOST = "saucepcnew.tail1234.ts.net"
ME = {"Host": HOST, "Tailscale-User-Login": "connor@example.com"}


@pytest.fixture
def ask(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    srv = display._QuietServer(("127.0.0.1", 0), display._Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def f(path, headers, body=None):
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
        c.request("POST" if body else "GET", path, body, headers)
        r = c.getresponse()
        out = r.status, r.read(), r.headers
        c.close()
        return out
    yield f
    srv.shutdown()
    srv.server_close()
    db.reset_connections()


def test_the_phone_gets_the_cartoon_page_and_nothing_else(ask):
    assert ask("/cartoons", ME)[0] == 200
    assert ask("/studio/v/figtree-latin-wght-normal.woff2", ME)[0] == 200
    for path in ("/", "/state", "/studio", "/studio/state", "/clipper/state", "/team", "/cartoonsx", "/cartoons/../state", "/studio/v/../../config.json"):
        assert ask(path, ME)[0] in (403, 404), path
    assert ask("/say", {**ME, "X-Jarvis-Token": display.TOKEN, "Origin": f"https://{HOST}"}, b'{"text": "hi"}')[0] == 403
    assert display.TYPED.empty()


def test_a_stranger_gets_nothing(ask):
    assert ask("/cartoons/state", {"Host": HOST})[0] == 403          # Tailscale's public Funnel has no sign-in on it
    assert ask("/cartoons/state", {"Host": HOST.upper() + ":443"})[0] == 403


def test_the_buttons_work_from_the_phone_but_not_from_another_site(ask):
    go = lambda origin: ask("/cartoons/action", {**ME, "X-Jarvis-Token": display.TOKEN, "Origin": origin}, b'{"action": "pause"}')   # noqa: E731
    for bad in ("https://evil.example", "https://other.ts.net", f"http://{HOST}"):
        assert go(bad)[0] == 403
    assert not db.get("paused")
    status, body, _ = go(f"https://{HOST}")
    assert status == 200 and json.loads(body)["ok"] and db.get("paused") is True


def test_the_state_is_packed_for_mobile_data(ask):
    _, body, h = ask("/cartoons/state", {**ME, "Accept-Encoding": "gzip"})
    assert h["Content-Encoding"] == "gzip" and json.loads(gzip.decompress(body))["token"] == display.TOKEN
    _, body, h = ask("/cartoons/state", {"Accept-Encoding": "gzip"})
    assert h["Content-Encoding"] is None and json.loads(body)


class Tail:
    """A stand-in for the tailscale program."""
    def __init__(self, monkeypatch, state="Running", line="ok\n", code=0):
        self.ran, self.opened = [], []
        out = json.dumps({"BackendState": state, "Self": {"DNSName": HOST + "."}})

        class P:
            stdout = [line]
            wait = staticmethod(lambda: code)
        monkeypatch.setattr(phone.shutil, "which", lambda n: "tailscale")
        monkeypatch.setattr(phone.subprocess, "run", lambda cmd, **k: type("R", (), {"stdout": out}))
        monkeypatch.setattr(phone.subprocess, "Popen", lambda cmd, **k: self.ran.append(cmd) or P())
        monkeypatch.setattr(phone.webbrowser, "open", self.opened.append)


def test_switching_it_on_shares_only_the_cartoon_page(monkeypatch):
    t = Tail(monkeypatch, line="To enable, visit:\n https://login.tailscale.com/f/serve?node=abc\n")
    assert phone.on() == f"https://{HOST}/cartoons"
    assert [c[-1] for c in t.ran] == ["http://127.0.0.1:8765/cartoons", "http://127.0.0.1:8765/studio/v"]
    assert all("serve" in c and "funnel" not in c and any(a.startswith("--set-path=/") and a != "--set-path=/" for a in c) for c in t.ran)
    assert t.opened[0] == "https://login.tailscale.com/f/serve?node=abc"


def test_it_says_plainly_what_is_missing(monkeypatch, capsys):
    t = Tail(monkeypatch, state="NeedsLogin")
    assert phone.main([]) == 1 and "sign in" in capsys.readouterr().out and not t.ran
    Tail(monkeypatch, line="denied\n", code=1)
    assert phone.main([]) == 1 and "denied" in capsys.readouterr().out
    t = Tail(monkeypatch)
    monkeypatch.setattr(phone.shutil, "which", lambda n: None)
    monkeypatch.setattr(phone, "PLACES", ())
    assert phone.main([]) == 1 and "isn't on this computer" in capsys.readouterr().out and t.opened == ["https://tailscale.com/download"]


def test_the_code_to_scan(tmp_path, monkeypatch):
    pytest.importorskip("segno")
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    page = phone.card(f"https://{HOST}/cartoons").read_text(encoding="utf-8")
    assert "<svg" in page and f"https://{HOST}/cartoons" in page
