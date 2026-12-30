"""What a picture has to pass, whether a repair is really better, and the report on a finished cartoon.

checks()   ten questions about one shot, answered from what the rehearsal measured and what the last look saw
worse()    what a new picture for a shot does wrong that the old one didn't, before anything is drawn again; refused() = the few of those that are reason enough not to draw it
decide()   which of two pictures stays, and exactly why
settle()   the better ones stay, the others go back to how they were
rows, note(), closed()   the list of every repair: what was wrong, what was tried, both scores, the decision, the reason, and whether the picture is really in the finished video
report()   the whole cartoon: what was meant against what is seen, for the page and the log
No Claude calls."""
import json
import re
import shutil

from builder import audit, db, diagnose, perform, relations, video_dir

LOOKED = (.12, .5, .92)                    # the three moments of a picture that are compared
OVER = (.08, .95)                          # where in a shot anything is looked for: not in the cut itself
SEEN = 14                                  # how many moments of a shot are held against each other to find those
SEVERE = {"critical": 3, "failure": 2, "minor": 1, "style": 0, "alternative": 0}

QUESTIONS = ("everybody and everything it needs is there", "they do the right thing", "one is really on, in, under or around the other", "hands and bodies touch where they should", "sizes fit each other",
             "what belongs together stays together", "nobody is inside something or somebody else", "it isn't hidden by a caption, a thing or the edge", "it goes on from the shot before", "it can be understood without the words")
FAILS = ((0, re.compile(r"can't be seen|out of the picture|nobody is seen|is missing|isn't there|can't be drawn|left out", re.I)), (1, re.compile(r"nobody is seen doing|hardly moves|action isn't shown|wrong (?:action|person)|can't be drawn|left out", re.I)),
         (2, re.compile(r"isn't (?:on|in|under|above)|doesn't (?:wear|fall)|don't belong|are apart", re.I)), (3, re.compile(r"doesn't reach|aren't round|are apart|isn't (?:on|under)", re.I)), (4, re.compile(r"too small|too big|scale|giant|size", re.I)),
         (5, re.compile(r"are apart|isn't above|doesn't wear|there are two|second|duplicate|detached", re.I)), (6, re.compile(r"through the ceiling|goes through|inside (?:the|a|another)|stuck in", re.I)), (7, re.compile(r"hidden|covers|caption|out of the picture|too small|cut off", re.I)),
         (8, re.compile(r"there are two|before|again whole|continu|earlier", re.I)))


def when(n=SEEN):
    """The moments of a shot telling() is asked about, as shares of it."""
    return [round(OVER[0] + (OVER[1] - OVER[0]) * k / (n - 1), 3) for k in range(n)]


def telling(pictures, n=3):
    """The numbers of the n pictures that differ most, of all those a shot was seen in: how it starts, how it ends, and what happens in between, when it happens.
    Fixed moments fell between the jumps: in cartoon 56 Gus jumped and stomped, and the last check wrote "never jumps" (shots 23 and 33). The strip with the caption doesn't count, its words change all the time."""
    import cv2
    import numpy as np
    small, last = [], len(pictures) - 1
    if last < n or any(p is None for p in pictures):
        return [round(last * k / (n - 1)) for k in range(n)]
    for img in pictures:
        t = cv2.GaussianBlur(cv2.resize(img, (54, 96), interpolation=cv2.INTER_AREA), (0, 0), 1.2).astype(np.float32)
        small.append(np.concatenate([t[:50], t[69:]]))              # without the caption (export.STRIP)
    apart = lambda i, j: round(float(np.abs(small[i] - small[j]).mean()), 2)      # noqa: E731
    got = [0, last]
    while len(got) < n:
        got.append(max((i for i in range(last) if i not in got), key=lambda i: (min(apart(i, j) for j in got), -abs(i - last / 2))))
    return sorted(got)


def looks(files, n=3):
    """The n of a shot's drawn frames that tell most (telling)."""
    import cv2
    import numpy as np
    mine = [files[min(len(files) - 1, int(len(files) * u))] for u in when()] if files else []
    return [mine[k] for k in telling([cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_REDUCED_COLOR_8) for f in mine], n)] if mine else []


def checks(trouble, problems=()):
    """[True/False] for the ten questions. trouble = what was measured, problems = what the last look said (its rows for this shot)."""
    text = " ; ".join([trouble or "", *(p["what"] for p in problems)])
    out = [not rx.search(text) for _, rx in FAILS]
    return out + [not any(p["level"] == "major" for p in problems)]


