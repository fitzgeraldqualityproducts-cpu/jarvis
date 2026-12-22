"""The project's YouTube channel. YouTube has no way for an app to create a channel, so Connor makes it by hand with the
steps here; then he signs in, Jarvis reads from YouTube which channel that really is, and Connor confirms it. Only then
can anything be uploaded (guard.py)."""
import re

from builder import db, guard

PROFILE_LIMIT = "YouTube doesn't let apps set a profile picture or channel name, so those are part of the steps."


def token_name(project_id):
    return f"builder_{int(project_id)}"


def steps(project_id):
    c = (db.project(project_id) or {}).get("concept") or {}
    return [
        "On this computer, open YouTube signed in to the Google account that should own the new channel. The same Google "
        "account can own several channels.",
        "Open youtube.com/channel_switcher and press Create a channel. Don't rename or reuse an existing channel.",
        f"Name it {c.get('name', 'the name you picked')} and use the handle @{c.get('handle', '')}. If YouTube says it's "
        "taken, add a word.",
        "In YouTube Studio, open Customization. Upload profile.png and banner.png, and paste description.txt (buttons "
        "below).",
        "Press Sign in below. On Google's page pick the NEW channel, not HussUniversity or your main one, and press Allow.",
        "Check the channel name shown here and press Yes, that's the new channel.",
    ]


def sign_in(project_id, open_browser=True, timeout=300):
    """Google's sign-in, then YouTube says which channel it is. A wrong channel's sign-in is thrown away."""
    from clipper import youtube
    if not youtube.client():
        raise RuntimeError("Jarvis's Google sign-in file isn't on this computer. Run Connect YouTube Business once first.")
    tok = youtube.exchange(youtube.browser_code(youtube.SCOPES, open_browser, timeout,
                                                done_text="Signed in. Go back to Jarvis and confirm the channel."))
    name, trial = token_name(project_id), token_name(project_id) + "_new"
    youtube._write_secret(youtube._token_path(trial), tok)
    try:
        me = whoami(project_id, trial)
        guard.lock(project_id, me["id"], me["title"], me["handle"])
        youtube._token_path(trial).replace(youtube._token_path(name))
    finally:
        youtube._token_path(trial).unlink(missing_ok=True)
    return me


def whoami(project_id, name=None):
    """The channel the sign-in belongs to right now, read from YouTube."""
    from clipper import youtube
    r = youtube.call(name or token_name(project_id), "GET", f"{youtube.API}/channels",
                     {"part": "snippet,contentDetails", "mine": "true"})
    items = r.get("items") or []
    if not items:
        raise guard.WrongChannel("That Google account has no YouTube channel yet. Create the channel first.")
    it = items[0]
    return {"id": it["id"], "title": it["snippet"]["title"], "handle": it["snippet"].get("customUrl", ""),
            "uploads": it.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")}


def confirm(project_id):
    """Connor said yes to the channel shown. YouTube is asked once more, so a stale page can't confirm the wrong one."""
    mine = guard.locked(project_id)
    if not mine:
        raise guard.WrongChannel("Sign in first.")
    me = whoami(project_id)
    guard.check_new(project_id, me["id"], me["title"])
    db.run("UPDATE channels SET confirmed=1, title=?, handle=? WHERE project_id=?", me["title"], me["handle"], project_id)
    db.log(f"\"{me['title']}\" is confirmed as this project's channel. It's the only one it can ever post to.", project_id)
    return me


def undo(project_id):
    """Connor said it's the wrong channel, before confirming it: forget the sign-in."""
    from clipper import youtube
    mine = guard.locked(project_id)
    if mine and mine["confirmed"]:
        raise guard.WrongChannel("This channel is already confirmed. Start a new project for a different channel.")
    db.run("DELETE FROM channels WHERE project_id=?", project_id)
    youtube._token_path(token_name(project_id)).unlink(missing_ok=True)
    db.log("Forgot that sign-in. Nothing was changed on YouTube.", project_id)


def state(project_id):
    from clipper import youtube
    mine = guard.locked(project_id)
    return {"signed_in": youtube.connected(token_name(project_id)), "confirmed": bool(mine and mine["confirmed"]),
            "title": mine and mine["title"], "handle": mine and re.sub(r"^@?", "@", mine["handle"] or "") or "",
            "url": f"https://www.youtube.com/channel/{mine['youtube_id']}" if mine else "", "steps": steps(project_id),
            "limit": PROFILE_LIMIT}
