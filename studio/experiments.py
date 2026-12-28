"""Experiments: one variable at a time, a fixed number of Shorts per arm, and a result only when the
difference is clear. A finished experiment becomes a SUGGESTION for Connor; nothing changes by itself.
Connor picked "always run one small test" (2026-12-28), so the next one in AUTO starts by itself when none is running
(config "auto_tests": false = only the ones Connor starts: `python -m studio experiment start hook_style`).

  CATALOG     the experiments the studio knows how to run (each changes one thing in the script prompt)
  start(name) / stop()           one experiment at a time
  instruction(topic)             the running experiment's arm for this topic (assigned once, arms take turns),
                                 as a line for the writer's prompt; "" when nothing is running
  evaluate()                     compares the arms on the channel's own performance index (analytics.index_all:
                                 50 = this channel's typical Short), once every arm has enough measured Shorts

Uses the experiments table (variable, arms, status, result). Assignments are stored in the result JSON."""
import contextlib
import json
import math
import statistics
import time

from studio import db

CATALOG = {
    "hook_style": {
        "variable": "the hook's shape",
        "arms": {"question": "Make line 1, and every one of the 5 hooks, one question the Short then answers. The question "
                             "word comes first (how, what, could, would...); no statement before it.",
                 "number": "Make line 1, and every one of the 5 hooks, OPEN on a surprising number from the facts: the "
                           "number is in the first three words, as a short statement, and a very short question "
                           "follows it (\"A million pounds, floating over your house. How?\"). Never the number "
                           "that is the Short's answer."},
        "per_arm": 6,
    },
    "length": {
        "variable": "script length (inside Connor's 52-57 words)",
        "arms": {"short": "Aim for the short end of the length range (about 52-54 words).",
                 "long": "Aim for the long end of the length range (about 55-57 words)."},
        "per_arm": 6,
    },
    # Added 2026-12-04 (Connor picked "more free tests"). A big study of Shorts views found the very short ones
    # (around 13 s) and the long ones did best, so this tests a ~20 s Short against the normal 35-45 s one.
    # 15 s is the shortest the quality checks allow. The limit (33-43) is a little wider than what the writer is
    # asked for (35-42): 49 words with long numbers came out at 27 s (Short 51, 2026-12-03).
    # Only Shorts in the "very_short" arm get the other limits.
    "very_short": {
        "variable": "a very short Short (about 20 s) vs the normal one (35-45 s until 2026-12-04, 23-31 s since)",
        "arms": {"very_short": {"say": "This is a VERY SHORT Short: 35-42 words in all (about 20 seconds). Keep "
                                       "the hook, one quick re-hook, the one key calculation, the payoff and a "
                                       "short CTA; cut every other line. Line 1 must say in plain words which real "
                                       "thing this is about and ask the question, so it makes sense on its own: no "
                                       "riddle, and no comparison unit nobody has explained yet. Say a big number at "
                                       "most twice, rounded (\"about 32,000\"), because long numbers are slow to "
                                       "say. Never ask a question the Short doesn't answer.",
                                "words": (33, 43), "seconds": (15.0, 25.0)},
                 "standard": ""},
        "per_arm": 6,
    },
    "music": {
        "variable": "background music vs none",
        "arms": {"music": "", "no_music": {"set": {"music": False}}},
        "per_arm": 6,
        "needs": ("music", "acestep"),
    },
    "first_frame": {
        "variable": "a bright first frame vs a dark one",
        "arms": {"bright": {"set": {"first_frame": "brightly lit, high-key light, sunny, light colours"}},
                 "dark": {"set": {"first_frame": "at night, dark dramatic low-key light, deep shadows"}}},
        "per_arm": 6,
        "needs": ("images", "sdxl"),
    },
}
CLEAR_GAP = 8.0          # index points between the arms' means
CLEAR_T = 2.0            # and Welch's t at least this big


class ExperimentError(Exception):
    pass


def running():
    r = db.one("SELECT * FROM experiments WHERE status='running' ORDER BY id DESC LIMIT 1")
    if not r:
        return None
    r = dict(r)
    r["arms"], r["result"] = json.loads(r["arms"] or "[]"), json.loads(r["result"] or "{}")
    return r


