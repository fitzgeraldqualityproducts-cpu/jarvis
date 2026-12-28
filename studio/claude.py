"""Asking Claude for the studio: Claude Code on Connor's plan (no API key, nothing extra to pay).

Every call goes through guard.allow("claude.ask"), has no file or shell tools (a call that looks at pictures
gets the Read tool only, inside its own empty folder), and counts against
a daily cap (config "studio" "claude_calls_per_day") because Connor's plan is shared with Jarvis's
own answers. web=True lets Claude use WebSearch/WebFetch (read-only) for research and fact-checks.
When the plan is busy or the cap is reached, work waits; there is never a paid fallback."""
import datetime
import json
import sys
import time

from studio import ROOT, config, db, guard
from studio.jobs import Permanent, QuotaWait, Transient

NO_TOOLS = "Edit Write NotebookEdit Bash Task"


def _today():
    return datetime.date.today().isoformat()


def used_today():
    return int(db.get(f"claude_calls_{_today()}", 0) or 0)


SYSTEM = """You are the research and writing engine of a science YouTube Shorts studio. Today is {date}.
Do exactly the task in the user's message, carefully and completely. Be accurate: never invent facts,
numbers, names, quotes, sources or URLs. When the task asks for JSON, answer with only that JSON:
no prose before or after it and no code fences."""
LOOK = "\nYou have the Read tool only to look at the image files named in the task. Read each of them."
WEB = ("\nYou have WebSearch and WebFetch. Use them to find and open real pages; only cite URLs you "
       "actually opened, and check claims against what the pages really say.")


def _room():
    """An empty working folder, so Claude Code adds no project files or git status to every call."""
    from studio import data_dir
    return str(data_dir("claude_room"))


def lean_on():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import brain
    return brain.lean_on() and config.general().get("lean_claude", True) is not False


def command(exe, prompt, web, lean=True, read=False):
    """The claude command. Lean (the default): only the tools the job needs (none, or the two read-only
    web tools), a short system prompt written for this studio instead of Claude Code's coding one, no
    skills, no MCP servers and no saved session. The model and its effort are left exactly as they are here; only a
    call that names a model (the new script writer, studio/writer.py) adds one afterwards."""
    if read and not web:          # looking at pictures copied into the room: the Read tool only
        if not lean:
            return [exe, "-p", prompt, "--allowedTools", "Read", "--disallowedTools", NO_TOOLS + " WebSearch WebFetch"]
        system = SYSTEM.format(date=datetime.date.today().strftime("%B %d, %Y")) + LOOK
        return [exe, "-p", prompt, "--tools", "Read", "--allowedTools", "Read", "--system-prompt", system,
                "--disable-slash-commands", "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"]
    if not lean:
        cmd = [exe, "-p", prompt]
        if web:
            return cmd + ["--allowedTools", "WebSearch WebFetch", "--disallowedTools", NO_TOOLS]
        return cmd + ["--disallowedTools", NO_TOOLS + " WebSearch WebFetch"]
    system = SYSTEM.format(date=datetime.date.today().strftime("%B %d, %Y")) + (WEB if web else "")
    cmd = [exe, "-p", prompt, "--tools", "WebSearch,WebFetch" if web else "", "--system-prompt", system,
           "--disable-slash-commands", "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"]
    if web:
        cmd += ["--allowedTools", "WebSearch WebFetch"]
    return cmd


def _result(r):
    """(ok, text, usage) from a claude run; understands --output-format json and plain text."""
    out = (r.stdout or "").strip()
    try:
        j = json.loads(out)
    except ValueError:
        j = None
    if isinstance(j, dict) and "result" in j:
        bad = r.returncode != 0 or j.get("is_error")
        return not bad, str(j.get("result") or ""), j
    return r.returncode == 0, r.stdout, None


