"""The odds of a story before it is drawn, from how the same things really came out (Connor's pick B, 2027-01-01).

The report card (reportcard.py) counts every action by its word alone: "lie" or "pick up", whatever it is done to. That is its weak spot. The same three stories, drawn again after some
twenty rounds of fixes, went from 18 to 50 right shots of 123 and stayed there, and what failed was nearly always a word the card called fine, done to something it had never met:
sitting came out on the couch and went through the bed, a cup was picked up and a table was not. So this module counts the pair, from the same marks of the same finished cartoons:

pairs()     what one planned shot asks for, as "slam door", "clutch suitcase", "poke somebody"
count()     {pair: [did a viewer see it, for each shot it was in]} over the latest checked cartoons (more of them than the card reads: a pair is met far less often than a word)
card()      each pair as "well", "mixed" or "badly", once it was seen often enough
lines()     that, as two lines of the report card: one list for whoever writes, never a second one that says something else (reportcard.menu adds them)
cost()      what a storyline loses in the ranking for standing on what rarely comes out: beside simple.cost in write.plan, switched off by itself
told()      the same as a sentence for the log, so it can be read afterwards why a storyline was passed over

A pair's verdict goes before its word's: "sit couch" that comes out well isn't held back by "sit" that is hit and miss, and the other way round.
No Claude calls. Option "odds" (on); 0 = storylines are ranked as before and the card has no lines by pair."""
import re

from builder import db, reportcard

LATEST = 20                     # cartoons that count for a pair
ENOUGH = 3                      # shots before anything is said about one
COST = 8                        # what a storyline loses when every one of its steps stands on something that rarely comes out (in proportion when some do); a rating goes to 50
UNTRIED = .5                    # of that, for a step that needs hands on something nobody has seen come out yet
SHOWN = 12                      # pairs in a line of the card at most
SOMEBODY = "somebody"
PEOPLE = re.compile(r"\b(?:him|her|them|s?he|they|wife|boss|neighbou?r|brother|somebody|someone|everyone)\b")      # a storyline names whoever it is done to like this


def on():
    from builder import options
    return bool(options.all().get("odds", 1))


def pairs(shot):
    """{"do what"} one planned shot asks the drawing for; whoever it is done to is "somebody"."""
    people = {c.get("who") for c in shot.get("cast") or [] if isinstance(c, dict)}
    out = set()
    for a in shot.get("action") or []:
        if not (isinstance(a, dict) and a.get("do")) or a.get("kept"):
            continue
        for to in (a.get("what"), a.get("to")):
            if to:
                out.add(f"{a['do']} {SOMEBODY if to in people else to}")
    return out


def read(script, look, into=None):
    """Adds one checked cartoon: {pair: [True|False for each shot it was in]}."""
    into = {} if into is None else into
    marks = (look or {}).get("audit") or {}
    shots = [x for s in (script or {}).get("scenes") or [] for x in s.get("shots") or []]
    for n, x in enumerate(shots, 1):
        row = marks.get(str(n))
        if isinstance(row, dict) and isinstance(row.get("marks"), dict):
            for pair in pairs(x):
                into.setdefault(pair, []).append(reportcard._worked("action", row["marks"]))
    return into


def count(latest=LATEST):
    out = {}
    for v in db.q("SELECT script, meta FROM videos WHERE meta LIKE '%\"audit\"%' ORDER BY id DESC LIMIT ?", latest):
        read(db.loads(v["script"], {}), (db.loads(v["meta"], {}) or {}).get("look"), out)
    return out


def hands(latest=LATEST):
    """(right, shots) with something done to a thing or a person, and (right, shots) without, in the latest checked cartoons. On 2027-01-01, by the last check's own verdicts over twenty
    cartoons: 129 of 480 with, 185 of 344 without, and not one pair had come out well three times. What is done to something is what fails, far more than which thing."""
    with_, without = [], []
    for v in db.q("SELECT script, meta FROM videos WHERE meta LIKE '%\"audit\"%' ORDER BY id DESC LIMIT ?", latest):
        marks = ((db.loads(v["meta"], {}) or {}).get("look") or {}).get("audit") or {}
        for n, x in enumerate((x for s in (db.loads(v["script"], {}) or {}).get("scenes") or [] for x in s.get("shots") or []), 1):
            row = marks.get(str(n))
            if isinstance(row, dict) and isinstance(row.get("marks"), dict):
                (with_ if pairs(x) else without).append(reportcard._worked("action" if pairs(x) else "pose", row["marks"]))
    return (sum(with_), len(with_)), (sum(without), len(without))


def card(counted=None):
    """{pair: ("well"|"mixed"|"badly", shots that worked, shots)} for what was seen often enough."""
    out = {}
    for pair, rows in (count() if counted is None else counted).items():
        if len(rows) >= ENOUGH:
            share = sum(rows) / len(rows)
            out[pair] = ("well" if share >= reportcard.WELL else "badly" if share < reportcard.BADLY else "mixed", sum(rows), len(rows))
    return out


