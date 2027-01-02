"""The finished story against what can be drawn, before the voice is recorded: the last moment at which a line can still change.

Most broken shots weren't drawn badly, they were never possible: the words named an action, a thing or a person there is no drawing of, and every new plan
went back to the same lists (Connor's pick, 2026-12-25: "check the script against what he can draw").

check() makes one Claude call: every moment in which somebody does something, with the action that shows it. Code then looks up each one (can()), because a name
that isn't on the lists can't be drawn, whatever Claude says. What's missing is learned first (artist.py). What still can't be drawn gets the other wording Claude gave
along with it, as long as the story keeps passing its own checks. What comes out goes to the shot planner, and into_shots() makes sure it's really in the plan.

It's a bonus: without calls left, or when something goes wrong, the story goes on as it was."""
import json
import re

from builder import action, artist, ask, db, gags, jokes, options, perform, stage

MOST = 24                       # moments looked at in one story
SWAPS = 4                       # lines changed at most, and as many of the big moments: the story passed as it is
LONGER = 6                      # words a changed line may have more than before
KEEP = 4                        # calls the video still needs afterwards: shot plan, picture check, new pictures, last check

PROMPT = """A finished story for a 3D cartoon TikTok is about to be recorded. Make sure that everything that happens in it can be SEEN, because after the recording no word can change.

THE STORY, told to "you", who is gus:
{story}

WHAT CAN BE DRAWN, and nothing else:
{menu}

Go through it from the first word to the last and list every moment in which somebody does something to a thing or a person, or something happens to somebody. Skip talk, feelings, opinions and moments
where people only stand, walk or react. For each one:
- "words": the part of the story in which it happens, copied exactly, from one comma or full stop to the next, 3 to 14 words
- the action that shows it: "who", "do", "what", "to", "with", "ends", exactly as under ACTIONS THAT TOUCH SOMETHING. Or, when it needs no contact, "does": one from ACTIONS (falling, running, crying) with "who" and "holds"
- "place": one of PLACES, where it happens. "also": others who are in the picture. "moods": {{"person": "mood"}}
- "big": true for the 3 to 8 moments the story stands on: the running main joke each time it grows, every turn that makes it worse, the image on which it ends. These are made as test pictures now, so choose the
  relationship exactly (WHO IS ON, IN OR UNDER WHAT): who is on whose shoulders, who is wound in what, who sits on what rises, who sticks out of where, what lies on whom. "joke": what the picture alone has to tell, under 20 words.
  A big moment is something that HAPPENS and can be seen happening. Never a thought, a fear, a plan or what somebody says will happen ("she's going to boil you!", "nobody picks you over a house"): nothing is there
  to see, and a picture made up for it (a bucket nobody mentioned) only confuses. Mark the event that causes it, or the one that follows.
  "shot": only for these, the picture that tells it: {picture}
  {gags}
  When one of those pictures is what the words say, or nearly, give "gag" and leave "shot" and the action out. Never one that shows another event than the words.
- "missing": only when the lists don't have what it needs. What to learn: {{"kind": "thing|place|person|action|touch", "name": "1-3 plain lowercase words", "look": "what it is and looks like in one or two sentences; for an action or touch what the body and hands do"}}.
  touch = an action in which hands touch a person or thing. It has to be buildable from simple solid shapes or simple arm and leg movements. Then use that name in "do", "what", "to" or "with" as if it existed.
- "instead": the same part in other words, for when it can't be drawn or goes by too fast. The same event and the same joke in the teller's voice, just as clear to somebody who only hears it, and never a calmer version, still fitting between the words before and after it, with an
  action from the lists that EXISTS: {{"words", "joke": what the picture of these words has to tell, and the action again, or a "gag"}}. Give one whenever something is missing, for every "big" moment, and whenever the part has too few words to see it: a hand on a thing or person needs at least 5 words, being hit or pushed 5,
  taping something on 7, a car or couch that lands on somebody 6. Longer by at most 6 words, never explaining the joke. Otherwise leave it out.

JSON: {{"moments": [{{"words", "who", "do", "what", "to", "with", "ends", "does", "holds", "place", "also": [], "moods": {{}}, "big": true, "joke": "", "gag": {{}}, "shot": {{}}, "missing": {{}}, "instead": {{"words", "joke", "who", "do", "what", "to", "with", "ends"}}}}]}} (leave out what's empty)"""