def _arm_spec(spec, arm):
    """An arm as {"say": prompt line, "set": render settings, "words"/"seconds": length limits}."""
    a = spec["arms"].get(arm)
    if isinstance(a, dict):
        return a
    return {"say": a or ""}


def _needs_ok(spec):
    need = spec.get("needs")
    if not need:
        return True
    try:
        from studio import engines
        return engines.settings().get(need[0]) == need[1]
    except Exception:
        return False


def start(name, now=None):
    if name not in CATALOG:
        raise ExperimentError(f"no experiment called {name!r}; known: {', '.join(CATALOG)}")
    if running():
        raise ExperimentError("an experiment is already running; stop it first (one variable at a time)")
    spec = CATALOG[name]
    if not _needs_ok(spec):
        raise ExperimentError(f"the {name} test needs {spec['needs'][0]} = {spec['needs'][1]} switched on first")
    eid = db.insert("INSERT INTO experiments(name, variable, arms, status, result, started) VALUES(?,?,?,?,?,?)",
                    name, spec["variable"], json.dumps(list(spec["arms"])), "running",
                    json.dumps({"assign": {}, "per_arm": spec["per_arm"]}), now or time.time())
    db.insert("INSERT INTO decisions(t, area, decision, evidence) VALUES(?,?,?,?)", now or time.time(), "experiment",
              f"started {name}: {spec['variable']}", json.dumps({"arms": list(spec["arms"])}))
    return eid


def stop(reason="stopped by Connor", now=None):
    r = running()
    if not r:
        return None
    res = dict(r["result"], stopped=reason)
    db.run("UPDATE experiments SET status='stopped', result=?, ended=? WHERE id=?", json.dumps(res), now or time.time(), r["id"])
    return r["id"]


def _assign(r, spec, topic_id):
    """This topic's arm in the running experiment r, given out once (the arms take turns)."""
    assign = r["result"].setdefault("assign", {})
    key = str(topic_id)
    arm = assign.get(key)
    if arm not in spec["arms"]:
        counts = {a: list(assign.values()).count(a) for a in spec["arms"]}
        arm = min(spec["arms"], key=lambda a: (counts[a], list(spec["arms"]).index(a)))
        assign[key] = arm
        db.run("UPDATE experiments SET result=? WHERE id=?", json.dumps(r["result"]), r["id"])
    return arm


def _testing():
    """Inside `studio test`: a held Short is never measured, so it takes no place in a running test (2026-12-21: most
    of the arms of the very short test had gone to held Shorts)."""
    try:
        from studio import qa
        return qa.testing()
    except Exception:
        return False


def instruction(topic):
    """The writer's extra line for this topic under the running experiment ("" if none). Arms take turns."""
    r = running()
    if not r or not topic or topic.get("id") is None:
        return ""
    spec = CATALOG.get(r["name"])
    if not spec or _testing():
        return ""
    arm = _assign(r, spec, topic["id"])
    say = _arm_spec(spec, arm).get("say") or ""
    return f"EXPERIMENT ({spec['variable']}, arm \"{arm}\"): {say}" if say else ""


def _begun_after(row, topic_id):
    """True when this idea's newest Short was started after the experiment ended. Short 125 (2026-12-22) got an idea
    that had been given a place in the very short test before Connor stopped it, so it came out at 35 words and failed."""
    if row["status"] == "running" or not row["ended"]:
        return False
    v = db.one("SELECT MAX(created) t FROM videos WHERE topic_id=?", topic_id)
    return bool(v and v["t"] and v["t"] > row["ended"])


def arm_for(topic_id, assign=False):
    """(experiment name, arm, arm spec) this topic belongs to, or None. A topic already in an experiment keeps its
    arm after that experiment ends, so a Short started in the test is finished the same way (a ~20 s Short isn't
    held to 35-45 s halfway through); a Short started after the end is a normal one. assign=True (the render) gives a topic an arm in a running test that changes
    the render (music, first frame); a test of the writing gives arms out only when the script is written."""
    if topic_id is None or _testing():
        return None
    key = str(topic_id)
    try:
        rows = db.q("SELECT * FROM experiments ORDER BY id DESC LIMIT 20")
    except Exception:
        return None
    for row in rows:
        spec = CATALOG.get(row["name"])
        res = json.loads(row["result"] or "{}")
        arm = (res.get("assign") or {}).get(key)
        if spec and arm in spec["arms"] and not _begun_after(row, topic_id):
            return row["name"], arm, _arm_spec(spec, arm)
    r = running() if assign else None
    spec = CATALOG.get(r["name"]) if r else None
    if not spec or not any(_arm_spec(spec, a).get("set") for a in spec["arms"]):
        return None
    arm = _assign(r, spec, topic_id)
    return r["name"], arm, _arm_spec(spec, arm)