def lines(counted=None):
    """The report card's lines by pair, or "" while there is too little to say."""
    if counted is None and not on():
        return ""
    got = card(counted)
    rows = {how: sorted(((p, g, t) for p, (h, g, t) in got.items() if h == how), key=lambda r: (-r[2], r[0]))[:SHOWN] for how in ("well", "badly")}
    if not (rows["well"] or rows["badly"]):
        return ""
    out = ["\nTHE SAME, BY WHAT IT IS DONE TO (this goes before the word alone above: an action that comes out with one thing fails with another):"]
    out += [f"- {said}: " + ", ".join(f"{p} ({g} of {t})" for p, g, t in rows[how]) for how, said in (("well", "comes out well"), ("badly", "rarely comes out")) if rows[how]]
    if rows["well"]:
        out.append("Where a step needs what rarely comes out here, tell the same trouble with a pair that comes out well: another thing for the same action, or another action with the same thing.")
    else:
        out.append("Nothing that is done to a thing or to a person has come out well three times yet. Where a step needs one of these, tell the same trouble with what a body does alone and the thing simply being there.")
    if counted is None:
        (a, b), (c, d) = hands()
        if b >= 20 and d >= 20 and c / d > a / b:
            out.append(f"In the latest cartoons a shot where somebody does something TO a thing or a person came out {a} times in {b}, a shot without that {c} times in {d}. So a storyline is the safer "
                       "the fewer of its steps need hands on something: keep those for the one or two moments the joke can't do without, and let the rest be seen in what a body does by itself.")
    return "\n".join(out)


def _units(line):
    return [t for t in [str(t) for t in line.get("steps") or []] + [str(line.get(k) or "") for k in ("joke", "ending")] if t.strip()]


def _weak(text, pair_card, word_card):
    """What in one step of a storyline rarely comes out: [pair or word]. A pair that is known speaks for its action and its thing."""
    named = reportcard._named(text)
    acts = [n for k, n in named if k in ("action", "pose")]
    low = text.lower()
    there = lambda t: bool(PEOPLE.search(low)) if t == SOMEBODY else bool(re.search(rf"(?<![\w-]){re.escape(t)}(?:e?s)?(?![\w-])", low))      # noqa: E731
    out, spoken = [], set()
    for pair, how in pair_card.items():
        a, _, t = next(((a, " ", pair[len(a) + 1:]) for a in acts if pair.startswith(a + " ")), ("", "", ""))
        if a and there(t):
            spoken |= {a, t}
            if how[0] == "badly":
                out.append(pair)
    for kind, n in named:
        if n not in spoken and (word_card.get((kind, n)) or ("",))[0] == "badly":
            out.append(n)
    return sorted(set(out))


def weak(line, cards=None):
    """[[what rarely comes out] for each step of a storyline, its joke and its ending]."""
    pair_card, word_card = cards if cards is not None else (card(), reportcard.card())
    return [_weak(t, pair_card, word_card) for t in _units(line)]


def untried(line, cards=None):
    """[does this step need hands on something that no finished cartoon has shown to come out] for each step of a storyline, its joke and its ending. Cartoon 81 (2027-01-01, the first
    short one) was picked with a cost of 0: a bucket balanced on a door, a couch tipped up, a floor stomped through, none of them ever drawn, so nothing was known against them. Over twenty
    cartoons such a shot came out one time in four, half as often as one without."""
    pair_card, word_card = cards if cards is not None else (card(), reportcard.card())
    out = []
    for t in _units(line):
        acts = {n for k, n in reportcard._named(t) if k == "action"}
        well = {a for a in acts for pair, how in pair_card.items() if pair.startswith(a + " ") and how[0] == "well"} | {a for a in acts if (word_card.get(("action", a)) or ("",))[0] == "well"}
        out.append(bool(acts - well))
    return out


def cost(line, cards=None):
    """What a storyline loses in the ranking (0 when "odds" is off or nothing is known yet): COST times the share of its steps that stand on something that rarely comes out."""
    if cards is None and not on():
        return 0
    try:
        found = weak(line, cards)
    except Exception as e:                                          # a help for the ranking: a story is planned without it too
        print(f"(cartoon: no odds for a storyline: {e})", flush=True)
        return 0
    try:
        new = untried(line, cards)
    except Exception:
        new = [False] * len(found)
    return round(COST * sum(1 if w else UNTRIED if n else 0 for w, n in zip(found, new)) / len(found), 1) if found else 0


def told(line, cards=None):
    """"2 of its 5 steps stand on what rarely comes out (lie bed, lift)" or ""."""
    try:
        found = weak(line, cards) if cards is not None or on() else []
    except Exception:
        return ""
    names = sorted({w for row in found for w in row})
    try:
        new = sum(1 for w, n in zip(found, untried(line, cards) if cards is not None or on() else []) if n and not w)
    except Exception:
        new = 0
    out = [f"{sum(1 for w in found if w)} of its {len(found)} steps stand on what rarely comes out ({', '.join(names[:6])})"] if names else []
    return "; ".join(out + ([f"{new} more need hands on something that hasn't come out yet"] if new else []))


def rate(lines):
    """[(cost, told)] for storylines, with the cards read once."""
    if not on():
        return [(0, "") for _ in lines]
    try:
        cards = (card(), reportcard.card())
    except Exception as e:
        print(f"(cartoon: no odds for the storylines: {e})", flush=True)
        return [(0, "") for _ in lines]
    return [(cost(x, cards), told(x, cards)) for x in lines]


def main(args=None):
    """`python -m builder.odds`: the card by pair as the writer reads it, and how many shots it stands on. No Claude calls."""
    counted = count()
    print(f"{sum(len(r) for r in counted.values())} judged actions in the latest {LATEST} checked cartoons, {len(counted)} different pairs, {len(card(counted))} seen at least {ENOUGH} times.")
    print(lines(counted) or "Too little yet to say anything by pair.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