def _bits(trouble):
    return [t.strip() for t in str(trouble or "").split(";") if t.strip()]


def _joined(x):
    """The relationships a shot shows."""
    return {(a["do"], a.get("who"), a.get("to")) for a in x.get("action") or [] if a["do"] in relations.VERBS or a["do"] in ("land on", "sit", "pile on")}


def worse(old, new):
    """What the new picture of a shot does wrong and the old one didn't ([] = nothing). Both come out of the rehearsal (make.rehearse)."""
    out = []
    kinds = lambda x: [t["kind"] for t in x["things"]] + [w["kind"] for w in x.get("world") or []]      # noqa: E731
    seats = lambda x: {k for k in kinds(x) if any(relations.same_kind(k, q) for q in kinds(x))}      # noqa: E731
    if seats(new) - seats(old):
        out.append("there are two of what was one: " + " and ".join(sorted(seats(new))))
    was, now = _bits(old.get("trouble")), _bits(new.get("trouble"))
    bare = lambda t: re.sub(r"[\d.]+", "", t)      # noqa: E731
    fresh = [t for t in now if bare(t) not in {bare(q) for q in was}]
    if len(now) > len(was) and fresh or fresh and not was:
        out += fresh[:2]
    lost = {c["who"] for c in old["cast"]} - {c["who"] for c in new["cast"]}
    from builder import basics
    named = set(basics._who(old)) & lost
    if named:
        out.append(f"{' and '.join(sorted(named))} is in the words and not in the picture any more")
    must = old.get("must") or {}
    gone = [w for w in must.get("people", []) if w in lost and w not in named]
    if gone:
        out.append(f"{' and '.join(gone)} has to be seen and isn't there any more")
    if old.get("action") and _joined(old) and not _joined(new):
        out.append("the relationship the words are about is gone: " + " and ".join(relations.still(a) or a["do"] for a in old["action"] if (a["do"], a.get("who"), a.get("to")) in _joined(old)))
    if new.get("skipped"):
        out.append("it can't be drawn as planned")
    return out


def refused(old, new):
    """The reasons that leave nothing to compare: it can't be drawn, somebody the words name is gone, or it's the same picture again. Everything else is decided by looking at both:
    in cartoon 29 good new pictures were thrown away because of what was only measured, and in 37 both tries at the last joke, a box that jingles, because a neighbor it doesn't need was gone."""
    out = [t for t in worse(old, new) if t == "it can't be drawn as planned" or t.endswith("not in the picture any more")]
    undone = perform.lacks(new, new.get("place") or "")
    if undone and perform.lacks(old, old.get("place") or ""):      # the fault it was sent back for is still in the plan: drawing that changes nothing
        out.append("the new plan doesn't perform the action either: " + undone[0])
    return out or (["it's the same picture again, so nothing about the cause changed"] if same(old, new) or _drawn_alike(old, new) else [])


def _drawn_alike(old, new):
    """Other words in the plan, and the very same drawing: four of the eight repairs of cartoon 57 were drawn, watched and compared for nothing."""
    from builder import stage
    if not all(isinstance(x.get("seconds"), (int, float)) and x.get("place") for x in (old, new)):
        return False
    order = lambda x: json.dumps(stage.order(x, x["place"], bool(x.get("night")), x["seconds"], "x", seed=1), sort_keys=True, default=str)      # noqa: E731
    try:
        return order(old) == order(new)
    except Exception:                                               # it's only to save time: the pictures decide
        return False


def same(old, new):
    """Is the new plan really the old one? Drawing it again would cost time and change nothing."""
    look = lambda x: [x.get(k) or [] for k in ("camera", "cast", "action", "things")]      # noqa: E731
    return look(old) == look(new)


def nth(script, n):
    """(the scene, the index) of a script's n-th shot, from 1."""
    for s in script["scenes"]:
        if n <= len(s["shots"]):
            return s, n - 1
        n -= len(s["shots"])
    raise IndexError(n)


def keep(folder, numbers):
    """Puts the frames of these shots aside before they're drawn again. Returns the numbers that were there."""
    out = []
    shutil.rmtree(folder / "before", ignore_errors=True)
    for n in numbers:
        src = folder / "shots" / f"{n - 1:03d}"
        if (src / "drawn.json").exists():
            shutil.copytree(src, folder / "before" / src.name)
            out.append(n)
    return out