def _bare(text):
    return re.findall(r"[a-z0-9']+", str(text or "").lower().replace("\u2019", "'"))


def find(story, words):
    """(from, to): where these words stand in the story, counted in words, or None when they aren't in it exactly once."""
    have, want = [("".join(_bare(w))) for w in story.split()], ["".join(_bare(w)) for w in str(words or "").split()]
    want = [w for w in want if w]
    hits = [i for i in range(len(have) - len(want) + 1) if have[i:i + len(want)] == want] if len(want) > 1 else []
    return (hits[0], hits[0] + len(want)) if len(hits) == 1 else None


def can(row):
    """The row's action as the drawing step takes it, {"does": ...} for a gesture that exists, or None when it can't be drawn."""
    if not isinstance(row, dict):
        return None
    if isinstance(row.get("gag"), str) and row.get("shot"):          # tried out beforehand, and put together once more in gags.whole()
        return {k: row[k] for k in ("who", "do", "does", "what", "to", "with", "ends", "text", "holds") if row.get(k)}
    people = (*stage.CAST, *stage.learned("person"))
    if row.get("do"):
        a = {k: row.get(k) for k in ("who", "do", "what", "to", "with", "ends", "text") if row.get(k)}
        cast = [action._person(a["who"], "left")] if a.get("who") in people else []
        got = action.tidy([a], cast, [], "rooftop" if action.relations.SAME.get(str(row["do"]).lower(), row["do"]) == "haul up" else "living_room", {}, people)
        lost = [k for k in ("what", "with") if row.get(k) and k in action.need(got[0]["do"]) and not got[0].get(k)] if got else []
        if got or row["do"] not in stage._does():
            return got[0] if got and not lost else None
    does = row.get("does") or row.get("do")                         # "do: cry" is a gesture under the wrong name
    if does in stage._does() and row.get("who") in people:
        holds = next((k for k in (row.get("holds"), row.get("what"), row.get("with")) if k in stage.HOLDS or k in stage.learned("thing")), None)
        return {"who": row["who"], "does": does, **({"holds": holds} if holds else {})}      # pouring with nothing in the hand is no pouring (story 34)
    return None


def _spoken_right(old, new):
    """The new words with the old ones' punctuation at the end and the same kind of first letter."""
    new = " ".join(str(new or "").split())
    end = re.search(r"[.,!?;:]*$", old).group(0)
    new = re.sub(r"[.,!?;:]*$", "", new) + end
    return new[0].upper() + new[1:] if old[:1].isupper() else new[:1] + new[1:] if new[:2] in ("I ", "I'") else new[:1].lower() + new[1:]


def _short(row):
    """Does it go by too fast to be seen?"""
    a = can(row)
    return bool(a and a.get("do")) and len(str(row["words"]).split()) < action.words_for(a["do"]) - 1


def ask_claude(story):
    ans = ask.data(PROMPT.format(story=story, menu=stage.menu(), picture=jokes.PICTURE, gags=gags.asked()), "can it be drawn", model=_model())
    rows = ans.get("moments") if isinstance(ans, dict) else None
    return [_with_gag(r) for r in rows if isinstance(r, dict) and find(story, r.get("words"))][:MOST] if isinstance(rows, list) else []


def _with_gag(r):
    """The moment with the pictures it asks for by name; one with such a picture is a big one, so it's looked at like the others."""
    r = gags.whole(r) if gags.on() else {k: v for k, v in r.items() if k != "gag"}
    if isinstance(r.get("instead"), dict) and r["instead"].get("gag"):
        r = dict(r, instead=gags.whole({**r["instead"], "place": r["instead"].get("place") or r.get("place")}))
    return dict(r, big=True) if r.get("gag") else r


def _model():
    from builder import write
    return write.MODEL


