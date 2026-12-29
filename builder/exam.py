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

    python -m builder.exam [folder] [--fresh] [--no-look] [--only 33,37]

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


def unknown(x):
    """What this computer has no drawing for in a planned shot (a place or thing the cartoon learned on the PC), or "". Such a shot is left out: it would only test what isn't here."""
    from builder import stage
    if x["place"] not in stage.places():
        return f"the place \"{x['place']}\""
    known = {*stage.THINGS, *stage.HOLDS, *stage.OBJECTS, *stage.learned("thing")}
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
    return bool([a for a in x.get("action") or [] if not a.get("kept")]) or bool(x.get("deed") and x.get("kind") in ("action", "consequence", "problem"))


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


def run(folder, only=None, look=True, beat=print, fresh=False):
    """Takes the exam. Returns {"rows": [...], "counts": {...}, "looked": bool} and writes it to folder/exam.json (the run before becomes exam-before.json)."""
    from builder import ask, make, preview
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rows, sheets = [], []
    for name, script, seconds in cases(only):
        beat(f"Exam: {script['title']}")
        work = folder / name
        work.mkdir(parents=True, exist_ok=True)
        again = None
        if fresh:
            beat("Exam: planning its shots again")
            again = replanned(script, beat)
            (work / "fresh-plan.json").write_text(json.dumps(again), encoding="utf-8")
        planned = shots(script, seconds, planned=again)
        left = {i: why for i, x in enumerate(planned) if (why := unknown(x))}
        here = [i for i in range(len(planned)) if i not in left]
        fixed, _ = make.rehearse([planned[i] for i in here], work)
        files, failed = preview.stills(fixed, work, beat)
        pictures = {n: f for n, f in enumerate(files, 1) if f}
        wrong, faults = {}, {}
        if look:
            numbers = sorted(pictures)
            for k in range(0, len(numbers), PART):
                if not ask.room()[0]:
                    raise RuntimeError("today's Claude calls ran out in the middle of the exam: run it again tomorrow, or with --no-look")
                beat(f"Exam: looking at shots {k + 1} to {min(k + PART, len(numbers))}")
                w, _, f = preview.look(fixed, {n: pictures[n] for n in numbers[k:k + PART]}, work, f"exam-{k // PART + 1}")
                wrong.update(w), faults.update(f)
        else:
            sheets += preview.sheets(pictures, folder, name)
        for i, x in enumerate(planned):
            row = {"case": name, "shot": i + 1, "say": x["say"], "asks": asks(x), "big": bool(x.get("big"))}
            if i in left:
                rows.append(dict(row, left=f"this computer has no drawing of {left[i]}"))
                continue
            n = here.index(i) + 1
            found = judge(fixed[n - 1], wrong.get(n, ""), faults.get(n, ""), failed.get(n, ""))
            rows.append(dict(row, sheet=n, **found, asks=row["asks"] or bool(found["performed"])))
    out = {"rows": rows, "counts": counts(rows), "looked": bool(look), "fresh": bool(fresh), "sheets": [str(f) for f in sheets]}
    now, before = folder / "exam.json", folder / "exam-before.json"
    if now.exists():
        now.replace(before)
    now.write_text(json.dumps(out, indent=1), encoding="utf-8")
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
    skipped = sum("left" in r for r in out["rows"])
    if skipped:
        lines.append(f"Left out: {skipped} shots with a place or thing this computer has no drawing of")
    if before:
        b = before["counts"]
        won, lost = ([], []) if out.get("fresh") else compare(before, out)      # planned again, shot 12 isn't the shot 12 of last time
        lines += ["", f"Against the run before: actions {b['performed'][0]} -> {c['performed'][0]}, without a glitch {b['clean'][0]} -> {c['clean'][0]}, big jokes {b['big'][0]} -> {c['big'][0]}",
                  "The shots were planned again, so only the counts compare." if out.get("fresh") else f"Now right: {len(won)}. Now wrong: {len(lost)}" + (" (a fix that breaks shots isn't one)" if lost else "")]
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
    if db.one("SELECT id FROM videos WHERE state='making' LIMIT 1"):
        print("A cartoon is being made right now. The exam waits until it's done.")
        return 1
    fresh = "--fresh" in argv
    folder = Path(args[0]) if args else data_dir("exam-fresh" if fresh else "exam")
    out = run(folder, only, "--no-look" not in argv, fresh=fresh)
    before = folder / "exam-before.json"
    was = json.loads(before.read_text(encoding="utf-8")) if before.exists() and not only else None
    text = told(out, was if was and was.get("looked", True) == out["looked"] and bool(was.get("fresh")) == fresh else None)
    (folder / "exam.txt").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