def before(folder, numbers):
    """{shot number: three old pictures}, to look at next to the new ones."""
    out = {}
    for n in numbers:
        f = sorted((folder / "before" / f"{n - 1:03d}").glob("f*.jpg"))
        if f:
            out[n] = looks(f)
    return out


def _bad(row):
    """How bad the worst thing about a picture is, 0 to 3."""
    return max([SEVERE.get(p.get("weight"), 2 if p.get("level") == "major" else 1) for p in row["problems"]] or [0])


STILL = "clearer than the first one, but not repaired: "


def decide(r, big=False):
    """(does the new picture stay, why, the old score, the new score) from a comparison (check.compare). None = nobody could tell, so the old one stays."""
    if not r:
        return False, "the two pictures couldn't be compared, so the first one stays", None, None
    was, now = audit.score(r["old"]["audit"], big), audit.score(r["new"]["audit"], big)
    text = lambda x: "; ".join(p["what"] for p in x["problems"] if p["what"])[:160]      # noqa: E731
    if r["better"] != "new":
        return False, ("the first picture tells it better" if r["better"] == "old" else "it's no clearer than the first one") + (f": {r['why']}" if r["why"] else ""), was, now
    if _bad(r["new"]) > _bad(r["old"]):
        return False, "it brings a worse mistake: " + (text(r["new"]) or "the action is lost"), was, now
    lost = audit.drop(r["old"]["audit"], r["new"]["audit"])
    if lost and _bad(r["new"]) >= _bad(r["old"]):               # better at one thing and much worse at another is no repair
        return False, "it got much worse: " + " and ".join(audit.SAID[k] for k in lost), was, now
    if now < was - .5:
        return False, f"its marks are lower ({now:g} instead of {was:g})", was, now
    if _bad(r["new"]) > 1:                                          # better, and still not what the words tell: it stays, but nobody calls it repaired
        return True, STILL + (text(r["new"]) or "the action still can't be seen"), was, now
    return True, r["why"] or "it shows its words better", was, now


def settle(folder, script, old, seen, turn=1):
    """(script, {shot number: (stays, why, old score, new score)}) after a comparison. old = {number: the shot as it was}. A new picture that isn't better goes: the old one comes back, frames and all."""
    out = {}
    for k, shot in old.items():
        n = int(k)
        s, i = nth(script, n)
        out[n] = decide(seen.get(n), bool(shot.get("big")))
        src, dst = folder / "before" / f"{n - 1:03d}", folder / "shots" / f"{n - 1:03d}"
        if out[n][0]:
            continue
        if not (src / "drawn.json").exists():
            out[n] = (True, "the first picture is gone, so there's nothing to go back to", *out[n][2:])
            continue
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(src, dst)
        s["shots"][i] = shot
    return script, out


