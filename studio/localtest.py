"""Offline test: can the PC's own AI model take over more of the studio's writing without hurting quality?
(Connor, 2026-12-11: "move more Shorts work onto the PC", test before switching anything on.)

    python -m studio localtest [--n 6] [--drafts 2] [--judge] [--model qwen2.5:7b] [--vision qwen2.5vl:3b]
                               [--parts drafts,length,polish,stills]

It replays past Shorts, changes no setting and saves nothing to the scripts or videos tables:
  drafts   rebuilds the writer's exact request for the newest ideas, has the local model write first drafts, runs
           the code's free checks on them and on Claude's own first draft of the same idea, and with --judge puts
           them side by side, unlabelled, in ONE Claude judging call per idea (the same "pick a draft" call the
           studio uses), so the scores are like for like
  length   word-count fits on past scripts that are now outside the word limit
  polish   rewording of lines the code flags as stiff, choppy or note-like (every number kept)
  stills   the local vision model looks at past picture sheets; compared with what Claude's stills check found
Only --judge uses Claude: one short call per idea, counted against the daily cap like any other call.
Report: studio_data/reports/localtest-<date>.md (and .json)."""
import contextlib
import json
import re
import time
from pathlib import Path
from unittest import mock

from studio import db, home, rules

PARTS = ("drafts", "length", "polish", "stills")


class _Got(Exception):
    def __init__(self, prompt):
        super().__init__("captured")
        self.prompt = prompt


@contextlib.contextmanager
def _dry():
    """Nothing the writer does while its request is rebuilt is saved (lessons, experiment arms, counters)."""
    with mock.patch.object(db, "put", lambda *a, **k: None), \
            mock.patch.object(db, "insert", lambda *a, **k: 0), \
            mock.patch.object(db, "run", lambda *a, **k: None), \
            mock.patch.object(db, "set_video", lambda *a, **k: None):
        yield


def _local():
    import sys
    from studio import ROOT
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import local_brain
    return local_brain


@contextlib.contextmanager
def _models(model=None, vision=None):
    """This run only: the models under test, with the studio jobs switched on (nothing is saved)."""
    lb = _local()
    real = lb.cfg

    def cfg():
        c = dict(real())
        c.update(studio_drafts="on", studio_rewrites="on", studio_length=True)
        if model:
            c["studio_model"] = model
        if vision:
            c["vision_model"] = vision
        return c
    with mock.patch.object(lb, "cfg", cfg):
        yield lb


def _wait_ready(lb, part, most=1800):
    """(True, "") once the local model can run this job; waits while a heavy studio job holds the computer."""
    t0, why = time.time(), ""
    while time.time() - t0 < most:
        ok, why = lb.ready(part)
        if ok:
            return True, ""
        if "heavy" not in why and "memory" not in why:
            return False, why
        time.sleep(20)
    return False, why


def capture_prompt(topic):
    """The writer's exact one-draft request for this idea, as the studio would send it today (no call made)."""
    from studio import claude, script

    def stop(prompt, *a, **k):
        raise _Got(prompt)
    with _dry(), mock.patch.object(script, "_local_draft_turn", lambda: False), \
            mock.patch.object(script, "_drafts_wanted", lambda *a: 1), \
            mock.patch.object(claude, "ask_json", stop):
        try:
            script.write(topic)
        except _Got as g:
            return g.prompt
    return None


def _ideas(n):
    """[(video id, topic, Claude's first draft row)] for the newest videos whose first draft Claude wrote."""
    from studio import topics
    out = []
    for r in db.q("SELECT v.id, v.topic_id FROM videos v WHERE v.topic_id IS NOT NULL ORDER BY v.id DESC LIMIT 60"):
        first = db.one("SELECT * FROM scripts WHERE video_id=? ORDER BY version LIMIT 1", r["id"])
        if not first:
            continue
        try:
            by = json.loads(first["structure"] or "{}").get("by") or "claude"
        except ValueError:
            continue
        t = topics.topic(r["topic_id"])
        if by != "claude" or not t or any(x[1].get("id") == t.get("id") for x in out):
            continue
        out.append((r["id"], t, dict(first)))
        if len(out) >= n:
            break
    return out


