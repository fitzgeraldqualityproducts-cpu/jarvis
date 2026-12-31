"""Somebody who hears the story once and knows nothing else: no plan, no rules, no idea what it was meant to say.

The editor (write.judge) reads a story with its plan beside it, so it fills every hole without noticing. On 2026-12-26 it gave a story 7.9 in which a howling dog, a fake pregnancy, a
secret due date and an exploding water cooler all went wrong together, and Connor said: "the chaotic scripts are not making sense anymore", and "only one thing should go wrong at a
time and it should progressively get worse".

So hear() makes one call with nothing but the words. It retells the story step by step, each with the words that caused it, and code decides (wrong()): a step that nothing in the
story caused, a second problem next to the first, a sentence in which two things go wrong, or trouble that doesn't grow sends the story back. It also hears the final words, after lines were
changed to fit the drawings (heard_again()), because those changes used to go out unread."""
import re

from builder import ask, db

# Set by eleven listens to seven stories on 2026-12-26. "sense" was the same at every listen: 8 for the two stories that confused Connor, 9 for the three they liked. What the listener
# lists (others, lost, steps) changed from one listen to the next, so by itself it once let a confusing story through.
SENSE = 9                       # 1-10, how well a listener could retell it
LAST = 8                        # on a story's last try: one small stumble is better than no cartoon, as long as it has one problem
LOST = 1                        # this many places where a listener has to guess are still fine; they go into the polish
MORE = 1                        # one small thing beside the main problem still passes: the pizza story Connor liked best has the bill for the pizzas
PILE = 3                        # this many new disasters in one step are a pile-up; two are often one crash with a result
PURPOSE = "first listen"

PROMPT = """You hear this story once, read aloud, in a 3D cartoon on TikTok. You know nothing else about it, and you can't rewind. "You" is the man it happens to.

{title}
{story}

Retell it from what was SAID, never from what was probably meant. A cartoon may be ridiculous: a silly rule the story states ("nobody leaves while there's still a question") is fine, and so is
everything that follows from it. What isn't fine is a thing that happens without a reason you were given, or a reason that you have to work out yourself.

- "problem": the ONE thing that goes wrong, in under 12 words. "others": other problems that run beside it and aren't just that same one getting bigger, each in under 8 words. NOT another problem: what
  is at stake or what he's late for (he'll be fired, it's her birthday), and what the problem or his fix directly causes (he's wet because the pipe he broke still leaks; the men he insulted chase him).
  Another problem: a different trouble with its own cause or its own rule, that would still be there if the first one were solved. Empty when there's only one.
- "steps": every event that changes things for "you", in order, up to 10. For each: "words": 3 to 8 words copied from the story where it happens. "because": the 3 to 10 words copied from EARLIER in the story, or
  from the same sentence, that made it happen, or empty when nothing said so. "follows": true when a stranger gets at once why this happens now, false when they'd think "wait, why?". "wrong_at_once": how many NEW things go
  wrong in this one step (0 = none, a try or a relief; 1 = one, also when one crash has several results; more = that many different troubles at the same moment). "trouble": how badly off "you" are right after it, 1 to 10
- "lost": the places where you'd have to guess who, what or why, or where a new person, thing or rule turns up without a word about it. "words" copied from the story, and "why" in under 20 words. Only real ones: what you'd
  really stumble over. Empty when you followed it all.
- "retold": the whole story as you'd tell it to a friend, in 3 sentences.
- "sense": 1-10. 10 = you could retell every step and why it happened. 8 = one small stumble. 6 = you got the joke but had to guess at a turn. 4 = a string of wild things. 2 = you gave up.

JSON: {{"problem": "", "others": [], "steps": [{{"words": "", "because": "", "follows": true, "wrong_at_once": 1, "trouble": 1}}], "lost": [{{"words": "", "why": ""}}], "retold": "", "sense": 1}}"""


def _bare(text):
    return re.findall(r"[a-z0-9']+", str(text or "").lower().replace("\u2019", "'"))


def said(story, words):
    """Are these words really in the story? A listener's quote may skip a comma, never make something up."""
    have, want = " " + " ".join(_bare(story)) + " ", _bare(words)
    return bool(want) and " " + " ".join(want) + " " in have