def setting(topic_id, key, default=None):
    """A render setting the topic's experiment arm changes (e.g. "music": False), else default."""
    a = arm_for(topic_id, assign=True)
    return (a[2].get("set") or {}).get(key, default) if a else default


@contextlib.contextmanager
def applied(topic_id):
    """While one stage of a Short runs: its arm's word and length limits (studio/rules.py) are in force."""
    a = arm_for(topic_id) if topic_id is not None else None
    over = {k: a[2][k] for k in ("words", "seconds") if a[2].get(k)} if a else {}
    from studio import rules
    tok = rules._LENGTH.set(over or None)
    try:
        yield a
    finally:
        rules._LENGTH.reset(tok)


def _welch(a, b):
    if len(a) < 2 or len(b) < 2:
        return 0.0
    va, vb = statistics.variance(a), statistics.variance(b)
    se = math.sqrt(va / len(a) + vb / len(b))
    return abs(statistics.mean(a) - statistics.mean(b)) / se if se > 0 else (math.inf if statistics.mean(a) != statistics.mean(b) else 0.0)


def evaluate(now=None, index=None):
    """Checks the running experiment. Returns {"state": "waiting"|"clear"|"no difference", ...} or None."""
    from studio import analytics
    r = running()
    if not r:
        return None
    spec = CATALOG[r["name"]]
    idx = index if index is not None else analytics.index_all(now)
    by_topic = {str(v.get("topic_id")): v["index"] for v in idx.values() if v.get("index") is not None}
    vals = {a: [] for a in spec["arms"]}
    for tid, arm in (r["result"].get("assign") or {}).items():
        if tid in by_topic and arm in vals:
            vals[arm].append(by_topic[tid])
    need = r["result"].get("per_arm") or spec["per_arm"]
    have = {a: len(v) for a, v in vals.items()}
    if min(have.values()) < need:
        return {"state": "waiting", "measured": have, "need": need}
    a, b = list(spec["arms"])
    ma, mb = statistics.mean(vals[a]), statistics.mean(vals[b])
    t = _welch(vals[a], vals[b])
    clear = abs(ma - mb) >= CLEAR_GAP and t >= CLEAR_T
    winner = (a if ma > mb else b) if clear else None
    res = dict(r["result"], means={a: round(ma, 1), b: round(mb, 1)}, t=round(t, 2), measured=have, winner=winner)
    db.run("UPDATE experiments SET status='done', result=?, ended=? WHERE id=?", json.dumps(res), now or time.time(), r["id"])
    from studio import health
    if clear:
        msg = (f"The {r['name'].replace('_', ' ')} test is done: \"{winner}\" did better ({res['means'][winner]} vs "
               f"{res['means'][b if winner == a else a]} on the channel's index, {need}+ Shorts each). It's only a "
               "suggestion: I haven't changed how Shorts are written. Say the word if you want it kept.")
    else:
        msg = (f"The {r['name'].replace('_', ' ')} test is done: no clear difference ({a} {res['means'][a]}, "
               f"{b} {res['means'][b]}). Nothing changes.")
    health.notify(f"experiment-{r['id']}", msg, "info")
    return {"state": "clear" if clear else "no difference", **res}


def maybe_evaluate(now=None):
    from studio import config
    if not config.enabled() or not running():
        return None
    return evaluate(now)


# Connor, 2026-12-28: "always run one small test". Every hook posted so far was a question, so nothing could be learned
# about the others. Only tests that change the writing, one at a time; not the ones Connor stopped (very short, music),
# nor the dark first frame, which the opening check turns down.
AUTO = ("hook_style", "length")
AGAIN_AFTER = 60 * 86400


