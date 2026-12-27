"""The big jokes as test pictures, before the voice is recorded: the last moment at which a line can still change.

drawable.py looks up whether the lists have what a line needs. That isn't enough: a street, an old lady and Gus were all on the lists, and the tower on her shoulders still came out as
people standing in a row. So the moments a story stands on ("big", 3 to 8 of them) are really put together here, in the place and with the people the shot will have:

    build    the composition as a shot, carried from one to the next like in the video (stage.carry), so the third one climbs onto the second
    measure  the rehearsal (make.rehearse, no Claude): is one really on, in or under the other, both in the picture, nothing in front, not under the caption
    look     one Claude call for all of them: would somebody who can't hear the words get it?
What fails is sorted first (diagnose.py). Only a missing drawing is learned. A relationship or a camera gets another composition of what there is. When that doesn't work either, only
that one line gets its other wording, the same event and the same joke. Whatever still can't be shown is written down ("open"), never passed over in silence.

At most 3 looks at one story, plus what is learned. When most of the big moments still can't be seen after all that, write.seen_jokes() has those parts of the story rewritten once.
Without Blender or calls the story goes on as it was."""
import json

from builder import action, artist, ask, blender, db, diagnose, relations, stage, video_dir

MOST = 8                        # big moments of one story
CLEAR = 7                       # understood this well without the words, or it gets another try
PROMPT = """These are quick test pictures for a 3D cartoon TikTok, made before the voice is recorded. Each number is one moment the whole story stands on; a, b and c are early, halfway and at its end:
{rows}

First look at each moment WITHOUT its words: what would somebody say who sees it on a phone with the sound off? Then compare it with "must_be_clear". The most common mistake is that the right people and
things are all there, but beside each other instead of on, in, under or around each other, so look exactly at who touches what. Rough grain, a missing caption and the simple style are fine.
For each moment:
- "clear": 1-10, how well the picture alone tells it. 8 = at once; 6 = only with the words; 3 = it shows something else. "seen": what is really seen, under 20 words
For those under {clear} also:
- "fault": asset (no drawing exists of a thing or place it needs) | relationship (the drawings exist but aren't joined the right way) | camera (it's right but hidden, cut off, too small) | acting (wrong gesture, face or person)
- "missing": only for asset, what to learn: {{"kind": "thing|place|person", "name": "1-3 plain words", "look": "what it is and looks like"}}
- "better": another way to put the SAME joke together from what can be drawn, usually simpler: fewer people, one strong relationship, a camera from the side:
  {{"place", "who", "do", "what", "to", "with", "ends", "also": [others in the picture], "moods": {{"person": "mood"}}}}
- "instead": when no composition can show it: the same part in other words, the same event, just as wild, still building up to what comes after, the punchline kept, at most 6 words longer: {{"words", "place", "who", "do", "what", "to", "with", "ends"}}
{lost}
WHAT CAN BE DRAWN, and nothing else:
{menu}

JSON: {{"moments": [{{"moment": number, "clear": 1-10, "seen": "", "fault": "", "missing": {{}}, "better": {{}}, "instead": {{}}}}]}}"""
LOST = """
NO PICTURE YET, because an action, person or thing isn't on the lists. Give "clear": 0, "fault", and "better" or "missing", and "instead" for each of these too:
{rows}
"""

REWRITE = """This story for a 3D cartoon TikTok is finished, but its big jokes were tried out as pictures and most of them can't be seen. Rewrite it so that they can, before the voice is recorded.

{house}

THE STORY, told to "you", who is gus:
{title}
{story}

THESE BIG MOMENTS DON'T WORK as a picture, whatever was tried:
{bad}

THESE DO, so leave their words exactly as they are:
{good}

WHAT CAN BE DRAWN, and nothing else:
{menu}

Replace each moment that doesn't work with another event that the lists above can show at once with the sound off: one clear action between one or two people, or a person and a thing. It has to do the same job in the
story: it happens because of what comes before it, it makes the same one problem worse, and it's just as wild and as funny. Change what hangs on it too, so nobody hears about something that no longer happens. Everything
else stays word for word, the first sentence and the voice above all, and the title still has to fit. About as long as now, never more than {most} words.

{again}JSON: {{"story": "the whole story"}}"""


