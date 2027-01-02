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
import re

from builder import action, artist, ask, blender, db, diagnose, gags, relations, stage, video_dir

MOST = 8                        # big moments of one story
CLEAR = 7                       # understood this well without the words, or it gets another try
SHAPE = """{"place", "camera": {"shot", "move", "on", "from"}, "cast": [{"who", "spot", "does", "mood", "then": {"does", "mood"}, "holds", "looks", "facing", "text"}], "action": [{"who", "do", "what", "to", "with", "ends", "text"}],
  "things": [{"kind", "spot", "size", "color", "text"}]}"""
PICTURE = """a whole shot, exactly as the shot planner writes one: %s.
  Everybody and everything the words need is in it, three people at most: "you" is gus, and whoever it's done to and whatever it's done with belong in it too. What somebody carries is in "holds", what stands around in "things".
  Nobody stands between the camera and what it's about: put the others to the side. The camera goes where the joke is: close or face for something small or on a face, from the side for two who touch, wide or low for something big.
  Up to two actions when it takes two. Leave out what's empty""" % SHAPE
PROMPT = """These are quick test pictures for a 3D cartoon TikTok, made before the voice is recorded. Each number is one moment the whole story stands on; a, b and c are early, halfway and at its end:
{rows}

First look at each moment WITHOUT its words: what would somebody say who sees it on a phone with the sound off? Then compare it with "must_be_clear". The most common mistake is that the right people and
things are all there, but beside each other instead of on, in, under or around each other, so look exactly at who touches what. Rough grain, a missing caption and the simple style are fine.
For each moment:
- "clear": 1-10, how well the picture alone tells it. 8 = at once; 6 = only with the words; 3 = it shows something else. "seen": what is really seen, under 20 words
For those under {clear} also:
- "fault": asset (no drawing exists of a thing or place it needs) | relationship (the drawings exist but aren't joined the right way) | camera (it's right but hidden, cut off, too small) | acting (wrong gesture, face or person)
- "missing": only for asset, what to learn: {{"kind": "thing|place|person", "name": "1-3 plain words", "look": "what it is and looks like"}}
- "better": another way to put the SAME joke together from what can be drawn, usually simpler: fewer people, one strong relationship, a better camera. Change what "seen" says is wrong; the same picture again is no answer. It is
  {picture}
  {gags}
  One of those pictures is the best answer whenever it shows the same event or one that does the same job: "better": {{"gag": {{...}}}}, or "instead": {{"words", "gag": {{...}}}}
- "instead": when no composition can show it: the same part in other words, the same event, just as wild, still building up to what comes after, the punchline kept, at most 6 words longer: {{"words", "joke": what the picture of these words has to tell, "shot": its picture, in the same form as "better"}}
"measured_wrong" is what a computer measured, and it can be mistaken: trust the picture.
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

Replace each moment that doesn't work with another event that the lists above can show at once with the sound off: one clear action between one or two people, or a person and a thing, and take it from PICTURES THAT WORK when that list is there. It has to do the same job in the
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


YOU = re.compile(r"\b(?:you|your|yours|yourself|you're|you've|you'll|you'd)\b", re.I)
HARD = re.compile(r"can't be (?:drawn|put together)")             # nobody has to look at that one


CROWD = re.compile(r"\b(?:crowds?|everybody|everyone|(?:the|a|his|her|your) whole (?:\w+ ){0,2}(?:street|town|office|building|family|party|neighbou?rhood|block|team)|(?:twenty|thirty|forty|fifty|sixty|a hundred|\d\d+) (?:\w+ ){0,3}(?:people|adults|neighbou?rs|guests|colleagues|strangers|men|women)|all (?:twenty|thirty|forty|fifty|of them))\b", re.I)
QUEUE = re.compile(r"\b(?:(?:there's|now|see|sees|saw) a (?:\w+ )?line\b(?! (?:on|through|in (?:his|her|your|the) (?:hair|face|contract)))|that line's|(?:stand|stood|wait|join|joined|get|got|cut|cuts)(?:s|ing|ting|ed)? (?:in |the |a )(?:\w+ )?line\b|(?:long|longest|longer|whole|endless) line\b(?! of (?:cars|work))|line (?:of (?:\w+ ){0,2}(?:people|guests|strangers|neighbou?rs|men|women)|for (?:the|your) (?:bathroom|toilet|door|couch))|(?:front|back|end) of the line|queues?)\b", re.I)
ACROSS = re.compile(r"\b(?:throw|threw|fling|flung|hurl|launch|dive|dove|leap|leapt|jump)\w*(?: (?:your|him|her)self)? (?:across|over|on|onto|on top of)\b", re.I)
BY_IT = re.compile(r"\b(?:standing|stands|stand|waits|waiting|posing|poses) (?:right )?(?:by|beside|next to|in front of) (?:\w+ ){0,4}?(couch|table|fridge|bed|desk)\b", re.I)
GONE = re.compile(r"\b(?:no|not|without|missing|isn't|instead of|where's)(?:\s+\w+){0,2}\s*$", re.I)


def _named(m, shot, place):
    """The plan with whoever its joke is about and it forgot. Of ten pictures nobody understood in stories 39 and 41, six had a joke that says "his wife", "the whole street" or "thirty grown adults" and a shot without them."""
    from builder import acting
    if place in ("town", "space"):
        return shot
    rows = lambda k: [r for r in shot.get(k) or [] if isinstance(r, dict)] if isinstance(shot.get(k), list) else []      # noqa: E731
    cast, things, roof = rows("cast"), rows("things"), place == "rooftop"
    say = f"{m.get('words') or ''} . {m.get('joke') or ''}"
    about = lambda rx: any(not GONE.search(say[:h.start()]) and not re.match(r"'s\b", say[h.end():]) for h in rx.finditer(say))      # "past his wife's bed" doesn't need the wife      # noqa: E731
    here = [c.get("who") for c in cast]
    if cast and not roof:                                           # whoever stands down on the lawn makes the one on the roof a dot
        for who, rx in acting._names().items():
            rx = re.compile(rx.pattern + r"|\bold (?:lady|woman)\b", re.I) if who == "neighbor" else rx
            if who != "gus" and who in stage._people() and who not in here and len(cast) < 3 and about(rx):
                spot = next((k for k in ("right", "left", "middle") if k not in [c.get("spot") for c in cast]), "right")
                cast.append({"who": who, "spot": spot, "does": "stand", "mood": (m.get("moods") or {}).get(who, "shocked") if isinstance(m.get("moods"), dict) else "shocked", "looks": here[0]})
                here.append(who)
    if not roof and QUEUE.search(m.get("words") or "") and "line" not in [t.get("kind") for t in things] and cast:      # three people side by side are no line (story 52)
        first = next((c for c in cast if c.get("who") == "gus"), cast[0])
        things = [t for t in things if t.get("kind") != "crowd"] + [{"kind": "line", "spot": "middle", "size": 2}]
        cast, shot = [dict(first, spot="left")], dict(shot, camera={"shot": "wide", "move": "still", "on": "middle"}, action=[a for a in rows("action") if a.get("who") == first.get("who") and a.get("to") not in here])
    by = BY_IT.search(m.get("words") or "")
    if by and len(cast) == 1 and not rows("action") and by.group(1).lower() in (action.FURNITURE.get(place) or {}):      # beside it, not in front of it: the couch was all behind him
        cast, shot = [dict(cast[0], spot="left")], dict(shot, camera={"shot": "wide", "move": "still", "on": by.group(1).lower()})
    if ACROSS.search(m.get("words") or ""):                        # bent over it with both hands on it he looked sick
        shot = dict(shot, action=[dict(a, do="fall onto") if a.get("do") in ("lean on", "touch", "press") and a.get("to") and a["to"] not in here else a for a in rows("action")])
    if not roof and about(CROWD) and "line" not in [t.get("kind") for t in things] and "crowd" not in [t.get("kind") for t in things]:
        things.append({"kind": "crowd", "spot": "back", "size": 2})
    return dict(shot, cast=cast, things=things)


def onto(m, new):
    """A moment told the short way ("gus, duck down") on the picture it had: the same people, furniture and camera, only what's done is new. Without it the bed, the wife and the crowd were gone, and with them the joke."""
    old = m.get("shot")
    if not isinstance(old, dict) or not isinstance(old.get("cast"), list) or not new.get("who") or isinstance(new.get("shot"), dict):
        return None
    cast = [dict(c) for c in old["cast"] if isinstance(c, dict)]
    for who in (new["who"], new.get("to")):
        if who in stage._people() and who not in [c.get("who") for c in cast]:
            cast = [*cast[:2], {"who": who, "spot": next((k for k in ("middle", "left", "right") if k not in [c.get("spot") for c in cast[:2]]), "middle")}]
    me = next((c for c in cast if c.get("who") == new["who"]), None)
    if not me:
        return None
    me.pop("then", None)
    me["does"] = new.get("does") or "stand"
    if new.get("holds"):
        me["holds"] = new["holds"]
    acts = [{k: new[k] for k in ("who", "do", "what", "to", "with", "ends", "text", "part") if new.get(k)}] if new.get("do") else []
    return dict({k: v for k, v in old.items() if k != "action"}, cast=cast, **({"action": acts} if acts else {}))


