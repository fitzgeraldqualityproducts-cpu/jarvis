"""Claude for the channel builder: Claude Code on Connor's plan, through studio/claude.py. At most "claude_per_day" calls a day are the builder's.

With "own_calls" (Connor, 2026-12-28) that number is its own: a cartoon takes 35 to 45 calls, and inside the Shorts studio's 40 a day, 20 of them kept for HussUniversity, one cartoon
would have taken two days. Jarvis's one limit for all background calls (budget.py) still counts every call, and what HussUniversity may still need of it today stays free.
Without "own_calls" every call also counts against the studio's daily number, and "studio_reserve" calls stay free for HussUniversity until it has a finished Short waiting.
When there's no room the work waits; nothing is ever paid."""
import datetime
import time

from builder import db, options

INTRO = ("This job is for a different channel from the usual science one: a new YouTube Shorts channel with its own "
         "format and subject, described below. Follow this message, not science habits.\n\n")


def _key():
    return f"claude_{datetime.date.today().isoformat()}"


def used():
    return int(db.get(_key(), 0) or 0)


def _studio_wants():
    """True while HussUniversity still needs today's calls (it's on and has no finished Short waiting)."""
    try:
        from studio import autopilot, config
        if not config.enabled():
            return False
        s = autopilot.status()
        return bool(s["on"]) and s["ready"] < 1
    except Exception:
        return True


def room(calls=1):
    """(True, "") or (False, why) for this many more calls now."""
    from studio import claude, config
    from builder import move
    if move.moved():
        return False, move.why()
    o = options.all()
    if used() + calls > o["claude_per_day"]:
        return False, f"today's {o['claude_per_day']} Claude calls for this module are used" + (" or needed for the rest" if calls > 1 else "")
    cap = config.general()["claude_calls_per_day"]
    if o["own_calls"]:
        from studio.jobs import QuotaWait
        try:
            free = claude._budget_open().left()
        except QuotaWait as e:
            return False, str(e)
        keep = max(0, cap - claude.used_today()) if _studio_wants() else 0
        if free is not None and calls > free - keep:
            return False, "HussUniversity needs the rest of today's Claude calls" if calls <= free else "today's Claude calls for background work are used up"
        return True, ""
    keep = o["studio_reserve"] if _studio_wants() else 0
    if claude.used_today() + calls > cap - keep:
        return False, "HussUniversity needs the rest of today's Claude calls" if keep else "today's Claude calls are used up"
    return True, ""


def text(prompt, purpose, images=(), web=False, timeout=600, model=None):
    from studio import claude
    from studio.jobs import QuotaWait
    ok, why = room()
    if not ok:
        raise QuotaWait(why, time.time() + 1800)
    db.put(_key(), used() + 1)
    return claude.ask(INTRO + prompt, timeout=timeout, web=web, purpose="channel builder " + purpose, images=images, model=model, own=bool(options.all()["own_calls"]))


def data(prompt, purpose, images=(), web=False, timeout=600, model=None):
    """Claude's answer as JSON; one more try when it isn't valid."""
    from clipper import llm
    from studio.jobs import Transient
    ask = prompt + "\n\nAnswer with ONLY the JSON."
    for _ in range(2):
        try:
            return llm.parse_json(text(ask, purpose, images, web, timeout, model))
        except llm.LLMError:
            ask = prompt + "\n\nYour last answer wasn't valid JSON. Answer with ONLY the JSON, nothing else."
    raise Transient("Claude's answer wasn't valid JSON twice")