def unclear(notes):
    """The big moments nobody gets from the picture, when those are most of them, else []: one lost joke is no reason to touch a story that passed."""
    bad = [n for n in notes or [] if n["state"] == "open"]
    return bad if len(bad) * 2 > len(notes or []) and len(notes) > 1 else []


def share(notes):
    """How much of what a story stands on can be seen, 0 to 1; 0 when nothing was tried out."""
    return sum(n["state"] in ("shown", "simpler", "reworded") for n in notes) / len(notes) if notes else 0.0


def rewritten(title, story, notes, house, most, model=None, last="", wrong=()):
    """The story with other events for the big moments that can't be seen, or "" (1 call). last, wrong = the try before this one and what the checks said about it."""
    bad = [n for n in notes if n["state"] == "open"]
    ans = ask.data(REWRITE.format(house=house, title=title, story=story, menu=stage.menu(), most=most,
                                  again="YOUR LAST TRY, which the editor sent back:\n" + last + "\nStart from it and fix all of this, in the parts that were there before too:\n- " + "\n- ".join(wrong) + "\n\n" if last else "",
                                  bad="\n".join(f"- \"{n['words']}\"" + (f" (meant: {n['joke']})" if n.get("joke") else "") + (f" (seen: {n['wrong'][:200]})" if n.get("wrong") else "") for n in bad),
                                  good="\n".join(f"- \"{n['words']}\"" for n in notes if n not in bad) or "(none)"), "story for the pictures", model=model)
    return " ".join(str((ans if isinstance(ans, dict) else {}).get("story") or "").split())


def important(moments):
    """The moments the story stands on. Claude marks them; the ones in which people or things belong together count too, the last one always."""
    big = [m for m in moments if m.get("big")]
    more = [m for m in moments if not m.get("big") and (m.get("do") in relations.VERBS or m.get("do") == "land on")]
    got = [m for m in moments if m in big or m in more[:max(0, MOST - len(big))]]
    if len(got) > MOST:                                             # the end is where the payoff is
        got = got[:MOST - 3] + got[-3:]
    return got


def place_of(m):
    if m.get("do") == "haul up":
        return "rooftop"
    return m["place"] if m.get("place") in stage.places() else "living_room"


def composed(m):
    """One moment as a shot, or None when nothing of it can be shown."""
    people, moods = stage._people(), m.get("moods") if isinstance(m.get("moods"), dict) else {}
    mood = lambda w, k: moods.get(w) if moods.get(w) in stage.MOODS else ("scared", "angry", "shocked")[min(k, 2)]      # noqa: E731
    names = list(dict.fromkeys(w for w in (m.get("who"), m.get("to"), *(m.get("also") if isinstance(m.get("also"), list) else [])) if w in people))[:3]
    cast = [{"who": w, "spot": ("left", "middle", "right")[k] if len(names) > 1 else "middle", "does": "stand", "mood": mood(w, k), **({"size": "tiny"} if (m.get("sizes") or {}).get(w) == "tiny" or m.get("do") == "peek out" and k == 0 and "tiny" in str(m.get("words")).lower() else {})} for k, w in enumerate(names)]
    place = place_of(m)
    shot = {"camera": {"shot": "medium", "move": "still", "on": names[0] if names else None}, "cast": cast, "things": []}
    if m.get("do"):
        shot["action"] = [{k: m.get(k) for k in ("who", "do", "what", "to", "with", "ends", "text")}]
    elif m.get("does") and cast:
        cast[0].update(does=m["does"], holds=m.get("holds"))
    t = stage.tidy(shot, place)
    if not t or m.get("do") and not t.get("action"):
        return None
    return dict(t, say=m["words"], feel=None, sounds=[], big=True, joke=str(m.get("joke") or "")[:200])


