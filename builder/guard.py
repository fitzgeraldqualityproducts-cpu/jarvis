"""The channel lock. Every project posts to ONE YouTube channel, the one Connor signed in to and confirmed for it.

Refused, always: @sauce2010 (written into studio/guard.py), every other channel on the studio's never-publish list, the
studio's own HussUniversity channel, channels the clipper is connected to, and a channel another project uses. The
signed-in channel is read from YouTube again right before every upload and every change to a video.

This file and publish.py / channel.py are on the list Jarvis's own self-edits may never change (selfedit.py), and they
must match the GitHub copy before anything is uploaded."""
import time

from builder import db

GUARDED_FILES = ("builder/guard.py", "builder/channel.py", "builder/publish.py")
HUSS = "UCIfBUEhiNl78bB_MoeE225A"          # HussUniversity, written here too so a reset can't lose it
INTEGRITY = None                           # tests swap this: () -> [changed files]


class WrongChannel(Exception):
    """Permanent: nothing is retried until Connor fixes the sign-in."""


def forbidden():
    from studio import guard as studio_guard
    ids = {HUSS} | set(studio_guard.PERMANENT_PROTECTED) | set(studio_guard.protected_channels())
    lock = studio_guard.locked_channel()
    if lock:
        ids.add(lock["youtube_channel_id"])
    return ids


def check_new(project_id, youtube_id, title=""):
    """Raises WrongChannel unless this channel may become the project's channel."""
    if not youtube_id:
        raise WrongChannel("YouTube didn't say which channel that sign-in belongs to.")
    if youtube_id in forbidden():
        raise WrongChannel(f"\"{title or youtube_id}\" is one of your existing channels. Sign in again and pick the "
                           "NEW channel.")
    other = db.one("SELECT project_id FROM channels WHERE youtube_id=? AND project_id!=?", youtube_id, project_id)
    if other:
        raise WrongChannel(f"\"{title or youtube_id}\" already belongs to another channel project.")
    mine = locked(project_id)
    if mine and mine["youtube_id"] != youtube_id:
        raise WrongChannel(f"This project is locked to \"{mine['title']}\", and that sign-in is for "
                           f"\"{title or youtube_id}\".")


def locked(project_id):
    return db.one("SELECT * FROM channels WHERE project_id=? AND youtube_id IS NOT NULL", project_id)


def lock(project_id, youtube_id, title, handle=""):
    check_new(project_id, youtube_id, title)
    db.run("INSERT INTO channels(project_id, youtube_id, title, handle, confirmed, locked_at) VALUES(?,?,?,?,0,?) "
           "ON CONFLICT(project_id) DO UPDATE SET title=excluded.title, handle=excluded.handle",
           project_id, youtube_id, title, handle, time.time())
    db.log(f"Signed in to \"{title}\" for this project. Waiting for you to confirm it's the new channel.", project_id)


def verify(project_id, signed_in_id):
    """Right before every change on YouTube. Returns the locked channel's id."""
    mine = locked(project_id)
    if not mine or not mine["confirmed"]:
        raise WrongChannel("no confirmed YouTube channel is connected to this project")
    if mine["youtube_id"] in forbidden():
        raise WrongChannel("the project's channel is on the never-publish list")
    if signed_in_id != mine["youtube_id"]:
        raise WrongChannel("the signed-in YouTube channel isn't this project's channel, so nothing was sent")
    bad = changed_files()
    if bad:
        raise WrongChannel("the channel-safety code differs from Jarvis's GitHub copy (" + ", ".join(bad) + ")")
    return mine["youtube_id"]


def changed_files():
    """Safety files that aren't a version from GitHub ([] when there's no GitHub copy to compare with)."""
    if INTEGRITY:
        return INTEGRITY()
    try:
        import updater
        from studio.guard import _blob
        ref = updater.REMOTE_REF
        if updater._git("rev-parse", "--verify", "-q", ref).returncode != 0:
            return []
        bad = []
        for f in GUARDED_FILES:
            mine = _blob((updater.HERE / f).read_bytes())
            hist = updater._git("log", "-n", "40", "--raw", "--no-abbrev", "--format=", ref, "--", f).stdout
            tip = updater._git("rev-parse", "-q", "--verify", f"{ref}:{f}").stdout.strip()
            known = {tip} | {ln.split()[3] for ln in hist.splitlines() if len(ln.split()) >= 4}
            if mine not in known:
                bad.append(f)
        return bad
    except Exception as e:
        return [f"couldn't be checked: {type(e).__name__}"]