def _lost(raw, t):
    """What the plan asked for and the shot doesn't have: a thing nobody can draw, an action with nothing to do it to. In story 31 the blanket was "torn off" with nobody under it, and three people stood in a row."""
    have = {c["who"] for c in t["cast"]} | {c["holds"] for c in t["cast"]} | {k["kind"] for k in t["things"]} | {a.get(k) for a in t.get("action") or [] for k in ("what", "to", "with")}
    rows = lambda k: [r for r in raw.get(k) or [] if isinstance(r, dict)] if isinstance(raw.get(k), list) else []      # noqa: E731
    asked = [c.get("who") for c in rows("cast")] + [c.get("holds") for c in rows("cast")] + [k.get("kind") for k in rows("things")]
    queue = "line" in have                                          # they stand in it now
    out = [str(n) for n in dict.fromkeys(asked) if n and n not in have and not (queue and (n in stage._people() or n == "crowd"))]
    why = [f"the action \"{r['do']}\" ({r['why']})" for r in t.get("refused") or []]      # with the reason, or the next picture asks for the same thing again (43 and 44: not one second try helped)
    if why:
        out += why
    elif len(t.get("action") or []) < len(rows("action")):
        out += [f"the action \"{a.get('do')}\"" for a in rows("action") if relations.SAME.get(str(a.get("do")).lower(), a.get("do")) not in [b["do"] for b in t.get("action") or []]]
    return out