def shots(moments):
    """{number of the moment: its shot, ready to be drawn}, with everything carried from one to the next as in the video."""
    rows, scenes = [(i, composed(m), place_of(m)) for i, m in enumerate(moments, 1)], []
    for i, x, place in rows:
        if x:
            if not scenes or scenes[-1]["place"] != place:
                scenes.append({"place": place, "night": False, "shots": []})
            scenes[-1]["shots"].append(dict(x, moment=i))
    out = {}
    for s in stage.carry(scenes) if scenes else []:
        for x in s["shots"]:
            secs = max(1.8, len(x["say"].split()) / action.PACE, action.seconds_for(x))
            out[x["moment"]] = dict(x, place=s["place"], night=s["night"], from_=0.0, seconds=round(secs, 2), panic=1, sfx="none")
    return out


def tested(moments, folder, beat, only=None):
    """({number: pictures}, {number: what was measured wrong}). only = these numbers, the ones before them are built for what they leave behind."""
    from builder import make, preview
    made = shots(moments)
    mine = {i: x for i, x in made.items() if only is None or i in only}
    if not mine:
        return {}, {i: "it can't be put together at all" for i in range(1, len(moments) + 1) if only is None or i in only}
    folder.mkdir(parents=True, exist_ok=True)
    beat(f"Trying out the {len(mine)} biggest moments before the voice")
    ready, _ = make.rehearse(list(mine.values()), folder, beat)
    files, failed = preview.stills(ready, folder, beat)
    if len(failed) == len(ready):
        raise blender.BlenderError(next(iter(failed.values())))
    wrong = {i: x["trouble"] for i, x in zip(mine, ready) if x.get("trouble")}
    wrong.update({i: "it can't be drawn: " + failed[k] for k, i in enumerate(mine, 1) if k in failed})
    wrong.update({i: "it can't be put together at all" for i in range(1, len(moments) + 1) if i not in made and (only is None or i in only)})
    return {i: f for i, f in zip(mine, files) if f}, wrong


def look(moments, pictures, wrong, lost, folder, name):
    """{number: Claude's row}. One call, and none for what was asked before a restart."""
    from builder import make, preview
    rows = [{"moment": i, "words": m["words"], "must_be_clear": m.get("joke") or " ".join(str(v) for v in (m.get("who"), m.get("do") or m.get("does"), m.get("what"), m.get("to"), m.get("ends")) if v), "planned": {k: m[k] for k in ("place", "who", "do", "does", "what", "to", "with", "ends", "also") if m.get(k)},
             **({"measured_wrong": wrong[i]} if i in wrong else {})} for i, m in enumerate(moments, 1) if i in pictures]
    none = [{"moment": len(moments) + k, "words": r["words"], "must_be_clear": r.get("joke") or r["words"]} for k, r in enumerate(lost, 1)] + [{"moment": i, "words": m["words"], "must_be_clear": m.get("joke") or ""} for i, m in enumerate(moments, 1) if i in wrong and i not in pictures]
    if not rows and not none:
        return {}
    path, key = folder / f"{name}.json", make._digest([rows, none, make._worker_version()])
    ans = make._done(path, key)
    if ans is None:
        ans = ask.data(PROMPT.format(rows="\n".join(json.dumps(r) for r in rows) or "(none)", clear=CLEAR, menu=stage.menu(), lost=LOST.format(rows="\n".join(json.dumps(r) for r in none)) if none else ""),
                       "big jokes", images=preview.sheets(pictures, folder, name) if pictures else ())
        make._done(path, key, ans)
    out = {}
    for r in ans.get("moments") or [] if isinstance(ans, dict) else []:
        n = r.get("moment") if isinstance(r, dict) else None
        if isinstance(n, int) and 0 < n <= len(moments) + len(lost):
            try:
                r = dict(r, clear=float(r.get("clear") or 0))
            except (TypeError, ValueError):
                r = dict(r, clear=0.0)
            out[n] = {**r, **{k: r.get(k) if isinstance(r.get(k), dict) else {} for k in ("missing", "better", "instead")}}
    return out


