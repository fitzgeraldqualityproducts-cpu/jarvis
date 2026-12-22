"""Settings for the channel builder, changed on the page and kept in its database (never in config.json, so a voice
self-edit can't switch public posting on)."""
from builder import db

DEFAULTS = {
    "videos_per_day": 1,            # at most this many new videos started a day
    "claude_per_day": 15,           # its share of the studio's daily Claude calls (Connor, 2026-12-22)
    "studio_reserve": 20,           # calls left alone for HussUniversity until it has a finished Short waiting
    "private_first": 3,             # the first videos go up private and wait for Connor's yes
    "publish_hour": 18,             # local time
    "max_seconds": 180,             # YouTube's longest Short
    "max_pictures": 24,             # AI pictures per video (each costs PC time)
}
LIMITS = {"videos_per_day": (0, 3), "claude_per_day": (0, 40), "studio_reserve": (0, 40), "private_first": (3, 20),
          "publish_hour": (0, 23), "max_seconds": (15, 180), "max_pictures": (4, 60)}


def all():
    saved = db.get("options", {}) or {}
    return {k: _fit(k, saved.get(k, v)) for k, v in DEFAULTS.items()}


def _fit(k, v):
    lo, hi = LIMITS[k]
    try:
        return min(hi, max(lo, int(v)))
    except (TypeError, ValueError):
        return DEFAULTS[k]


def save(changes):
    now = all()
    now.update({k: _fit(k, v) for k, v in (changes or {}).items() if k in DEFAULTS})
    db.put("options", now)
    return now