def check(draft, video_id, problems=lambda story: [], beat=lambda s: None):
    """(the draft, perhaps with a few lines changed, the moments the pictures have to show). problems(story) = what a story's own checks say about it. Paid for once per video."""
    from studio.jobs import Interrupted
    v = db.video(video_id)
    done = v["meta"].get("drawable")
    if done and done.get("story") == draft["story"]:
        return draft, done.get("moments") or []
    if not options.all()["story_check"] or not ask.room(1 + KEEP)[0]:
        return draft, []
    beat("Checking that every line can be drawn")
    try:
        rows = ask_claude(draft["story"])
        wishes = [r["missing"] for r in rows if isinstance(r.get("missing"), dict) and r["missing"].get("name") and not can(r)]
        learned = artist.learn(artist.want(wishes, video_id), beat, keep=KEEP, video_id=video_id) if wishes else []
        story, moments, changed, lost = _settle(draft["story"], rows, problems)
        from builder import lessons
        lessons.from_story(video_id, rows, can)                     # what no drawing shows is kept for a lesson; the story goes on with other words
        story, moments, tried = jokes.prove(video_id, story, moments, [r for r in rows if r["words"] in lost], problems, beat, SWAPS, KEEP)      # small lines never use up what the big ones need
        changed += [[n["old"], n["words"]] for n in tried if n.get("old")]
        lost = [w for w in lost if w not in [n.get("old") or n["words"] for n in tried if n["state"] in ("simpler", "reworded")]]
    except Interrupted:
        raise
    except Exception as e:                                          # the story passed: it goes on as it is
        db.log(f"The story wasn't checked against the drawings: {type(e).__name__}: {e}", v["project_id"])
        return draft, []
    new = dict(draft, story=story, scenes=[{"say": story, "shots": []}])
    db.merge_meta(video_id, drawable={"story": story, "moments": moments, "learned": learned, "changed": changed, "lost": lost, "jokes": tried}, **({"story": new} if changed else {}))
    db.log(f"Checked \"{draft['title']}\" against what I can draw: {len(moments)} moments can be shown" + (f", learned {', '.join(learned)}" if learned else "") +
           (", changed " + "; ".join(f"\"{a}\" to \"{b}\"" for a, b in changed) if changed else "") + (", no picture yet for " + "; ".join(f"\"{x}\"" for x in lost) if lost else "") + ".", v["project_id"])
    if tried:
        db.log("Test pictures of the big moments: " + jokes.told(tried)[:600] + ".", v["project_id"])
    return new, moments


def _settle(story, rows, problems):
    """Keeps what can be drawn, swaps in the other wording where it can't or goes by too fast. (story, moments, [(old, new)], [what still can't be shown])"""
    moments, changed, lost = [], [], []
    for r in rows:
        now, other = can(r), r.get("instead") if isinstance(r.get("instead"), dict) else None
        if (not now or _short(r)) and other and len(changed) < SWAPS:
            better = can(other)
            if better and _brings(r["words"], other.get("words")):      # cartoon 75: "like that." became "with a wink and a poke." right after the wink had been refused
                better = None
            got = reworded(story, r["words"], other.get("words"), problems, longer=bool(now)) if better else None
            if got:
                story = got[0]
                changed.append([got[1], got[2]])
                if other.get("gag"):
                    other = dict(other, joke=str(other.get("joke") or ""))
                    moments.append({**{k: v for k, v in _about(r).items() if k in ("sizes",)}, **other, "words": got[2], "big": True})
                    continue
                there = jokes.onto(r, better) if other.get("place") in (None, "", r.get("place")) else None      # the old words' picture with the new action in it, never that action alone in an empty room
                moments.append({**{k: v for k, v in {**_about(r), "words": got[2], **better, "joke": joke_now(r, other)}.items() if k != "shot"}, **({"shot": there} if there else {})})
                continue
        if now:
            moments.append({**_about(r), "words": r["words"], **now})
        else:
            lost.append(r["words"])
    return story, moments, changed, lost


def _brings(old, new):
    """What the other wording names that was tried and can't be drawn, and the words it replaces didn't."""
    from builder import showable
    return [n for n, _ in showable.named(str(new or "")) if not any(n == m for m, _ in showable.named(str(old or "")))]


