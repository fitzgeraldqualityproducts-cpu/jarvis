"""The practice exam: the same shots of past cartoons, planned and looked at through the camera again, in minutes instead of a whole new cartoon (Connor's pick, 2026-12-28).

Until now every drawing fix was tried on a new cartoon: an hour and a half, some 36 Claude calls, and another story each time, so nobody could tell whether the fix had helped or the story had
been easier. The exam keeps the stories still. builder/exam/*.json are finished cartoons as they were planned (the script's shots and how long each one lasted). Every run takes them the
way a cartoon is made (make.timeline, make.rehearse, stage.order), draws its quick test pictures (preview.stills), has them looked at the way a cartoon's are (preview.look), and counts:

    performed   of the shots in which somebody has to do something: is it seen being done
    clean       of all shots: nothing else a viewer would notice (hidden or cut-off people, wrong spot or size, under the caption, a thing that isn't there)
    big jokes   of the shots a story stands on: both of the above

Connor, 2026-12-28: "the small glitches bother me a lot and the big joke is also a concern". So a shot with the right action and a glitch still fails, and the counts stand side by side.
What the rehearsal measures by code (a hand that doesn't reach, a face out of the picture) is nearly always put right by the rehearsal itself: on the first run code alone passed 83 of 85 shots of
cartoons in which the last check had failed four in ten. What goes wrong is what only eyes see. So the pictures are looked at by Claude, 24 shots a call: about 6 calls for all of it, against
some 36 and an hour and a half for a new cartoon. Its marks differ a little from look to look, so one shot changing sides says little; the counts and compare() say more.
--no-look draws the sheets only, for a person (or a coding session without Jarvis's Claude) to look at.

--fresh has today's shot planner plan the same words again first (two or three more calls a cartoon). The plain exam replays the old plans, so it shows what a fix does to pictures that were
planned before it and says nothing about a new action the planner has to choose: on 2026-12-28 a fix that added actions moved it by 5 shots of 126. With --fresh the cuts fall elsewhere each
time, so only the counts are compared, not shot against shot, and its results are kept apart from the plain exam's (folder exam-fresh).

    python -m builder.exam [folder] [--fresh] [--no-look] [--only 33,37] [--twice]
    python -m builder.exam ... --resume            goes on where a run of the same kind stopped in the last day: finished cartoons keep their results, a plan that was made is used
    python -m builder.exam --fresh --kept          the plans of the last --fresh run, drawn and looked at with today's code
                                                   (a shot whose test pictures came out the same as when it was last looked at keeps that verdict: fewer calls and none of
                                                   the look's own wobble; --look-all looks at every shot again)
    python -m builder.exam --fresh --full          the same pictures looked at a second time, against each shot's long description ("full") in place of its one act ("deed")
    python -m builder.exam --board [--fresh]

THE SCOREBOARD (Connor's pick, 2026-12-30): every run with a look at all the cartoons is kept as one line in history.jsonl beside its results, with the day and the code it ran on, and --board
prints them one under the other. A fix counts when the board goes up, not when one new cartoon with another story happened to come out better. --twice has the same pictures looked at a
second time and says how many shots changed sides between the two looks: a difference between two runs that is no bigger than that is the look's own wobble, not a gain.

Never run while a cartoon is being made: it uses Blender like a cartoon does."""
import json
import sys
from pathlib import Path

CASES = Path(__file__).parent / "exam"
PART = 24                       # shots looked at in one call, as check.PART
DEED = ("acting", "plan", "character", "asset", "relationship")     # kinds of mistake (diagnose.KINDS) that mean it wasn't done; the others are how it's shown


