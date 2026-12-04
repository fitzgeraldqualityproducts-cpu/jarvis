"""Engine roll call: makes sure the video tools the studio is set to use really work, before it makes a Short.

When a switched-on tool (Chatterbox voice, whisperX timing, Manim diagrams, Remotion, SDXL-Turbo pictures,
ACE-Step music) is broken, the studio quietly falls back to a plainer version of the Short and spends the same
Claude calls on it. This check runs a tiny probe in each tool's own environment (it loads the library, not the
models) when the studio starts and every few hours while it's idle. If a tool is broken twice in a row, Jarvis
tells Connor which one and holds autopilot; the next roll call that finds everything working lets it go again
(only a hold this check made: a hold Connor or the failure streak made stays).

Not counted as broken: a tool that's short of memory right now (that's the computer being busy, and each render
already waits for memory). The local brain (Ollama) is reported but never holds autopilot: Claude covers for it.
Config "studio.engine_rollcall": false turns it off. `python -m studio rollcall` runs it by hand."""
import json
import time

from studio import config, db

EVERY_HOURS = 6
HOLD = "engine check: "            # the reason prefix of a hold this module made
NAMES = {"chatterbox": "the Chatterbox voice", "whisperx": "whisperX word timing", "manim": "the Manim diagrams",
         "remotion": "the Remotion video builder", "sdxl": "the AI picture maker (SDXL-Turbo)",
         "acestep": "the ACE-Step background music"}
BUSY = ("free memory", "Windows memory", "kept the computer busy")
CHECK = None                       # tests swap this: tool -> (ok, detail)
_started = {"done": False}


def on():
    return config.general().get("engine_rollcall", True) is not False


def in_use():
    """The upgraded tools the studio is set to use right now."""
    from studio import engines
    s = engines.settings()
    return [tool for area, tool in engines.TOOL_FOR.items() if s.get(area) == engines.UPGRADED[area]]


def _probe(tool):
    if CHECK:
        return CHECK(tool)
    from studio import engines
    try:
        return engines.check(tool)
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:160]}"


def run(say=lambda m: None):
    """Probes every tool in use. Returns {"broken": {tool: detail}, "busy": [...], "ok": [...], "local_brain": str}."""
    out = {"broken": {}, "busy": [], "ok": [], "local_brain": ""}
    for tool in in_use():
        ok, detail = _probe(tool)
        detail = str(detail or "")
        if ok:
            out["ok"].append(tool)
        elif any(b in detail for b in BUSY):
            out["busy"].append(tool)
        else:
            out["broken"][tool] = detail[:200]
        say(f"  {NAMES.get(tool, tool)}: {'works' if ok else detail[:120]}")
    try:
        from studio import claude
        lb = claude._local()
        if lb and lb.enabled():
            ok, why = lb.ready()
            out["local_brain"] = "ready" if ok else why
    except Exception:
        pass
    return out


def act(res, now=None):
    """Holds or releases autopilot from a roll call's result. Returns what it did: "held", "released" or ""."""
    from studio import autopilot, health
    now = now or time.time()
    broken = res["broken"]
    prev = db.get("rollcall_broken") or {}
    db.put("rollcall_last", {"t": now, **res})
    if not broken:
        db.put("rollcall_broken", {})
        h = autopilot.halted()
        if h and str(h.get("reason", "")).startswith(HOLD):
            autopilot.resume()
            health.recovery("engines", "every video tool works again", "autopilot released")
            return "released"
        return ""
    db.put("rollcall_broken", broken)
    again = [t for t in broken if t in prev]          # broken on two roll calls in a row, not a one-off hiccup
    if not again:
        return ""
    names = " and ".join(NAMES.get(t, t) for t in again)
    first = broken[again[0]]
    if not autopilot.halted():
        autopilot.halt(f"{HOLD}{names} isn't working ({first[:120]}), so new Shorts would come out plainer")
    health.notify("engines", f"{names[0].upper() + names[1:]} isn't working on this computer ({first[:120]}). "
                             "I've held autopilot so it doesn't make plainer Shorts. I'll check again in a few hours "
                             "and carry on by myself once it works.", "warn")
    return "held"


def maybe_run(now=None):
    """Background chore: at start-up, then every EVERY_HOURS hours (a broken tool is checked again sooner)."""
    if not config.enabled() or not on():
        return None
    now = now or time.time()
    last = db.get("rollcall_last") or {}
    gap = EVERY_HOURS * 3600 if not (db.get("rollcall_broken") or {}) else 20 * 60
    if _started["done"] and now - float(last.get("t", 0) or 0) < gap:
        return None
    _started["done"] = True
    if not in_use():
        db.put("rollcall_last", {"t": now, "broken": {}, "busy": [], "ok": [], "local_brain": ""})
        return None
    res = run()
    did = act(res, now)
    print(f"[studio] engine roll call: ok {', '.join(res['ok']) or 'none'}"
          + (f"; broken {json.dumps(res['broken'])[:300]}" if res["broken"] else "")
          + (f"; busy {', '.join(res['busy'])}" if res["busy"] else "")
          + (f"; local brain {res['local_brain']}" if res["local_brain"] else "") + (f" -> {did}" if did else ""))
    return res