def _words(d):
    from studio import script
    hooks = [h for h in d.get("hooks") or [] if not script.hook_checks(h)]
    return len(script.text_of(d, hooks[0] if hooks else (d.get("hooks") or [None])[0]).split())


def _free_fixes(d, lb, model):
    """The free fixes the studio applies to any first draft (CTA, "!" marks, word count), with the local model."""
    from studio import script
    d, _ = rules.fix_cta(d)
    d, _ = rules.calm(d)
    d, polished = script.local_polish(d, model=model, force=True)
    n = _words(d)
    lo, hi = script._wr()
    fitted = None
    if not lo <= n <= hi:
        goal = "Cut" if n > hi else "Add"
        target = f"{hi - 10}-{hi - 3}" if n > hi else f"{lo + 5}-{hi - 5}"
        fitted = script._local_fit(d, n, goal, target)
        if fitted:
            d = fitted
    return d, {"polished": polished, "length_fit": None if lo <= n <= hi else bool(fitted), "words": _words(d)}


def _code_problems(d, facts):
    from studio import script
    hooks = [h for h in d.get("hooks") or [] if not script.hook_checks(h)]
    rule = [p for p in rules.script_problems(d.get("lines"), hooks[0] if hooks else None) if p.startswith("rule: ")]
    return {"screen": script._screen(d), "rules": rule, "facts": script._draft_problem(d, facts) or ""}


def test_drafts(n=6, drafts=2, judge=False, model=None, say=print):
    from studio import claude, script
    lb = _local()
    model = model or lb.cfg().get("studio_model")
    out = []
    for vid, topic, first in _ideas(n):
        say(f"\nIdea {topic.get('id')} (video {vid}): {topic['title']}")
        row = {"video": vid, "topic": topic.get("id"), "title": topic["title"], "local": [], "claude": {}}
        prompt = capture_prompt(topic)
        if not prompt:
            say("  couldn't rebuild the writer's request, skipped")
            row["skipped"] = "no prompt"
            out.append(row)
            continue
        facts = script._facts(topic)
        mine = script._draft_of(first)
        row["claude"] = {"draft": mine, "words": _words(mine), "checks": _code_problems(mine, facts)}
        for k in range(drafts):
            ok, why = _wait_ready(lb, "studio_drafts")
            if not ok:
                say(f"  local brain not ready ({why}), stopping")
                row["local"].append({"usable": False, "why": why})
                break
            t0 = time.time()
            d, why = script.local_draft_one(prompt, facts, k, model=model)
            secs = round(time.time() - t0, 1)
            if why:
                say(f"  local draft {k + 1}: not usable ({why}), {secs:.0f}s")
                row["local"].append({"usable": False, "why": why, "seconds": secs})
                continue
            d, fx = _free_fixes(d, lb, model)
            chk = _code_problems(d, facts)
            say(f"  local draft {k + 1}: usable, {fx['words']} words, {secs:.0f}s; code problems: "
                f"{len(chk['screen']) + len(chk['rules'])}")
            row["local"].append({"usable": True, "seconds": secs, "draft": d, "fixes": fx, "checks": chk})
        good = [x for x in row["local"] if x.get("usable")]
        if judge and good:
            pool = [(0, mine)] + [(i + 1, x["draft"]) for i, x in enumerate(good)]
            if topic.get("id", 0) % 2:
                pool = pool[1:] + pool[:1]            # Claude's draft isn't always "A"
            real = claude.ask_json

            def ask(prompt, *a, purpose="", **k):
                return real(prompt, *a, purpose="local test: " + topic["title"], **k)
            try:
                with mock.patch.object(claude, "ask_json", ask):
                    scores, why, notes, editor = script._judge(pool, topic)
            except Exception as e:
                say(f"  judge failed: {str(e)[:160]}")
                scores, why, notes, editor = {}, "", {}, {}
            for k, (who, d) in enumerate(pool):
                total = round(script.judge_score(scores.get(k)) - script.editor_penalty(editor.get(k)), 2) \
                    if scores.get(k) else None
                ed = editor.get(k) or {}
                verdict = {"score": total, "scores": scores.get(k), "editor": ed,
                           "rewrite_needed": script.early_problems(dict(d, editor=ed)) if ed else None}
                if who == 0:
                    row["claude"]["judge"] = verdict
                else:
                    good[who - 1]["judge"] = verdict
            row["judge_why"] = why
            say(f"  judge: Claude {row['claude'].get('judge', {}).get('score')}, local "
                + ", ".join(str(x.get("judge", {}).get("score")) for x in good))
        out.append(row)
    return out


