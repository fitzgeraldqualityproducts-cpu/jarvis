"""The weekly failure evidence: one small plain-words file about the past week's Shorts that failed, were
thrown away, rewritten or redrawn, and the Claude calls that went into them. Read only: it changes nothing.

Why a file: Connor's weekly failure review runs in the cloud on Sunday morning (a scheduled Claude Code task), and it
can't open studio.db on the PC. So the PC writes studio_data/reports/failures-<date>.md once a week (Saturday
evening or later, at most once every 6 days), and the Google Drive backup copies it to "Jarvis YouTube Backups/
Reports" like the weekly report. The cloud review reads that copy, ranks the causes and offers Connor 1-3 fixes.
Costs no Claude call.

build(now, days)     the text
maybe_write(now)     the background chore (in studio/jobs.py IDLE)
`python -m studio failreview [--days N] [--save]`"""
import collections
import datetime
import json
import time

from studio import db

DAYS = 7
SATURDAY = 5                # datetime.weekday()
FROM_HOUR = 18              # Saturday 6 PM local, so Drive has it well before the Sunday 9 AM review
TOP = 8


def _short(text, n=140):
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _meta(v):
    try:
        return json.loads(v["meta"] or "{}")
    except Exception:
        return {}


def _count(rows, key):
    return collections.Counter(str(r[key] or "other") for r in rows)


def _top(counter, n=TOP):
    return ", ".join(f"{k.replace('_', ' ')} {c}" for k, c in counter.most_common(n)) or "none"


def build(now=None, days=DAYS):
    """The evidence text for the last `days` days. Never raises on one bad section; it says what's missing."""
    now = now or time.time()
    since = now - days * 86400
    day = lambda t: datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d")
    lines = [f"# Shorts failure evidence {day(since)} to {day(now)}", "",
             "Written by the PC for the weekly failure review. Read only; nothing was changed.", ""]

    def section(title, fn):
        lines.extend(["", f"## {title}", ""])
        try:
            lines.extend(fn())
        except Exception as e:
            lines.append(f"(couldn't read this part: {_short(e, 160)})")

    def shorts():
        vids = db.q("SELECT * FROM videos WHERE created>=? ORDER BY id", since)
        if not vids:
            return ["No Shorts were started this week."]
        out = ["| Short | Test? | End state | Why it stopped | Final review | Redo rounds | Script versions | Claude calls |",
               "|---|---|---|---|---|---|---|---|"]
        states = collections.Counter()
        for v in vids:
            m = _meta(v)
            test = str(v["error"] or "").startswith("TEST SHORT") or bool(m.get("test"))
            states["test" if test else v["state"]] += 1
            fr = m.get("final_review") or {}
            score = fr.get("score")
            hist = m.get("redo_history") or []
            rounds = " -> ".join(str(h.get("score")) for h in hist) if hist else "0"
            nver = (db.q("SELECT COUNT(*) AS n FROM scripts WHERE video_id=?", v["id"]) or [{"n": 0}])[0]["n"]
            calls = (db.get(f"claude_video:{v['id']}") or {}).get("calls", "?")
            why = "" if v["state"] in ("published", "ready", "scheduled", "uploading", "processing") and not test \
                else _short(v["error"], 110)
            out.append(f"| {v['id']} {_short(v['title'] or '(no title yet)', 50)} | {'yes' if test else ''} | {v['state']} "
                       f"| {why.replace('|', '/')} | {score if score is not None else '-'} | {rounds} | {nver} | {calls} |")
        return [f"Started: {len(vids)} ({_top(states)})", ""] + out

    def script_stage():
        from studio import stops
        return stops.text(since).split("\n")

    def qa():
        rows = db.q("SELECT check_name, detail FROM qa_checks WHERE t>=? AND passed=0", since)
        if not rows:
            return ["No failed QA checks."]
        out = [f"Failed QA checks by name: {_top(_count(rows, 'check_name'), 12)}", "", "Latest examples:"]
        seen = set()
        for r in reversed(rows):
            if r["check_name"] in seen or len(seen) >= TOP:
                continue
            seen.add(r["check_name"])
            out.append(f"- {r['check_name']}: {_short(r['detail'], 180)}")
        return out

    def final_reviews():
        out = []
        for v in db.q("SELECT id, meta FROM videos WHERE created>=? ORDER BY id", since):
            fr = _meta(v).get("final_review") or {}
            if not fr:
                continue
            probs = [p for p in fr.get("problems") or [] if isinstance(p, dict)]
            probs.sort(key=lambda p: p.get("severity") != "major")
            issues = "; ".join(f"{p.get('severity', '?')} {_short(p.get('issue'), 70)}" for p in probs[:4]) or "none"
            imp = fr.get("improve") or {}
            out.append(f"- Short {v['id']} scored {fr.get('score', '?')}: {issues}"
                       + (f". Fix pictures: {_short(imp.get('pictures'), 90)}" if imp.get("pictures") else "")
                       + (f". Fix script: {_short(imp.get('script'), 90)}" if imp.get("script") else ""))
        return out or ["No final reviews this week."]

    def lessons_week():
        rows = db.q("SELECT stage, category FROM lessons WHERE t>=?", since)
        if not rows:
            return ["No mistakes logged."]
        by = collections.Counter(f"{r['stage']}/{r['category']}" for r in rows)
        return [f"Mistakes logged (stage/category): {_top(by, 12)}"]

    def story():
        rows = db.q("SELECT kind, root_cause FROM narrative_failures WHERE t>=?", since)
        if not rows:
            return ["No story-check failures."]
        return [f"Story-check failures by kind: {_top(_count(rows, 'kind'))}",
                f"Root causes: {_top(_count(rows, 'root_cause'), 6)}"]

    def errors():
        rows = db.q("SELECT kind, stage, detail FROM errors WHERE t>=?", since)
        if not rows:
            return ["No pipeline errors."]
        by = collections.Counter(f"{r['stage']}/{r['kind']}" for r in rows)
        return [f"Errors (stage/kind): {_top(by, 10)}"]

    def usage():
        from studio import claude
        return claude.week_report(days).split("\n")

    def halts():
        from studio import autopilot
        return [f"Autopilot halted now: {autopilot.halted() or 'no'}"]

    section("Every Short started", shorts)
    section("Script stage", script_stage)
    section("Final review problems", final_reviews)
    section("QA checks that failed", qa)
    section("Story checks", story)
    section("Mistakes Jarvis logged", lessons_week)
    section("Pipeline errors", errors)
    section("Claude calls", usage)
    section("Autopilot", halts)
    return "\n".join(lines) + "\n"


def due(now=None):
    now = now or time.time()
    t = datetime.datetime.fromtimestamp(now)
    if t.weekday() < SATURDAY or (t.weekday() == SATURDAY and t.hour < FROM_HOUR):
        return False
    return now - float(db.get("failreview_last", 0) or 0) >= 6 * 86400


def save(now=None, days=DAYS):
    from studio import data_dir
    now = now or time.time()
    out = data_dir("reports") / f"failures-{datetime.date.fromtimestamp(now).isoformat()}.md"
    out.write_text(build(now, days), encoding="utf-8")
    return out


def maybe_write(now=None):
    """Background chore: once a week, from Saturday evening, write the evidence file (Drive backup copies it)."""
    from studio import config
    now = now or time.time()
    if not config.enabled() or not due(now):
        return None
    db.put("failreview_last", now)                  # even if writing fails, don't retry every tick
    return str(save(now))