def _about(row):
    """What goes along with a moment: where it is, who else is there, and what it has to tell."""
    return {k: row[k] for k in ("place", "also", "moods", "sizes", "big", "joke", "instead", "shot", "gag") if row.get(k)}


def joke_now(row, other):
    """What the picture has to tell once the line has other words: what goes with those, and the old joke only when the same thing still happens. In story 96 "a ball of bandages taller than Gus" became
    "now you're a mummy", he was drawn as one, and the pictures were still looked at for the ball: four of its five unclear moments."""
    same = all(str(row.get(k) or "").lower() == str(other.get(k) or "").lower() for k in ("who", "do", "does", "what", "to"))
    return " ".join(str(other.get("joke") or "").split())[:200] or (row.get("joke") or "" if same else "")


def reworded(story, old, new, problems=lambda s: [], longer=False):
    """(the story with these words in other words, the old ones, the new ones), or None when it wouldn't be the same story any more. longer = only when it gives more time."""
    at = find(story, old)
    if not at or not new:
        return None
    words = story.split()
    old = " ".join(words[at[0]:at[1]])
    new = _spoken_right(old, new)
    if new.lower() == old.lower():
        return None                                                 # the same words: nothing changed, and it doesn't count
    n, try_it = len(new.split()), " ".join([*words[:at[0]], new, *words[at[1]:]])
    return (try_it, old, new) if 3 <= n <= len(old.split()) + LONGER and (not longer or n > len(old.split())) and not problems(try_it) else None


def told(moments):
    """The moments for the shot planner, or ""."""
    if not moments:
        return ""
    keys = ("words", "place", "who", "do", "does", "what", "to", "with", "ends", "also", "moods", "big")
    tried = lambda m: {"shot": m["shot"]} if m.get("proven") and isinstance(m.get("shot"), dict) else {}      # noqa: E731
    return ("\nWHAT HAPPENS, checked already: all of this can be drawn. Each of these moments is ONE shot that holds all of its words, with exactly this action (\"do\" goes in the shot's \"action\", \"does\" in \"cast\"). The \"big\" ones were tried out as pictures and work like this: same place, same action, nothing in front. One with a \"shot\" gets exactly that picture:\n" +
            "\n".join(json.dumps({**{k: m[k] for k in keys if m.get(k)}, **tried(m)}) for m in moments) + "\n")


def into_shots(script, moments):
    """The script with every checked action in the shot that says it. Returns (script, [what was put in])."""
    from builder import lasting
    put, k, at = [], 0, []
    for s in script["scenes"]:
        for x in s["shots"]:
            n = len(x["say"].split())
            at.append((k, k + n, s, x))
            k += n
    story, people = " ".join(x["say"] for *_, x in at), (*stage.CAST, *stage.learned("person"))
    for m in moments:
        span = find(story, m["words"]) if m.get("do") or m.get("big") else None
        if not span:
            continue
        over = sorted(at, key=lambda r: min(r[1], span[1]) - max(r[0], span[0]), reverse=True)
        mine = [r for r in over if min(r[1], span[1]) > max(r[0], span[0])]
        if m.get("big"):
            mine[0][3].update(big=True, joke=m.get("joke") or mine[0][3].get("joke") or "")
        if m.get("proven") and isinstance(m.get("shot"), dict) and lasting._home(mine[0][2]["place"]) == lasting._home(jokes.place_of(m)):
            new = _pictured(mine[0][2], mine[0][3], m, people)
            _as_tried(mine[0][3], m)
            if new:
                put.append(f"{m['words']}: the picture that was tried out")
                continue
        if not m.get("do") or any(a["do"] == m["do"] or not m.get("big") and a.get("to") == m.get("to") and a["who"] == m.get("who") for *_, x in mine for a in x.get("action") or []):
            continue                                                # it's there, or something just like it
        s, x = mine[0][2], mine[0][3]
        if x.get("action") and not m.get("big"):
            continue
        row = {k: m.get(k) for k in ("who", "do", "what", "to", "with", "ends", "text")}
        row["word"] = m["words"].split()[-1]
        acts = action.tidy([row], x["cast"], x["things"], s["place"], stage.places()[s["place"]]["spots"], people)
        if acts:
            x["action"] = acts
            put.append(f"{m['words']}: {m['do']}")
    return script, put