def next_auto(now=None):
    """The test to start next: one that never ran, else the one that finished longest ago; None when there is none."""
    now = now or time.time()
    last = {}
    for r in db.q("SELECT name, status, ended FROM experiments ORDER BY id"):
        last[r["name"]] = r
    for name in AUTO:
        if name not in last:
            return name
    done = [(float(last[n]["ended"] or 0), n) for n in AUTO if last[n]["status"] == "done"]     # a stopped one stays stopped
    return min(done)[1] if done and now - min(done)[0] >= AGAIN_AFTER else None


def maybe_start(now=None):
    """Background chore: starts the next test when none is running. Returns its name, or None."""
    from studio import config, jobs
    g = config.general()
    if not config.enabled() or not g["autopilot"] or g.get("auto_tests", True) is False or jobs.paused() or running():
        return None
    name = next_auto(now)
    if name:
        start(name, now)
    return name


def status_text():
    r = running()
    if not r:
        last = db.one("SELECT name, status, result FROM experiments ORDER BY id DESC LIMIT 1")
        if not last:
            return "No experiment has run yet. Known: " + ", ".join(CATALOG)
        res = json.loads(last["result"] or "{}")
        return f"No experiment running. The last one, {last['name']}, ended {last['status']}: " + json.dumps(
            {k: res.get(k) for k in ("means", "winner", "measured", "stopped") if k in res})
    assign = r["result"].get("assign") or {}
    return f"Running {r['name']} ({CATALOG[r['name']]['variable']}): " + ", ".join(
        f"{a} {list(assign.values()).count(a)} Shorts" for a in r["arms"])


LABELS = {"hook_style": "Hook: question vs number", "length": "Length: 52-54 vs 55-57 words",
          "very_short": "Very short (about 20 s) vs normal", "music": "Music vs no music",
          "first_frame": "Bright vs dark first frame"}
ARM_LABELS = {"very_short": "about 20 s", "standard": "normal", "music": "with music", "no_music": "no music",
              "question": "question", "number": "number", "short": "52-54 words", "long": "55-57 words",
              "bright": "bright", "dark": "dark"}
SHOW_DONE_FOR = 30 * 86400          # a finished test stays on the dashboard this long


def summary(now=None, index=None):
    """The test for the dashboard, from the database only (no Claude): the running one with each side's Shorts
    (given and measured so far), else the last one finished in the past 30 days with its result. None if neither."""
    now = now or time.time()
    r = running()
    row = r
    if not r:
        last = db.one("SELECT * FROM experiments ORDER BY id DESC LIMIT 1")
        if not last or (last["ended"] or 0) < now - SHOW_DONE_FOR:
            return None
        row = dict(last)
        row["arms"], row["result"] = json.loads(row["arms"] or "[]"), json.loads(row["result"] or "{}")
    res = row["result"] or {}
    assign = res.get("assign") or {}
    need = res.get("per_arm") or (CATALOG.get(row["name"]) or {}).get("per_arm") or 6
    measured = res.get("measured") or {}
    if r and not measured:
        try:
            from studio import analytics
            idx = index if index is not None else analytics.index_all(now)
            have = {str(v.get("topic_id")) for v in idx.values() if v.get("index") is not None}
            measured = {a: sum(1 for t, x in assign.items() if x == a and t in have) for a in row["arms"]}
        except Exception:
            measured = {}
    means = res.get("means") or {}
    sides = [{"arm": a, "label": ARM_LABELS.get(a, a.replace("_", " ")),
              "shorts": list(assign.values()).count(a), "measured": measured.get(a, 0), "mean": means.get(a)}
             for a in row["arms"]]
    state = "running" if r else row["status"]
    winner = res.get("winner")
    if state == "done":
        text = (f"{ARM_LABELS.get(winner, winner)} did better. Only a suggestion: nothing changed by itself."
                if winner else "No clear difference. Nothing changes.")
    elif state == "stopped":
        text = "Stopped before it finished."
    else:
        text = f"Waiting for {need} measured Shorts on each side (YouTube's numbers come in 1-3 days after upload)."
    return {"name": row["name"], "label": LABELS.get(row["name"], row["name"].replace("_", " ")), "state": state,
            "need": need, "sides": sides, "winner": winner, "text": text,
            "started": row.get("started"), "ended": row.get("ended")}

