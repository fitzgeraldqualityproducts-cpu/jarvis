"""What a picture has to pass, whether a repair is really better, and the report on a finished cartoon.

checks()   ten questions about one shot, answered from what the rehearsal measured and what the last look saw
worse()    what a new picture for a shot does wrong that the old one didn't, before anything is drawn again
settle()   after the last look at old and new next to each other: which repairs stay; the others go back to how they were
report()   the whole cartoon: what was meant against what is seen, for the page and the log
No Claude calls."""
import re
import shutil

from builder import audit, db, diagnose, relations

QUESTIONS = ("everybody and everything it needs is there", "they do the right thing", "one is really on, in, under or around the other", "hands and bodies touch where they should", "sizes fit each other",
             "what belongs together stays together", "nobody is inside something or somebody else", "it isn't hidden by a caption, a thing or the edge", "it goes on from the shot before", "it can be understood without the words")
FAILS = ((0, re.compile(r"can't be seen|out of the picture|nobody is seen|is missing|isn't there|can't be drawn|left out", re.I)), (1, re.compile(r"nobody is seen doing|hardly moves|action isn't shown|wrong (?:action|person)|can't be drawn|left out", re.I)),
         (2, re.compile(r"isn't (?:on|in|under|above)|doesn't (?:wear|fall)|don't belong|are apart", re.I)), (3, re.compile(r"doesn't reach|aren't round|are apart|isn't (?:on|under)", re.I)), (4, re.compile(r"too small|too big|scale|giant|size", re.I)),
         (5, re.compile(r"are apart|isn't above|doesn't wear|there are two|second|duplicate|detached", re.I)), (6, re.compile(r"through the ceiling|goes through|inside (?:the|a|another)|stuck in", re.I)), (7, re.compile(r"hidden|covers|caption|out of the picture|too small|cut off", re.I)),
         (8, re.compile(r"there are two|before|again whole|continu|earlier", re.I)))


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
            out[n] = [f[min(len(f) - 1, int(len(f) * u))] for u in (.12, .5, .92)]
    return out


def settle(folder, script, meta, seen):
    """(script, seen, accepted, rejected) after the last look. A repair stays only when it's clearly better; else its old picture comes back, frames and all."""
    old, rows = meta.get("before") or {}, {r["shot"]: r for r in seen.get("repairs") or []}
    good, bad, why = [], [], {}
    was, now = ((meta.get("first_look") or {}).get("audit") or {}), seen.get("audit") or {}
    first = (meta.get("first_look") or {}).get("problems") or []
    count = lambda ps, n: sum(1 if p["level"] == "major" else .3 for p in ps if p["shot"] == n)      # noqa: E731
    for k, shot in old.items():
        n, r = int(k), rows.get(int(k))
        fixed = r["better"] and not (r["new"] and r.get("serious", True)) if r else count(seen["problems"], n) < count(first, n)      # nobody compared them: fewer errors than before
        worse_in = audit.drop(was.get(str(n)), now.get(str(n)))
        if fixed and worse_in:                                      # better at one thing and much worse at another is no repair
            fixed = False
        if fixed:
            good.append(n)
            continue
        src, dst = folder / "before" / f"{n - 1:03d}", folder / "shots" / f"{n - 1:03d}"
        if not (src / "drawn.json").exists():
            good.append(n)                                          # there's nothing to go back to
            continue
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(src, dst)
        s, i = nth(script, n)
        s["shots"][i] = shot
        bad.append(n)
        why[str(n)] = ("; ".join(r["new"])[:200] if r and r["new"] else "it got worse: " + ", ".join(worse_in) if worse_in else "it wasn't better than the old one") if r or worse_in else "it had as many faults as before"
    if bad:
        if not good:
            seen = dict(meta.get("first_look") or seen, repairs=seen.get("repairs") or [])
        else:
            probs = [p for p in seen["problems"] if p["shot"] not in bad] + [p for p in first if p["shot"] in bad]
            marks = {**{n: r for n, r in now.items() if int(n) not in bad}, **{str(n): was[str(n)] for n in bad if str(n) in was}}
            seen = dict(seen, **({"audit": marks, "marks": audit.average(marks)} if marks else {}), problems=probs, ok=seen["score"] >= 6 and sum(p["level"] == "major" for p in probs) <= 1)
    return script, dict(seen, put_back=why), sorted(good), sorted(bad)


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
    fixed = meta.get("repairs") or {}
    preview = meta.get("preview") or {}
    out = {"shots": len(shots), "passed": passed, "failed": len(shots) - passed, "score": look.get("score"), "score_before": first.get("score"),
           "repaired": len(fixed.get("tried") or []) or (0 if meta.get("repaired") in (None, [0]) else len(meta["repaired"])), "accepted": fixed.get("accepted") or [], "rejected": fixed.get("rejected") or [], "why": fixed.get("why") or {},
           "replanned": len(preview.get("wrong") or {}) if preview.get("changed") else 0, "skipped": [{"shot": n, "what": s["skipped"]} for n, s in enumerate(shots, 1) if s.get("skipped")],
           "substituted": [{"words": j["words"], "how": j.get("shows") or "", "state": j["state"]} for j in jokes if j["state"] in ("simpler", "reworded")], "open_jokes": [{"words": j["words"], "wrong": j.get("wrong") or "", "kind": j.get("fault") or ""} for j in jokes if j["state"] in ("open", "untested")],
           "marks": look.get("marks") or {}, "marks_before": first.get("marks") or {}, "beats": len((meta.get("beats") or {}).get("beats") or []), "problems": rows, "places": places(shots), "learn_calls": int(meta.get("learn_calls") or 0)}
    db.merge_meta(video_id, report=out)
    return out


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
    if r["replanned"]:
        out.append(f"{n(r['replanned'], 'shot', 'shots')} got a new picture before drawing")
    if r["repaired"]:
        out.append(f"{n(r['repaired'], 'shot was', 'shots were')} repaired afterwards, {len(r['accepted'])} kept and {len(r['rejected'])} put back because the old picture was as good or better")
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