def test_length(n=8, model=None, say=print):
    """Word-count fits on past scripts now outside the limit (the studio's "script length" Claude calls)."""
    from studio import script
    lb = _local()
    lo, hi = script._wr()
    out = []
    for r in db.q("SELECT * FROM scripts WHERE status IN ('passed','failed') ORDER BY id DESC LIMIT 200"):
        d = script._draft_of(r)
        if not d["lines"] or not d["hooks"]:
            continue
        w = _words(d)
        if lo <= w <= hi or w > hi + 25 or w < lo - 20:
            continue
        ok, why = _wait_ready(lb, "studio_length")
        if not ok:
            say(f"  local brain not ready ({why}), stopping")
            break
        goal = "Cut" if w > hi else "Add"
        target = f"{hi - 10}-{hi - 3}" if w > hi else f"{lo + 5}-{hi - 5}"
        t0 = time.time()
        got = script._local_fit(d, w, goal, target)
        secs = round(time.time() - t0, 1)
        item = {"script": r["id"], "video": r["video_id"], "words_before": w, "fitted": bool(got), "seconds": secs}
        if got:
            item["words_after"] = _words(got)
            item["before"] = script.text_of(d, d["hooks"][0])
            item["after"] = script.text_of(got, got["hooks"][0])
        say(f"  script {r['id']}: {w} words -> " + (f"{item['words_after']} (kept every number)" if got else "not fitted")
            + f", {secs:.0f}s")
        out.append(item)
        if len(out) >= n:
            break
    return out


def test_polish(n=8, model=None, say=print):
    """Rewording of lines the code flags as stiff, on past drafts."""
    from studio import script
    lb = _local()
    out = []
    for r in db.q("SELECT * FROM scripts ORDER BY id DESC LIMIT 300"):
        d = script._draft_of(r)
        targets = script.polish_targets(d)
        if not targets:
            continue
        ok, why = _wait_ready(lb, "studio_rewrites")
        if not ok:
            say(f"  local brain not ready ({why}), stopping")
            break
        t0 = time.time()
        new, fixed = script.local_polish(d, model=model, force=True)
        secs = round(time.time() - t0, 1)
        item = {"script": r["id"], "flagged": {str(i + 1): w for i, w in targets.items()}, "fixed": fixed,
                "seconds": secs, "changes": [{"line": i, "before": d["lines"][i - 1]["text"],
                                              "after": new["lines"][i - 1]["text"]} for i in fixed]}
        say(f"  script {r['id']}: {len(fixed)} of {len(targets)} flagged line(s) fixed, {secs:.0f}s")
        out.append(item)
        if len(out) >= n:
            break
    return out


STILLS_ASK = """You check the background pictures of a science YouTube Short. The picture is a sheet of {n} scene
backgrounds, numbered "scene 1", "scene 2" and so on. Captions are added later, so judge only the picture.

{said}

For each scene, look for: a picture that doesn't show what the line is about; broken AI artwork (melted, warped or
doubled shapes, extra limbs, floating parts, garbled text); an object that doesn't look real (a hybrid of two things,
the same thing twice); a damaged photo. "major" means a viewer would notice. If a scene is fine, leave it out.

JSON only: {{"problems": [{{"scene": 2, "issue": "what is wrong, briefly", "severity": "minor|major"}}]}}"""


