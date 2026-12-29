"""The cartoon page on Connor's phone, at home or away: `python -m builder.phone` (and `... off`).

It uses Tailscale, a free private network between Connor's own devices, so nothing is put on the internet and no port is opened on the router or the firewall.
Only /cartoons (and its font) is passed on: Jarvis's own page, his type box and the YouTube dashboard are not. display._Handler checks the same again (_away_ok).
Jarvis never installs Tailscale or signs in: Connor does that once on the computer and once on the phone."""
import json
import re
import shutil
import subprocess
import sys
import urllib.request
import webbrowser
from pathlib import Path

LOCAL = "http://127.0.0.1:8765"
PATHS = ("/cartoons", "/studio/v")
PLACES = (r"C:\Program Files\Tailscale\tailscale.exe", "/Applications/Tailscale.app/Contents/MacOS/Tailscale")
CONSENT = re.compile(r"https://login\.tailscale\.com/\S+")


class PhoneError(Exception):
    pass


def tool():
    found = shutil.which("tailscale") or next((p for p in PLACES if Path(p).is_file()), None)
    if not found:
        webbrowser.open("https://tailscale.com/download")
        raise PhoneError("Tailscale isn't on this computer yet. I opened its download page: install it, sign in, then open this again.")
    return found


def name(ts):
    """This computer's private address, like saucepcnew.tail1234.ts.net."""
    r = subprocess.run([ts, "status", "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    try:
        s = json.loads(r.stdout)
    except ValueError:
        s = {}
    host = ((s.get("Self") or {}).get("DNSName") or "").rstrip(".")
    if s.get("BackendState") != "Running" or not host:
        raise PhoneError("Tailscale isn't connected. Open it from the icons by the clock, sign in, then open this again.")
    return host


def _run(cmd):
    """Runs it and shows what it says. The first time, Tailscale asks for a yes on a web page and waits for it."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    said = []
    for line in p.stdout:
        said.append(line)
        m = CONSENT.search(line)
        if m:
            print("Tailscale needs your OK once. I opened the page: press the button there, and this carries on by itself.")
            print(m[0])
            webbrowser.open(m[0])
    if p.wait():
        raise PhoneError("Tailscale said no: " + ("".join(said).strip()[-600:] or "no reason given"))


def on():
    ts = tool()
    host = name(ts)
    for path in PATHS:
        _run([ts, "serve", "--bg", "--yes", "--https=443", f"--set-path={path}", LOCAL + path])
    return f"https://{host}/cartoons"


def off():
    ts = tool()
    for path in PATHS:
        _run([ts, "serve", "--yes", "--https=443", f"--set-path={path}", "off"])


def card(url):
    """A page with a code to scan, or None when the QR part isn't installed yet."""
    try:
        import segno
    except ImportError:
        return None
    from builder import home
    f = home() / "phone.html"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text('<!doctype html><meta charset="utf-8"><title>Cartoons on your phone</title><body style="font:18px/1.5 system-ui;text-align:center;margin:48px 16px;background:#fff;color:#13201f">'
                 f"<h1>Scan this with your phone</h1>{segno.make(url, error='m').svg_inline(scale=8)}<p>{url}</p>"
                 "<p>The phone needs the Tailscale app, signed in to the same account and switched on.</p>", encoding="utf-8")
    return f


def main(args):
    try:
        if args == ["off"]:
            off()
            print("Off. The cartoon page can't be opened from your phone any more.")
            return 0
        if args:
            print("Use it without anything to switch it on, or with: off")
            return 2
        url = on()
    except (PhoneError, OSError, subprocess.TimeoutExpired) as e:
        print(e)
        return 1
    print("\nThe cartoon page is ready for your phone:\n\n    " + url + "\n")
    print("Your phone needs the Tailscale app, signed in to the same account and switched on.")
    print("It works while this computer is awake and Jarvis is running. You only have to do this once.")
    f = card(url)
    if f:
        webbrowser.open(f.as_uri())
    try:
        urllib.request.urlopen(LOCAL + "/cartoons", timeout=5).close()
    except OSError:
        print("\nJarvis isn't running right now, so start him before you try it.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