def _with(m, new):
    """The moment put together the other way, when that can be drawn, else None."""
    from builder import drawable
    if not new or not (new.get("do") or new.get("does")):
        return None
    got = drawable.can(new)
    if not got:
        return None
    place = new.get("place") if new.get("place") in stage.places() else m.get("place")
    keep = {k: m[k] for k in ("words", "joke", "big", "sizes") if m.get(k)}
    row = {**keep, **got, "place": place, "also": new.get("also") if isinstance(new.get("also"), list) else m.get("also"), "moods": new.get("moods") if isinstance(new.get("moods"), dict) else m.get("moods")}
    return row if composed(row) else None


def _same(a, b):
    """Is it the same composition?"""
    return all((a.get(k) or "") == (b.get(k) or "") for k in ("place", "who", "do", "does", "what", "to", "with", "ends"))


def prove(video_id, story, moments, lost, problems=lambda s: [], beat=lambda s: None, swaps=4, keep=4):
    """(the story, the moments, how each big one went). Every big moment is seen as a picture first; what can't be seen is put together in another way or its line changes."""
    from builder import drawable, options
    from studio.jobs import Interrupted
    big = important(moments)
    lost = [r for r in lost if r.get("big")][:MOST - 1]
    if not options.all()["joke_check"] or blender.RUNNER or not blender.installed() or not (big or lost):
        return story, moments, []
    folder = video_dir(video_id) / "jokes"
    folder.mkdir(parents=True, exist_ok=True)
    notes = {}
    try:
        pictures, wrong = tested(big, folder / "one", beat) if big else ({}, {})
        seen = {}
        if ask.room(1 + keep)[0]:
            beat("Looking at the biggest moments")
            seen = look(big, pictures, wrong, lost, folder, "jokes-1")
        rows = [*big, *lost]
        clear = lambda i, seen, wrong: i not in wrong and seen.get(i, {}).get("clear", CLEAR) >= CLEAR      # noqa: E731
        weak = [i for i in range(1, len(rows) + 1) if i > len(big) or not clear(i, seen, wrong)]
        for i in range(1, len(rows) + 1):
            notes[i] = {"words": rows[i - 1]["words"], "joke": rows[i - 1].get("joke") or "", "state": "open" if i in weak else "shown", "clear": seen.get(i, {}).get("clear"), "wrong": wrong.get(i) or (seen.get(i, {}).get("seen") if i in weak else "") or ""}
        wishes = {}
        for i in weak:                                              # what kind of mistake first: only a missing drawing is learned
            r = seen.get(i, {})
            miss = r.get("missing") if r.get("missing", {}).get("name") else None
            fault = diagnose.sort(f"{wrong.get(i, '')} {r.get('seen') or ''}", miss, r.get("fault"))
            notes[i]["fault"] = fault
            if fault == "asset" and miss:
                wishes[i] = miss
        learned = artist.learn(artist.want(list(wishes.values()), video_id), beat, keep=keep, video_id=video_id) if wishes else []
        other = {}
        for i in weak:
            new = _with(rows[i - 1], seen.get(i, {}).get("better"))
            if not new or _same(new, rows[i - 1]):                  # the same picture again shows the same mistake: how its other wording would be drawn, with the words as they are
                new = _with(rows[i - 1], seen.get(i, {}).get("instead")) or new
            if not new and i in wishes and artist.bare(wishes[i].get("name")) in learned:
                new = _with(rows[i - 1], rows[i - 1])               # the same one, with the drawing it lacked
            if new:
                other[i] = new
        if other:                                                   # the simpler composition, next to what comes before it
            trial = [other.get(i, m) for i, m in enumerate(rows, 1)]
            index = [i for i, m in enumerate(trial, 1) if m.get("do") or m.get("does")]
            pics, bad = tested([trial[i - 1] for i in index], folder / "two", beat, {k for k, i in enumerate(index, 1) if i in other})
            pics, bad = {index[k - 1]: f for k, f in pics.items()}, {index[k - 1]: t for k, t in bad.items()}
            again = {}
            if ask.room(1 + keep)[0] and pics:
                beat("Looking at the biggest moments, put together in another way")
                again = look(trial, pics, bad, [], folder, "jokes-2")
            for i, m in other.items():
                before, now = seen.get(i, {}).get("clear", 0), again.get(i, {}).get("clear")
                good = i not in bad and (now is None or now >= CLEAR)
                if good or i not in bad and now is not None and now > before:
                    rows[i - 1] = m
                    notes[i].update(state="simpler" if good else "open", clear=now, wrong="" if good else str(again[i].get("seen") or ""), shows=" ".join(str(m[k]) for k in ("who", "do", "does", "what", "to", "ends") if m.get(k)))
                if not good and again.get(i, {}).get("instead"):
                    seen.setdefault(i, {})["instead"] = again[i]["instead"]
        lines = {}
        for i in weak:                                              # last of all the words of that one line
            if notes[i]["state"] != "open" or swaps < 1:
                continue
            new = seen.get(i, {}).get("instead") or (rows[i - 1].get("instead") if isinstance(rows[i - 1].get("instead"), dict) else {})
            m = _with(rows[i - 1], new)
            got = drawable.reworded(story, rows[i - 1]["words"], new.get("words"), problems) if m else None
            if not got:
                continue
            m = dict(m, words=got[2])
            pics, bad = tested([m], folder / f"line{i}", beat)
            if bad:
                continue
            story, rows[i - 1], swaps = got[0], m, swaps - 1
            lines.update({i: f for f in pics.values()})
            notes[i].update(state="reworded", old=got[1], words=got[2], shows=" ".join(str(m[k]) for k in ("who", "do", "does", "what", "to", "ends") if m.get(k)))
        if lines and ask.room(1 + keep)[0]:                          # measured isn't seen: the new lines are looked at like all the others
            beat("Looking at the reworded moments")
            for i, r in look(rows, lines, {}, [], folder, "jokes-3").items():
                if i in lines:
                    notes[i]["clear"] = r["clear"]
                    if r["clear"] < CLEAR:
                        notes[i].update(state="open", wrong=str(r.get("seen") or ""), fault=diagnose.sort(str(r.get("seen") or ""), None, r.get("fault")))
    except Interrupted:
        raise
    except Exception as e:                                          # the story passed: it goes on, and the check of all shots still comes
        db.log(f"The big moments weren't tried out: {type(e).__name__}: {e}", db.video(video_id)["project_id"])
        return story, moments, [dict(n, state="untested") for n in notes.values()]
    better = {id(m): r for m, r in zip(big, rows)}
    out = [dict(better.get(id(m), m), **({"proven": True} if notes.get(next((i for i, b in enumerate(big, 1) if b is m), 0), {}).get("state") in ("shown", "simpler", "reworded") else {})) for m in moments]
    out += [dict(r, **({"proven": True} if notes[i]["state"] != "open" else {})) for i, r in enumerate(rows[len(big):], len(big) + 1) if notes[i]["state"] == "simpler" or notes[i].get("old")]
    at = lambda m: (drawable.find(story, m["words"]) or (10 ** 6,))[0]      # noqa: E731
    return story, sorted(out, key=at), [notes[i] for i in sorted(notes)]


def told(notes):
    """The outcome in one line for the log."""
    n = lambda s: [x for x in notes if x["state"] == s]      # noqa: E731
    return (f"{len(n('shown'))} of {len(notes)} big moments worked at once" + (f", {len(n('simpler'))} after putting them together in another way" if n("simpler") else "") +
            ("".join(f"; changed \"{x['old']}\" to \"{x['words']}\"" for x in notes if x.get("old"))) + ("; still not clear: " + "; ".join(f"\"{x['words']}\" ({x.get('fault') or 'unknown'} problem: {x['wrong'][:80]})" for x in n("open")) if n("open") else ""))
