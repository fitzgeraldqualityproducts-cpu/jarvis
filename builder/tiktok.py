"""The views of posted cartoons, read from TikTok itself (Connor's pick, 2026-12-30). Reading only: posting stays by hand.

Until now the views of a posted cartoon had to be typed in on the cartoon page, and none ever was, so the ideas never learned from a viewer (write._learned, learn.py). TikTok's Display
API gives an account its own videos with their counts (views, likes, comments, shares; no watch time) for free. It needs a developer app of Connor's own on developers.tiktok.com with
"Login Kit" and the scope video.list; in sandbox mode with his own account as target user that works without TikTok's review. "Connect TikTok" asks for that app's client key and secret
once, opens TikTok's own sign-in page in the browser and keeps the tokens in the cartoon database on this computer (never in the code, never sent anywhere but TikTok).

Once connected, the counts are read once a day (worker.tick): a TikTok video is one of ours when its caption is the one from the ready folder, it is marked as posted, and its
views go where typed-in views went. Nothing happens, and nothing is asked of TikTok, while it isn't connected. No Claude calls, nothing paid.

    python -m builder.tiktok connect | read | status | forget"""
import difflib
import hashlib
import json
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from builder import db

AUTH = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN = "https://open.tiktokapis.com/v2/oauth/token/"
LIST = "https://open.tiktokapis.com/v2/video/list/"
PORT = 8791
REDIRECT = f"http://localhost:{PORT}/callback/"            # has to be entered like this in the app's Login Kit settings (desktop)
SCOPE = "user.info.basic,video.list"
FIELDS = "id,title,video_description,create_time,share_url,view_count,like_count,comment_count,share_count"
EVERY = 20 * 3600               # seconds between two readings
SEND = None                     # tests put their own sender here: (url, data, headers) -> dict


class TikTokError(RuntimeError):
    pass