def _note(usage, seconds, purpose):
    """Adds one call's tokens and time to today's totals (python -m studio usage shows them)."""
    try:
        u = (usage or {}).get("usage") or {}
        key = f"claude_usage_{_today()}"
        d = db.get(key, {}) or {}
        d["calls"] = d.get("calls", 0) + 1
        d["seconds"] = round(d.get("seconds", 0) + seconds, 1)
        d["input"] = d.get("input", 0) + int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0))
        d["cached"] = d.get("cached", 0) + int(u.get("cache_read_input_tokens", 0))
        d["output"] = d.get("output", 0) + int(u.get("output_tokens", 0))
        d["searches"] = d.get("searches", 0) + int((u.get("server_tool_use") or {}).get("web_search_requests", 0))
        tag = (purpose or "other").split(":")[0].strip()[:40] or "other"
        d.setdefault("by", {})[tag] = d.get("by", {}).get(tag, 0) + 1
        job = d.setdefault("jobs", {}).setdefault(tag, {"calls": 0, "input": 0, "cached": 0, "output": 0, "seconds": 0})
        job["calls"] += 1                         # per job too, so the heaviest jobs show up by size, not just count
        job["input"] += int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0))
        job["cached"] += int(u.get("cache_read_input_tokens", 0))
        job["output"] += int(u.get("output_tokens", 0))
        job["seconds"] = round(job["seconds"] + seconds, 1)
        db.put(key, d)
        _note_video(u)
        kind = LOCAL_KINDS.get(tag)
        if kind:                                  # so the local brain's "tokens saved" uses real sizes
            local = _local()
            if local:
                local.claude_used(kind, sum(int(u.get(k) or 0) for k in (
                    "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")))
    except Exception:
        pass


def _note_video(u):
    """Adds one call to the Short being worked on (if any), so the report can say what a kept Short cost."""
    from studio import timings
    vid = timings.current()
    if vid is None:
        return
    key = f"claude_video:{int(vid)}"
    v = db.get(key, {}) or {}
    v["calls"] = v.get("calls", 0) + 1
    v["input"] = v.get("input", 0) + int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0))
    v["output"] = v.get("output", 0) + int(u.get("output_tokens", 0))
    v["searches"] = v.get("searches", 0) + int((u.get("server_tool_use") or {}).get("web_search_requests", 0))
    db.put(key, v)


KEPT = ("published", "ready", "uploading", "processing", "scheduled")


def pass_rate(days=7):
    """How many real Shorts (test Shorts left out) were kept vs thrown away in the last few days, and what
    the studio's Claude use works out to per kept Short. Never raises."""
    import datetime as _dt
    days = max(1, int(days))
    out = {"days": days, "started": 0, "kept": 0, "binned": 0, "in_progress": 0, "tests": 0,
           "calls": 0, "per_kept": None, "kept_avg": None, "binned_avg": None}
    try:
        out["calls"] = sum(int(u.get("calls", 0) or 0) for u in usage(days).values())
        since = time.mktime((_dt.date.today() - _dt.timedelta(days=days - 1)).timetuple())
        kept_calls, binned_calls = [], []
        for r in db.q("SELECT id, state, error FROM videos WHERE created>=?", since):
            if str(r["error"] or "").startswith("TEST SHORT"):
                out["tests"] += 1
                continue
            out["started"] += 1
            spent = (db.get(f"claude_video:{r['id']}") or {}).get("calls")
            if r["state"] in KEPT:
                out["kept"] += 1
                if spent:
                    kept_calls.append(spent)
            elif r["state"] in ("failed", "rejected"):
                out["binned"] += 1
                if spent:
                    binned_calls.append(spent)
            else:
                out["in_progress"] += 1
        if out["kept"]:
            out["per_kept"] = round(out["calls"] / out["kept"], 1)
        if kept_calls:
            out["kept_avg"] = round(sum(kept_calls) / len(kept_calls), 1)
        if binned_calls:
            out["binned_avg"] = round(sum(binned_calls) / len(binned_calls), 1)
    except Exception:
        pass
    return out


LOCAL_KINDS = {"json repair": "studio_json", "script length": "studio_length", "script": "studio_draft"}


def _local():
    """local_brain (Ollama on this computer), or None."""
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        import local_brain
        return local_brain
    except Exception:
        return None


def _words(text):
    import re
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", str(text).lower())


def _values(obj):
    if isinstance(obj, dict):
        return " ".join(f"{k} {_values(v)}" for k, v in obj.items())
    if isinstance(obj, list):
        return " ".join(_values(v) for v in obj)
    if obj is None or isinstance(obj, bool):
        return json.dumps(obj)
    return str(obj)