# ------------------------------------------------------------------------------------------ the list of repairs
def strip(folder, n, turn, which):
    """One small picture of a shot's three moments, kept for whoever wants to see what was repaired. Its path inside the video's folder, or None."""
    import cv2
    import numpy as np
    src = folder / ("before" if which == "before" else "shots") / f"{n - 1:03d}"
    f = sorted(src.glob("f*.jpg"))
    pics = [cv2.imdecode(np.fromfile(str(q), np.uint8), cv2.IMREAD_COLOR) for q in looks(f)]
    if not pics or any(p is None for p in pics):
        return None
    out = folder / "repairs" / f"shot-{n:03d}-try-{turn}-{which}.jpg"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(cv2.imencode(".jpg", np.hstack([cv2.resize(p, (360, 640), interpolation=cv2.INTER_AREA) for p in pics]), [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes())
    return f"repairs/{out.name}"


def note(shot, n, turn, failure, cause, told, new=None, why=None):
    """A line on the list, from the moment a repair is planned. why = it was refused before it was drawn."""
    from builder import stage
    return {"shot": n, "try": turn, "words": shot["say"], "was": shot.get("shows") or "", "failure": failure[:300], "cause": cause, "instruction": told[:600], "plan": stage.text(new)[:300] if new else "",
            "decision": "refused" if why else "drawn", "reason": why or "", "old_score": None, "new_score": None, "before": None, "after": None, "in_video": False}


def decided(rows, turn, out):
    """The list with what was decided about the pictures of this round."""
    return [dict(r, decision="accepted" if out[r["shot"]][0] else "rejected", reason=out[r["shot"]][1], old_score=out[r["shot"]][2], new_score=out[r["shot"]][3]) if r["try"] == turn and r["decision"] == "drawn" and r["shot"] in out else r for r in rows]


def closed(rows, folder, stamps, film):
    """The list held against the finished video: a repair counts only when its picture is really in it. stamps = the shots' pictures now, film = export.verify()."""
    out = []
    last = {}
    for r in rows:
        if r["decision"] == "accepted":
            last[r["shot"]] = r["try"]
    for r in rows:
        there = bool((film.get("shots") or {}).get(str(r["shot"])))
        if r["decision"] == "accepted":
            if last[r["shot"]] != r["try"]:
                r = dict(r, decision="replaced", reason="a later try is better still", in_video=False)
            elif there:
                r = dict(r, in_video=True, stamp=stamps.get(r["shot"]))
            else:
                r = dict(r, decision="lost", reason="it was better, but it isn't in the finished video", in_video=False)
        elif r["decision"] == "drawn":                          # it was never compared: that's never a success
            r = dict(r, decision="unchecked", reason="it was drawn, but nobody compared it with the first one")
        out.append(r)
    return out


def report(video_id):
    """How the finished cartoon turned out, shot by shot: what it was meant to show against what is seen."""
    meta = db.video(video_id)["meta"]
    shots, look, first = meta.get("shots") or [], meta.get("look") or {}, meta.get("first_look") or {}
    probs, measured = look.get("problems") or [], (meta.get("rehearsal") or {}).get("actions") or {}
    rows, passed = [], 0
    for n, s in enumerate(shots, 1):
        mine = [p for p in probs if p["shot"] == n]
        trouble = measured.get(str(n), "")
        big = bool(s.get("big") or [p for p in s.get("plan") or []])
        ok = not any(p["level"] == "major" for p in mine)
        passed += ok
        if ok and not mine and not trouble and not s.get("skipped"):
            continue
        text = "; ".join([p["what"] for p in mine] + _bits(trouble))
        rows.append({"shot": n, "words": s["say"], "meant": s.get("joke") or s.get("shows") or "", "ok": ok, "important": big, "wrong": text[:300], "kind": diagnose.sort(text) if text else "", "no": [q for q, yes in zip(QUESTIONS, checks(trouble, mine)) if not yes] if big else [],
                     **({"skipped": s["skipped"]} if s.get("skipped") else {})})
    jokes = (meta.get("drawable") or {}).get("jokes") or []
    listed, film = (meta.get("repairs") or {}).get("rows") or [], meta.get("export") or {}
    big = [(n, s) for n, s in enumerate(shots, 1) if s.get("joke")]
    unclear = {n for n, _ in big if any(p["shot"] == n and p["level"] == "major" for p in probs) or ((look.get("audit") or {}).get(str(n)) or {"marks": {"comedy": 10}})["marks"]["comedy"] < audit.GOOD}
    fixed = meta.get("repairs") or {}
    preview = meta.get("preview") or {}
    out = {"shots": len(shots), "passed": passed, "failed": len(shots) - passed, "score": look.get("score"), "score_before": first.get("score"),
           "repaired": len(fixed.get("tried") or []) or (0 if meta.get("repaired") in (None, [0]) else len(meta["repaired"])), "accepted": fixed.get("accepted") or [], "rejected": fixed.get("rejected") or [], "why": fixed.get("why") or {},
           "replanned": len(preview.get("wrong") or {}) if preview.get("changed") else 0, "skipped": [{"shot": n, "what": s["skipped"]} for n, s in enumerate(shots, 1) if s.get("skipped")],
           "substituted": [{"words": j["words"], "how": j.get("shows") or "", "state": j["state"]} for j in jokes if j["state"] in ("simpler", "reworded")], "open_jokes": [{"words": j["words"], "wrong": j.get("wrong") or "", "kind": j.get("fault") or ""} for j in jokes if j["state"] in ("open", "untested")],
           "marks": look.get("marks") or {}, "marks_before": first.get("marks") or {}, "beats": len((meta.get("beats") or {}).get("beats") or []), "problems": rows, "places": places(shots), "learn_calls": int(meta.get("learn_calls") or 0),
           "looked": look.get("looked"), "critical": sum(p.get("weight") == "critical" for p in probs), "minor": sum(p["level"] != "major" for p in probs), "jokes": len(big), "jokes_shown": len(big) - len(unclear),
           "unclear": [{"shot": n, "joke": s["joke"], "words": s["say"]} for n, s in big if n in unclear], "arc": look.get("arc") or {}, "breaks": [{"shot": p["shot"], "what": p["what"], "level": p["level"]} for p in probs if p.get("fault") in ("continuity", "place")],
           "repairs": listed, "export": film, "performed": performed(shots, look, listed)}
    db.merge_meta(video_id, report=out)
    try:
        written(out, video_dir(video_id), db.video(video_id)["title"])
    except OSError as e:
        db.log(f"The report couldn't be written down: {e}")
    return out


def performed(shots, look, repairs):
    """Was every action the story tells really performed, and if not, where it was lost on its way into the video (Connor, 2026-12-28: "distinguish between a failure to generate a good scene and a
    failure to retain the good scene in the final video"). {"told", "done", "rows": [{"shot", "words", "deed", "kind", "lost", "why"}]}"""
    kinds, no, rows, count = (look.get("actions") or {}).get("kinds") or {}, (look.get("actions") or {}).get("failed") or {}, [], 0
    probs = look.get("problems") or []
    for n, s in enumerate(shots, 1):
        deed = (s.get("asks") or {}).get("must_happen") or "; ".join(p["action"] for p in s.get("plan") or [] if "action" in p)
        if not deed:
            continue
        count += 1
        broken = [p["what"] for p in probs if p["shot"] == n and p["level"] == "major" and p.get("fault") != "continuity"]
        kind = kinds.get(str(n)) or ("missing action" if broken and not no.get(str(n)) else "")
        if not broken:
            continue
        mine = [r for r in repairs if r["shot"] == n]
        lost = ("in the export: a better picture was accepted and isn't in the video" if any(r["decision"] == "lost" for r in mine) else
                "in the plan: it asked for something that can't be drawn" if s.get("refused") else "in the plan: nobody was told to do it" if s.get("lacks") or not any("action" in p for p in s.get("plan") or []) else
                "before the drawing: it couldn't be drawn as planned" if s.get("skipped") else "in the framing: it happens, but it can't be seen well" if kind == "poor camera framing" else "in the drawing: it was planned, and the picture doesn't show it")
        tried = "; ".join(f"try {r['try']} {r['decision']}: {r['reason']}" for r in mine)
        rows.append({"shot": n, "words": s["say"], "deed": deed[:200], "kind": kind, "lost": lost, "why": "; ".join([*broken, *(r["why"] for r in s.get("refused") or []), *((s.get("lacks") or [])[:1] if not s.get("refused") else [])])[:400], "repairs": tried[:400]})
    return {"told": count, "done": count - len(rows), "rows": rows}


def written(r, folder, title):
    """The report as a page of plain words beside the video: picture-report.txt."""
    kept = [x for x in r["repairs"] if x["decision"] == "accepted" and x["in_video"]]
    film, out = r["export"], [f"PICTURE REPORT: {title}", ""]
    out += [f"Shots: {r['shots']}", f"Looked at in the finished video: {r['looked'] if r['looked'] is not None else 'not counted'}", f"Passed: {r['passed']}", f"Failed: {r['failed']} (the story or a joke is lost in {r['critical']})", f"Small flaws: {r['minor']}",
            f"Pictures as a whole: {r['score']}/10" + (f", {r['score_before']}/10 before the repairs" if r["score_before"] is not None else ""), "",
            f"Repairs tried: {len(r['repairs'])}, in the finished video: {len(kept)}, not used: {len(r['repairs']) - len(kept)}"]
    for x in r["repairs"]:
        marks = f" (marks {x['old_score']:g} before, {x['new_score']:g} after)" if x["old_score"] is not None and x["new_score"] is not None else ""
        out += [f"  Shot {x['shot']}, try {x['try']}: \"{x['words']}\"", f"    Wrong: {x['failure']} [{x['cause']}]", f"    {x['decision'].capitalize()}{marks}: {x['reason']}"] + ([f"    Pictures: {x['before']} and {x['after']}"] if x["before"] and x["after"] else [])
    if r.get("performed"):
        done = r["performed"]
        out += ["", f"Actions the story tells: {done['told']}, really performed in the finished video: {done['done']}"]
        for x in done["rows"]:
            out += [f"  Shot {x['shot']}: \"{x['words']}\"", f"    Should be done: {x['deed']}", f"    {(x['kind'] or 'not shown').capitalize()}, lost {x['lost']}", f"    Seen: {x['why']}"] + ([f"    Repairs: {x['repairs']}"] if x["repairs"] else [])
    out += ["", f"Important jokes: {r['jokes']}, clearly shown: {r['jokes_shown']}"] + [f"  Not clear: shot {j['shot']}, \"{j['words']}\": {j['joke']}" for j in r["unclear"]]
    if r["arc"]:
        out.append("  " + ", ".join(f"{name}: {'seen' if r['arc'][k] else 'not seen'}" for k, name in (("premise", "the problem at the start"), ("escalation", "it gets worse"), ("payoff", "the ending's payoff")) if k in r["arc"]))
    out += ["", f"Things that don't go on from the shots before: {len(r['breaks'])}"] + [f"  Shot {b['shot']}: {b['what']}" for b in r["breaks"]]
    if film:
        out += ["", "The exported video: " + ("every picture in it is the approved one, in order and on time" if film["ok"] else "something is wrong with it")] + [f"  {p}" for p in film["problems"]]
        out += [f"  {film['width']}x{film['height']}, {film['fps']:g} pictures a second, {film['seconds']:g} s" + (f", {film['captions']:.0%} of the words on screen" if film.get("captions") is not None else "")]
    out += ["", "Still wrong:"] + ([f"  Shot {p['shot']}: {p['wrong']}" for p in r["problems"] if not p["ok"]] or ["  nothing important"])
    (folder / "picture-report.txt").write_text("\n".join(out) + "\n", encoding="utf-8")


def places(shots):
    """{"most": the longest row of shots in one place, "of": how many places}."""
    longest = row = 0
    for a, b in zip([{"place": None}, *shots], shots):
        row = row + 1 if a["place"] == b["place"] else 1
        longest = max(longest, row)
    return {"longest": longest, "different": len({s["place"] for s in shots})}


def told(r):
    """The report in plain words, for the log."""
    n = lambda k, one, many: f"{k} {one if k == 1 else many}"      # noqa: E731
    out = [f"{r['passed']} of {r['shots']} shots show what they should"]
    if (r.get("performed") or {}).get("told"):
        out.append(f"{r['performed']['done']} of {r['performed']['told']} actions of the story are really performed")
    if r["replanned"]:
        out.append(f"{n(r['replanned'], 'shot', 'shots')} got a new picture before drawing")
    if r["repaired"]:
        out.append(f"{n(r['repaired'], 'shot was', 'shots were')} repaired afterwards, {len(r['accepted'])} kept and {len(r['rejected'])} put back because the old picture was as good or better")
    if r.get("jokes"):
        out.append(f"{r['jokes_shown']} of {r['jokes']} important jokes are clearly shown" + (", not " + ", ".join(f"shot {j['shot']}" for j in r["unclear"]) if r["unclear"] else ""))
    if r.get("breaks"):
        out.append("it doesn't go on from the shot before in " + ", ".join(f"shot {b['shot']}" for b in r["breaks"][:6]))
    if r.get("export"):
        out.append("the exported video was held against the approved pictures: " + ("all of them are in it, in order and on time" if r["export"]["ok"] else "; ".join(r["export"]["problems"][:3])))
    if r.get("marks"):
        out.append("marks out of 10: " + ", ".join(f"{k} {v:g}" for k, v in r["marks"].items()))
    if r["why"] and r["rejected"]:
        out.append("why the old picture stayed: " + "; ".join(f"shot {n}: {t[:80]}" for n, t in list(r["why"].items())[:4]))
    if r["skipped"]:
        out.append("simpler pictures because the planned one couldn't be drawn: " + ", ".join(f"shot {s['shot']} ({s['what']})" for s in r["skipped"]))
    if r["substituted"]:
        out.append("big moments shown in another way: " + ", ".join(f"\"{s['words']}\"" for s in r["substituted"]))
    if r["open_jokes"]:
        out.append("big moments that still aren't clear: " + ", ".join(f"\"{s['words']}\"" for s in r["open_jokes"]))
    left = [p for p in r["problems"] if not p["ok"]]
    if left:
        out.append("still wrong: " + "; ".join(f"shot {p['shot']} ({p['kind']}): {p['wrong'][:90]}" for p in left[:5]))
    if r["score"] is not None:
        out.append(f"pictures {r['score']:g}/10" + (f" (was {r['score_before']:g})" if r["score_before"] is not None else ""))
    return ". ".join(t[0].upper() + t[1:] for t in out) + "."