def composed(m):
    """One moment as a shot, or None when nothing of it can be shown. A moment with a whole "shot" is drawn like that; the old way knew one action, one camera and people who stand."""
    if isinstance(m.get("shot"), dict):
        t = stage.tidy(_named(m, m["shot"], place_of(m)), place_of(m))
        if t and (t.get("action") or not m["shot"].get("action") or not m.get("do") and (t["things"] or len(t["cast"]) > 1)):      # one action that can't be done is no reason to throw the rest of the picture away: the tree went with it (story 51)
            left = _lost(m["shot"], t)
            return dict(t, say=m["words"], feel=None, sounds=[], big=True, whole=True, joke=str(m.get("joke") or "")[:200], **({"left": left} if left else {}))
        if not (m.get("do") or m.get("does")):
            return None
    people, moods = stage._people(), m.get("moods") if isinstance(m.get("moods"), dict) else {}
    mood = lambda w, k: moods.get(w) if moods.get(w) in stage.MOODS else ("scared", "angry", "shocked")[min(k, 2)]      # noqa: E731
    names = list(dict.fromkeys(w for w in (m.get("who"), m.get("to"), *(["gus"] if YOU.search(str(m.get("words") or "")) else []), *(m.get("also") if isinstance(m.get("also"), list) else [])) if w in people))[:3]
    cast = [{"who": w, "spot": ("left", "middle", "right")[k] if len(names) > 1 else "middle", "does": "stand", "mood": mood(w, k), **({"size": "tiny"} if (m.get("sizes") or {}).get(w) == "tiny" or m.get("do") == "peek out" and k == 0 and "tiny" in str(m.get("words")).lower() else {})} for k, w in enumerate(names)]
    place = place_of(m)
    shot = {"camera": {"shot": "medium", "move": "still", "on": names[0] if names else None}, "cast": cast, "things": []}
    if m.get("do"):
        shot["action"] = [{k: m.get(k) for k in ("who", "do", "what", "to", "with", "ends", "text")}]
    elif m.get("does") and cast:
        cast[0].update(does=m["does"], holds=m.get("holds"))
    t = stage.tidy(_named(m, shot, place), place)
    if not t or m.get("do") and not t.get("action"):
        return None
    return dict(t, say=m["words"], feel=None, sounds=[], big=True, joke=str(m.get("joke") or "")[:200])