def test_stills(n=8, vision=None, say=print):
    """The local vision model on past picture sheets, compared with Claude's stills check of the same sheet."""
    from studio import script
    lb = _local()
    out = []
    for v in db.q("SELECT id, path, meta FROM videos ORDER BY id DESC LIMIT 80"):
        try:
            meta = json.loads(v["meta"] or "{}")
        except ValueError:
            continue
        sc = meta.get("stills_check")
        if not isinstance(sc, dict) or not isinstance(sc.get("problems"), list):
            continue
        folder = Path(v["path"]).parent if v["path"] else home() / "videos" / str(v["id"])
        sheet = folder / "stills_check.png"
        if not sheet.exists():
            continue
        row = script.latest(v["id"])
        lines = [ln.get("text", "") for ln in json.loads(row["structure"] or "{}").get("lines") or []] if row else []
        scenes = len(meta.get("scenes") or []) or len(lines)
        ok, why = _wait_ready(lb, "studio_vision")
        if not ok:
            say(f"  local vision model not ready ({why}), stopping")
            break
        said = "\n".join(f"Scene {i + 1}: the narrator says \"{lines[i] if i < len(lines) else ''}\"" for i in range(scenes))
        t0 = time.time()
        ans = lb.chat_json([{"role": "user", "content": STILLS_ASK.format(n=scenes, said=said)}], images=[sheet],
                           max_tokens=600, timeout=300, first_timeout=180, num_ctx=8192, temperature=0,
                           model=lb.model_for("studio_vision"))
        secs = round(time.time() - t0, 1)
        theirs = {int(p["scene"]) for p in sc["problems"] if isinstance(p, dict) and p.get("severity") == "major"
                  and str(p.get("scene", "")).isdigit()}
        mine = {int(p["scene"]) for p in (ans or {}).get("problems") or [] if isinstance(p, dict)
                and str(p.get("severity")).lower() == "major" and str(p.get("scene", "")).isdigit()}
        item = {"video": v["id"], "scenes": scenes, "claude_major": sorted(theirs), "local_major": sorted(mine),
                "caught": len(theirs & mine), "missed": len(theirs - mine), "false_alarms": len(mine - theirs),
                "local_answer": ans, "seconds": secs}
        say(f"  video {v['id']}: Claude flagged {sorted(theirs) or 'none'}, local flagged {sorted(mine) or 'none'}, {secs:.0f}s")
        out.append(item)
        if len(out) >= n:
            break
    return out


# ---------- the report ----------