def _num(v, lo, hi, other):
    try:
        return min(hi, max(lo, float(v)))
    except (TypeError, ValueError):
        return other


def _line(v, most=200):
    return " ".join(str(v or "").split())[:most]


def hear(title, story, model=None):
    """What a stranger understood, in one call: {"problem", "others", "steps", "lost", "retold", "sense"}. None when the answer can't be used: never a reason to turn a story down."""
    ans = ask.data(PROMPT.format(title=title, story=story), PURPOSE, model=model)
    if not isinstance(ans, dict) or _num(ans.get("sense"), 1, 10, None) is None or not isinstance(ans.get("steps"), list):
        return None
    steps = [{"words": _line(x.get("words")), "because": _line(x.get("because")), "follows": x.get("follows") is not False, "wrong_at_once": int(_num(x.get("wrong_at_once"), 0, 9, 1)),
              "trouble": _num(x.get("trouble"), 1, 10, 5)} for x in ans["steps"] if isinstance(x, dict) and said(story, x.get("words"))]
    lost = [{"words": _line(x.get("words")), "why": _line(x.get("why"))} for x in ans.get("lost") or [] if isinstance(x, dict) and said(story, x.get("words"))] if isinstance(ans.get("lost"), list) else []
    others = [_line(x, 100) for x in ans.get("others") or [] if _line(x).lower().strip(".") not in ("", "none", "no", "nothing")] if isinstance(ans.get("others"), list) else []
    return {"problem": _line(ans.get("problem")), "others": others, "steps": steps, "lost": lost, "retold": _line(ans.get("retold"), 700), "sense": _num(ans.get("sense"), 1, 10, 1)}


def jumps(heard):
    """The steps that nothing caused, the first one aside: that one is how the story starts."""
    return [x for x in heard["steps"][1:] if not x["follows"]]


def places(heard):
    """(steps nothing caused, other spots where a listener had to guess), each place once. In cartoon 65 one surprise was counted twice, as "reads you the note: not connected" and "not connected. It's a
    fucking ornament!", and that second place threw the whole story away."""
    gone = jumps(heard)
    return gone, [x for x in heard["lost"] if not any(_same_place(x["words"], g["words"]) for g in gone)]


def _same_place(a, b):
    """Two quotes for one spot: one is in the other, or they share at least two words in a row where one ends and the other begins."""
    a, b = _bare(a), _bare(b)
    if not a or not b:
        return False
    inside = lambda q, p: any(p[i:i + len(q)] == q for i in range(len(p) - len(q) + 1))      # noqa: E731
    return inside(a, b) or inside(b, a) or any(a[-n:] == b[:n] or b[-n:] == a[:n] for n in range(2, min(len(a), len(b)) + 1))


def wrong(heard, last=False):
    """Why the story goes back, as notes for the writer ([] = it makes sense). last = there's no other try after this one."""
    if not heard:
        return []
    out, (gone, lost) = [], places(heard)
    if len(heard["others"]) > MORE:
        out.append(f"only one thing may go wrong, and here it's \"{heard['problem']}\". Take these other problems out completely, with everything that hangs on them, and let the first one get bigger instead: " +
                   "; ".join(heard["others"][:3]))
    pile = [x["words"] for x in heard["steps"] if x["wrong_at_once"] > 1]
    if len(pile) > 1 or any(x["wrong_at_once"] >= PILE for x in heard["steps"]):
        out.append("several things go wrong at the same moment; keep the one that is the main problem getting worse and cut the rest: " + "; ".join(f'"{w}"' for w in pile[:3]))
    if len(gone) + len(lost) > LOST or heard["sense"] < (LAST if last else SENSE):
        rows = [f"\"{x['words']}\" (nothing said why it happens)" for x in gone] + [f"\"{x['words']}\" ({x['why']})" for x in heard["lost"]]
        out.append("somebody who hears it once can't follow it here, so give the reason in plain words before it happens, or cut it: " + "; ".join(rows[:5]) if rows else
                   "somebody who hears it once can't retell it; tell fewer things, each with its reason. They understood: " + heard["retold"][:300])
    return out


