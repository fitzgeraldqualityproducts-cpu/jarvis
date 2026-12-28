"""Where a cartoon's minutes go: how long each step took, added up over restarts and repair rounds.

Kept in the builder's own database under "minutes_<video id>", and told in one line of the log when the cartoon is finished, so a slow step is
seen instead of guessed. A timer never stops a cartoon: whatever goes wrong in here is swallowed."""
import time
from contextlib import contextmanager

from builder import db


def _key(video_id):
    return f"minutes_{int(video_id)}"


@contextmanager
def step(video_id, name):
    """Times the block and adds it to this video's step of that name."""
    began = time.monotonic()
    try:
        yield
    finally:
        try:
            took = db.get(_key(video_id), {}) or {}
            took[name] = round(took.get(name, 0) + time.monotonic() - began, 1)
            db.put(_key(video_id), took)
        except Exception:
            pass


def steps(video_id):
    """{step: seconds} so far."""
    try:
        return dict(db.get(_key(video_id), {}) or {})
    except Exception:
        return {}


def told(video_id, started=None, now=None):
    """"132 min: drawing 31, writing the story 20, ..., waiting 12", the longest first. started = when the video was begun: what no step accounts for was waiting
    (for today's Claude calls, the studio's Short, a restart)."""
    took = steps(video_id)
    if not took:
        return ""
    worked = sum(took.values())
    whole = max(worked, (now or time.time()) - started) if started else worked
    parts = [f"{name} {s / 60:.0f}" if s >= 90 else f"{name} {s:.0f} s" for name, s in sorted(took.items(), key=lambda r: -r[1])]
    if whole - worked >= 90:
        parts.append(f"waiting {(whole - worked) / 60:.0f}")
    return f"{whole / 60:.0f} min: " + ", ".join(parts)