NIGHT = re.compile(r"\b(?<!good )(?:tonight|midnight|night)\b(?! (?:stand|light|shirt|table|gown|cream))", re.I)


def shots(moments):
    """{number of the moment: its shot, ready to be drawn}, with everything carried from one to the next as in the video."""
    rows, scenes = [(i, composed(m), place_of(m)) for i, m in enumerate(moments, 1)], []
    for i, x, place in rows:
        if x:
            dark = bool(NIGHT.search(f"{moments[i - 1].get('words') or ''} {(x.get('deed') or '')}"))      # "out into the freezing night", and the sun shone (story 95)
            if not scenes or scenes[-1]["place"] != place or dark and not scenes[-1]["night"]:
                scenes.append({"place": place, "night": dark, "shots": []})
            scenes[-1]["shots"].append(dict(x, moment=i))
    out = {}
    for s in stage.carry(scenes) if scenes else []:
        for x in s["shots"]:
            secs = max(1.8, len(x["say"].split()) / action.PACE, action.seconds_for(x))
            who = [n for a in x.get("action") or [] if not a.get("kept") for n in (a.get("who"), a.get("to")) if n in stage._people()]
            x = dict(x, must={"people": list(dict.fromkeys(who))}) if who else x      # an old lady behind Gus at the window isn't seen banging on it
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
    for i, x in mine.items():                                       # an action the scene before it leaves no room for is dropped there, and nobody used to hear about it
        gone = [*(x.get("left") or []), *(f"the action \"{a['do']}\"" for a in (composed(moments[i - 1]) or {}).get("action") or [] if a["do"] not in [b["do"] for b in x.get("action") or []])]
        if gone:
            wrong[i] = "; ".join([*([wrong[i]] if i in wrong else []), "not in the picture: " + ", ".join(dict.fromkeys(gone))])
    wrong.update({i: "it can't be drawn: " + failed[k] for k, i in enumerate(mine, 1) if k in failed})
    wrong.update({i: "it can't be put together at all" for i in range(1, len(moments) + 1) if i not in made and (only is None or i in only)})
    return {i: f for i, f in zip(mine, files) if f}, wrong