def local_json_repair(prompt, text):
    """The local model turns a broken JSON answer into valid JSON, or None. Used only if it kept the answer
    word for word: every word it gives back was in the answer, and it dropped almost nothing."""
    local = _local()
    if not local or not local.ready("studio_json")[0]:
        return None
    from clipper import llm
    size = len(text)
    if size > 16000:
        return None
    ans = local.chat([{"role": "system", "content": "You fix broken JSON. Rewrite the answer as valid JSON in the shape "
                                                    "asked for. Keep every value and word exactly as it is; add nothing, "
                                                    "drop nothing. Answer with ONLY the JSON."},
                      {"role": "user", "content": "The shape asked for:\n" + _shape(prompt) + "\n\nThe answer:\n" + text.strip()}],
                     json_mode=True, max_tokens=int(size / 2.5) + 300, timeout=180, first_timeout=60,
                     num_ctx=min(16384, 2048 + int(size / 2)), temperature=0)
    if not ans:
        return None
    try:
        fixed = llm.parse_json(ans)
    except llm.LLMError:
        return None
    raw = text.strip()
    a, b = min([i for i in (raw.find("{"), raw.find("[")) if i >= 0] or [0]), max(raw.rfind("}"), raw.rfind("]"))
    before, after = _words(raw[a:b + 1] if b > a else raw), _words(_values(fixed))
    have = set(_words(raw))
    if not after or any(w not in have for w in after) or len(after) < 0.9 * len(before):
        print("(local brain: its JSON fix changed the answer, asking Claude instead)")
        return None
    local.saved("studio_json")
    return fixed


_OLD = []


def _too_old(error):
    """True (and the old way from now on) if this Claude Code doesn't know one of the lean options."""
    low = (error or "").lower()
    if any(w in low for w in ("unknown option", "unknown argument", "error: option")):
        _OLD.append(True)
        return True
    return False


def _with_model(cmd, model):
    return cmd + ["--model", model] if model else cmd


def _bad_model(err):
    """This Claude Code or plan doesn't have the model asked for."""
    low = str(err or "").lower()
    return "model" in low and any(w in low for w in ("not exist", "not found", "not have access", "no access", "invalid",
                                                     "unknown", "unavailable", "not available", "not supported"))


def _claude(prompt, timeout, web, purpose="", read=False, model=None):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import brain
    exe = brain.find_claude()
    if not exe:
        raise Permanent("Claude Code isn't installed or logged in on this computer")
    lean = lean_on() and not _OLD
    t0 = time.time()

    def run(lean, model):
        cmd = _with_model(command(exe, prompt, web, lean, read), model)
        return brain._run_claude(cmd, timeout, _room()) if lean else \
            brain.run_claude(cmd, timeout, _room() if read else None)
    r = run(lean, model)
    ok, text, usage = _result(r)
    if lean and not ok and not text.strip() and _too_old(r.stderr):
        lean = False
        r = run(lean, model)                                                           # older CLI
        ok, text, usage = _result(r)
    if model and not ok and _bad_model(text or r.stderr):
        print(f"[studio] this computer's Claude can't use {model}, so its usual model writes this one")
        r = run(lean, None)
        ok, text, usage = _result(r)
    if model and ok:
        print("[studio] written by " + (", ".join((usage or {}).get("modelUsage") or {}) or model))
    _note(usage, time.time() - t0, purpose)
    if not ok:
        err = (text if usage else "") or r.stderr or r.stdout or "Claude Code failed"
        err = err.strip()[-300:]
        if _plan_busy(err):
            try:
                import budget
                budget.saw(err)
            except Exception:
                pass
            raise QuotaWait(f"Claude is busy or the plan's limit is reached: {err}", time.time() + 3600)
        raise Transient(err)
    return text


BUSY = ("overloaded", "529", "too many requests")


def _plan_busy(err):
    """The plan's limit or a busy Claude, read from the error's exact wording. Bug scan 2026-12-14: any error that
    merely contained "rate" ("generate", "separate"), "usage" or "limit" used to wait an hour instead of retrying."""
    low = str(err or "").lower()
    if any(w in low for w in BUSY):
        return True
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        import budget
        return bool(budget.LIMIT.search(low))
    except Exception:
        return "limit" in low


