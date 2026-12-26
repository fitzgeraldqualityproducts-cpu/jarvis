"""The finished story against what can be drawn, before the voice is recorded: the last moment at which a line can still change.

Most broken shots weren't drawn badly, they were never possible: the words named an action, a thing or a person there is no drawing of, and every new plan
went back to the same lists (Connor's pick, 2026-12-25: "check the script against what he can draw").

check() makes one Claude call: every moment in which somebody does something, with the action that shows it. Code then looks up each one (can()), because a name
that isn't on the lists can't be drawn, whatever Claude says. What's missing is learned first (artist.py). What still can't be drawn gets the other wording Claude gave
along with it, as long as the story keeps passing its own checks. What comes out goes to the shot planner, and into_shots() makes sure it's really in the plan.

It's a bonus: without calls left, or when something goes wrong, the story goes on as it was."""
import json
import re

from builder import action, artist, ask, db, options, stage

MOST = 24                       # moments looked at in one story
SWAPS = 4                       # lines changed at most: the story passed as it is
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
- "missing": only when the lists don't have what it needs. What to learn: {{"kind": "thing|place|person|action|touch", "name": "1-3 plain lowercase words", "look": "what it is and looks like in one or two sentences; for an action or touch what the body and hands do"}}.
  touch = an action in which hands touch a person or thing. It has to be buildable from simple solid shapes or simple arm and leg movements. Then use that name in "do", "what", "to" or "with" as if it existed.
- "instead": the same part in other words, for when it can't be drawn or goes by too fast. The same event and the same joke in the teller's voice, just as wild, never a calmer version, still fitting between the words before and after it, with an
  action from the lists that EXISTS: {{"words", and the action again}}. Give one whenever something is missing, and whenever the part has too few words to see it: a hand on a thing or person needs at least 5 words, being hit or pushed 5,
  taping something on 7, a car or couch that lands on somebody 6. Longer by at most 6 words, never explaining the joke. Otherwise leave it out.

JSON: {{"moments": [{{"words", "who", "do", "what", "to", "with", "ends", "does", "holds", "missing": {{}}, "instead": {{"words", "who", "do", "what", "to", "with", "ends"}}}}]}} (leave out what's empty)"""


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
    people = (*stage.CAST, *stage.learned("person"))
    if row.get("do"):
        a = {k: row.get(k) for k in ("who", "do", "what", "to", "with", "ends", "text") if row.get(k)}
        cast = [action._person(a["who"], "left")] if a.get("who") in people else []
        got = action.tidy([a], cast, [], "living_room", {}, people)
        lost = [k for k in ("what", "with") if row.get(k) and k in action.need(got[0]["do"]) and not got[0].get(k)] if got else []
        return got[0] if got and not lost else None
    if row.get("does") in stage._does() and row.get("who") in people:
        return {"who": row["who"], "does": row["does"]}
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
    ans = ask.data(PROMPT.format(story=story, menu=stage.menu()), "can it be drawn", model=_model())
    rows = ans.get("moments") if isinstance(ans, dict) else None
    return [r for r in rows if isinstance(r, dict) and find(story, r.get("words"))][:MOST] if isinstance(rows, list) else []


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
        learned = artist.learn(artist.want(wishes, video_id), beat, keep=KEEP) if wishes else []
        story, moments, changed, lost = _settle(draft["story"], rows, problems)
    except Interrupted:
        raise
    except Exception as e:                                          # the story passed: it goes on as it is
        db.log(f"The story wasn't checked against the drawings: {type(e).__name__}: {e}", v["project_id"])
        return draft, []
    new = dict(draft, story=story, scenes=[{"say": story, "shots": []}])
    db.merge_meta(video_id, drawable={"story": story, "moments": moments, "learned": learned, "changed": changed, "lost": lost}, **({"story": new} if changed else {}))
    db.log(f"Checked \"{draft['title']}\" against what I can draw: {len(moments)} moments can be shown" + (f", learned {', '.join(learned)}" if learned else "") +
           (", changed " + "; ".join(f"\"{a}\" to \"{b}\"" for a, b in changed) if changed else "") + (", no picture yet for " + "; ".join(f"\"{x}\"" for x in lost) if lost else "") + ".", v["project_id"])
    return new, moments


def _settle(story, rows, problems):
    """Keeps what can be drawn, swaps in the other wording where it can't or goes by too fast. (story, moments, [(old, new)], [what still can't be shown])"""
    moments, changed, lost = [], [], []
    for r in rows:
        now, other = can(r), r.get("instead") if isinstance(r.get("instead"), dict) else None
        if (not now or _short(r)) and other and len(changed) < SWAPS:
            at, better = find(story, r["words"]), can(other)
            if at and better:
                words = story.split()
                old = " ".join(words[at[0]:at[1]])
                new = _spoken_right(old, other.get("words"))
                n = len(new.split())
                try_it = " ".join([*words[:at[0]], new, *words[at[1]:]])
                if 3 <= n <= len(old.split()) + LONGER and (not now or n > len(old.split())) and not problems(try_it):
                    story = try_it
                    changed.append([old, new])
                    moments.append({"words": new, **better})
                    continue
        if now:
            moments.append({"words": r["words"], **now})
        else:
            lost.append(r["words"])
    return story, moments, changed, lost


def told(moments):
    """The moments for the shot planner, or ""."""
    if not moments:
        return ""
    keys = ("words", "who", "do", "does", "what", "to", "with", "ends")
    return ("\nWHAT HAPPENS, checked already: all of this can be drawn. Each of these moments is ONE shot that holds all of its words, with exactly this action (\"do\" goes in the shot's \"action\", \"does\" in \"cast\"):\n" +
            "\n".join(json.dumps({k: m[k] for k in keys if m.get(k)}) for m in moments) + "\n")


def into_shots(script, moments):
    """The script with every checked action in the shot that says it. Returns (script, [what was put in])."""
    put, k, at = [], 0, []
    for s in script["scenes"]:
        for x in s["shots"]:
            n = len(x["say"].split())
            at.append((k, k + n, s, x))
            k += n
    story, people = " ".join(x["say"] for *_, x in at), (*stage.CAST, *stage.learned("person"))
    for m in moments:
        span = find(story, m["words"]) if m.get("do") else None
        if not span:
            continue
        over = sorted(at, key=lambda r: min(r[1], span[1]) - max(r[0], span[0]), reverse=True)
        mine = [r for r in over if min(r[1], span[1]) > max(r[0], span[0])]
        if any(a["do"] == m["do"] or a.get("to") == m.get("to") and a["who"] == m.get("who") for *_, x in mine for a in x.get("action") or []):
            continue                                                # it's there, or something just like it
        s, x = mine[0][2], mine[0][3]
        if x.get("action"):
            continue
        row = {k: m.get(k) for k in ("who", "do", "what", "to", "with", "ends", "text")}
        row["word"] = m["words"].split()[-1]
        acts = action.tidy([row], x["cast"], x["things"], s["place"], stage.places()[s["place"]]["spots"], people)
        if acts:
            x["action"] = acts
            put.append(f"{m['words']}: {m['do']}")
    return script, put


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