def cases(only=None):
    """[(name, script, [seconds of each shot])]"""
    out = []
    for f in sorted(CASES.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not only or f.stem in only or str(d.get("cartoon")) in only:
            out.append((f.stem, {"title": d["title"], "scenes": d["scenes"]}, d["seconds"]))
    return out


def said(script, seconds):
    """A voice for make.timeline with every shot as long as it was: its words evenly through it."""
    words, t = [], 0.0
    for x, sec in zip((x for s in script["scenes"] for x in s["shots"]), seconds):
        ws = x["say"].split() or ["."]
        words += [(round(t + i * sec / len(ws), 3), round(t + (i + 1) * sec / len(ws), 3), w) for i, w in enumerate(ws)]
        t += sec
    return {"words": words, "seconds": round(t, 3)}


def unknown(x, walled=True):
    """What this computer has no drawing for in a planned shot (a place or thing the cartoon learned on the PC), or "". Such a shot is left out: it would only test what isn't here.
    A door, a window and a wall are no drawings of their own: they are the wall behind the people (action.WALLED), so every computer has them. The first scoreboard run left 12 shots
    out for "door" (2026-12-31); walled=False is that old way, kept to count the same shots both ways."""
    from builder import action, stage
    if x["place"] not in stage.places():
        return f"the place \"{x['place']}\""
    known = {*stage.THINGS, *stage.HOLDS, *stage.OBJECTS, *stage.learned("thing"), *(action.WALLED if walled else ())}
    named = [t["kind"] for t in x.get("things") or []] + [c["holds"] for c in x.get("cast") or [] if c.get("holds")] + [w["kind"] for w in x.get("world") or []]
    return next((f"the thing \"{k}\"" for k in named if k not in known), "")


def shots(script, seconds, fps=15, planned=None):
    """The shots as a cartoon's are made. planned = another shot plan of the same words (replanned), timed by the voice of the old one."""
    from builder import make
    return make.timeline(planned or script, said(script, seconds), fps)


def replanned(script, beat=print):
    """The same words, cut into shots again by today's planner, with the lists, the report card and the lessons it has now. Two or three Claude calls; nothing new is learned to draw for it."""
    from builder import beats, db, write
    p = db.project(db.one("SELECT id FROM projects ORDER BY id LIMIT 1")["id"])
    story = " ".join(x["say"] for s in script["scenes"] for x in s["shots"])
    sheet = beats.plan(None, story, (), beat, write.MODEL)
    new = write.shots(p, script["title"], story, None, beat, None, (), sheet, learn_new=False)
    if [w for s in new["scenes"] for x in s["shots"] for w in x["say"].split()] != story.split():
        raise RuntimeError("the new plan doesn't say the same words")
    return new


def asks(x):
    """Does somebody have to DO something in this shot?"""
    from builder import openhand
    return openhand.done(x) or bool([a for a in x.get("action") or [] if not a.get("kept")]) or bool(x.get("deed") and x.get("kind") in ("action", "consequence", "problem"))


def judge(x, wrong="", fault="", failed=""):
    """{"performed": [why not], "clean": [glitches]} for one shot as it would be drawn now. wrong, fault = what whoever looked at its pictures said; failed = why it couldn't be drawn."""
    undone, glitches = [], []
    if failed:
        return {"performed": [f"it can't be drawn: {failed}"] if asks(x) else [], "clean": [f"it can't be drawn: {failed}"]}
    for t in str(x.get("trouble") or "").split("; "):               # what the rehearsal measured and couldn't put right
        if t:
            said = t.startswith("nobody is seen doing it")           # the words tell a deed, whether or not anybody planned one
            (undone if said or asks(x) and (t.startswith("it can't be drawn as planned") or "reach" in t or "when it happens" in t) else glitches).append(t)
    if wrong:
        (undone if asks(x) and fault in DEED else glitches).append(wrong)
    return {"performed": list(dict.fromkeys(undone)), "clean": list(dict.fromkeys(glitches))}


def commit():
    """The code this runs on, as git names it, or ""."""
    import subprocess
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=Path(__file__).parent, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def keep(folder, out, when=None):
    """One line on the scoreboard for a whole run somebody looked at. Runs of some cartoons only, or without a look, would stand beside numbers they can't be held against."""
    import datetime
    if not out.get("looked") or out.get("only"):
        return None
    line = {"when": when or datetime.datetime.now().isoformat(timespec="minutes"), "commit": commit(), "fresh": bool(out.get("fresh")), **({"kept": True} if out.get("kept") else {}), "counts": out["counts"], **({"counts_as_before": out["counts_as_before"]} if out.get("counts_as_before") else {}),
            "left": sum("left" in r for r in out["rows"]), **({"wobble": {k: out["wobble"][k] for k in ("flipped", "shots")}} if out.get("wobble") else {})}
    with (Path(folder) / "history.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    return line


def history(folder):
    f = Path(folder) / "history.jsonl"
    out = []
    for row in f.read_text(encoding="utf-8").splitlines() if f.exists() else []:
        try:
            out.append(json.loads(row))
        except ValueError:                                          # a line cut short by a crash doesn't hide the others
            continue
    return out


def board(rows):
    """The scoreboard in plain words: one run a line, oldest first, and what the last one did against the one before."""
    if not rows:
        return "No exam has been kept yet. Run: python -m builder.exam"
    share = lambda c, k: f"{c[k][0]} of {c[k][1]}"      # noqa: E731
    lines = ["SCOREBOARD" + (", planned afresh" if rows[-1].get("fresh") else "") + ": the same past cartoons after every change", ""]
    for r in rows:
        c = r["counts"]
        lines.append(f"{r['when'][:16].replace('T', ' ')}  {r.get('commit') or '?':8}  nothing wrong {share(c, 'both'):11}  actions {share(c, 'performed'):10}  no glitch {share(c, 'clean'):11}  big jokes {share(c, 'big')}"
                     + ("  (same plans as the line above)" if r.get("kept") else "") + (f"  (the look's wobble: {r['wobble']['flipped']} of {r['wobble']['shots']} shots)" if r.get("wobble") else ""))
    if len(rows) > 1:
        a, b = rows[-2]["counts"], rows[-1]["counts"]
        step = b["both"][0] - a["both"][0]
        wobble = next((r["wobble"]["flipped"] for r in reversed(rows) if r.get("wobble")), None)
        same = a["both"][1] == b["both"][1]
        lines += ["", f"Last change: {'+' if step > 0 else ''}{step} shots with nothing wrong." + ("" if same else " The two runs didn't count the same shots, so that says little.")
                  + (f" The look alone moves {wobble} shots between two looks at the same pictures, so " + ("that's a real step." if abs(step) > wobble else "that's within its wobble: not proven either way.") if wobble is not None and same else
                     " How much the look wobbles hasn't been measured yet (--twice)." if same else "")]
    return "\n".join(lines)


def flips(first, second):
    """How many shots change sides between two looks at the same pictures, and which: {"flipped", "shots", "which": [[cartoon, shot, what the first look said, the second]]}."""
    passed = lambda r: not r["performed"] and not r["clean"]      # noqa: E731
    a = {(r["case"], r["shot"]): passed(r) for r in first if "left" not in r}
    b = {(r["case"], r["shot"]): passed(r) for r in second if "left" not in r}
    both = a.keys() & b.keys()
    said = lambda rs: {(r["case"], r["shot"]): "; ".join(r["performed"] + r["clean"]) or "nothing wrong" for r in rs}      # noqa: E731
    one, two = said(first), said(second)
    which = [[k[0], k[1], one[k], two[k]] for k in sorted(both, key=lambda k: (str(k[0]), k[1])) if a[k] != b[k]]
    return {"flipped": len(which), "shots": len(both), "which": which}


SMALL = (96, 170)                # a test picture made small to compare it with the one that was looked at
MOVED = (12, 5)                 # a still is another one when 5 of its small points differ by more than 12 of 255: a tear or a key in a hand is that small, and an unchanged drawing comes out the same to the pixel


def thumb(files):
    """The test pictures of one shot as one small grey picture, or None."""
    import cv2
    import numpy as np
    got = [cv2.imread(str(f), cv2.IMREAD_GRAYSCALE) for f in files]
    if not got or any(g is None for g in got):
        return None
    return np.concatenate([cv2.resize(g, SMALL, interpolation=cv2.INTER_AREA) for g in got], axis=1)


def same(a, b):
    """Whether two small pictures show the same drawing: the same size, and in no still more than a few points that moved."""
    import numpy as np
    if a is None or b is None or a.shape != b.shape:
        return False
    far = np.abs(a.astype(np.int16) - b.astype(np.int16)) > MOVED[0]
    return all(int(far[:, k:k + SMALL[0]].sum()) < MOVED[1] for k in range(0, far.shape[1], SMALL[0]))      # still by still


def seen(work):
    """{shot number: small picture} of the pictures the last look saw for this cartoon."""
    import numpy as np
    try:
        with np.load(work / "looked.npz") as z:
            return {int(k): z[k] for k in z.files}
    except (OSError, ValueError):
        return {}


def _part(folder, key):
    """What a run that stopped half way had finished, when it was the same kind of run in the last day: {"key", "when", "planned": [cases], "done": {case: {"rows", "again"}}}; else a new, empty one."""
    import time
    try:
        got = json.loads((Path(folder) / "exam-part.json").read_text(encoding="utf-8"))
        if got.get("key") == key and time.time() - float(got.get("when") or 0) < 86400:
            return got
    except (OSError, ValueError):
        pass
    return {"key": key, "when": time.time(), "planned": [], "done": {}}


def run(folder, only=None, look=True, beat=print, fresh=False, twice=False, kept=False, full=False, all_again=False, resume=False):
    """Takes the exam. Returns {"rows": [...], "counts": {...}, "looked": bool} and writes it to folder/exam.json (the run before becomes exam-before.json)."""
    from builder import ask, make, preview
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rows, sheets, again_rows = [], [], []
    try:                                                            # the run before: with the kept plans, a shot whose pictures didn't change keeps what was said about it
        was = json.loads((folder / "exam.json").read_text(encoding="utf-8"))
        last = {(r["case"], r["shot"]): r for r in was["rows"] if "left" not in r} if was.get("looked") and was.get("fresh") else {}
    except (OSError, ValueError, KeyError):
        last = {}
    reuse = bool(fresh and kept and look and not twice and not full and not all_again)
    key = [bool(look), bool(fresh), bool(kept), bool(twice), bool(full), sorted(only) if only else None]
    part = _part(folder, key) if resume else {"key": key, "when": __import__("time").time(), "planned": [], "done": {}}      # every finished cartoon is written down at once: a run that stops keeps what it paid for
    taken = []
    for name, script, seconds in cases(only):
        if name in part["done"]:                                    # finished before the run stopped: not planned, drawn or looked at again
            beat(f"Exam: {script['title']} was finished before the run stopped")
            rows += part["done"][name]["rows"]
            again_rows += part["done"][name]["again"]
            taken.append(name)
            continue
        first, first_again = len(rows), len(again_rows)
        beat(f"Exam: {script['title']}")
        work = folder / name
        work.mkdir(parents=True, exist_ok=True)
        again = None
        if fresh and kept:                                          # the last fresh run's plans once more: a drawing fix is tried on the very same shots, with no luck of a new plan
            try:
                again = json.loads((work / "fresh-plan.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raise RuntimeError(f"there is no kept plan for {name} yet: run the exam with --fresh once, without --kept") from None
            beat("Exam: its shots as they were planned last time")
        elif fresh and name in part["planned"] and (work / "fresh-plan.json").exists():      # planned in the run that stopped: that plan is paid for
            beat("Exam: its shots as the stopped run planned them")
            again = json.loads((work / "fresh-plan.json").read_text(encoding="utf-8"))
        elif fresh:
            beat("Exam: planning its shots again")
            again = replanned(script, beat)
            (work / "fresh-plan.json").write_text(json.dumps(again), encoding="utf-8")
            part["planned"] = [*part["planned"], name]
            (folder / "exam-part.json").write_text(json.dumps(part), encoding="utf-8")
        planned = shots(script, seconds, planned=again)
        left = {i: why for i, x in enumerate(planned) if (why := unknown(x))}
        here = [i for i in range(len(planned)) if i not in left]
        fixed, _ = make.rehearse([planned[i] for i in here], work)
        (work / "orders.json").write_text(json.dumps([{"shot": i + 1, "say": planned[i]["say"], **{k: v for k, v in x.items() if k in ("place", "cast", "action", "things", "world", "camera", "fix", "caption_y", "trouble")}}
                                                      for i, x in zip(here, fixed)], indent=1, default=str), encoding="utf-8")      # what was asked of the drawing, shot by shot
        files, failed = preview.stills(fixed, work, beat)
        pictures = {n: f for n, f in enumerate(files, 1) if f}
        wrong, faults, numbers = {}, {}, sorted(pictures)
        small = {n: thumb(pictures[n]) for n in numbers} if look else {}
        before = seen(work) if reuse else {}
        still = {n for n in numbers if (name, here[n - 1] + 1) in last and same(small[n], before.get(here[n - 1] + 1))}      # drawn as it was when it was last looked at
        numbers = [n for n in numbers if n not in still]
        if look:
            for k in range(0, len(numbers), PART):
                if not ask.room()[0]:
                    raise RuntimeError("today's Claude calls ran out in the middle of the exam: run it again tomorrow, or with --no-look")
                beat(f"Exam: looking at shots {k + 1} to {min(k + PART, len(numbers))}")
                w, _, f = preview.look(fixed, {n: pictures[n] for n in numbers[k:k + PART]}, work, f"exam-{k // PART + 1}")
                wrong.update(w), faults.update(f)
            import numpy as np
            np.savez_compressed(work / "looked.npz", **{str(n): g for n, g in {**before, **{here[n - 1] + 1: small[n] for n in numbers}}.items() if g is not None})      # an unchanged shot keeps the picture it was judged on, so small steps can't add up unseen
        else:
            sheets += preview.sheets(pictures, folder, name)
        wrong2, faults2 = {}, {}
        more = twice or full
        rich = [dict(x, deed=x["full"]) if x.get("full") and x.get("deed") else x for x in fixed] if full else fixed      # held against the long description too: a shorter "deed" makes the test easier, not the drawing better
        if look and more:                                          # the same pictures once more: what differs is the look, not the drawing
            for k in range(0, len(numbers), PART):
                if not ask.room()[0]:
                    raise RuntimeError("today's Claude calls ran out in the middle of the second look: run it again tomorrow, without --twice if need be")
                beat(f"Exam: looking at shots {k + 1} to {min(k + PART, len(numbers))} a second time")
                w, _, f = preview.look(rich, {n: pictures[n] for n in numbers[k:k + PART]}, work, f"exam-again-{k // PART + 1}")
                wrong2.update(w), faults2.update(f)
        for i, x in enumerate(planned):
            row = {"case": name, "shot": i + 1, "say": x["say"], "asks": asks(x), "big": bool(x.get("big"))}
            if i in left:
                rows.append(dict(row, left=f"this computer has no drawing of {left[i]}"))
                continue
            if unknown(x, walled=False):                            # counted since 2026-12-31: marked, so the lines before it still compare
                row["once_left"] = True
            n = here.index(i) + 1
            if n in still:
                old_row = last[(name, i + 1)]
                rows.append(dict(row, sheet=n, performed=old_row.get("performed", []), clean=old_row.get("clean", []), asks=bool(old_row.get("asks")), same=True))
                continue
            found = judge(fixed[n - 1], wrong.get(n, ""), faults.get(n, ""), failed.get(n, ""))
            rows.append(dict(row, sheet=n, **found, asks=row["asks"] or bool(found["performed"])))
            if look and more:
                again_rows.append(dict(row, **judge(rich[n - 1], wrong2.get(n, ""), faults2.get(n, ""), failed.get(n, ""))))
        part["done"][name] = {"rows": rows[first:], "again": again_rows[first_again:]}
        (folder / "exam-part.json").write_text(json.dumps(part), encoding="utf-8")
    old = [r for r in rows if not r.get("once_left")]
    out = {"rows": rows, "counts": counts(rows), **({"counts_as_before": counts(old)} if len(old) < len(rows) else {}), "looked": bool(look), "fresh": bool(fresh), **({"kept": True} if fresh and kept else {}), "sheets": [str(f) for f in sheets], **({"only": sorted(only)} if only else {}),
           **({"drawn_again": [sum(1 for r in rows if "left" not in r and not r.get("same")), sum(1 for r in rows if "left" not in r)]} if reuse else {}), **({"resumed": taken} if taken else {}),
           **({"counts_full": counts(again_rows)} if look and full else {"wobble": flips(rows, again_rows)} if look and twice else {})}
    now, before = folder / "exam.json", folder / "exam-before.json"
    if now.exists():
        now.replace(before)
    now.write_text(json.dumps(out, indent=1), encoding="utf-8")
    keep(folder, out)
    (folder / "exam-part.json").unlink(missing_ok=True)             # it ended: nothing to go on from
    return out


def counts(rows):
    rows = [r for r in rows if "left" not in r]
    acts, big = [r for r in rows if r["asks"]], [r for r in rows if r["big"]]
    return {"shots": len(rows), "performed": [sum(not r["performed"] for r in acts), len(acts)], "clean": [sum(not r["clean"] for r in rows), len(rows)],
            "big": [sum(not r["performed"] and not r["clean"] for r in big), len(big)], "both": [sum(not r["performed"] and not r["clean"] for r in rows), len(rows)]}


def compare(before, now):
    """(shots that pass now and didn't, shots that passed and don't any more), each as (case, shot, what's wrong now or was wrong)."""
    passed = lambda r: "left" not in r and not r["performed"] and not r["clean"]      # noqa: E731
    was = {(r["case"], r["shot"]): r for r in before["rows"]}
    won, lost = [], []
    for r in now["rows"]:
        old = was.get((r["case"], r["shot"]))
        if old is None or "left" in r or "left" in old:
            continue
        if passed(r) and not passed(old):
            won.append((r["case"], r["shot"], "; ".join(old["performed"] + old["clean"])))
        elif passed(old) and not passed(r):
            lost.append((r["case"], r["shot"], "; ".join(r["performed"] + r["clean"])))
    return won, lost


def told(out, before=None):
    """The result in plain words."""
    c = out["counts"]
    lines = [*([] if out.get("looked", True) else ["NOBODY LOOKED AT THE PICTURES: only what the rehearsal measured is counted. The sheets are for you to look at."]), f"PRACTICE EXAM{', planned afresh' if out.get('fresh') else ''}: {c['shots']} shots of {len({r['case'] for r in out['rows']})} past cartoons",
             f"Actions performed: {c['performed'][0]} of {c['performed'][1]}", f"Shots without a glitch: {c['clean'][0]} of {c['clean'][1]}",
             f"Big jokes performed and clean: {c['big'][0]} of {c['big'][1]}", f"Shots with nothing wrong at all: {c['both'][0]} of {c['both'][1]}"]
    if out.get("resumed"):
        lines.append(f"Taken from the run that stopped, not done again: {', '.join(out['resumed'])}")
    if out.get("drawn_again"):
        d = out["drawn_again"]
        lines.append(f"Drawn differently from last time: {d[0]} of {d[1]} shots. The other {d[1] - d[0]} have the same pictures and keep what was said about them (--look-all looks at every shot again)")
    skipped = sum("left" in r for r in out["rows"])
    if skipped:
        lines.append(f"Left out: {skipped} shots with a place or thing this computer has no drawing of")
    if out.get("counts_as_before"):
        o = out["counts_as_before"]
        lines.append(f"Counted the way runs before 2026-12-31 were (shots with a door left out): actions {o['performed'][0]} of {o['performed'][1]}, without a glitch {o['clean'][0]} of {o['clean'][1]}, "
                     f"big jokes {o['big'][0]} of {o['big'][1]}, nothing wrong {o['both'][0]} of {o['both'][1]}")
    if before:
        b = before["counts"]
        again = out.get("fresh") and not out.get("kept")            # with the kept plans shot 12 is the shot 12 of last time
        won, lost = ([], []) if again else compare(before, out)      # planned again, shot 12 isn't the shot 12 of last time
        lines += ["", f"Against the run before: actions {b['performed'][0]} -> {c['performed'][0]}, without a glitch {b['clean'][0]} -> {c['clean'][0]}, big jokes {b['big'][0]} -> {c['big'][0]}",
                  "The shots were planned again, so only the counts compare." if again else f"Now right: {len(won)}. Now wrong: {len(lost)}" + (" (a fix that breaks shots isn't one)" if lost else "")]
        lines += [f"  + {case} shot {n}: was: {why}" for case, n, why in won] + [f"  - {case} shot {n}: {why}" for case, n, why in lost]
    lines.append("")
    for r in out["rows"]:
        wrong = r.get("performed", []) + r.get("clean", [])
        if wrong:
            lines.append(f"{r['case']} shot {r['shot']}{' (big joke)' if r['big'] else ''} \"{r['say']}\": " + "; ".join(wrong))
    return "\n".join(lines)


def main(argv):
    from builder import data_dir, db, move
    if move.moved():
        print(f"No exam here: {move.why()}.")
        return 1
    args = [a for a in argv if not a.startswith("--")]
    only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else None
    args = [a for a in args if not only or a != ",".join(only)]
    fresh = "--fresh" in argv
    folder = Path(args[0]) if args else data_dir("exam-fresh" if fresh else "exam")
    if "--board" in argv:                                           # reads only: fine while a cartoon is being made
        print(board(history(folder)))
        return 0
    if db.one("SELECT id FROM videos WHERE state='making' LIMIT 1"):
        print("A cartoon is being made right now. The exam waits until it's done.")
        return 1
    out = run(folder, only, "--no-look" not in argv, fresh=fresh, twice="--twice" in argv, kept="--kept" in argv, full="--full" in argv, all_again="--look-all" in argv, resume="--resume" in argv)
    before = folder / "exam-before.json"
    was = json.loads(before.read_text(encoding="utf-8")) if before.exists() and not only else None
    text = told(out, was if was and was.get("looked", True) == out["looked"] and bool(was.get("fresh")) == fresh else None)
    if out.get("counts_full"):                                      # whatever moved here too is the drawing; what moved only above is a shorter description
        c = out["counts_full"]
        text += "\n\nThe same pictures against the long descriptions (\"full\"): " + ", ".join(f"{k} {c[v][0]} of {c[v][1]}" for k, v in (("nothing wrong", "both"), ("actions", "performed"), ("no glitch", "clean"), ("big jokes", "big"))) + "."
    if out.get("wobble"):
        text += f"\n\nTwo looks at the same pictures disagreed on {out['wobble']['flipped']} of {out['wobble']['shots']} shots." + "".join(
            f"\n  {c} shot {n}: first \"{x}\", then \"{y}\"" for c, n, x, y in out["wobble"].get("which") or [])
    (folder / "exam.txt").write_text(text, encoding="utf-8")
    print(text)
    if out["looked"] and not only:
        print("\n" + board(history(folder)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