def _avg(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(sum(xs) / len(xs), 2) if xs else None


def summary(res):
    """Plain-words findings for Connor, from the test results."""
    lines = []
    d = res.get("drafts")
    if d is not None:
        tries = [x for r in d for x in r["local"]]
        good = [x for x in tries if x.get("usable")]
        lines.append(f"Drafts: the local model wrote {len(good)} usable drafts out of {len(tries)} tries "
                     f"(average {_avg([x.get('seconds') for x in tries]) or 0:.0f} s each).")
        why = {}
        for x in tries:
            if not x.get("usable"):
                k = re.sub(r": .*", "", str(x.get("why")))
                why[k] = why.get(k, 0) + 1
        if why:
            lines.append("  Not usable because: " + ", ".join(f"{k} ({v})" for k, v in why.items()) + ".")
        judged = [r for r in d if r["claude"].get("judge")]
        if judged:
            cs = [r["claude"]["judge"].get("score") for r in judged]
            ls = [max([x["judge"].get("score") for x in r["local"] if x.get("judge") and x["judge"].get("score")
                       is not None] or [None]) for r in judged]
            wins = sum(1 for c, x in zip(cs, ls) if isinstance(c, (int, float)) and isinstance(x, (int, float)) and x >= c)
            lines.append(f"  Judge (same call, unlabelled): Claude's first drafts averaged {_avg(cs)}, the local "
                         f"model's best {_avg(ls)}; local matched or beat Claude on {wins} of {len(judged)} ideas.")
            cr = sum(1 for r in judged if r["claude"]["judge"].get("rewrite_needed"))
            lr = sum(1 for r in judged if any(x.get("judge", {}).get("rewrite_needed") for x in r["local"]
                                              if x.get("judge")) and not any(
                x.get("judge") and not x["judge"].get("rewrite_needed") for x in r["local"]))
            lines.append(f"  Would need a Claude rewrite before the fact-check: Claude {cr} of {len(judged)}, "
                         f"local {lr} of {len(judged)}.")
    ln = res.get("length")
    if ln is not None:
        ok = [x for x in ln if x["fitted"]]
        lines.append(f"Word-count fits: {len(ok)} of {len(ln)} done locally with every number kept "
                     f"(each one saves a Claude call).")
    po = res.get("polish")
    if po is not None:
        flagged = sum(len(x["flagged"]) for x in po)
        fixed = sum(len(x["fixed"]) for x in po)
        lines.append(f"Stiff-line fixes: {fixed} of {flagged} flagged lines reworded locally and passed the checks.")
    st = res.get("stills")
    if st is not None:
        caught, missed, false = (sum(x[k] for x in st) for k in ("caught", "missed", "false_alarms"))
        lines.append(f"Picture checks: of {caught + missed} bad pictures Claude found, the local vision model also "
                     f"found {caught}; it raised {false} alarm(s) Claude didn't.")
    return lines


def _md(res):
    out = [f"# Local model test, {time.strftime('%Y-%m-%d %H:%M')}", "",
           f"Models: writing {res.get('model')}, pictures {res.get('vision')}", ""]
    out += summary(res) + [""]
    for r in res.get("drafts") or []:
        out.append(f"## Idea {r['topic']}: {r['title']}")
        c = r["claude"]
        if c:
            out.append(f"Claude's first draft ({c.get('words')} words, judge {c.get('judge', {}).get('score')}):")
            out.append("> " + " ".join(str(ln.get("text", "")) for ln in c["draft"]["lines"]))
        for i, x in enumerate(r["local"], 1):
            if not x.get("usable"):
                out.append(f"Local draft {i}: not usable ({x.get('why')})")
                continue
            out.append(f"Local draft {i} ({x['fixes']['words']} words, judge {x.get('judge', {}).get('score')}, "
                       f"{x['seconds']:.0f} s):")
            out.append("> " + " ".join(str(ln.get("text", "")) for ln in x["draft"]["lines"]))
            probs = x["checks"]["screen"] + x["checks"]["rules"]
            if probs:
                out.append("Code checks: " + "; ".join(probs[:4]))
            rw = (x.get("judge") or {}).get("rewrite_needed")
            if rw:
                out.append("Judge would send it back for: " + "; ".join(str(p)[:160] for p in rw[:3]))
        out.append("")
    for x in res.get("polish") or []:
        for ch in x["changes"]:
            out.append(f"- Line fix (script {x['script']}): \"{ch['before']}\" -> \"{ch['after']}\"")
    return "\n".join(out) + "\n"


def run(parts=PARTS, n=6, drafts=2, judge=False, model=None, vision=None, say=print):
    with _models(model, vision) as lb:
        res = {"model": lb.cfg().get("studio_model"), "vision": lb.cfg().get("vision_model"), "started": time.time()}
        ok, why = lb.ready()
        if not ok and "heavy" not in why and "memory" not in why:
            say(f"The local brain isn't ready: {why}.")
            return None
        try:
            if "drafts" in parts:
                say(f"Drafts: the newest {n} ideas, {drafts} local draft(s) each"
                    + (", judged next to Claude's in one call per idea" if judge else " (no Claude calls)"))
                res["drafts"] = test_drafts(n, drafts, judge, lb.cfg().get("studio_model"), say)
            if "length" in parts:
                say("\nWord-count fits:")
                res["length"] = test_length(max(4, n), say=say)
            if "polish" in parts:
                say("\nStiff-line fixes:")
                res["polish"] = test_polish(max(4, n), say=say)
            if "stills" in parts:
                say("\nPicture checks:")
                res["stills"] = test_stills(max(4, n), say=say)
        finally:
            lb.unload()
    res["finished"] = time.time()
    folder = home() / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M")
    (folder / f"localtest-{stamp}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    (folder / f"localtest-{stamp}.md").write_text(_md(res), encoding="utf-8")
    say("\n" + "\n".join(summary(res)))
    say(f"\nReport: {folder / f'localtest-{stamp}.md'}")
    res["report"] = str(folder / f"localtest-{stamp}.md")
    return res


def main(argv):
    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default
    parts = tuple(p for p in (opt("--parts") or ",".join(PARTS)).split(",") if p in PARTS) or PARTS
    res = run(parts, n=int(opt("--n", 6)), drafts=int(opt("--drafts", 2)), judge="--judge" in argv,
              model=opt("--model"), vision=opt("--vision"))
    return 0 if res else 1