RUNNER = _claude          # tests swap this: (prompt, timeout, web) -> text


def _budget_open():
    """The studio also counts toward Jarvis's one daily limit for background Claude calls (budget.py): raises
    QuotaWait when that is used up, or the plan's own limit was reached a moment ago."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import budget
    ok, why = budget.check("studio")
    if not ok:
        until = budget.paused_until()
        raise QuotaWait(f"waiting: {why}", until if until > time.time() else _tomorrow())
    return budget


def _shared_budget():
    _budget_open().spend("studio")


def _show(images):
    """Copies pictures into the room (Claude's only folder) and returns (their relative paths, the copies)."""
    import shutil
    from pathlib import Path
    look = Path(_room()) / "look"
    look.mkdir(exist_ok=True)
    rel, copies = [], []
    for k, src in enumerate(images):
        dst = look / f"{int(time.time() * 1000)}_{k}{Path(src).suffix or '.png'}"
        shutil.copyfile(src, dst)
        copies.append(dst)
        rel.append(f"look/{dst.name}")
    return rel, copies


def check_cap():
    """Raises QuotaWait when today's studio calls are used up."""
    cap = config.general()["claude_calls_per_day"]
    if used_today() >= cap:
        # look again in 30 minutes (no Claude call is spent on a look), so raising the cap frees it soon
        raise QuotaWait(f"the studio has used today's {cap} Claude calls", min(_tomorrow(), time.time() + 1800))


def check_open():
    """Raises QuotaWait when a call can't be made now (today's calls used up, or the plan's limit reached), without
    making or counting one."""
    check_cap()
    _budget_open()


def ask(prompt, timeout=300, web=False, purpose="", images=(), model=None, own=False):
    """Claude's answer as text. images: picture files Claude looks at (with the Read tool, nothing else).
    model: a Claude model for this call only (None = this computer's usual one).
    own: the caller keeps a daily number of its own (the cartoon maker, builder/ask.py), so the call isn't counted against the studio's. Jarvis's one limit for all background calls (budget.py) counts it either way."""
    guard.allow("claude.ask", purpose or prompt[:120], record=False)
    if not own:
        check_cap()
    if RUNNER is _claude:
        _shared_budget()
    if not own:
        db.put(f"claude_calls_{_today()}", used_today() + 1)
    from studio import timings
    copies = []
    if images:
        rel, copies = _show(images)
        prompt += "\n\nThe image files (open each with the Read tool): " + ", ".join(rel)
    try:
        with timings.step("Claude: " + (str(purpose).split(":")[0].strip() or "call")[:40], "claude"):
            if RUNNER is _claude:
                return _claude(prompt, timeout, web, purpose, read=bool(images), **({"model": model} if model else {}))
            return RUNNER(prompt, timeout, web)
    finally:
        for c in copies:
            try:
                c.unlink()
            except OSError:
                pass


def _shape(prompt):
    """The part of a prompt that describes the JSON answer (its last paragraph, normally "JSON only: ...")."""
    i = max(prompt.rfind("\nJSON"), prompt.rfind("\n\nJSON"))
    return prompt[i:].strip()[:1500] if i >= 0 else prompt[-800:]


def ask_json(prompt, timeout=300, web=False, purpose="", images=(), model=None):
    """Claude's answer parsed as JSON. If it isn't valid JSON, a small no-web call first turns that same
    answer into JSON (so a web research job isn't redone); only if that fails is the whole question asked again.
    Every call, the repair too, counts against the daily cap."""
    from clipper import llm
    using = {"model": model} if model else {}
    text = ask(prompt, timeout, web, purpose, images, **using)
    try:
        return llm.parse_json(text)
    except llm.LLMError:
        pass
    if text.strip():
        fixed = local_json_repair(prompt, text)          # on this computer first: no Claude call
        if fixed is not None:
            return fixed
        fixed = ask("Rewrite the answer below as valid JSON in exactly the shape asked for. Keep every value and "
                    "word as it is; add nothing, drop nothing. Answer with ONLY the JSON.\n\nThe shape asked for:\n"
                    + _shape(prompt) + "\n\nThe answer:\n" + text.strip()[-20000:], 180, False, "json repair")
        try:
            return llm.parse_json(fixed)
        except llm.LLMError:
            pass
    text = ask(prompt + "\n\nYour last answer wasn't valid JSON. Answer with ONLY the JSON, nothing else.",
               timeout, web, purpose, images, **using)
    try:
        return llm.parse_json(text)
    except llm.LLMError:
        raise Transient("Claude's answer wasn't valid JSON twice")


def usage(days=7):
    """The studio's Claude use for the last few days: calls, tokens, seconds, web searches, by job."""
    out = {}
    for n in range(days):
        d = (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
        u = db.get(f"claude_usage_{d}")
        if u:
            out[d] = u
    return out


def week_report(days=7):
    """Plain-words summary of where the studio's Claude use went, biggest first, plus how many Shorts it
    started and how many were thrown away (test Shorts and ones that failed their checks)."""
    days = max(1, int(days))
    totals, jobs = {"calls": 0, "input": 0, "cached": 0, "output": 0}, {}
    for d, u in usage(days).items():
        for k in totals:
            totals[k] += int(u.get(k, 0) or 0)
        detail = u.get("jobs") or {}
        for tag, n in (u.get("by") or {}).items():
            j = jobs.setdefault(tag, {"calls": 0, "input": 0, "cached": 0, "output": 0, "sized": 0})
            j["calls"] += int(n)
            if tag in detail:
                j["sized"] += int(detail[tag].get("calls", 0))
                for k in ("input", "cached", "output"):
                    j[k] += int(detail[tag].get(k, 0) or 0)
    pr = pass_rate(days)
    lines = [f"Studio Claude use, last {days} days: {totals['calls']} calls, "
             f"{(totals['input'] + totals['output']) // 1000}k new tokens ({totals['output'] // 1000}k written by Claude) "
             f"and {totals['cached'] // 1000}k re-read cheaply from cache."]
    if pr["started"] or pr["tests"]:
        done = pr["kept"] + pr["binned"]
        rate = f" ({round(100 * pr['kept'] / done)}% of finished ones passed)" if done else ""
        lines.append(f"Real Shorts started: {pr['started']}. Kept: {pr['kept']}. Thrown away by checks: {pr['binned']}. "
                     f"Still being made: {pr['in_progress']}{rate}. Test Shorts: {pr['tests']}.")
        if pr["per_kept"]:
            lines.append(f"That's about {pr['per_kept']:.0f} Claude calls per kept Short, counting the thrown-away "
                         "and test ones.")
        else:
            lines.append("No Short was kept in this time, so every call went to Shorts that were thrown away or tests.")
        if pr["kept_avg"] or pr["binned_avg"]:
            parts = []
            if pr["kept_avg"]:
                parts.append(f"a kept Short used {pr['kept_avg']:.0f} calls on average")
            if pr["binned_avg"]:
                parts.append(f"a thrown-away one used {pr['binned_avg']:.0f} before it stopped")
            lines.append("Per Short: " + ", ".join(parts) + ".")
    oc = db.get("offline_check_counts") or {}
    if oc.get("offline") or oc.get("web"):
        lines.append(f"Fact-checks done from pages already read (no web search): {oc.get('offline', 0)}; "
                     f"with web search: {oc.get('web', 0)}"
                     + (f" (last reason: {oc['last_why']})." if oc.get("last_why") else "."))
    weight = lambda j: (j["input"] + 5 * j["output"]) if j["sized"] else 0
    order = sorted(jobs.items(), key=lambda kv: (weight(kv[1]), kv[1]["calls"]), reverse=True)
    lines.append("Biggest jobs:")
    for tag, j in order[:10]:
        size = (f", {j['output'] // 1000}k written, {j['input'] // 1000}k read new" if j["sized"] else "")
        lines.append(f"  {tag}: {j['calls']} calls{size}")
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        import budget
        w = budget.week(days)
        if w["total"]:
            parts = ", ".join(f"{k} {v}" for k, v in sorted(w["by"].items(), key=lambda kv: -kv[1]))
            lines.append(f"All of Jarvis's own background calls: {w['total']} ({parts}).")
    except Exception:
        pass
    return "\n".join(lines)


def _tomorrow():
    t = datetime.datetime.combine(datetime.date.today() + datetime.timedelta(days=1), datetime.time(0, 5))
    return t.timestamp()