def _send(url, data=None, headers=None, form=False):
    if SEND is not None:
        return SEND(url, data, headers or {})
    body = urllib.parse.urlencode(data).encode() if form else json.dumps(data or {}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/x-www-form-urlencoded" if form else "application/json", **(headers or {})}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except ValueError:
            raise TikTokError(f"TikTok answered {e.code}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise TikTokError(f"TikTok can't be reached: {e}") from None


def saved():
    return db.get("tiktok", {}) or {}


def connected():
    return bool(saved().get("refresh_token"))


def challenge(verifier):
    """TikTok's desktop sign-in wants the SHA256 of the verifier as hex, not base64 like most others."""
    return hashlib.sha256(verifier.encode()).hexdigest()


def link(client_key, verifier, state):
    return AUTH + "?" + urllib.parse.urlencode({"client_key": client_key, "scope": SCOPE, "response_type": "code", "redirect_uri": REDIRECT, "state": state,
                                                "code_challenge": challenge(verifier), "code_challenge_method": "S256"})


def _keep(got, base):
    if not isinstance(got, dict) or not got.get("access_token"):
        raise TikTokError("TikTok didn't sign in: " + str((got or {}).get("error_description") or (got or {}).get("error") or got)[:200])
    now = dict(base, access_token=got["access_token"], until=time.time() + int(got.get("expires_in") or 3600) - 120, refresh_token=got.get("refresh_token") or base.get("refresh_token"), open_id=got.get("open_id") or base.get("open_id"))
    db.put("tiktok", now)
    return now


def finish(client_key, client_secret, code, verifier):
    """The code from the sign-in page becomes tokens."""
    got = _send(TOKEN, {"client_key": client_key, "client_secret": client_secret, "code": code, "grant_type": "authorization_code", "redirect_uri": REDIRECT, "code_verifier": verifier}, form=True)
    return _keep(got, {"client_key": client_key, "client_secret": client_secret})


def _token():
    s = saved()
    if not s.get("refresh_token"):
        raise TikTokError("TikTok isn't connected yet")
    if s.get("access_token") and time.time() < (s.get("until") or 0):
        return s["access_token"]
    got = _send(TOKEN, {"client_key": s["client_key"], "client_secret": s["client_secret"], "grant_type": "refresh_token", "refresh_token": s["refresh_token"]}, form=True)
    return _keep(got, s)["access_token"]


def videos(most=200):
    """The account's own videos, newest first: [{"id", "title", "video_description", "view_count", ...}]."""
    out, cursor, token = [], None, _token()
    while len(out) < most:
        got = _send(LIST + "?fields=" + FIELDS, {"max_count": 20, **({"cursor": cursor} if cursor else {})}, {"Authorization": "Bearer " + token})
        err = (got or {}).get("error") or {}
        if err.get("code") not in (None, "ok"):
            raise TikTokError(f"TikTok didn't list the videos: {err.get('code')}: {err.get('message')}"[:200])
        data = (got or {}).get("data") or {}
        out += [v for v in data.get("videos") or [] if isinstance(v, dict)]
        if not data.get("has_more") or not data.get("cursor") or not data.get("videos"):
            break
        cursor = data["cursor"]
    return out[:most]


def _bare(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()


def match(ours, theirs):
    """{our video id: their video}: a TikTok video is ours when its caption holds ours (or its title), as it was pasted from the ready folder; else when the two are nearly the same.
    ours = [{"id", "title", "caption"}]. Each of theirs is given away once, to the cartoon it fits best."""
    pairs = []
    for o in ours:
        cap, title = _bare(re.sub(r"#\w+", "", o.get("caption") or "")), _bare(o.get("title"))
        for k, t in enumerate(theirs):
            said = _bare(re.sub(r"#\w+", "", f"{t.get('video_description') or ''} {t.get('title') or ''}"))
            if not said:
                continue
            how = 1.0 if cap and len(cap) >= 12 and cap in said or title and len(title) >= 12 and title in said else max(difflib.SequenceMatcher(None, q, said[:len(q) + 20]).ratio() for q in (cap or "-", title or "-"))
            if how >= .72:
                pairs.append((how, o["id"], k))
    out, used = {}, set()
    for how, oid, k in sorted(pairs, key=lambda p: -p[0]):
        if oid not in out and k not in used:
            out[oid] = theirs[k]
            used.add(k)
    return out


def read():
    """Reads the counts and writes them to our videos. Returns [(title, views)] of what was found."""
    from builder import worker
    rows = []
    for v in db.q("SELECT id FROM videos WHERE state IN ('ready', 'held', 'posted') AND script IS NOT NULL ORDER BY id"):
        v = db.video(v["id"])
        try:
            cap = worker.caption(v["script"])
        except (KeyError, TypeError):
            cap = ""
        rows.append({"id": v["id"], "title": (v["script"] or {}).get("title") or v["title"], "caption": cap})
    found, out = match(rows, videos()), []
    for r in rows:
        t = found.get(r["id"])
        if not t:
            continue
        views = max(0, int(t.get("view_count") or 0))
        db.update("videos", r["id"], state="posted", views=views)
        db.merge_meta(r["id"], tiktok={"id": t.get("id"), "likes": t.get("like_count"), "comments": t.get("comment_count"), "shares": t.get("share_count"), "url": t.get("share_url"), "read": time.time()})
        out.append((r["title"], views))
    db.put("tiktok_read", time.time())
    return out


def daily():
    """Asked by the worker between jobs: reads once a day when connected. Never raises."""
    if not connected() or time.time() - float(db.get("tiktok_read", 0) or 0) < EVERY:
        return False
    db.put("tiktok_read", time.time())                              # a failing day isn't tried again every few seconds
    try:
        got = read()
        if got:
            db.log("Views from TikTok: " + "; ".join(f"\"{t}\" {n:,}" for t, n in got[:6]) + (f" and {len(got) - 6} more" if len(got) > 6 else "") + ".")
    except Exception as e:
        db.log(f"The TikTok views couldn't be read today: {type(e).__name__}: {e}"[:300])
    return True


def connect(client_key, client_secret, wait=300, show=print):
    """Signs in through the browser: a small page on this computer catches TikTok's answer."""
    import http.server
    import webbrowser
    verifier, state, got = secrets.token_urlsafe(64)[:96], secrets.token_urlsafe(16), {}

    class Catch(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state:
                got.update(code=q.get("code", [""])[0], error=q.get("error_description", q.get("error", [""]))[0])
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h2>Done. You can close this tab and go back to Jarvis.</h2>")

        def log_message(self, *a):
            pass
    server = http.server.HTTPServer(("127.0.0.1", PORT), Catch)
    server.timeout = 2
    url = link(client_key, verifier, state)
    show("Opening TikTok's sign-in page. If it doesn't open, paste this into your browser:\n" + url)
    webbrowser.open(url)
    end = time.time() + wait
    try:
        while not got and time.time() < end:
            server.handle_request()
    finally:
        server.server_close()
    if not got.get("code"):
        raise TikTokError("nobody signed in" if not got else "TikTok said no: " + (got.get("error") or "no reason given"))
    finish(client_key, client_secret, got["code"], verifier)
    return True


def main(argv):
    what = argv[0] if argv else "status"
    try:
        if what == "connect":
            print("This reads the views of your posted cartoons. It can't post, delete or change anything.\n"
                  "You need a free developer app on developers.tiktok.com: add \"Login Kit\" with the redirect address " + REDIRECT + "\nand the scope video.list, switch the app to Sandbox, and add your TikTok account as a target user.\n")
            key, secret = input("Client key: ").strip(), input("Client secret: ").strip()
            if not key or not secret:
                print("Nothing entered, nothing changed.")
                return 1
            connect(key, secret)
            print("Connected. Reading the views now...")
            what = "read"
        if what == "read":
            got = read()
            print("\n".join(f"{n:>9,}  {t}" for t, n in got) if got else "None of your TikTok videos has the caption of a finished cartoon yet.")
        elif what == "forget":
            db.put("tiktok", {})
            print("TikTok is disconnected on this computer.")
        elif what == "status":
            print("TikTok is connected." if connected() else "TikTok isn't connected. Double-click \"Connect TikTok\".")
        else:
            print(__doc__)
            return 1
    except TikTokError as e:
        print(f"That didn't work: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