def _as_tried(x, m):
    """It was looked at and it was clear: no later step plans another one, and what it's said to show is what it shows. In cartoon 57 three clear test pictures were planned anew, because the list of
    moments asked for something else in them, and all three ended up worse."""
    x["tried"] = True
    does = m.get("does") or m.get("do") or ""
    if x.get("deed") and not perform.told_by(x["deed"], does):
        x["shows"] = m.get("joke") or x.get("shows")
        for k in ("deed", "touch", "proof"):
            if x.get(k):
                x[k] = [] if isinstance(x[k], list) else ""


def _pictured(s, x, m, people):
    """Puts the test picture that was clear into the shot: its people, action and camera, exactly as it was looked at. True when that changed something. In cartoon 53 the plan kept the parts and
    moved them about, added a third person and took another camera: seven of eight were clear before, one afterwards. Other places stay as planned."""
    from builder import lasting
    t = jokes.composed(m) if lasting._home(s["place"]) == lasting._home(jokes.place_of(m)) else None
    if not t:
        return False
    parts = lambda q: ({c["who"] for c in q["cast"]} | {c["holds"] for c in q["cast"] if c["holds"]} | {k["kind"] for k in q["things"]} | {(a["do"], a.get("to")) for a in q.get("action") or []})      # noqa: E731
    look = lambda q: ([(c["who"], c["spot"], c["does"]) for c in q["cast"]], (q["camera"]["shot"], q["camera"]["on"]))      # noqa: E731
    if parts(t) == parts(x) and look(t) == look(x):
        return False
    mine = {k["kind"] for k in t["things"]}
    x.update(whole=True, cast=t["cast"], things=(t["things"] + [k for k in x["things"] if k["kind"] in stage.STAYS and k["kind"] not in mine])[:5], camera=t["camera"])
    x.pop("action", None)
    if t.get("action"):
        x["action"] = [dict(a, word=a.get("word") or m["words"].split()[-1]) for a in t["action"]]
    return True


def roomy(script, most=13):
    """The script with enough time for its actions: a shot too short to see one takes in a neighbour from the same scene that has none of its own."""
    made = 0
    for s in script["scenes"]:
        i = 0
        while i < len(s["shots"]):
            x = s["shots"][i]
            short = action.short(x)
            if short:
                def free(j):
                    q = s["shots"][j] if 0 <= j < len(s["shots"]) else None
                    return q if q and not q.get("action") and not action.asked(q["say"]) and not q.get("pause") and len(q["say"].split()) + len(x["say"].split()) <= most else None
                after, before = free(i + 1), free(i - 1)
                ends = lambda t: t["say"].rstrip()[-1:] in ".!?"      # noqa: E731
                if before and (i - 1 or s is not script["scenes"][0]) and (not after or ends(x) and not ends(before)) and not x.get("pause"):
                    x["say"] = before["say"] + " " + x["say"]
                    x["pause"], x["sounds"] = before.get("pause"), ((before.get("sounds") or []) + (x.get("sounds") or []))[:2]
                    _keep(before, x)
                    s["shots"].pop(i - 1)
                    made += 1
                    continue
                if after:
                    x["say"] += " " + after["say"]
                    x["sounds"] = ((x.get("sounds") or []) + (after.get("sounds") or []))[:2]
                    _keep(after, x)
                    s["shots"].pop(i + 1)
                    made += 1
                    continue
            i += 1
    return script, made


def _keep(gone, x):
    """What a shot that was taken in brought or took away is still brought or taken away."""
    have = {t["kind"] for t in x["things"]}
    x["things"] = (x["things"] + [t for t in gone["things"] if t["kind"] in stage.STAYS and t["kind"] not in have])[:5]
    x["gone"] = list(dict.fromkeys((gone.get("gone") or []) + (x.get("gone") or [])))
    x["lamp_falls"] = x.get("lamp_falls") or gone.get("lamp_falls", False)
    if gone.get("big") and not x.get("big"):
        x["big"], x["joke"] = True, gone.get("joke") or ""