def look(moments, pictures, wrong, lost, folder, name):
    """{number: Claude's row}. One call, and none for what was asked before a restart."""
    from builder import make, preview
    rows = [{"moment": i, "words": m["words"], "must_be_clear": m.get("joke") or " ".join(str(v) for v in (m.get("who"), m.get("do") or m.get("does"), m.get("what"), m.get("to"), m.get("ends")) if v), "planned": {k: m[k] for k in ("place", "who", "do", "does", "holds", "what", "to", "with", "ends", "also", "shot", "gag") if m.get(k)},
             **({"measured_wrong": wrong[i]} if i in wrong else {})} for i, m in enumerate(moments, 1) if i in pictures]
    none = [{"moment": len(moments) + k, "words": r["words"], "must_be_clear": r.get("joke") or r["words"]} for k, r in enumerate(lost, 1)] + [{"moment": i, "words": m["words"], "must_be_clear": m.get("joke") or ""} for i, m in enumerate(moments, 1) if i in wrong and i not in pictures]
    if not rows and not none:
        return {}
    path, key = folder / f"{name}.json", make._digest([rows, none, make._worker_version()])
    ans = make._done(path, key)
    if ans is None:
        ans = ask.data(PROMPT.format(rows="\n".join(json.dumps(r) for r in rows) or "(none)", clear=CLEAR, picture=PICTURE, gags=gags.asked(), menu=stage.menu(), lost=LOST.format(rows="\n".join(json.dumps(r) for r in none)) if none else ""),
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
    if isinstance((new or {}).get("gag"), (dict, str)) and gags.on():      # one that was tried out beforehand
        row = gags.whole({**{k: m[k] for k in ("words", "joke", "big") if m.get(k) and (k != "joke" or not m.get("gag"))}, "place": new.get("place") or m.get("place"), "gag": new["gag"]})
        if row.get("gag"):
            return row
    raw = new.get("shot") if isinstance((new or {}).get("shot"), dict) else new if isinstance((new or {}).get("cast"), list) or isinstance((new or {}).get("action"), list) else None
    if raw:
        place = next((p for p in (raw.get("place"), new.get("place"), m.get("place")) if p in stage.places()), None)
        row = {**{k: m[k] for k in ("words", "joke", "big") if m.get(k)}, "place": place, "shot": {k: raw[k] for k in ("camera", "cast", "action", "things") if raw.get(k)}}
        t = composed(row)
        if not t:
            return None
        a = next(iter(t.get("action") or []), None)                 # said in the short way too: the shot planner reads it, and into_shots looks for it
        one = next((c for c in t["cast"] if c["does"] != "stand"), None)
        return {**row, **({k: a[k] for k in ("who", "do", "what", "to", "with", "ends", "text") if a.get(k)} if a else {"who": one["who"], "does": one["does"], **({"holds": one["holds"]} if one["holds"] else {})} if one else {}),
                "also": [c["who"] for c in t["cast"]], "moods": {c["who"]: c["mood"] for c in t["cast"]}}
    if not new or not (new.get("do") or new.get("does")):
        return None
    got = drawable.can(new)
    if not got:
        return None
    place = new.get("place") if new.get("place") in stage.places() else m.get("place")
    if place == m.get("place"):
        there = onto(m, {**new, **got})
        row = there and _with(m, {"shot": there})
        if row:
            return row
    keep = {k: m[k] for k in ("words", "joke", "big", "sizes") if m.get(k)}
    row = {**keep, **got, "place": place, "also": new.get("also") if isinstance(new.get("also"), list) else m.get("also"), "moods": new.get("moods") if isinstance(new.get("moods"), dict) else m.get("moods")}
    return row if composed(row) else None


def _same(a, b):
    """Is it the same composition?"""
    return all((a.get(k) or "") == (b.get(k) or "") for k in ("place", "who", "do", "does", "what", "to", "with", "ends", "shot"))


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
        hard = lambda i, wrong: bool(HARD.search(wrong.get(i, "")))      # noqa: E731
        clear = lambda i, seen, wrong: not hard(i, wrong) and seen[i]["clear"] >= CLEAR if i in seen else i not in wrong      # what was looked at counts by what was seen, not by the measurement      # noqa: E731
        weak = [i for i in range(1, len(rows) + 1) if i > len(big) or not clear(i, seen, wrong)]
        for i in range(1, len(rows) + 1):
            notes[i] = {"words": rows[i - 1]["words"], "joke": rows[i - 1].get("joke") or "", "state": "open" if i in weak else "shown", "clear": seen.get(i, {}).get("clear"), "wrong": wrong.get(i) or (seen.get(i, {}).get("seen") if i in weak else "") or ""}
        for i in weak:
            if rows[i - 1].get("gag") and i in seen:
                notes[i]["missed"] = rows[i - 1]["gag"]
        wishes = {}
        for i in weak:                                              # what kind of mistake first: only a missing drawing is learned
            r = seen.get(i, {})
            miss = r.get("missing") if r.get("missing", {}).get("name") else None
            fault = diagnose.sort(f"{wrong.get(i, '')} {r.get('seen') or ''}", miss, r.get("fault"))
            notes[i]["fault"] = fault
            if fault == "asset" and miss:
                wishes[i] = miss
        learned = artist.learn(artist.want(list(wishes.values()), video_id), beat, keep=keep, video_id=video_id) if wishes else []
        other, third = {}, {}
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
                good = clear(i, again, bad)
                if good or not hard(i, bad) and now is not None and now > before:
                    rows[i - 1] = m
                    notes[i].update(state="simpler" if good else "open", clear=now, wrong="" if good else str(again[i].get("seen") or ""), shows=" ".join(str(m[k]) for k in ("who", "do", "does", "what", "to", "ends") if m.get(k)))
                if not good and again.get(i, {}).get("instead"):
                    seen.setdefault(i, {})["instead"] = again[i]["instead"]
                if not good and again.get(i, {}).get("better"):
                    third[i] = again[i]["better"]
        lines, had = {}, {}
        for i in weak:                                              # last of all the words of that one line
            if notes[i]["state"] != "open" or swaps < 1:
                continue
            m = _with(rows[i - 1], third.get(i))                    # whoever saw both tries knows best what was wrong: that picture first, with the words as they are. It was asked for and thrown away
            if m and not _same(m, rows[i - 1]):
                trial = [q for q in (*rows[:i - 1], m) if q.get("do") or q.get("does") or q.get("shot")]
                pics, bad = tested(trial, folder / f"third{i}", beat, {len(trial)})
                if pics and not bad:
                    swaps -= 1
                    lines.update({i: f for f in pics.values()})
                    had[i] = rows[i - 1], dict(notes[i])
                    rows[i - 1] = m
                    notes[i].update(state="simpler", shows=" ".join(str(m[k]) for k in ("who", "do", "does", "what", "to", "ends") if m.get(k)))
                    continue
            new = seen.get(i, {}).get("instead") or (rows[i - 1].get("instead") if isinstance(rows[i - 1].get("instead"), dict) else {})
            m = _with(rows[i - 1], new)
            got = drawable.reworded(story, rows[i - 1]["words"], new.get("words"), problems) if m else None
            if not got:
                continue
            m = dict(m, words=got[2], joke=drawable.joke_now(rows[i - 1], dict(m, joke=new.get("joke"))))
            trial = [q for q in (*rows[:i - 1], m) if q.get("do") or q.get("does") or q.get("shot")]      # with what the moments before it leave behind: alone, Gus had lost his blanket and the crowd (story 37)
            pics, bad = tested(trial, folder / f"line{i}", beat, {len(trial)})
            if hard(len(trial), bad) or bad and not pics:
                continue
            story, rows[i - 1], swaps = got[0], m, swaps - 1
            lines.update({i: f for f in pics.values()})
            notes[i].update(state="reworded", old=got[1], words=got[2], joke=m["joke"], shows=" ".join(str(m[k]) for k in ("who", "do", "does", "what", "to", "ends") if m.get(k)))
        if lines and ask.room(1 + keep)[0]:                          # measured isn't seen: the new lines are looked at like all the others
            beat("Looking at the reworded moments")
            for i, r in look(rows, lines, {}, [], folder, "jokes-3").items():
                if i in lines:
                    if i in had and r["clear"] <= (had[i][1].get("clear") or 0) and r["clear"] < CLEAR:      # no better than what there was
                        rows[i - 1], notes[i] = had[i]
                        continue
                    notes[i]["clear"] = r["clear"]
                    if r["clear"] < CLEAR:
                        notes[i].update(state="open", wrong=str(r.get("seen") or ""), fault=diagnose.sort(str(r.get("seen") or ""), None, r.get("fault")))
    except Interrupted:
        raise
    except Exception as e:                                          # the story passed: it goes on, and the check of all shots still comes
        db.log(f"The big moments weren't tried out: {type(e).__name__}: {e}", db.video(video_id)["project_id"])
        return story, moments, [dict(n, state="untested") for n in notes.values()]
    for i, m in enumerate(rows, 1):                                 # which of the tried pictures it is, and how it went: gags.failing()
        if m.get("gag") and i in notes:
            notes[i]["gag"] = m["gag"]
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