def small(heard):
    """What a story that makes sense could still say more clearly: for the polish."""
    return [f"\"{x['words']}\": {x['why']}" for x in (heard or {}).get("lost") or []]


def at(heard, words):
    """Does the listener get lost at these words?"""
    mine = " ".join(_bare(words))
    spots = [x["words"] for x in (heard or {}).get("lost") or []] + [x["words"] for x in jumps(heard)] if heard else []
    return any(s and (s in mine or mine in s) for s in (" ".join(_bare(w)) for w in spots))


def heard_again(video_id, draft, moments, model=None, keep=4):
    """The story after lines were changed for the drawings, heard once more. Changed lines at which a listener gets lost go back to the words that passed. (draft, moments)"""
    v = db.video(video_id)
    done = v["meta"].get("drawable") or {}
    pairs = [c for c in done.get("changed") or [] if len(c) == 2 and c[0] != c[1]]
    if not pairs or done.get("story") != draft["story"] or done.get("heard") or not ask.room(1 + keep)[0]:
        return draft, moments
    heard = hear(draft["title"], draft["story"], model)
    if heard is None:
        return draft, moments
    story, back = draft["story"], []
    for old, new in pairs:
        if story.count(new) == 1 and at(heard, new):
            story, moments = story.replace(new, old), [m for m in moments if m["words"] != new]
            back.append([new, old])
    new = dict(draft, story=story, scenes=[{"say": story, "shots": []}])
    db.merge_meta(video_id, drawable=dict(done, story=story, moments=moments, heard=heard, put_back=back), **({"story": new} if back else {}))
    if back:
        db.log(f"Put {len(back)} lines of \"{draft['title']}\" back, because the changed ones were hard to follow: " + "; ".join(f'"{a}"' for a, _ in back), v["project_id"])
    return new if back else draft, moments


# ------------------------------------------------------------------------------------------ a few words instead of another story
MENDS = 3                       # at most this many spots; more, and the story itself is the problem

MEND = """This story for a 3D cartoon on TikTok is good and has passed every check but one: somebody who heard it once got lost here:
{spots}

{title}
{story}

Close these with the smallest change there is, and leave every other word alone. A reason or a hint belongs EARLIER, in a sentence that's there already, and a few plain words are enough ("the boxes all have
bows on them"); it may not give the ending away. Or say it plainer at the spot itself. The same voice, the same swearing, no new event, person or rule. It may get at most {room} words longer in all, so
cut some words in the sentences you touch.

JSON: {{"edits": [{{"old": "one whole sentence copied exactly from the story", "new": "that sentence as it should be"}}]}}, 1 to 4 of them"""


def small_enough(heard, last=False):
    """Only a few words are missing: one problem, no pile-up, and the listener stumbled at one to three spots."""
    if not heard:
        return False
    notes = wrong(heard, last)
    return len(notes) == 1 and notes[0].startswith("somebody who hears it once can't follow") and 0 < sum(map(len, places(heard))) <= MENDS


def mended(title, story, heard, room=12, model=None):
    """The story with those spots closed by changing a few sentences, or None. One call. In cartoon 58 a story with 7.5 of 10 was thrown away because nothing hinted that the parcels were wedding presents;
    two whole rewrites and a coached one hadn't closed it, and one of them made it too long."""
    spots = "\n".join([f"- \"{x['words']}\": nothing said why it happens" for x in jumps(heard)] + [f"- \"{x['words']}\": {x['why']}" for x in heard["lost"]])
    ans = ask.data(MEND.format(title=title, story=story, spots=spots, room=max(0, room)), "story", model=model)
    out, done = story, 0
    for e in (ans.get("edits") if isinstance(ans, dict) and isinstance(ans.get("edits"), list) else [])[:4]:
        old, new = (" ".join(str((e if isinstance(e, dict) else {}).get(k) or "").split()) for k in ("old", "new"))
        if old and new and old != new and out.count(old) == 1:
            out, done = out.replace(old, new), done + 1
    return out if done else None
