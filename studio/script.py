"""Scripts (Phase 6): write, pick a hook, fact-check, revise.

write(topic)         Claude (no web) writes 5 hooks and an 18-27 s script from the topic's CHECKED
                     sources only. Every line says which facts it uses; every number that's worked
                     out is given as a calculation (an expression we can re-run here).
hook_checks(hook)    the hard rules for an opening line (short, concrete, honest, no clickbait).
review(draft, topic) a separate Claude pass WITH web search: each claim checked against its source,
                     the hooks scored, originality judged. Calculations are re-run in Python, so a
                     wrong number can't slip through on Claude's word.
make(topic, vid)     write -> review -> (one revision with the problems listed) -> review again.
                     Saves every version to the scripts table and claim verdicts to sources.
                     Raises ScriptRejected when the script still fails, so nothing unchecked moves on."""
import ast
import json
import math
import operator
import re
import time

from studio import coach, db, guard, rules
from studio.certainty import ASK as CERTAINTY_ASK      # each claim's "status" (master upgrade fix 1)

WORDS_MIN, WORDS_MAX = rules.WORDS      # Connor's choice (2026-12-10): 52-57 words with a 25 s maximum (ninth directive)
HOOK_MAX_WORDS = rules.HOOK_MAX_WORDS   # said by rules.HOOK_BY (5 s)
HOOK_GRAB_WORDS = rules.HOOK_GRAB_WORDS # the question or number in the first 4 words (by 1.5 s)
HOOK_SPOKEN_MAX = rules.HOOK_SPOKEN_MAX # words once numbers and units are read out ("1,670 km" is 6)


def _wr():
    """The word limits for the Short being written: Connor's 52-57, or a length test's own while one runs."""
    o = rules.length_override()
    return tuple(o["words"]) if o and o.get("words") else (WORDS_MIN, WORDS_MAX)


def _aim():
    """The word count a writer is told to aim for: just inside the limits. ("5 over the least, 3 under the most" was
    written for a 20-word range; with 52-57 it read "57-54".)"""
    lo, hi = _wr()
    return f"{lo + 1}-{hi - 1}"


def _secs():
    lo, hi = rules.seconds()
    return f"{lo:g}-{hi:g} seconds"


CLICKBAIT = ("you won't believe", "you wont believe", "shocking", "insane", "mind-blowing", "mind blowing",
             "nobody is talking about", "they don't want you to know", "100% true", "in this video", "hey guys",
             "make sure to subscribe", "wait for it", "gone wrong")
HOOK_WEIGHTS = {"curiosity": 0.3, "clarity": 0.2, "specificity": 0.2, "honesty": 0.2, "speed": 0.1, "visual": 0.1,
                "proven": 0.2}            # "proven": vs this channel's best-holding openings (only once there are some)
ANSWERED_MIN = 4                        # the payoff must answer the hook's question at least this well (0-10)
PROVEN_WEAK = 5                         # a chosen hook rated under this against the best openings gets an editor note
CALC_TOLERANCE = 0.03                   # a stated result may be rounded by up to 3%
MAX_REVISIONS = 2                       # a draft and up to two rewrites with the reviewer's notes
WORD_SLACK = 4                          # words outside the limit that are a note, not a stop (rules diet, 2026-12-07)
SIMILAR_SCRIPT = 0.6                    # word overlap with an earlier script that counts as a remake


from studio.jobs import Permanent  # noqa: E402


class ScriptRejected(Permanent):
    """The script can't be made right; the job stops instead of retrying."""


# ---------- re-running calculations ----------

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"sqrt": math.sqrt, "log10": math.log10, "log": math.log, "exp": math.exp, "sin": math.sin,
          "cos": math.cos, "tan": math.tan, "radians": math.radians, "abs": abs, "round": round,
          "min": min, "max": max}
_CONSTS = {"pi": math.pi, "e": math.e, "g": 9.81, "c": 299_792_458.0}


def calc(expr):
    """Safely evaluates a plain arithmetic expression (numbers, + - * / **, a few maths functions)."""
    expr = str(expr).replace("^", "**").replace("×", "*").replace("÷", "/")
    expr = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", expr)                # 1,000 -> 1000 (not f(a, b))
    expr = re.sub(r"(?<=\d)_(?=\d)", "", expr)

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 100:
                raise ValueError("exponent too large")
            return _OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Name) and n.id in _CONSTS:
            return _CONSTS[n.id]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
            return _FUNCS[n.func.id](*[ev(a) for a in n.args])
        raise ValueError(f"not plain arithmetic: {ast.dump(n)[:80]}")
    return float(ev(ast.parse(expr, mode="eval")))


def check_calcs(calcs):
    """[{expr, result, unit, ok, actual, problem}] for the script's worked-out numbers."""
    out = []
    for c in calcs or []:
        c = dict(c) if isinstance(c, dict) else {"expr": str(c)}
        try:
            actual = calc(c.get("expr", ""))
            stated = float(str(c.get("result")).replace(",", ""))
            ok = math.isclose(actual, stated, rel_tol=CALC_TOLERANCE, abs_tol=1e-9)
            c.update(actual=round(actual, 6), ok=ok,
                     problem=None if ok else f"{c.get('expr')} is {actual:.4g}, not {stated:g}")
        except Exception as e:
            c.update(actual=None, ok=False, problem=f"couldn't re-run {c.get('expr')!r}: {e}")
        out.append(c)
    return out


# ---------- hooks ----------

def hook_checks(hook):
    """Problems with an opening line (empty list = passes the hard rules)."""
    h = " ".join(str(hook).split())
    low = h.lower()
    problems = []
    words = len(h.split())
    if not h:
        return ["empty"]
    if words > HOOK_MAX_WORDS:
        problems.append(f"{words} words (max {HOOK_MAX_WORDS}, said by {rules.HOOK_BY:g} seconds)")
    else:
        said = hook_spoken_words(h)
        if said > HOOK_SPOKEN_MAX:
            problems.append(f"{said} words when read aloud (numbers and units said out, max {HOOK_SPOKEN_MAX}), about "
                            f"{said / rules.PACE:.1f} s: it must be said by {rules.HOOK_BY:g} seconds, so use a rounder "
                            f"number or fewer words")
    for c in CLICKBAIT:
        if c in low:
            problems.append(f"clickbait phrase \"{c}\"")
    big = r"\b(hundred|thousand|million|billion|trillion)s?\b"     # "a billion tons" is a number too
    if not (re.search(r"\d", h) or "?" in h or re.search(r"\b(why|how|what|which|if)\b", low) or re.search(big, low)):
        problems.append("no concrete number or question")
    if low.startswith(("so,", "so ", "hi", "hello", "today", "in this video", "have you ever", "let's", "did you know")):
        problems.append("slow start")
    try:                                           # the gold set is inspiration only, never copied
        from studio import goldset
        theirs = goldset.copied_hook(h)
    except Exception:
        theirs = None
    if theirs:
        problems.append(f"copies another channel's hook (\"{theirs[:60]}\"): say it in our own words")
    if not problems:                               # Connor's viral directive: three hook shapes, no pure statements
        problems += rules.hook_shape_problems(h)
    first = " ".join(h.split()[:HOOK_GRAB_WORDS])
    if not problems and not (re.search(r"\d", first) or re.search(big, first.lower()) or "?" in first and len(h.split()) <= HOOK_GRAB_WORDS or
                             re.search(r"\b(why|how|what|which|if|never|only|every|no)\b", first.lower()) or
                             "?" in h and re.match(r"(could|can|would|will|is|are|do|does|did|guess|you)\b", low)):
        problems.append(f"the grabbing part comes too late (put the number or the question in the first {HOOK_GRAB_WORDS} words)")
    return problems


def hook_spoken_words(hook):
    """How many words the narrator actually says for this hook ("1,670 km" -> "one thousand six hundred seventy
    kilometers"), which is what decides whether it is said by rules.HOOK_BY."""
    from studio import voicecheck
    try:
        return len(voicecheck.tokens(voicecheck.spoken(hook)))
    except Exception:
        return len(str(hook).split())


def hook_score(rating):
    vals = {k: rating.get(k) for k in HOOK_WEIGHTS}
    have = {k: float(v) for k, v in vals.items() if isinstance(v, (int, float))}
    w = sum(HOOK_WEIGHTS[k] for k in have)
    return round(10 * sum(HOOK_WEIGHTS[k] * v for k, v in have.items()) / w, 1) if w else 0.0


def best_hook(hooks, ratings):
    """The highest-scoring hook that passes the hard rules: (index, score) or (None, 0)."""
    best = (None, 0.0)
    for i, h in enumerate(hooks):
        if hook_checks(h):
            continue
        s = hook_score(ratings.get(i) or {})
        if s > best[1]:
            best = (i, s)
    return best


# ---------- writing ----------

WELL_KNOWN = (   # everyday references a comparison may use without a source of its own (Connor, 2026-12-07)
    "the tallest building, the Burj Khalifa, is 828 m (2,717 ft) tall", "Mount Everest is 8,849 m (29,032 ft) high",
    "the Eiffel Tower is 330 m tall", "the Empire State Building is 443 m tall to its tip",
    "a US football field is 100 yards (91 m) long", "a school bus is about 12 m (40 ft) long",
    "a cruising airliner flies about 11 km (36,000 ft) up", "the Moon is 384,400 km away on average",
    "Earth is 12,742 km wide", "a marathon is 42.2 km (26.2 miles)", "modern humans have existed for about 300,000 years",
    "the oldest verified person, Jeanne Calment, lived to 122", "the pyramids of Giza are about 4,500 years old")
WELL_KNOWN_TXT = "; ".join(WELL_KNOWN)


def _facts(topic):
    return [s for s in topic["sources"] if s.get("verdict") == "reachable"]


# Short 117 (2026-12-20): the idea's "about as much as 100 elephants" (Short 116 kept it) was lost between the idea
# and the script: the writer followed the twist ("how many of your own bodyweights") and dropped it. A strong
# comparison the idea names (a number of everyday things you can picture) is handed to the writer to keep.
COMPARISON = re.compile(r"\b((?:(?:about|roughly|nearly|almost|over|more than|as (?:much|heavy|big|tall|long|wide|fast|"
                        r"loud|hot|bright) as|weighs?(?: about)?|equals?)\s+){0,3}(\d[\d,]*|a hundred|a thousand|"
                        r"a million|a billion)\s+((?:[a-z]+\s+)?[a-z]{3,}s))\b", re.I)
COMPARISON_SKIP = {"times", "people", "years", "days", "hours", "minutes", "seconds", "percent", "degrees", "ways",
                   "things", "steps", "facts", "reasons", "parts", "pieces", "units", "kinds", "types"}


def idea_comparison(topic):
    """The idea's strongest everyday comparison ("about as much as 100 elephants"), or ""."""
    from studio import video
    text = " ".join(str((topic or {}).get(k) or "") for k in ("hook", "title"))
    for m in COMPARISON.finditer(text):
        noun = m.group(3).split()[-1].lower()
        if noun in COMPARISON_SKIP or noun in video.UNITS or noun.rstrip("s") in video.UNITS:
            continue
        return " ".join(m.group(1).split())
    return ""


def comparison_text(topic):
    """The writer's note to keep that comparison, or ""."""
    cmp_ = idea_comparison(topic)
    if not cmp_:
        return ""
    return (f"\n\nKEEP THE IDEA'S COMPARISON: the idea pictures the answer as \"{cmp_}\". Keep that picture in the "
            "script (best in the payoff line or right after it, said once), unless the facts above can't back its "
            "number: then use the closest everyday comparison the facts do back. A personal twist (your own weight) "
            "may come too, but never instead of it.")


def newcomer_text(topic, facts):
    """The writer's "say these first" list: the background facts the idea's rating said a newcomer needs, each with
    the fact id that states it (topics.background found them for free). "" when the idea has none."""
    sc = topic.get("scores") if isinstance(topic.get("scores"), dict) else {}
    bg = sc.get("background") if isinstance(sc.get("background"), dict) else {}
    need = [str(f) for f in sc.get("newcomer") or []]
    if not need:
        return ""
    ids = {str(s.get("claim")): f"F{i + 1}" for i, s in enumerate(facts)}
    rows = []
    for fact in need[:4]:
        fid = ids.get(str((bg.get("found") or {}).get(fact) or ""))
        rows.append(f"- {fact}" + (f" ({fid})" if fid else " (no page states it: only say it if it is everyday "
                                                              "knowledge; otherwise answer so it isn't needed)"))
    return ("\n\nSAY THESE FIRST: a newcomer must hear each of these plain facts before the line that relies on it "
            "(in the hook's question or the setup lines, in your own words, with its fact id). Put each in the model's "
            "\"background\" if you write a model:\n" + "\n".join(rows))


def _drawable():
    try:
        from studio import video
        return video.drawable_list() or "a big number, side-by-side bars"
    except Exception:
        return "a big number, side-by-side bars"


def _niche():
    from studio import topics
    d = topics.niche() or {}
    return d, d.get("plan") or {}


LOOP_ENDING = """and a LOOP ending: the last line must lead straight back into the first line,
  so when the Short repeats it plays as one continuous thought (for example the last line sets up the hook's
  question again, or ends mid-thought that the hook completes). No outro, no "like and subscribe"."""
# Connor's core rules (2026-11-27): hook -> setup -> key insight or calculation -> punchline answer -> CTA.
CTA_ENDING = """and an ending as the last line that resolves the hook's question. The ending is """ + rules.CTA_RULE + """, said
  the way a person talks. Never """ + rules.CTA_BANNED + """. ONE primary big
  number: the payoff's; other numbers only as the inputs it needs.
- Say the subject's name (Saturn, the Moon, LEGO) in the hook or the very next sentence, so a viewer knows what
  it's about within 3 seconds; a riddle hook ("a planet lighter than your bathwater?") names it straight after.
- Natural, flowing spoken English: a smart, slightly excited friend telling you something wild. Contractions
  (it's, you're, don't) and sentences that run on naturally into the next thought ("Saturn's so light that it'd
  float, with nearly a third poking out"). Never a choppy run of tiny clipped sentences ("Less dense floats.
  Saturn is 687. Water is 1,000."): join them. Never stiff or robotic phrasing ("delve", "fascinating", "it's important to note", "furthermore",
  "embark", "testament to", "ever wondered"). The excitement is in the words, not the punctuation: at most ONE
  exclamation mark in the whole Short, on the payoff (the big reveal), and none elsewhere. Questions only in the
  hook and the ending: never a little rhetorical question in the middle ("Is it dead by morning?"); say it as a
  statement that keeps the tension. Every line is a normal spoken sentence, never notes: no colons or semicolons
  ("Moon: 384,400 kilometers off; Clipper's plan: within 3,450" -> "The Moon is 384,400 kilometers away, and
  Clipper flew within 3,450."). Never stack two possessives in one sentence ("Your bed's continent rides a moving
  plate of Earth's shell" -> "The ground under your bed is sliding."). No textbook asides tacked on a line ("since
  weight is just gravity's pull"). The flow to aim for (Grok's own rewrite, 2026-12-11): "How heavy is a
  thousand-pound backpack on the Moon? On Earth it would crush you. But the Moon's gravity is so weak, that same
  backpack only feels like 165 pounds. That's still like having a full-grown adult sitting on your shoulders the
  entire time. Under 200, or close to a thousand? Comment your guess." Short, smooth sentences that sound like talking."""

# Grok's seventh directive (2026-12-10): the Starship sample said Starship "circled Earth about 14 times" and "the
# launch tower caught" it; the flights were suborbital and only the booster was caught, yet the fact-check passed
# it, because it checked the numbers. Every claim about WHAT HAPPENED is checked too (rides in the same call).
# Short 100 (popcorn, 2026-12-17) was stopped for "'pressure cooker' is a comparison not on the page" (the page backs
# the steam pressure under it) and for "nearly all pop" when the page says 96% popped
FAIR_READING = """Read each line the way a viewer hears it. A clearly marked comparison or analogy ("like a tiny pressure
cooker", "as if", "think of it as") is judged on the fact underneath it: "supported" when a source backs that fact,
even if the page never uses the image; it is "wrong" only when the image misleads about the fact. Hedged words are
judged with their hedge: "nearly all", "almost all" fit about 85-100%; "most" fits over half; "about", "roughly",
"around" allow a few percent either way. "Nearly all pop" is supported by "96% popped"; it is wrong only when the
source's number falls outside the hedge. A real wrong number is still "wrong".
"""

EVENT_CHECK = """Check every claim about WHAT HAPPENED, word by word, as strictly as the numbers: the verb (orbited vs
went part-way round on a suborbital path, landed vs was caught vs splashed down, launched vs was tested), WHICH
part or vehicle did it (a booster vs the ship on top, a lander vs the orbiter), and who did it. A line whose
numbers are right but whose event is wrong ("it circled Earth 14 times" when it flew suborbital laps of a test
path; "the tower caught the ship" when it caught the booster) is "wrong", with the correct statement."""

DRAFTS = 3                              # first drafts written side by side; the strongest goes on (config studio.drafts)
BEATS = ("hook", "setup", "math", "rehook", "payoff", "loop")
STOCK_REHOOKS = ("here's the thing", "here's the weird part", "but wait", "wait for it", "it turns out", "plot twist")

# Connor's Video 20 audit (2026-11-25): the story must be scientifically defensible BEFORE it is made exciting.
STORY_FIRST = """

WORK IN THIS ORDER (the story must make sense before it is made exciting; never write a hook first and invent the
explanation afterwards):
1. The central question: one plain question a curious viewer would ask.
2. The physical model: what object, what happens to it, what is measured, and the assumptions (each with why it is
   fair). Check that the formula really describes THIS situation (a half-circle bend is not a full circle; a minimum
   length needed is not a length "lost"); arithmetic being right is not enough.
3. The maths: starting values with units and where each comes from (a fact id, "example" for your own labelled
   pick, "standard" for textbook science), the formula, the substitution, the result, and what it means.
4. Only then the narration. Every beat depends only on what the viewer was already told: never use a number,
   term or assumption before the line that introduces it. The working stays in the model and "calcs" (the hidden
   maths): unit changes, constants (gravity's 9.8, the speed of light), well-known references and numbers from the
   facts are never read out. Your own assumed or example value is said once, with why it is fair, in a few words
   ("say it's 0.1 mm thick, about a sheet of paper"; never the stiff aside "my pick"). A volume or area you work
   out is said with its shape and every side ("a cube of cloud a kilometer on each side"), never one size alone ("a
   kilometer wide"); a value that varies (a content, density or average) is said as typical ("a typical puffy cloud
   holds about..."). Never use a technical label (a band name like
   "Ks", an abbreviation, a term of art) unless a line before says in plain words what it is; plain words are
   better. Two different quantities (a sheet's length and a street's, material used and material
   left) never share a number or a word. The last line's answer follows from the lines before it and answers the
   opening question, not a different one. Say the answer plainly in the PAYOFF line, which is also the peak and
   lands by about the middle (see PEAK EARLY).
5. A hands-on model (a ball, a lamp, a sticky note, a torch...) is a demonstration, and it must show the real
   science: put "demo" in the model with what each object stands for, what the viewer
   (observer) stands for, the marker or reference point (what it stands for and exactly where it sits), what
   moves, what rotates and how much ("once per circle, so the same side always faces you"; or "nothing"), what
   stays fixed, what it proves and its limits. The narration says where the marker sits relative to the viewer
   ("a note on the side facing away from you: the ball's far side"), never just "at the center", and every lit
   or dark moment it describes must follow from that place.
6. A repeating period says which cycle it is, the first time its number is heard. For the Moon: 27.3 days is one
   turn (or one lap) measured against the stars (sidereal); 29.53 days is New Moon to New Moon (the synodic
   month), which is also sunrise to sunrise at any spot on the Moon (its solar day): never call 29.53 days a lap
   or a turn. Use the technical name only when it helps (never in the hook); plain words come first. When the
   answer depends on place (latitude, the poles, terrain), say in a few words where it holds ("near the equator").
7. Plan what a newcomer must already know (like "the Moon always shows us the same face"). Before writing
   lines, list in the model's "background" every plain fact (not a number) the answer depends on that a curious
   14-year-old might not know. Each must be said in a line before (or in) the first line that relies on it; if
   it can't fit, pick a simpler question. A fraction or share you work out says what it is a share of ("a
   quarter of the Moon's month"), never a bare 0.25 on its own. A size word ("atom-sized", "car-sized") says the size
   it stands for the first time it is used ("an atom, about a tenth of a nanometer").
Write the model ONCE as "model" (before the drafts), and for every line say "learn" (what the viewer learns there,
under 12 words), "uses" (the model quantity names that line relies on), "tells" (the background keys that line
states) and "needs" (the background keys it relies on: each must be in "tells" of that line or an earlier one)."""
MOON_CYCLES = (" For the Moon: 27.3 days is one\n   turn (or one lap) measured against the stars (sidereal); 29.53 days is New Moon to New Moon (the synodic\n"
               "   month), which is also sunrise to sunrise at any spot on the Moon (its solar day): never call 29.53 days a lap\n"
               "   or a turn.")
MOON_WORDS = ("moon", "lunar", "month", "synodic", "sidereal")


def _story_first(topic, facts=()):
    """STORY_FIRST for this topic. Rules diet (Connor's pick 2, 2026-12-07): the Moon's cycle names only go to a Short
    that is about the Moon or a month; every other Short gets the general rule without them."""
    text = " ".join([str((topic or {}).get(k) or "") for k in ("title", "angle", "hook")]
                    + [str(f.get("claim") or "") for f in facts or [] if isinstance(f, dict)]).lower()
    if any(w in text for w in MOON_WORDS):
        return STORY_FIRST
    return STORY_FIRST.replace(MOON_CYCLES, "")


MODEL_SHAPE = ('"model": {"question": "...", "premise": "what physically happens, to what", "assumptions": [{"what": '
               '"...", "why": "..."}], "quantities": [{"name": "t", "means": "tissue thickness", "value": 0.1, "unit": '
               '"mm", "from": "F2|example|standard|calc"}], "background": [{"key": "one_face", "fact": "the Moon always '
               'shows Earth the same face", "from": "F3|standard"}], "formula": {"expr": "pi*t*(2**n+4)*(2**n-1)/6", '
               '"means": "...", "applies_because": "..."}, "result": {"value": 879, "unit": "m"}, "answer": "...", '
               '"demo": {"objects": [{"thing": "ball", "stands_for": "the Moon"}], "observer": "you = someone on '
               'Earth", "marker": {"thing": "sticky note", "stands_for": "a spot on the far side", "where": "the side '
               'facing away from you"}, "moves": "...", "rotates": "...", "fixed": "...", "proves": "...", '
               '"limits": "..."} (only when the narration uses a hands-on model; else leave "demo" out)},\n')


def _narrative_on():
    from studio import narrative
    return narrative.mode() != "off"


def _drafts_wanted(feedback, previous):
    if feedback or previous:
        return 1                                # a revision fixes the one draft that was checked
    try:
        from studio import config
        n = int(config.general().get("drafts") or DRAFTS)
    except Exception:
        n = DRAFTS
    return max(1, min(3, n))


def write(topic, feedback=None, previous=None, only_originality=False, keep_original=False, coaching=""):
    """A draft: {"hooks": [5], "lines": [{"text", "facts": [ids], "visual", "beat"}], "calcs": [...], "titles": [...]}.
    A first draft is written three ways at once (each built around a different everyday image); the code drops the
    ones that break a hard rule and a short judging call picks the strongest of the rest."""
    from studio import claude
    d, plan = _niche()
    facts = _facts(topic)
    fact_list = "\n".join(f"F{i + 1}. {s['claim']} (source: {s['url']})" for i, s in enumerate(facts))
    from studio import experiments, lessons
    learned = lessons.advice("script")
    from studio import graph
    mine = graph.connor_notes("script", topic)          # Connor's own notes in the vault (a few lines, no extra call)
    if mine:
        learned = (learned + "\n\n" + mine).strip()
    learned = ("\n\n" + learned) if learned else ""
    test = experiments.instruction(topic) if not feedback else ""      # a revision keeps the arm it was written in
    if test:
        learned += "\n\n" + test
    fix = ""
    if feedback:
        tips = [p.split("(", 1)[1].rstrip(")") for p in feedback if p.startswith("originality ") and "(" in p]
        idea = ("\n\nThe reviewer found it too generic. Rebuild the Short around this idea, as one image that runs from "
                "the hook to the last line: " + tips[-1]) if tips else ""
        story_fix = ""
        if any(str(p).startswith("narrative: ") for p in feedback):
            story_fix = ("\n\nFor each story problem (\"narrative: ...\"): if a value is \"never told\" or heard too late, "
                         "add it in plain words (with its unit) to a line BEFORE the line that uses it, or take it out of "
                         "the model and the maths. If a number is \"unexplained\", say the input the viewer is missing (your "
                         "own pick, or a value from the facts) in a line before the result, without reading out the "
                         "sum, or drop that number. If a line \"leans on something "
                         "never established\", add the missing step to the line before it. An assumption needs a few "
                         "words on why it is fair. To stay in length, shorten or cut a line that explains nothing "
                         "(a teaser, a restatement), never the step that was missing. Say the answer plainly in the "
                         "payoff line. Update \"model\" to match, with every formula input a named quantity with its unit.")
        critic_fix = ""
        if any(str(p).startswith("critic: ") for p in feedback):
            critic_fix = ("\n\nThe CRITIC scored its hook, pacing or CTA too low. This "
                          "is a real rewrite of the wording, not a touch-up: cut every line that adds nothing new, "
                          f"keep each line under {rules.PACE_LINE_MAX} words, say the answer plainly in the payoff "
                          f"line in {rules.PAYOFF_MAX} words or fewer, and end on ONE clear last line in plain words the "
                          "viewer already knows, " + rules.CTA_RULE + ". Do every line-level fix the critic lists. "
                          "Keep the facts, numbers, calculation and story order.")
        fix = ("\n\nYour previous draft failed review. Fix EVERY problem below and change nothing else that was fine. "
               "Don't add any new claim while fixing:\n"
               + "\n".join(f"- {p}" for p in feedback) + idea + story_fix + critic_fix + "\n\nPrevious draft:\n"
               + json.dumps(previous)[:6000])
        if keep_original and not tips:            # the previous draft passed originality: don't lose it while fixing
            fix += ("\n\nThe previous draft's everyday image and way of explaining PASSED the originality check. "
                    "Keep that same image and framing from the hook to the loop while you fix the problems above; "
                    "never fall back on the standard explainer of this question (Test 28 lost its 6/10 that way).")
        if only_originality:                      # the last, originality-only rewrite (Connor, 2026-11-26)
            fix = ("\n\nYour previous draft failed review twice for the same reason: it reads like the standard "
                   "explainer of this question. Its facts, numbers and maths were fine, so this rewrite is ONLY about "
                   "originality. Keep every fact, number, calculation and the answer; keep each value said before the "
                   "line that uses it. Change the everyday image, the way the viewer discovers the answer and the "
                   "wording, so it is our own explanation from the hook to the loop."
                   + (" Build it on the reviewer's own suggestion: " + tips[-1] if tips else "")
                   + "\nThe review said:\n" + "\n".join(f"- {p}" for p in feedback)
                   + "\n\nPrevious draft:\n" + json.dumps(previous)[:6000])
    fix += coaching                               # the last try of a stuck script (studio/coach.py)
    story_first = _story_first(topic, facts) if _narrative_on() else ""
    ending = CTA_ENDING if rules.on() else LOOP_ENDING
    feedback_tips = ""
    if rules.on():
        try:
            feedback_tips = rules.feedback_advice(db.get("studio_insights", {}) or {})
        except Exception:
            feedback_tips = ""
    if feedback_tips:
        learned += "\n\n" + feedback_tips
    try:
        from studio import taste
        liked = taste.advice("script")
    except Exception:
        liked = ""
    if liked:
        learned += "\n\n" + liked
    try:
        from studio import formats
        told_as = formats.instruction(topic)       # Connor's pick 3 (2026-12-07): a fun format, off until he OKs one
    except Exception:
        told_as = ""
    if told_as:
        learned += "\n\n" + told_as
    if not feedback and not previous:              # Connor's pick 1 (2026-12-07): the channel's own winners, first drafts only
        try:
            from studio import examples
            learned += examples.prompt_text(topic, _wr()[1])
        except Exception:
            pass
        try:                                       # top science Shorts' hooks and story shape (gold set), 0 calls
            from studio import goldset
            learned += goldset.prompt_text()
        except Exception:
            pass
    newcomer = newcomer_text(topic, facts) + comparison_text(topic)
    prompt = f"""Write a YouTube Short script. Channel: {d.get('name', '')}. Positioning: {plan.get('positioning', '')}.
Audience: {plan.get('audience', 'curious US adults')}. Style: {plan.get('style', 'calm, clear, conversational')}.
Topic: {topic['title']}
Angle (the calculation the Short shows): {topic.get('angle', '')}
Suggested opening: {topic.get('hook', '')}

FACTS YOU MAY USE (nothing else; never invent numbers, dates, names or quotes):
{fact_list}{newcomer}

Rules:
- {_wr()[0]}-{_wr()[1]} words in total (aim for {_aim()}; count them before answering),
  read aloud by one narrator (no stage directions in the text).
- Structure: hook (line 1, at most {HOOK_MAX_WORDS} words, said in under {rules.HOOK_BY:g} seconds, its question
  word or number in the first {HOOK_GRAB_WORDS} words; no warm-up like "did you know" or "in this video"). The hook
  is a clean, natural QUESTION or curiosity gap that is easy to say out loud, the way a friend would ask it, never
  a flat factual statement, never stiff, clipped or wordy. A surprising number gets its question in the same line.
  Shapes like these (shapes only, never copy the topic): "How far do you actually travel through space during a
  coffee break?", "Moving 30 km a second... how long to cross Earth?",
  "One LEGO brick can hold 375,000 others... how tall is that?". Then a quick setup, the payoff (the big answer,
  which is also the peak, by about the middle), one or two lines that make it hit harder, {ending}
- THE HOOK IS COUNTED AS SPOKEN: at most {HOOK_SPOKEN_MAX} words once every number and unit is said out loud
  ("354 hours" is five words: three hundred fifty-four hours; "500 km/h" is five too). So use a round, short number
  ("two weeks of dark", "a billion tons") or put the exact number in a later line. Each of the 5 hooks must pass.
- PEAK EARLY, MIDDLE TIGHT: the payoff is the "wait... what?" moment that makes the viewer think "no way" (an
  extreme scale comparison, a counter-intuitive result, a surprisingly huge or tiny number), mark it "payoff",
  and it lands by about the middle of the Short, never in the last line before the CTA. After it, one or two lines
  that make it hit harder (what it means for the viewer), then the CTA. Cut any line that only explains. Never say the working out loud ("distance
  divided by speed", "12,756 over 30"): the voice says only the answer, and the screen shows only numbers the
  voice says (the working stays in "calcs").
- ONE STEP: one surprising number and at most ONE calculation from numbers the viewer has
  just heard (one multiply or divide, then what it means). Never a chain where a worked-out number feeds the next
  calculation: in 25 seconds a viewer can't follow it. If the angle needs more, keep only its most surprising step.
- ONE QUESTION: the whole Short answers one clear question that the hook raises (asked out loud or plainly
  implied). Every line moves toward the answer, and the payoff answers it in plain words, so a viewer can say the
  answer back after one watch. Nothing that belongs to a different question.
- ONE LISTEN: the viewer hears this once, scrolling, and
  can't rewind. At most two names they won't already know (a mission, a small moon, an agency); say the others as
  plain words ("a space probe", "a small moon"). A technical idea is said as what it means, not as its label ("each
  dot in the photo covers 2.7 meters", not "2.7 meters per pixel"). {SCIENCE_TERM_RULE} One new idea per line, at most 15 words. Leave
  out any true side fact the answer doesn't need. The question you answer is the Topic's own question or its plain
  simpler version, never a neighbouring one with the topic's subject left as a side mention.
- AT MOST THREE NUMBERS SAID OUT LOUD: the inputs and the answer, nothing else. A unit
  change (seconds into years, cubic km into cubic m) is done in "calcs", never said, and so never shown.
- SAY THE SOURCED ANSWER: when a fact gives the answer, or its inputs do, the narrator may just say it as a finding
  ("Engineers crushed one LEGO brick. It took 950 pounds. That's a tower 2 miles high."). The working still goes
  in "calcs"; it isn't worked out aloud or shown.
- ONE COMPARISON: the answer gets ONE everyday comparison a viewer feels, and it is the peak ("longer than humans have existed", "4 times the tallest
  building"). For a distance, size, speed or space topic the PEAK is that comparison, made extreme so the viewer
  feels how absurdly big or far it is ("like driving nonstop for 8 months"), never just the number or a count of
  laps, and the peak is best something the viewer can DO or FEEL right now ("tap your desk every 1.6
  seconds: each tap, the Sun burns off another Great Pyramid"), from the facts or from these well-known references (mark that line's facts ["general"]):
  {WELL_KNOWN_TXT}. Full sentences with verbs, never note-style fragments ("Ocean over flow: ...").
- EVERY LINE EARNS ITS PLACE: each line adds one new thing (a fact, a step, a twist); never restate a line, never
  spend two lines on simple arithmetic. Say the why in plain words, inside the lines that move the story on (no
  line that only explains), so a viewer with no background follows it. Write for the screen: each line names something a viewer could SEE (an object, a
  place, a drawn diagram), so the visuals can show exactly what is said.
- That comparison is the only one needed: the inputs are just said ("127 C, hotter than boiling water" only if
  127 C is the answer). The comparison must follow from the facts or be
  everyday knowledge (water boils at 100 C), never a new number about this topic. Never compare to an animal's or
  object's speed, size or weight unless a fact or one of the well-known references below states it (a fact-checker rejects "slower than a snail" when no
  source says how fast a snail is); instead put the number in a unit a viewer can picture, worked out in "calcs"
  ("2 micrometres a second is about 7 millimetres an hour").
- When the facts come from two or more different pages, lean on at least two of them (a Short resting on one
  page lists a single source, which reads as thin; the lightning sample, video 91).
- Every factual line lists the fact ids it relies on. Every number you work out must appear in "calcs"
  as a plain arithmetic expression (e.g. "384400/3474") with its result and unit, using only the facts' numbers.
- No made-up caveats or framing: never add a hedge, caveat or "honest uncertainty" line that claims anything the
  facts don't say (like "the forecast could change" or "this is an average"); a model the facts themselves name
  (the standard atmosphere) is said in 2-4 words, see US units below. A transition is a plain link
  with no claim in it (a statement, never a question).
- US spelling and US units first (Connor's audience is American, Iteration 2 upgrade): °F, feet, miles,
  pounds, mph are what the narrator says; a metric value only where it really helps (never both for every number:
  that's two numbers). A value that comes from a model or an average the facts name (the standard atmosphere, an
  average day) says so in 2-4 words ("on a standard day"), once. ANSWER WHAT YOU ASK: when the hook asks "how
  cold/fast/far/big...", the payoff says the actual amount ("around -70°F"), and only then the difference as the wow
  ("nearly 129 degrees colder than at sea level"); a difference or a rate is never the answer. No clickbait words ("insane", "you won't believe"): the
  energy comes from the true numbers and how they're said.
- VIRAL FIRST: the goal is a "wait... what?" reaction, watch time and comments.
  Emotional impact beats completeness: ONE powerful idea, delivered perfectly. Punchy, energetic, spoken (never
  stiff or formal); cut any line a viewer could skip. Every number is still true and from the facts: impact never
  comes from exaggeration.
- HOOK SHAPES (the hooks and line 1): only (a) a shock claim + question ("The Moon is drifting away. How
  fast?"), (b) a direct challenge question to the viewer ("Could you outrun a raindrop?") or (c) an
  impossible-sounding number WITH its question ("A billion tons in one teaspoon... how?"). Every hook asks
  something: a statement with no question is banned, even with a big number. The one exception, (d) ANSWER FIRST
  (Connor's Iteration 2 upgrade): the surprising answer with its number, then "Here's why." ("At 36,000 feet, the air outside
  a passenger jet is nearly -70°F. Here's why."): the curiosity gap is the why. The number or question word comes in
  the first {HOOK_GRAB_WORDS} words (said by 1.5 s).
- Original: your own explanation and wording, not a summary of a known video. Make it yours with ONE concrete,
  unusual image or everyday example of your own (a specific object, place or moment, like a kitchen, a car,
  a stadium, a phone) that makes the answer EASIER to picture (best: the same image as the peak's comparison, so there is only one), and say the result in a way a
  textbook wouldn't. The image compares or sets the scene; it never renames the real unit ("call each pixel one
  cross-stitch", then an answer in stitches) and never needs a line of its own to explain it. If the subject is
  clearer without it, let the viewer's own angle or wording be what's original. Not the standard textbook analogy or diagram for this topic: that scores 5/10. Avoid stock explainer lines ("here's the thing", "it turns out",
  "scientists say", "mind-blowing").
- If this question already has a famous explainer (a Space.com, NASA or Wikipedia page, a popular video), don't
  retell that page's answer in its order with its example: the reviewer marks that "reads like the standard
  explainer" (5/10). Ask it through the viewer's own world instead (their walk, their car, their kitchen) and let
  the famous number be a step, not the whole Short.
- Standard textbook science (a named law or formula such as Newton's laws, Kepler's third law, E = mc^2, or a
  well-known constant like g = 9.8 m/s^2 or the speed of light) may be used without a fact: mark that line's facts
  as ["general"]. Every number about THIS topic must still come from the facts above.
- No number, constant or reference value beyond the facts above, apart from the standard textbook science just
  described. Never call a value "typical" or "about" to get around this. If the explanation truly needs a value the
  facts don't give (like the wavelength of red light), write that line with the value, mark its facts ["needs"]
  and list it in "needs". Jarvis then looks for a real page that states it; if none does, the line is dropped. At
  most two needs, and only when the Short doesn't work without them.
- A worked example may use ONE input you choose yourself (a turn's radius, a car's length, a glass of water), but
  only when the line plainly says it's your pick ("say the car is 4.5 m long", "picture a 10 m circle"), with a
  realistic round value, and mark that line's facts ["example"]. Never state a chosen value as a fact, never as
  "typical", and never pick one that happens to equal a result (that reads as a trick).
- Never say how long this Short is ("this Short runs 25 seconds", "by the end of this video", "while you watch
  this"): its real length is only known after the voice is recorded, and a wrong one is a false fact on screen (the
  lightning sample said 25 s and ran 22.5). Use a plain time span instead ("in 25 seconds", "in one minute").
- Talk to the viewer: say "you" and put the calculation in their world (your kitchen, your phone, your commute)
  wherever it fits naturally. Never "we" as in "today we'll look at".
- RE-HOOK (optional): only if the payoff can't come before line 4, one short line (under 10 words) before it that
  raises the stakes, as a statement, not a question. Your own words: not a stock phrase like "but here's the
  thing", "wait for it" or "it turns out". It must be honest (the script delivers it).
- Give every line a "beat": "hook" (line 1), "setup", "math" (the key insight or a step of the calculation),
  "rehook", "payoff" (the punchline answer: the line that lands the surprising result; exactly one) or "loop" (the
  last line{', the CTA' if rules.on() else ''}). The beats drive the edit: the
  payoff gets the big on-screen moment and the narrator leans on it.
- "visual" says what the screen shows for that line, as one of: the REAL thing a camera would see (name it and how
  it looks, where it is and what is happening: "a towering white cumulus cloud over flat farmland", "the space
  station crossing a sunrise over Earth"), or one of the drawings the studio can make: {_drawable()}. Never a map,
  a chart or words alone, and never only a mood. A line you can't give a visual like that should change.
Also write 5 different hooks (each could replace line 1) and 3 title options (under 60 characters, honest).{story_first}{learned}{fix}

{{shape}}"""
    from studio import writer
    new_writer = writer.on()
    if new_writer:                                 # the short rulebook (studio/writer.py), off until Connor OKs a sample
        later = lessons.next_time("script") if not feedback else ""        # what the reviewer asked future Shorts to do
        kept = "".join("\n\n" + str(x).strip() for x in (mine, later, test, liked, told_as) if str(x or "").strip())
        prompt = writer.prompt(topic, d.get("name", ""), fact_list, _wr(), newcomer, kept, fix)
    using = {"model": writer.model()} if new_writer and writer.model() else {}
    model_shape = MODEL_SHAPE if story_first else ""
    line_extra = ', "learn": "...", "uses": ["t"], "tells": ["one_face"], "needs": []' if story_first else ""
    one = ('JSON only: {' + model_shape + '"hooks": ["..." x5], "lines": [{"text": "...", "facts": ["F1"], "visual": "...", '
           '"beat": "setup"' + line_extra + '}],\n'
           '"calcs": [{"expr": "...", "result": 0.0, "unit": "...", "says": "what it shows"}], "titles": ["..." x3],\n'
           '"needs": [{"line": 4, "what": "the wavelength of red light", "value": "700 nm"}]} ("needs" is usually empty)')
    n = _drafts_wanted(feedback, previous)
    first = not feedback and not previous
    ans = None
    if first and _local_draft_turn():
        ans = _local_draft(prompt.replace("{shape}", one), facts, topic, n)   # first drafts written on this computer
    if ans is None and n == 1:
        ans = claude.ask_json(prompt.replace("{shape}", one), timeout=600, web=False, purpose=("originality rewrite" if only_originality else "rewrite" if feedback else "script")
                              + f": {topic['title']}", **using)
    if ans is None:
        many = (f"Write {n} COMPLETE drafts that follow every rule above. Each is built around a DIFFERENT everyday image "
                "or angle (say which in \"angle\"), so they are real alternatives, not rewordings. Same facts, same "
                "honesty rules" + (", and all of them tell the SAME model (one model, written once, first)" if story_first
                                   else "") + ".\n\n"
                'JSON only: {' + model_shape + '"drafts": [{"angle": "...", "hooks": ["..." x5], "lines": [{"text": "...", '
                '"facts": ["F1"], "visual": "...", "beat": "setup"' + line_extra + '}], "calcs": [{"expr": "...", '
                '"result": 0.0, "unit": "...", "says": '
                f'"..."}}], "titles": ["..." x3], "needs": []}} x{n}]}}')
        raw = claude.ask_json(prompt.replace("{shape}", many), timeout=900, web=False,
                              purpose=f"script ({n} drafts): {topic['title']}", **using)
        ans = pick_draft(raw, topic)
    if not isinstance(ans, dict) or not ans.get("lines"):
        raise ScriptRejected("Claude didn't return a script")
    if feedback and previous and isinstance(previous.get("model"), dict) and not isinstance(ans.get("model"), dict):
        ans["model"] = previous["model"]          # a rewrite keeps the model unless it fixed it
    ans = _clean(ans)
    if previous:
        ans = _carry_plan(ans, previous)
    ans, cta_note = rules.fix_cta(ans)            # a last line that isn't one of Connor's CTA types: free fix
    if cta_note:
        ans["rules_fixed"] = [cta_note]
    ans, calm_note = rules.calm(ans)              # forced "!" marks (the Rhode Island sample): free fix
    if calm_note:
        ans["rules_fixed"] = list(ans.get("rules_fixed") or []) + [calm_note]
    ans, semi_note = rules.no_semicolons(ans)     # "born; kindergarten's still silent" (sun-yell sample): free fix
    if semi_note:
        ans["rules_fixed"] = list(ans.get("rules_fixed") or []) + [semi_note]
    ans, polished = local_polish(ans)             # a stiff or choppy line reworded on this computer (off by default)
    if polished:
        ans["rules_fixed"] = list(ans.get("rules_fixed") or []) + [f"local brain reworded line(s) {polished}"]
    if number_check_on():
        ans, rep = tag_numbers(ans, topic)
        if rep["tagged"] or rep["looked_up"]:
            ans["number_check"] = rep
    ans = fill_needs(ans, topic)
    for _ in range(2):                            # wrong length: fix it here, before a costly fact-check
        n = len(text_of(ans, ans["hooks"][0] if ans["hooks"] else None).split())
        if _wr()[0] <= n <= _wr()[1]:
            break
        ans = _kept_story(ans, _fit_length(ans, n))
    return ans


def narrative_hard(d):
    """The code's own story stops for a draft (no Claude call), [] when the story check is off."""
    if not _narrative_on():
        return []
    from studio import narrative
    try:
        return narrative.evaluate(d)["hard"]
    except Exception:
        return []


def _story_hard(d):
    if not _narrative_on():
        return 0
    from studio import narrative
    try:
        return len(narrative.evaluate(d)["hard"])
    except Exception:
        return 0


def _kept_story(before, after):
    """The length-fixed draft, unless fixing the length broke the story (a cut step, a number now said before
    its inputs): then the original, which the fact-check sends back for its length instead."""
    if not after:
        return before
    return after if _story_hard(after) <= _story_hard(before) else before


JUDGE_WEIGHTS = {"hook": 0.3, "payoff": 0.2, "clarity": 0.2, "momentum": 0.15, "you": 0.05, "original": 0.1}


def _clean(d):
    """A draft with empty lines dropped, at most 5 hooks and a known beat on every line."""
    d = dict(d)
    d["lines"] = [dict(ln) for ln in d.get("lines") or [] if isinstance(ln, dict) and str(ln.get("text", "")).strip()]
    last = len(d["lines"]) - 1
    for i, ln in enumerate(d["lines"]):
        b = str(ln.get("beat") or "").strip().lower()
        ln["beat"] = "hook" if i == 0 else b if b in BEATS and b != "hook" else ("loop" if i == last else "setup")
    d["hooks"] = [str(h) for h in (d.get("hooks") or []) if str(h).strip()][:5]
    return d


def _screen(d):
    """Hard problems the code can see before any judging (empty list = worth judging)."""
    problems = []
    if len(d.get("lines") or []) < 4:
        problems.append("too few lines")
    hooks = [h for h in d.get("hooks") or [] if not hook_checks(h)]
    if not hooks:
        problems.append("no hook passes the rules")
    calcs = check_calcs(d.get("calcs"))
    if not calcs:
        problems.append("no calculation")
    problems += [c["problem"] for c in calcs if not c["ok"]]
    n = len(text_of(d, hooks[0] if hooks else None).split()) if d.get("lines") else 0
    if not _wr()[0] - 20 <= n <= _wr()[1] + 25:          # a little over or under is fixed later; far off isn't
        problems.append(f"{n} words; it must be {_wr()[0]}-{_wr()[1]}: " + ("cut" if n > _wr()[1] else "add"))
    low = " ".join(str(ln["text"]).lower() for ln in d.get("lines") or [])
    problems += [f"stock phrase \"{p}\"" for p in STOCK_REHOOKS if p in low]
    if rules.on():
        problems += [f"robotic phrase \"{p}\"" for p in rules.robotic(low) if not p.startswith("no contractions")][:2]
    if _narrative_on():                         # free: an unexplained number or unit slip drops a draft before judging
        from studio import narrative
        try:
            problems += narrative.evaluate(dict(d, hook=hooks[0] if hooks else None))["hard"][:3]
        except Exception as e:
            print(f"(story check skipped: {str(e)[:120]})")
    return problems


def judge_score(scores):
    have = {k: float(v) for k, v in (scores or {}).items() if k in JUDGE_WEIGHTS and isinstance(v, (int, float))}
    w = sum(JUDGE_WEIGHTS[k] for k in have)
    return round(sum(JUDGE_WEIGHTS[k] * v for k, v in have.items()) / w, 2) if w else 0.0


ORIGINAL_MIN = 5                  # originality under this stops a script (Connor, 2026-12-08: "require less
                                  # originality?"; it was 6)
EDITOR_ORIGINAL_MIN = ORIGINAL_MIN  # (strict values; strictness "loose" uses 4: original_min()) the fact-check rejects under this, so the editor's pick is held to it too
EDITOR_GAPS_MAX = 2               # more story gaps than this (or one in the hook/payoff) gets the repair first


def original_min():
    from studio import strictness
    return strictness.original_min()


def editor_on():
    """Pipeline order review (2026-11-27): the draft-picking call also judges story and originality with the
    fact-check's own rules, and a weak pick is repaired once before the paid fact-check. Config editor_first."""
    try:
        from studio import config
        return config.general().get("editor_first", True) is not False
    except Exception:
        return True


EARLY_BAR = rules.CRITIC_MIN      # (strict; loose uses rules.critic_min()) judge_early: a picked draft's hook, pacing or CTA under this gets the one rewrite
EARLY_ANSWERED_MIN = 6            # ... and so does a payoff that doesn't plainly answer the hook's question


# Connor's system upgrade (2026-12-20, "deeper scientific explanations"): the ONE LISTEN rule used to ban every label,
# so scripts said "air pushes back harder" and never "terminal velocity". One real term is now allowed when it is the
# reason behind the answer, explained in plain words; the judge's existing call says whether it helped (see
# _editor_verdict "term") and a term that slowed the Short or was misused is fixed on the rewrite that runs anyway.
SCIENCE_TERM_RULE = ("ONE SCIENCE WORD (optional): you may name ONE real science term (terminal velocity, air "
                     "resistance, inertia, atmospheric pressure, centripetal force...) when it is the reason behind the "
                     "answer and naming it makes the idea stick; say what it means in plain words first, tied to this "
                     "exact thing, then name it (\"Air pushes back harder as it speeds up, until it matches gravity. "
                     "Scientists call that terminal velocity.\"). It replaces words, never adds a line; it counts as one "
                     "of the two new names; never a term only to sound smart. A what-if is said as one (\"with no air "
                     "at all, ...\"), never as if it happens.")


# Segment-level retention (system upgrade 2026-12-20): the judge already reads every line, so in the same call it
# says what job each line does for a viewer. A line that does none of them, a line that repeats an earlier one, a
# reveal that lands too late or an ending off the main story become notes that ride on the one rewrite that runs
# anyway (no extra Claude call, no new hard stop: loose rules, PRs 213-217).
JOBS = ("new", "builds", "curious", "clarifies", "anticipation", "payoff", "none")
LINE_JOBS_ASK = """
Also, line by line, "jobs": the ONE main job each line does for a viewer, in order: "new" (a new fact), "builds"
(takes the last line further), "curious" (opens or sharpens a question), "clarifies" (makes a step or a science idea
plain), "anticipation" (makes the viewer wait for the answer), "payoff" (a number or picture that lands the answer),
or "none" (it restates something or could be cut with nothing lost; the hook and the last line are never "none").
"repeats": lines that say again what an earlier line said, as [n]. "reveal_late": true when the biggest reveal only
comes in the last line or after it. "ending_ties": false when the last line is about something other than the
Short's own question. "term": the one science term the draft names ("" if none) and "term_ok": false when it is
misused, never explained in plain words, or slows the Short more than it helps."""
LINE_JOBS_SHAPE = '"jobs": [], "repeats": [], "reveal_late": false, "ending_ties": true, "term": "", "term_ok": true'


def line_jobs(ed):
    """The judge's per-line verdict in plain form: {"jobs": [...], "idle": [line numbers], "repeats": [...],
    "reveal_late": bool, "ending_ties": bool, "term": str, "term_ok": bool}; {} when the call didn't give it."""
    if not isinstance(ed, dict):
        return {}
    jobs = [str(j).strip().lower() for j in ed.get("jobs") or [] if isinstance(j, str)]
    jobs = [j if j in JOBS else "new" for j in jobs]
    if not jobs and "term" not in ed:
        return {}
    idle = [i for i, j in enumerate(jobs, 1) if j == "none" and 1 < i < len(jobs)]

    def ints(xs):
        out = []
        for x in xs or []:
            try:
                out.append(int(x))
            except (TypeError, ValueError):
                continue
        return out
    return {"jobs": jobs, "idle": idle, "repeats": [n for n in ints(ed.get("repeats")) if n > 1][:4],
            "reveal_late": ed.get("reveal_late") is True, "ending_ties": ed.get("ending_ties") is not False,
            "term": " ".join(str(ed.get("term") or "").split())[:60], "term_ok": ed.get("term_ok") is not False}


def retention_notes(ed):
    """The judge's line-job findings as rewrite notes ([] = nothing to fix)."""
    lj = line_jobs(ed)
    if not lj:
        return []
    out = []
    dead = sorted(set(lj["idle"]) | set(lj["repeats"]))
    if dead:
        out.append("retention: line(s) " + ", ".join(map(str, dead)) + " add nothing new (a repeat or a line a viewer "
                   "could skip); cut or merge them and spend the words on the explanation or the payoff")
    if lj["reveal_late"]:
        out.append("retention: the biggest reveal lands too late; bring the answer in before the last line, so the "
                   "ending has room to land it")
    if not lj["ending_ties"]:
        out.append("retention: the last line drifts off the Short's own question; end on this story's answer or a "
                   "question about it")
    if lj["term"] and not lj["term_ok"]:
        out.append(f"science word: \"{lj['term']}\" is misused, unexplained or slows the Short; explain it in plain "
                   "words tied to this thing, or drop the label")
    return out


def judge_early_on():
    """Connor's reorder (2026-12-03): all the "is it a good Short" judging (critic hook/pacing/CTA, story, core rules,
    does the payoff answer the hook) happens in the pick-a-draft call, BEFORE the paid web fact-check, with one
    rewrite. The fact-check then only hard-blocks on facts and originality (plus the code's own rules: maths that
    re-runs, a hook that passes, the length); its critic and polish findings become notes.
    A failed story check still stops it: the QA gate would reject the finished video for the same thing (Shorts 51
    and 55 were rendered for nothing). Config judge_early."""
    try:
        from studio import config
        return config.general().get("judge_early", True) is not False
    except Exception:
        return True


def early_bar():
    try:
        from studio import config
        v = float(config.general().get("early_bar", rules.critic_min()))
        return v if 1 <= v <= 10 else rules.critic_min()
    except Exception:
        return rules.critic_min()


# (metric, US) words for the same kind of size: a cloud "a kilometer on each side" that holds "a million pounds" is fine
UNIT_PAIRS = [tuple(re.compile(rf"\b(?:{x})\b", re.I) for x in pair) for pair in (
    (r"kilomet(?:er|re)s?|km|centimet(?:er|re)s?|cm", r"miles?|mph|feet|foot|inch(?:es)?|yards?"),
    (r"kilograms?|kilos?|kg", r"pounds?|lbs?"), (r"celsius", r"fahrenheit"))]


def mixed_units(draft):
    """A problem text when the spoken lines give the same kind of size in metric and in US units, else "". Short 129 (2026-12-22) said
    Earth moves "29.78 kilometers" a second and then that it is 8,000 miles wide, so nobody could compare the two."""
    said = " ".join(str(ln.get("text") or "") for ln in draft.get("lines") or [] if isinstance(ln, dict))
    m, u = next(((a, b) for a, b in ((x.search(said), y.search(said)) for x, y in UNIT_PAIRS) if a and b), (None, None))
    if not m:
        return ""
    return (f"units: it says both \"{m.group(0)}\" and \"{u.group(0)}\"; say every size, distance and speed in US units, "
            "rounded the way people talk, and convert in \"calcs\"")


def early_problems(draft):
    """judge_early: what the one scoring step found in the picked draft, as problems the rewrite fixes ([] = none).
    The critic's scores and "answered" come from the pick-a-draft call; Connor's core rules are checked by the
    code (free)."""
    if not judge_early_on():
        return []
    out = []
    ed = draft.get("editor") or {}
    bar = early_bar()
    low = [k for k in rules.CRITIC if isinstance(ed.get(k), (int, float)) and ed[k] < bar]
    if low and rules.on():
        note = str(ed.get("note") or "").strip()
        pacing = rules.pacing_notes(draft.get("lines")) if ("pacing" in low or "cta" in low) else []
        out.append("critic: " + ", ".join(f"{k} {ed[k]:g}/10" for k in low) + (f": {note[:200]}" if note else "")
                   + ("; make the hook stop a scroller in its first 4 words" if "hook" in low else "")
                   + ("; " + "; ".join(pacing[:4]) if pacing else "")
                   + ("; fix the last line: it should be " + rules.CTA_RULE if "cta" in low else ""))
    if rules.on() and mixed_units(draft):
        out.append(mixed_units(draft))
    out += rules.viral(ed.get("viral"), len(draft.get("lines") or []))[1]   # the virality gate: any "no" -> the one rewrite
    a = ed.get("answered")
    if isinstance(a, (int, float)) and a < EARLY_ANSWERED_MIN:
        out.append(f"one question: the payoff doesn't plainly answer the hook's question (answered {a:g}/10); make "
                   "the payoff answer it and cut what belongs elsewhere")
    hooks = [h for h in draft.get("hooks") or [] if not hook_checks(h)]
    out += [p for p in rules.script_problems(draft.get("lines"), hooks[0] if hooks else None, words=False)
            if p.startswith("rule: ")]
    return out


def read_problems(read):
    """What the local newcomer read couldn't follow, as problem texts ([] when it followed it all)."""
    if not read:
        return []
    out = [f"narrative: line {c['line']} leans on something never established ({c['why']})"
           for c in read.get("confusing") or [] if isinstance(c, dict) and c.get("line")]
    if isinstance(read.get("match"), int) and read["match"] <= EXPLAIN_MIN_MATCH and read.get("takeaway"):
        out.append(f"clarity: a first-time viewer would come away with \"{read['takeaway']}\" instead of the point")
    return out


def editor_penalty(ed):
    """Points off a draft's judge score for what the fact-check would stop it for."""
    if not ed:
        return 0.0
    pen = 0.0
    o = ed.get("original")
    if isinstance(o, (int, float)) and o < original_min():
        pen += 2.0 * (original_min() - o)
    pen += 0.75 * len(ed.get("gaps") or [])
    p = ed.get("premise")
    if isinstance(p, (int, float)) and p < 5:
        pen += 5 - p
    if judge_early_on():                          # what would cost the one rewrite counts against a draft too
        bar = early_bar()
        for k in rules.CRITIC:
            v = ed.get(k)
            if isinstance(v, (int, float)) and v < bar:
                pen += 0.5 * (bar - v)
        a = ed.get("answered")
        if isinstance(a, (int, float)) and a < EARLY_ANSWERED_MIN:
            pen += 0.5 * (EARLY_ANSWERED_MIN - a)
        pen += 0.5 * sum(1 for k in rules.VIRAL if (ed.get("viral") or {}).get(k) is False)
    lj = line_jobs(ed)                            # a line that does nothing for the viewer weighs a draft down a little
    if lj:
        pen += 0.5 * len(set(lj["idle"]) | set(lj["repeats"])) + (0.5 if lj["term"] and not lj["term_ok"] else 0)
    return pen


def editor_problems(ed, lines):
    """The problems the fact-check would stop the picked draft for, from the editor's verdict ([] = none)."""
    if not ed or not editor_on():
        return []
    out = []
    o = ed.get("original")
    if isinstance(o, (int, float)) and o < original_min():
        tip = str(ed.get("original_fix") or "").strip()
        out.append(f"originality {o:g}/10: needs its own explanation" + (f" ({tip[:300]})" if tip else ""))
    gaps = [g for g in ed.get("gaps") or [] if isinstance(g, dict) and isinstance(g.get("line"), int)]
    beats = {i: str(ln.get("beat") or "") for i, ln in enumerate(lines or [], 1)}
    key = [g for g in gaps if g["line"] <= 2 or beats.get(g["line"]) == "payoff"]
    if len(gaps) > EDITOR_GAPS_MAX or key:
        out += [f"narrative: line {g['line']} leans on something never established ({str(g.get('missing') or '')[:160]})"
                for g in gaps if beats.get(g["line"]) != "loop"]
    return out


def _judge(pool, topic):
    """({letter: scores}, why, notes, {letter: editor verdict}) from one short Claude call (no web) that compares
    the drafts as a viewer would and, with editor_first on, judges story and originality the way the fact-check
    will, so the pick is a draft that passes it."""
    from studio import claude
    letters = "ABCDE"
    parts = []
    for k, (_, d) in enumerate(pool):
        hook = next((h for h in d["hooks"] if not hook_checks(h)), d["lines"][0]["text"])
        body = "\n".join(f"  L{i + 1} [{ln.get('beat')}] {hook if i == 0 else ln['text']}" for i, ln in enumerate(d["lines"]))
        parts.append(f"Draft {letters[k]} (angle: {str(d.get('angle') or '')[:120]}):\n{body}")
    ed_on = editor_on() or judge_early_on()
    early = judge_early_on() and rules.on()
    ed_ask = ed_shape = ""
    if ed_on:
        ed_ask = """
Also judge each draft the way the fact-checker will, so the one you pick passes it:
"original" uses the fact-checker's scale: own explanation and wording vs a generic or copied explainer; the
standard textbook explainer or analogy of this question (the one a Space.com, NASA or Wikipedia page gives) is 5,
and anything under 5 is rejected. "original_fix": for a draft under 7, one sentence naming what reads generic and a
concrete idea to make it the channel's own. "premise" 0-10: after the first two lines, does a viewer who knows
nothing about this know what physical thing is happening and what question is answered? "gaps": every line that
needs something a newcomer hasn't been told yet (a term, a value, a background fact, a step) or doesn't follow
from the line before, as {"line": n, "missing": "what was never said"}; [] if none. The last line may end on an
open question: never list it.""" + LINE_JOBS_ASK
        ed_shape = ', "editor": {"A": {"original": 0, "original_fix": "", "premise": 0, "gaps": [], ' + LINE_JOBS_SHAPE
        if early:                                 # the critic's gate, judged here instead of after the fact-check
            ed_ask += """
Also score each draft as the CRITIC, 1-10 each, against this scale, not against perfection: 9-10 = one of the best
Shorts you have read, 8 = clean and ready to film (follows the brief, nothing a viewer would trip on), 7 = one small
fix you can name, 6 = one clear flaw, 5 or less = it doesn't work yet. "hook" (the draft's best hook: does it stop a
scrolling thumb in its first 4 words?), "pacing" (every line moves on at a spoken rhythm, no dead or stiff spot,
natural spoken English), "cta" (""" + rules.ENDING_ASK + """), "answered" 0-10 (does the payoff answer the hook's question plainly? when the hook asks
"how cold/fast/far..." the payoff must say the actual amount; a difference ("71.5 degrees colder") or a rate alone
scores 3 at most) and "note": for any score
under 8, quote the exact line and say the fix in one sentence; otherwise "".
Also, for each draft, the """ + rules.VIRAL_ASK
            ed_shape += ', "hook": 0, "pacing": 0, "cta": 0, "answered": 0, "note": "", ' + rules.VIRAL_SHAPE
        ed_shape += '}}'
    ans = claude.ask_json(f"""Judge these drafts of one YouTube Short about "{topic['title']}" as a sharp short-form editor would.
Facts are checked later, so judge only how well each one would hold a scrolling viewer to the end.

""" + "\n\n".join(parts) + """

Score each 0-10: "hook" (would a scroller stop in the first second?), "payoff" (how surprising and satisfying the
result is), "clarity" (can you follow the math by ear, once?), "momentum" (keeps pulling forward, no dead or
repeated lines), "you" (puts it in the viewer's own world), "original" (not the standard textbook explainer).
""" + ed_ask + """

For every draft that is NOT best, "notes": one sentence on what held it back, written as advice a writer could
follow next time (e.g. "the hook gave the answer away before the question").

JSON only: {"scores": {"A": {"hook": 0, "payoff": 0, "clarity": 0, "momentum": 0, "you": 0, "original": 0}}, "best": "A",
"why": "one sentence", "notes": {"B": "..."}""" + ed_shape + "}",
                          timeout=300, web=False, purpose=f"pick a draft: {topic['title']}")
    out, notes, editor = {}, {}, {}
    if isinstance(ans, dict):
        for key, into in (("scores", out), ("notes", notes), ("editor", editor)):
            for k, v in (ans.get(key) or {}).items() if isinstance(ans.get(key), dict) else []:
                k = str(k).strip().upper()[:1]
                if k in letters[:len(pool)] and (isinstance(v, dict) if key != "notes" else str(v).strip()):
                    into[letters.index(k)] = " ".join(str(v).split())[:200] if key == "notes" else v
    for k, v in list(editor.items()):
        editor[k] = _editor_verdict(v)
    return out, (str(ans.get("why") or "")[:300] if isinstance(ans, dict) else ""), notes, editor


def _editor_verdict(v):
    def num(x):
        try:
            return max(0.0, min(10.0, float(x)))
        except (TypeError, ValueError):
            return None
    gaps = []
    for g in v.get("gaps") or []:
        try:
            gaps.append({"line": int(g.get("line")), "missing": " ".join(str(g.get("missing") or "").split())[:160]})
        except (AttributeError, TypeError, ValueError):
            continue
    out = {"original": num(v.get("original")), "original_fix": " ".join(str(v.get("original_fix") or "").split())[:300],
           "premise": num(v.get("premise")), "gaps": gaps[:6]}
    for k in ("hook", "pacing", "cta", "answered"):       # judge_early's critic scores, when the call gave them
        if num(v.get(k)) is not None:
            out[k] = num(v.get(k))
    if str(v.get("note") or "").strip():
        out["note"] = " ".join(str(v.get("note")).split())[:200]
    vr = rules.viral(v.get("viral"))[0]
    if vr:
        out["viral"] = vr
    lj = line_jobs(v)
    if lj:
        out.update({k: lj[k] for k in ("jobs", "repeats", "reveal_late", "ending_ties", "term", "term_ok")})
    return out


def _learn_from_drafts(topic, drafts, good, scores, notes, best):
    """The drafts that didn't go through become lessons the writer reads next time (studio/lessons.py), kept apart
    from real script rejections (stage "draft", so an idea's pillar isn't marked as failing):
    - each hard problem that screened a draft out (a calculation that doesn't re-run, no usable hook, far off length,
      a stock phrase);
    - each judge score where a losing draft was clearly weaker than the winner (2+ points behind and 6 or under),
      with the judge's own note on what held it back."""
    from studio import lessons
    try:
        for i, d in enumerate(drafts):
            if not any(d is g for _, g in good):
                lessons.record("draft", [f"draft screened out: {p}" for p in _screen(d)[:3]], topic)
        win = scores.get(best) or {}
        for k, sc in scores.items():
            if k == best or not isinstance(sc, dict):
                continue
            weak = []
            for dim in JUDGE_WEIGHTS:
                a, b = sc.get(dim), win.get(dim)
                if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a <= 6 and b - a >= 2:
                    weak.append((b - a, f"judge: weaker {dim} ({a:g} vs {b:g})" + (f" | {notes[k]}" if notes.get(k) else "")))
            weak = [w for _, w in sorted(weak, key=lambda x: -x[0])]   # the biggest gaps first
            if not weak and notes.get(k):
                weak.append(f"judge: weaker {min(JUDGE_WEIGHTS, key=lambda d: sc.get(d, 10) if isinstance(sc.get(d), (int, float)) else 10)} | {notes[k]}")
            lessons.record("draft", weak[:2], topic)
    except Exception as e:                        # learning never stops a script
        print(f"(couldn't save what the losing drafts taught: {str(e)[:120]})")


def _find_drafts(raw, depth=0):
    """Every draft (a dict with a list of "lines") in Claude's answer, wherever it sits: {"drafts": [...]},
    {"drafts": {"1": {...}}}, a bare list of drafts, one draft, or one level deeper (test 36's first try came
    back in a shape the old code couldn't read and the whole call was lost)."""
    if depth > 3:
        return []
    if isinstance(raw, dict):
        if isinstance(raw.get("lines"), list) and raw["lines"]:
            return [raw]
        out = []
        for key in ("drafts", "scripts", "options", "versions"):
            v = raw.get(key)
            if isinstance(v, dict):
                v = list(v.values())
            if isinstance(v, list):
                out += [d for x in v for d in _find_drafts(x, depth + 1)]
        if out:
            return out
        for v in raw.values():
            if isinstance(v, (dict, list)) and v is not raw.get("model"):
                out += _find_drafts(v, depth + 1)
        return out
    if isinstance(raw, list):
        return [d for x in raw for d in _find_drafts(x, depth + 1)]
    return []


def _log_unusable(raw, topic):
    """Says what came back when no draft could be read, and keeps it for a look (studio_data/research)."""
    shape = (f"a {type(raw).__name__} with keys {sorted(raw)[:8]}" if isinstance(raw, dict) else
             f"a list of {len(raw)}" if isinstance(raw, list) else type(raw).__name__)
    print(f"(script: no readable draft in Claude's answer: {shape})")
    try:
        from studio import data_dir
        (data_dir("research") / "last_unreadable_script.json").write_text(json.dumps(
            {"topic": (topic or {}).get("title"), "shape": shape, "answer": raw}, indent=1, default=str)[:200000])
    except Exception:
        pass


def pick_draft(raw, topic):
    """The strongest of the side-by-side drafts (or the only one). Drafts that break a hard rule the code can
    check are dropped first; a short judging call ranks the rest. Never fails because of the judge."""
    drafts = [_clean(d) for d in _find_drafts(raw)]
    if not drafts:
        _log_unusable(raw, topic)
        return None
    if isinstance(raw, dict) and isinstance(raw.get("model"), dict):
        drafts = [d if isinstance(d.get("model"), dict) else dict(d, model=raw["model"]) for d in drafts]
    screened = {i: _screen(d) for i, d in enumerate(drafts)}
    good = [(i, d) for i, d in enumerate(drafts) if not screened[i]]
    fewest = min(len(v) for v in screened.values())          # none clean: judge only the ones with fewest problems
    pool = good or [(i, d) for i, d in enumerate(drafts) if len(screened[i]) == fewest]
    reads = {}
    for i, d in pool:                             # free: the local newcomer read, before anything is paid for
        try:
            r = newcomer_read(topic, d)
        except Exception as e:
            print(f"(newcomer read skipped: {str(e)[:120]})")
            break
        if r is None:
            break
        reads[i] = r
    clear = [(i, d) for i, d in pool if i in reads and not read_problems(reads[i])]
    print("[studio] newcomer read: " + (f"{len(reads)} of {len(pool)} drafts read on this computer, {len(clear)} "
                                       f"followed with no problems" if reads else
                                       "skipped (switched off, or the local brain isn't ready)"))
    if reads and clear and len(clear) < len(pool):
        pool = clear                              # drafts a newcomer could follow go on; the others are dropped
    scores, why, notes, editor = {}, "", {}, {}
    if len(pool) > 1 or judge_early_on():       # judge_early: even a lone draft is scored before the paid check
        try:
            scores, why, notes, editor = _judge(pool, topic)
        except Exception as e:
            print(f"(couldn't judge the drafts: {str(e)[:120]}; using the first good one)")
    best = max(range(len(pool)), key=lambda k: (judge_score(scores.get(k)) - editor_penalty(editor.get(k)), -k)) \
        if scores else 0
    if len(drafts) > 1:
        _learn_from_drafts(topic, drafts, good, scores, notes, best)
    chosen = dict(pool[best][1])
    chosen.pop("angle", None)
    if isinstance(raw, dict) and isinstance(raw.get("model"), dict) and not isinstance(chosen.get("model"), dict):
        chosen["model"] = raw["model"]
    if editor:
        e = editor.get(best) or {}
        print(f"[studio] editor (in the pick-a-draft call): picked draft {best + 1} of {len(pool)}; originality "
              f"{e.get('original')}, premise {e.get('premise')}, story gaps {len(e.get('gaps') or [])}")
    elif len(pool) > 1:
        print("[studio] editor: no verdict (editor_first off, or the judge's answer had none)")
    else:
        print("[studio] editor: skipped (only one draft left to judge, so no pick-a-draft call)")
    if pool[best][0] in reads:
        chosen["newcomer_read"] = reads[pool[best][0]]
    if editor.get(best):
        chosen["editor"] = editor[best]
    chosen["picked"] = {"of": len(drafts), "passed_screen": len(good), "angle": str(pool[best][1].get("angle") or "")[:160],
                        "score": judge_score(scores.get(best)) if scores else None, "why": why,
                        "dropped": {str(i): screened[i][:3] for i in screened if screened[i]}}
    return chosen


MAX_NEEDS = 2


def comparison_check_on():
    """Config "comparison_check" (default on): size, distance, speed and weight comparisons re-worked by code."""
    try:
        from studio import config
        return config.general().get("comparison_check", True) is not False
    except Exception:
        return True


def number_check_on():
    try:
        from studio import config
        return config.general().get("number_check", True) is not False
    except Exception:
        return True


def look_up(asked, topic, most=MAX_NEEDS):
    """{key: {"what", "value"}} -> {key: "F<n>"}: one web search looks for a reputable page that states each value;
    Jarvis downloads that page itself and keeps it only if the page's own text has the value's numbers. A kept page
    becomes one more source of the topic. Values without a number of 2+ digits can't be verified and are skipped."""
    from studio import topics
    found = {}
    todo = {k: v for k, v in list(asked.items())[:most] if v.get("what") and topics._nums(v.get("value"))}
    if not todo:
        return found
    from studio import claude
    ans = claude.ask_json(
        "Use web search. For each value below, find ONE reputable page (a university, government or science "
        "agency, standards body, encyclopedia or textbook publisher) whose own text states that value. Only "
        "pages you opened; if none states it, leave it out. Don't round or adjust the value.\n\n"
        + "\n".join(f"{k}. {v['what']}: {v['value']}" for k, v in todo.items())
        + '\n\nJSON object keyed by the number: {"4": {"url": "https://...", "quote": "the page\'s own sentence", '
        '"source": "publisher"}}', timeout=300, web=True, purpose=f"look up values: {topic['title']}")
    for k, v in todo.items():
        hit = ans.get(str(k)) if isinstance(ans, dict) else None
        url = str((hit or {}).get("url") or "").strip() if isinstance(hit, dict) else ""
        if not url.startswith(("http://", "https://")):
            continue
        text = topics.page_text(url)               # the value only counts if it's on the downloaded page
        if not text or not topics._nums(v["value"]) <= topics._nums(text):
            continue
        status = topics.check_url(url)
        if not topics._reachable(status):
            continue
        claim = f"{v['what']}: {v['value']}"
        row = {"topic_id": topic["id"], "claim": claim[:400], "url": url[:500], "title": str(hit.get("source") or "")[:200],
               "domain": topics.domain(url), "tier": topics.tier(url), "http_status": status, "verdict": "reachable"}
        row["id"] = db.insert("INSERT INTO sources(topic_id, claim, url, title, domain, tier, http_status, verdict, retrieved) "
                              "VALUES(?,?,?,?,?,?,?,?,?)", row["topic_id"], row["claim"], row["url"], row["title"],
                              row["domain"], row["tier"], row["http_status"], "reachable", time.time())
        topic.setdefault("sources", []).append(row)      # same order as topics.topic() reloads them (by id)
        found[k] = f"F{len(_facts(topic))}"
    return found


SMALL = 12                          # whole numbers up to this are ordinary words ("two steps"), not claims


def _known_numbers(draft, facts):
    known = set().union(*[_numbers(f.get("claim", "")) for f in facts]) if facts else set()
    for c in draft.get("calcs") or []:
        if isinstance(c, dict):
            known |= _numbers(c.get("expr", "")) | _numbers(c.get("result", ""))
            try:
                v = float(c.get("result"))
                known |= {f"{v:g}", str(round(v)), f"{v:.1f}", f"{v:.2f}"}
            except (TypeError, ValueError):
                pass
    return known


def tag_numbers(draft, topic):
    """The free number check, before any fact-check call. A line that says a number but lists no fact gets the
    fact whose own words have that number. A number found in no fact and no calculation, on a line not marked as
    textbook science, is turned into a "needs" lookup (fill_needs then finds a page that states it, or drops the
    line), so it never reaches the fact-check unsourced. Returns (draft, report)."""
    facts = _facts(topic)
    known = _known_numbers(draft, facts)
    rep = {"tagged": [], "looked_up": []}
    needs = list(draft.get("needs") or [])
    lines = []
    for i, ln in enumerate(draft.get("lines") or [], 1):
        nums = {n for n in _numbers(ln.get("text", "")) if not (n.isdigit() and int(n) <= SMALL)}
        tags = [str(f) for f in ln.get("facts") or []]
        if nums and not [t for t in tags if t not in ("none", "")]:
            hits = [f"F{k + 1}" for k, f in enumerate(facts) if nums & _numbers(f.get("claim", ""))]
            if hits:
                ln = dict(ln, facts=hits[:2])
                rep["tagged"].append(i)
        tags = [str(f) for f in ln.get("facts") or []]
        loose = sorted(n for n in nums if n not in known)
        beat = str(ln.get("beat") or "")
        if loose and not {"general", "needs", "example"} & set(tags) and i > 1 and beat not in PRUNE_KEEP_BEATS:
            ln = dict(ln, facts=tags + ["needs"])
            needs.append({"line": i, "what": " ".join(str(ln.get("text", "")).split())[:200], "value": loose[0]})
            rep["looked_up"].append(i)
        lines.append(ln)
    return dict(draft, lines=lines, needs=needs), rep


def fill_needs(draft, topic):
    """Lines the writer marked "needs" use a value the topic's sources don't give. One web search looks for a
    reputable page that states each one; Jarvis then downloads that page itself and keeps the value only if the
    page's own text has its numbers. A kept page becomes one more source of the topic (with its link, cited in the
    description) and the line points at it, so the fact-checker checks it like any other line. Anything else is
    dropped: a line is never left resting on the writer's word."""
    from studio import lessons, topics
    marked = [i for i, ln in enumerate(draft.get("lines") or [], 1) if "needs" in [str(f) for f in ln.get("facts") or []]]
    asked = {}
    for nd in draft.get("needs") or []:
        if isinstance(nd, dict) and str(nd.get("line", "")).isdigit() and int(nd["line"]) in marked:
            asked.setdefault(int(nd["line"]), {"what": str(nd.get("what") or "")[:200], "value": str(nd.get("value") or "")[:60]})
    draft.pop("needs", None)
    if not marked:
        return draft
    found = look_up(asked, topic, MAX_NEEDS)
    lines, dropped = [], []
    for i, ln in enumerate(draft["lines"], 1):
        if i in marked:
            if i not in found:
                dropped.append(asked.get(i, {}).get("what") or f"line {i}")
                continue
            ln = dict(ln, facts=[found[i] if str(f) == "needs" else f for f in ln.get("facts") or []])
        lines.append(ln)
    draft["lines"] = lines
    if dropped:
        lessons.record("script", [f"a line needed a value no source states ({w}), so it was dropped" for w in dropped],
                       topic)
    return draft


def _fit_length(draft, n):
    """Asks Claude to shorten (or lengthen) the lines to fit, keeping every fact id, number and calc."""
    from studio import claude
    goal = "Cut" if n > _wr()[1] else "Add"
    target = _aim()
    fitted = _local_fit(draft, n, goal, target)        # on this computer first, checked before it's used
    if fitted:
        return fitted
    ans = claude.ask_json(f"""This Short script is {n} words with its first hook as line 1; it must be {_wr()[0]}-{_wr()[1]}.
{goal} words so the whole thing is {target} words. Keep every number, fact id and the calculation; keep the
meaning and the closing line. Never cut a step of the explanation or the line that introduces a number before
it is used: cut words, not steps. Change nothing else. Each hook must stay under {HOOK_MAX_WORDS} words.

{json.dumps(draft)[:6000]}

JSON only, the same shape (keep each line's "beat"): {{"hooks": [...], "lines": [{{"text": "...", "facts": [...], "visual": "...", "beat": "..."}}],
"calcs": [...], "titles": [...]}}""", timeout=300, web=False, purpose="script length")
    if not isinstance(ans, dict) or not ans.get("lines"):
        return None
    lines = [ln for ln in ans["lines"] if isinstance(ln, dict) and str(ln.get("text", "")).strip()]
    if not lines:
        return None
    out = _clean(dict(draft, lines=lines))
    hooks = [str(h) for h in (ans.get("hooks") or []) if str(h).strip()][:5]
    if hooks:
        out["hooks"] = hooks
    if ans.get("calcs"):
        out["calcs"] = ans["calcs"]
    return out


# ---------- the local brain (Ollama on this computer, local_brain.py) ----------
# Claude still fact-checks every script. The local model only writes some first drafts (a measured trial
# that turns itself off if its drafts do worse than Claude's) and fixes the word count, and both are
# checked here before they're used.

TRIAL_KEY = "local_draft_trial"
TRIAL_MIN = 5                     # finished scripts from each writer before the trial decides


def _local():
    try:
        from studio.claude import _local as get
        return get()
    except Exception:
        return None


def _numbers(text):
    return set(re.findall(r"\d+(?:[.,]\d+)*", str(text).replace(",", "")))


def _draft_model():
    local = _local()
    try:
        return local.model_for("studio_drafts") if local else None
    except Exception:
        return None


def _trial():
    d = db.get(TRIAL_KEY, {}) or {}
    model = _draft_model()
    was = d.get("model") or ("qwen2.5:3b" if d.get("tried") else None)    # trials before 2026-12-11 used the 3b
    if model and was not in (None, model):
        # a new local model starts its own trial (qwen2.5:3b wrote 0 usable drafts in 4 tries, 2026-12)
        d = {"claude": d.get("claude"), "model": model, "before": {k: d.get(k) for k in
                                                                   ("model", "local", "invalid", "tried", "verdict")}}
    if model and not d.get("model"):
        d["model"] = model
    for k in ("local", "claude"):
        if not isinstance(d.get(k), dict):
            d[k] = {"n": 0, "passed": 0, "reviews": 0}
    d.setdefault("invalid", 0)
    d.setdefault("tried", 0)
    return d


def _local_draft_turn():
    """Should the local model write this first draft? "on", "off", or "trial": every other draft until
    the trial has enough finished scripts to decide, then whatever it decided."""
    local = _local()
    if not local:
        return False
    mode = str(local.cfg().get("studio_drafts", "off")).lower()
    if mode in ("off", "false") or not local.ready("studio_drafts")[0]:
        return False
    if mode in ("on", "true"):
        return True
    d = _trial()
    if d.get("verdict"):
        return d["verdict"] == "on"
    if d["tried"] >= 4 and d["invalid"] / d["tried"] > 0.6:
        return False                              # it mostly can't write a usable draft: not worth the wait
    turn = d.get("next", "local")
    d["next"] = "claude" if turn == "local" else "local"
    db.put(TRIAL_KEY, d)
    return turn == "local"


def _ctx(text, answer_tokens):
    """A context window that holds this prompt (about 3.5 characters a token) and the answer."""
    need = int(len(text) / 3.5) + answer_tokens + 256
    return min(16384, max(4096, 1024 * -(-need // 1024)))


LOCAL_VARIETY = ("", "\n\nUse a different everyday image from the most obvious one (somewhere in the viewer's own home).",
                 "\n\nUse a different everyday image from the most obvious one (a car, a road trip or a sports field).")


def local_draft_one(prompt, facts, k=0, model=None):
    """(draft, why not) from the local model: one first draft, kept only if it follows the rules the code can
    check (fact ids that exist, calculations that re-run, no number from nowhere). No database writes."""
    from studio import claude
    local = _local()
    if not local:
        return None, "no local brain"
    system = claude.SYSTEM.format(date=time.strftime("%B %d, %Y"))
    text = prompt + LOCAL_VARIETY[k % len(LOCAL_VARIETY)]
    ans = local.chat_json([{"role": "system", "content": system}, {"role": "user", "content": text}],
                          max_tokens=2000, timeout=420, first_timeout=120, num_ctx=_ctx(system + text, 2000),
                          temperature=0.7 if k == 0 else 0.85, model=model or _draft_model())
    why = _draft_problem(ans, facts)
    if why:
        return None, why
    ans = _clean(ans)
    ans["by"] = "local"
    return ans, ""


def _local_draft(prompt, facts, topic=None, n=1):
    """The first draft written on this computer, or None (Claude writes it). With n > 1 the local model writes n
    drafts and Claude's usual short judging call picks the best, exactly as for Claude's own drafts, so the
    quality gate is the same and only the big writing call is saved."""
    local = _local()
    d = _trial()
    good, whys = [], []
    for k in range(max(1, n)):
        d["tried"] += 1
        ans, why = local_draft_one(prompt, facts, k)
        if why:
            d["invalid"] += 1
            whys.append(why)
        else:
            good.append(ans)
    db.put(TRIAL_KEY, d)
    if not good:
        print(f"(local brain: its draft{'s' if n > 1 else ''} weren't usable ({'; '.join(whys)[:200]}), Claude is writing it)")
        return None
    if n > 1 and topic is not None:
        chosen = pick_draft({"drafts": good}, topic)
        if not chosen:
            return None
        chosen["by"] = "local"
    else:
        chosen = good[0]
    local.saved("studio_draft")
    print(f"(local brain wrote {len(good)} first draft(s); Claude judges and fact-checks as usual)")
    return chosen


def _draft_problem(ans, facts):
    if not isinstance(ans, dict) or not isinstance(ans.get("lines"), list) or len(ans["lines"]) < 4:
        return "no script"
    ids = {f"F{i + 1}" for i in range(len(facts))} | {"general", "needs", "example"}
    hooks = [str(h) for h in ans.get("hooks") or [] if str(h).strip()]
    if len(hooks) < 3:
        return "too few hooks"
    for ln in ans["lines"]:
        if not isinstance(ln, dict) or not str(ln.get("text", "")).strip():
            return "an empty line"
        used = [str(f) for f in ln.get("facts") or []]
        if any(f not in ids for f in used):
            return "a fact id that doesn't exist"
    calcs = check_calcs(ans.get("calcs"))
    if not calcs or not all(c["ok"] for c in calcs):
        return "a calculation that doesn't re-run"
    known = set().union(*[_numbers(f.get("claim", "")) for f in facts]) if facts else set()
    for c in calcs:
        known |= _numbers(c.get("expr", "")) | _numbers(c.get("result", ""))
        try:
            v = float(c.get("actual"))
            known |= {f"{v:g}", str(round(v)), str(int(v)), f"{v:.1f}", f"{v:.2f}", str(round(v * 100))}
        except (TypeError, ValueError):
            pass
    said = _numbers(" ".join(str(ln["text"]) for ln in ans["lines"]) + " " + " ".join(hooks))
    loose = {n for n in said if n not in known and not (n.isdigit() and int(n) <= 12)}
    if loose:
        return "numbers that aren't in the facts: " + ", ".join(sorted(loose)[:4])
    return None


def _local_fit(draft, n, goal, target):
    """The word count fixed on this computer, or None. Kept only if every number, fact id and the closing
    line's numbers survive and it now fits."""
    local = _local()
    if not local or not local.ready("studio_length")[0]:
        return None
    model = local.model_for("studio_length")
    lines = "\n".join(f"L{i + 1}. {ln['text']}" for i, ln in enumerate(draft["lines"]))
    ans = local.chat_json([{"role": "user", "content": f"""This Short script is {n} words; it must be {target} words.
{goal} words: reword or {"shorten" if goal == "Cut" else "lengthen"} lines. Keep every number exactly, keep every line's
meaning and the last line. Don't add any new fact or number. Each hook must stay under {HOOK_MAX_WORDS} words.

Hooks:
""" + "\n".join(f"H{i}. {h}" for i, h in enumerate(draft["hooks"])) + f"""

Lines:
{lines}

JSON only: {{"hooks": ["..."], "lines": ["line 1 text", "line 2 text", ...]}} with the same number of lines ({len(draft["lines"])}) in order."""}],
                          max_tokens=900, timeout=180, first_timeout=90, num_ctx=4096, temperature=0.3, model=model)
    if not ans:
        return None
    new = [str(x).strip() for x in ans.get("lines") or []]
    hooks = [str(h).strip() for h in ans.get("hooks") or [] if str(h).strip()]
    if len(new) != len(draft["lines"]) or not all(new) or (hooks and len(hooks) != len(draft["hooks"])):
        return None
    for old, now in zip(draft["lines"], new):
        if _numbers(old["text"]) != _numbers(now):
            return None
    for old, now in zip(draft["hooks"], hooks):
        if _numbers(old) != _numbers(now) or len(now.split()) > HOOK_MAX_WORDS:
            return None
    out = dict(draft, lines=[dict(old, text=now) for old, now in zip(draft["lines"], new)])
    if hooks:
        out["hooks"] = hooks
    words = len(text_of(out, out["hooks"][0] if out.get("hooks") else None).split())
    if not _wr()[0] <= words <= _wr()[1]:
        return None
    local.saved("studio_length")
    print(f"(local brain fitted the script to {words} words)")
    return out


# ---------- simple line fixes on this computer (Connor, 2026-12-11: "move more Shorts work onto the PC") ----------
# A line the code already flags as stiff (a little question in the middle, a note-style line, a choppy run, a stiff
# phrase, the working said aloud) would otherwise cost a Claude rewrite round. The local model rewords just that
# line, and the new wording is kept only if every number is the same, the flag is gone, no new rule problem
# appears and the line keeps its own picture (most of its words). Config local_brain.studio_rewrites: "off" until
# Connor OKs the offline test (`python -m studio localtest`).

POLISH_GROWTH = 3                  # a fixed line may be at most this many words longer


def _line_flags(lines, i):
    """What the code flags in body line i (not the hook or the CTA), as advice for the rewrite, or ""."""
    if i <= 0 or i >= len(lines) - 1:
        return ""
    ln = lines[i]
    t = str(ln.get("text") or "")
    one = [{"text": "Hook?"}, ln, {"text": "Comment your guess."}]
    if rules.mid_questions(one):
        return "it asks a little question in the middle, which sounds AI-written: say it as a statement that keeps the tension"
    if rules.note_lines(one):
        return "it reads like a note (colons or semicolons): say it as one normal spoken sentence"
    if rules.choppy(one):
        return "it is a run of tiny choppy sentences: join them into one flowing sentence"
    stiff = [r for r in rules.robotic(t) if not r.startswith("no contractions")]
    if stiff:
        return f"stiff or robotic phrasing ({'; '.join(stiff[:2])}): say it the way an excited friend would"
    if rules.spoken_working([ln]):
        return "it says the working of the sum out loud: say only the answer"
    return ""


def polish_targets(draft):
    """{line index: what's wrong} for the lines a local rewrite may fix."""
    lines = [ln for ln in (draft or {}).get("lines") or [] if isinstance(ln, dict)]
    return {i: w for i in range(len(lines)) for w in [_line_flags(lines, i)] if w}


def _polish_ok(old, new, why_before):
    if not new or new == old["text"]:
        return False
    if _numbers(old["text"]) != _numbers(new):
        return False
    if len(new.split()) > len(str(old["text"]).split()) + POLISH_GROWTH:
        return False
    if not _keeps_image(old["text"], new):
        return False
    return not _line_flags([{"text": "Hook?"}, dict(old, text=new), {"text": "Comment your guess."}], 1)


def local_polish(draft, model=None, force=False):
    """(draft with the flagged lines reworded on this computer, [fixed line numbers]). Unchanged when switched
    off, nothing is flagged, or no rewording passes the checks. force=True skips the on/off switch (the offline test)."""
    targets = polish_targets(draft)
    local = _local()
    if not targets or not local:
        return draft, []
    if not force and not local.ready("studio_rewrites")[0]:
        return draft, []
    model = model or local.model_for("studio_rewrites")
    if not model:
        return draft, []
    lines = draft["lines"]
    listing = "\n".join(f"L{i + 1}. {ln['text']}" for i, ln in enumerate(lines))
    asks = "\n".join(f"- L{i + 1}: {why}" for i, why in targets.items())
    ans = local.chat_json([{"role": "user", "content": f"""This is a YouTube Short script, read aloud by one narrator.
Reword ONLY the flagged lines so they sound natural and spoken. Keep every number exactly as written, keep each
line's meaning and its picture (the same objects and places), add no new fact, and keep each line about as long.

Script:
{listing}

Flagged:
{asks}

JSON only: {{"lines": [{{"line": 2, "text": "..."}}]}} listing just the flagged lines."""}],
                          max_tokens=500, timeout=180, first_timeout=90, num_ctx=4096, temperature=0.4, model=model)
    out, fixed, blocking = [dict(ln) for ln in lines], [], 0
    for e in (ans or {}).get("lines") or []:
        if not isinstance(e, dict) or not str(e.get("line", "")).isdigit():
            continue
        i = int(e["line"]) - 1
        new = " ".join(str(e.get("text") or "").split())
        if i in targets and i not in [f - 1 for f in fixed] and _polish_ok(lines[i], new, targets[i]):
            out[i]["text"] = new
            fixed.append(i + 1)
    if not fixed:
        return draft, []
    before = set(rules.script_problems(lines, words=False))
    after = set(rules.script_problems(out, words=False))
    if after - before:                         # the rewording made something else worse: keep the original
        return draft, []
    blocking = len([p for p in before - after if p.startswith("rule: ")])
    if blocking and not force:
        local.saved("studio_rewrite")
    if not force:
        print(f"(local brain reworded line(s) {', '.join(map(str, fixed))} so they sound natural)")
    return dict(draft, lines=out), fixed


def _trial_outcome(topic, video_id, passed):
    """Records how a finished script did, by who wrote its first draft, and decides the trial when there's enough."""
    try:
        first = db.one("SELECT structure FROM scripts WHERE video_id IS ? ORDER BY version LIMIT 1", video_id)
        if not first:
            return
        by = json.loads(first["structure"] or "{}").get("by") or "claude"
        reviews = db.one("SELECT COUNT(*) n FROM scripts WHERE video_id IS ? AND status IN ('passed','failed')",
                         video_id)["n"]
        d = _trial()
        key = f"{topic.get('id')}:{video_id}"
        done = d.setdefault("done", [])
        if key in done:
            return
        done.append(key)
        del done[:-100]
        e = d[by]
        e["n"] += 1
        e["passed"] += 1 if passed else 0
        e["reviews"] += reviews
        if not d.get("verdict") and d["local"]["n"] >= TRIAL_MIN and d["claude"]["n"] >= TRIAL_MIN:
            lr, cr = (d[k]["passed"] / d[k]["n"] for k in ("local", "claude"))
            lrev, crev = (d[k]["reviews"] / d[k]["n"] for k in ("local", "claude"))
            d["verdict"] = "on" if lr >= cr and lrev <= crev + 0.5 else "off"
            d["decided"] = time.time()
            print(f"(local draft trial decided: {d['verdict']}; local passed {lr:.0%} in {lrev:.1f} reviews, "
                  f"Claude {cr:.0%} in {crev:.1f})")
        db.put(TRIAL_KEY, d)
    except Exception as e:
        print(f"(local draft trial: couldn't record: {e})")


def trial_report():
    """The local-draft trial so far, for the dashboard and 'python -m studio usage'."""
    return _trial()


def text_of(draft, hook=None):
    lines = [str(ln["text"]).strip() for ln in draft["lines"]]
    if hook is not None and lines:
        lines[0] = hook
    return " ".join(lines)


def _overlap(a, b):
    from studio import topics
    wa, wb = topics._words(a), topics._words(b)
    return len(wa & wb) / min(len(wa), len(wb)) if wa and wb else 0.0


def similar_script(text, video_id=None):
    """(score, video_id) of the most similar earlier passed script."""
    from studio.__main__ import TEST_HOLD
    best = (0.0, None)
    # a held test never reached a viewer, so the real Short of the same idea isn't a remake of it (2026-12-21)
    for r in db.q("SELECT video_id, body FROM scripts WHERE status='passed' AND video_id IS NOT ? AND (video_id IS NULL "
                  "OR video_id NOT IN (SELECT id FROM videos WHERE state='rejected' AND error=?))", video_id, TEST_HOLD):
        s = _overlap(text, r["body"] or "")
        if s > best[0]:
            best = (round(s, 2), r["video_id"])
    return best


# ---------- review ----------

def offline_check_on():
    """config studio.offline_check (default on): the fact-check runs without web search when the free page
    text Jarvis already read covers every number in the script (see offline_ready)."""
    try:
        from studio import config
        return config.general().get("offline_check", True) is not False
    except Exception:
        return True


def offline_ready(draft, facts, seen):
    """(True, "") when the fact-check can be done from the page text Jarvis already read, with no web search:
    every source a line uses was read here, no line still "needs" a value, and every number the script says
    (other than small counting words) is in the page text of the sources its line uses, or is worked out by
    one of the script's own calculations. Otherwise (False, why). Free: no Claude call."""
    calc_known = set()
    for c in draft.get("calcs") or []:
        if isinstance(c, dict):
            calc_known |= _numbers(c.get("expr", "")) | _numbers(c.get("result", ""))
            try:
                v = float(c.get("result"))
                calc_known |= {f"{v:g}", str(round(v)), f"{v:.1f}", f"{v:.2f}"}
            except (TypeError, ValueError):
                pass
    for i, ln in enumerate(draft.get("lines") or [], 1):
        tags = [str(t).strip() for t in ln.get("facts") or []]
        if "needs" in tags:
            return False, f"line {i} still needs a source"
        idx = []
        for t in tags:
            t = t.upper().lstrip("F")
            if t.isdigit():
                idx.append(int(t) - 1)
        for k in idx:
            if not (0 <= k < len(facts)) or not (seen[k] if k < len(seen) else ""):
                return False, f"line {i} uses a page Jarvis couldn't read"
        page = set().union(*[_numbers(seen[k]) for k in idx]) if idx else set()
        nums = {n for n in _numbers(ln.get("text", "")) if not (n.isdigit() and int(n) <= SMALL)}
        loose = nums - page - calc_known
        if loose:
            return False, f"line {i}: {sorted(loose)[0]} isn't in its source's page text"
    return True, ""


def review(draft, topic, video_id=None, recheck=None):
    """Independent check. Returns {"ok", "problems", "claims", "hooks", "hook", "calcs", ...}. recheck: after
    "fix lines" changed a few lines of a script that was checked in full, only those lines are checked again (see
    _recheck); everything else keeps its verdicts and ratings from that check."""
    from studio import claude
    from studio import topics
    facts = _facts(topic)
    seen = topics.excerpts(facts)                 # the pages' own words, so the checker needn't fetch them all
    fact_list = "\n".join(f"F{i + 1}. {s['claim']} <{s['url']}>\n    page text: "
                          + (f'"{seen[i]}"' if seen[i] else "(couldn't read it here: open the page yourself)")
                          for i, s in enumerate(facts))
    lines = "\n".join(f"L{i + 1}. {ln['text']}  [uses: {', '.join(map(str, ln.get('facts') or [])) or 'none'}]"
                      for i, ln in enumerate(draft["lines"]))
    hooks = "\n".join(f"H{i}. {h}" for i, h in enumerate(draft["hooks"]))
    if recheck:
        ans = _recheck(draft, topic, fact_list, lines, recheck, unread={f"F{i + 1}" for i in range(len(facts))
                                                                        if not seen[i]}, video_id=video_id)
        if ans is not None:
            return _judged(draft, ans, video_id, rechecked=sorted(recheck["changed"]), facts=facts)
    story_ask = story_shape = model_txt = ""
    if _narrative_on():
        from studio import narrative
        story_ask, story_shape = narrative.REVIEW_ASK, narrative.REVIEW_SHAPE
        m = draft.get("model") if isinstance(draft.get("model"), dict) else None
        model_txt = ("\nThe writer's model (the physics and maths the story rests on):\n" + json.dumps(m)[:2500] + "\n"
                     if m else "\nThe writer gave no model: judge the physics from the narration.\n")
    loop_ask = ('"loop" 0-10 (read the LAST line and then the FIRST line: does it flow back into the start as one '
                'continuous\nthought, so a viewer would keep watching when it repeats?)')
    critic_ask = critic_shape = strength_key = ""
    if rules.on():                                # Connor's critic gate rides in this same call (no extra call)
        loop_ask = ('"loop" 0-10 (the LAST line is a call to action: how clear and specific is it, so a viewer '
                    'knows exactly what to do?)')
        titles = "\n".join(f"T{i}. {t}" for i, t in enumerate((draft.get("titles") or [])[:3]))
        critic_ask = "\n" + rules.CRITIC_ASK + ("\nTitle options:\n" + titles if titles else "") + \
            '\nAlso rate each hook "strength" 0-10 (would it stop a scrolling thumb in its first 4 words?).'
        critic_shape = rules.CRITIC_SHAPE
        strength_key = ', "strength": 0'
    from studio import packaging
    best = packaging.best_openings()
    proven_txt = proven_key = ""
    if best:
        proven_txt = ("\nThese openings kept the most real viewers past the first seconds on this channel:\n"
                      + "\n".join(f"- \"{b['hook']}\" ({100 * b['hold']:.0f}% still watching at 10%)" for b in best)
                      + "\nAlso rate each hook \"proven\" 0-10: would it hold a viewer as well as those openings? "
                        "(the same pull, not the same words or topic)")
        proven_key = ', "proven": 0'
    web, why_web = True, "offline check off"
    if offline_check_on():
        ready, why_web = offline_ready(draft, facts, seen)
        web = not ready
    _log_check_mode(video_id, web, why_web)
    how = ("Use it, and open the page or search the web whenever that text doesn't\nclearly settle a claim, or a "
           "source has none." if web else
           "Judge ONLY from that text (you can't open pages here). If it doesn't clearly\nsettle a claim, the verdict "
           "is \"unsupported\" with a note saying what the page text is missing.")
    ans = claude.ask_json(f"""You are a strict fact-checker and editor for a science Shorts channel. Each source below comes with
text Jarvis just read from that page. {how} Do not trust the writer.

Sources:
{fact_list}

Script lines:
{lines}
{model_txt}
Hooks:
{hooks}

For EVERY script line that states a fact or number, give a verdict: "supported" (a source says it, or it follows by
arithmetic from sourced numbers), "unsupported" (no source backs it) or "wrong" (a source contradicts it; give the
correct statement and the URL). A line that only states standard textbook science (a named law or formula, or a
well-known physical constant, stated correctly in its usual form) gets "standard" without needing a source, and so
does a correct comparison with one of these well-known references: {WELL_KNOWN_TXT}; any
number specific to this topic never counts as standard. A value the line plainly presents as the narrator's own
chosen example ("say the car is 4.5 m long", "picture a 10 m circle") is "standard" when it is realistic and only
used to work the example; stated as a fact, as "typical", or equal to a result it is "unsupported". Leave opinion and transition lines out (no entry).
Check the EXPLANATION too, not just the numbers: a line whose numbers are sourced but whose reasoning or
relationship is wrong (for example calling the gap between two hot spots the distance from a hot spot to a cold
spot, mixing up a wavelength and half of it, or a cause that isn't the real cause) is "wrong", with the correct
statement. Any calculation in the narration must follow from the line before it. When a claim is uncertain or
debated, the line must say so plainly; a guess stated as a fact is "unsupported".
{FAIR_READING}{EVENT_CHECK}{CERTAINTY_ASK}{rejected_ask(video_id)}
Rate each hook 0-10 on curiosity, clarity, specificity, honesty (10 = fully delivered by the script, no bait),
speed (gets to the point at once) and visual (the opening picture can show what it says).{proven_txt}
Also: {loop_ask}, "rehook" 0-10 (does the middle keep a drifting viewer
watching until the payoff?), "question" (the one
question the hook raises, in your words), "answered" 0-10 (does the payoff answer exactly that question plainly,
with nothing left hanging?), "bare_numbers" (the payoff's big number, if it is said with no plain comparison a
viewer can picture, e.g. ["127 C"]; [] otherwise: the other numbers don't need one), "originality" 0-10 (own explanation and wording vs a generic or copied explainer), "originality_fix" (if originality is under 7: one
sentence naming what reads generic and a concrete idea to make it the channel's own), "inauthentic_risk"
"low/medium/high" (does it read like mass-produced template content?), and "problems": anything else a careful
editor would fix (confusing step, misleading simplification, unit mistake).
{story_ask}{critic_ask}

For each "supported" or "wrong" claim also give "quote": the source's own words that settle it (at most 25 words,
copied exactly), "confidence": 0.0-1.0 (how sure you are of the verdict), and "source_date": the page's
published or updated date if it shows one (YYYY-MM-DD), else "". Give "note" only for "unsupported", "wrong" and
"standard" (what is missing or wrong and the correct statement, or which law or constant): leave it out for
"supported", where the quote already says it.

JSON only: {{"claims": [{{"line": 1, "verdict": "supported|standard|unsupported|wrong", "fact": "F1",
"quote": "...", "confidence": 0.9, "source_date": "", "status": "established"}}, {{"line": 2, "verdict": "unsupported", "note": "...", "status": "estimate"}}],
"hooks": {{"0": {{"curiosity": 0, "clarity": 0, "specificity": 0, "honesty": 0, "speed": 0, "visual": 0{proven_key}{strength_key}}}}},
"loop": 0, "rehook": 0, "question": "...", "answered": 0, "bare_numbers": [], "originality": 0, "originality_fix": "...", "inauthentic_risk": "low", "problems": ["..."]{story_shape}{critic_shape}}}""", timeout=900, web=web,
        purpose=f"fact-check: {topic['title']}" if web else f"fact-check (no web): {topic['title']}")
    if not isinstance(ans, dict):
        raise ScriptRejected("the fact-check didn't return a result")
    return _judged(draft, ans, video_id, facts=facts)


def _log_check_mode(video_id, web, why):
    """Remembers how many fact-checks needed web search, and why (shown by `python -m studio usage --report`)."""
    try:
        from studio import db
        d = db.get("offline_check_counts", {}) or {}
        k = "web" if web else "offline"
        d[k] = d.get(k, 0) + 1
        if web:
            d["last_why"] = str(why)[:160]
        db.put("offline_check_counts", d)
    except Exception:
        pass


def plain_question(text):
    """A line that only asks (a transition or the loop question: "So what does infrared actually do?") makes no
    claim, so "unsupported" can't apply to it (test 23 was stopped twice on one). A question that states a
    number or a fact on the way ("Why is the Sun 5,500 C?") is still checked."""
    t = " ".join(str(text or "").split())
    if not t.endswith("?") or len(t.split()) > 16:
        return False
    if t.count("?") > 1 or re.search(r"[.!:;]\s", t):
        return False                                 # a statement before the question
    return not [n for n in _numbers(t) if not (n.isdigit() and int(n) <= SMALL)]


HEDGES = ((r"\b(?:nearly|almost|virtually|practically) (?:all|every)\b", 85, 100),
          (r"\b(?:nearly|almost) none\b|\bhardly any\b", 0, 15),
          (r"\bmost\b(?! of the time)", 50.01, 100),
          (r"\b(?:about|roughly|around|nearly|almost) half\b", 40, 60))
ANALOGY = re.compile(r"\b(?:like an?|as if|as though|think of (?:it|them) as|works like|acts like|a bit like)\b", re.I)
ONLY_THE_IMAGE = re.compile(r"\b(?:comparison|analogy|metaphor|image|wording|phrase|phrasing)\b.{0,60}\b(?:not|never|isn't|doesn't|no)\b"
                            r"|\b(?:not|never|isn't|doesn't)\b.{0,40}\b(?:on the page|in the source|use[sd]? (?:that|this|the) "
                            r"(?:comparison|analogy|image|term|phrase))", re.I)
CONTRADICTS = re.compile(r"\b(?:actually|contradict|incorrect|false|misleading|in fact)\b", re.I)


URLS = re.compile(r"https?://\S+|\bwww\.\S+|\(F\d+\)|\bF\d+\b")


def no_urls(text):
    """A checker's note without its links and source tags: the digits in "PMC4345489" or "F3" are not numbers the
    note gives (Short 100's real note cited a URL, so the hedge rule never saw only the shares)."""
    return URLS.sub(" ", str(text or ""))


def _shares(text):
    """Percentages a note or quote gives: "96%", "96 percent", "48 of 50" (as 96)."""
    t = str(text or "").replace(",", "")
    out = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent\b|per cent\b)", t, re.I)]
    for a, b in re.findall(r"\b(\d+(?:\.\d+)?) (?:of|out of) (?:the )?(\d+(?:\.\d+)?)\b", t):
        if float(b) > 0 and float(a) <= float(b):
            out.append(100 * float(a) / float(b))
    return out


def fair_reading(claims, texts):
    """The code's safety net for two over-strict verdicts (Short 100, 2026-12-17); the checker is also told
    (FAIR_READING). A hedged line ("nearly all pop") called wrong when the checker's own numbers are shares inside
    the hedge (96%, 48 of 50) and it names no other number the line doesn't say: supported. A marked comparison
    ("like a tiny pressure cooker") called unsupported only because the page doesn't use the image, when the checker
    still cited a source for the line: supported. Anything else, a real wrong number included, is left alone."""
    for c in claims:
        n = c.get("line")
        if not isinstance(n, int) or not 1 <= n <= len(texts):
            continue
        t, why = texts[n - 1], no_urls(" ".join(str(c.get(k) or "") for k in ("note", "quote")))
        if c.get("verdict") == "wrong":
            shares = _shares(why)
            hedge = next(((lo, hi) for pat, lo, hi in HEDGES if re.search(pat, t, re.I)), None)
            rest = re.sub(r"\d+(?:\.\d+)?\s*(?:%|percent\b|per cent\b)|\b\d+(?:\.\d+)? (?:of|out of) (?:the )?\d+(?:\.\d+)?\b",
                          " ", why.replace(",", ""), flags=re.I)
            if hedge and shares and all(hedge[0] <= x <= hedge[1] for x in shares) and \
                    _numbers(rest) <= _numbers(t):
                c.update(verdict="supported", overruled="wrong", note=f"hedged wording fits the source ({why[:160]})")
        elif c.get("verdict") == "unsupported" and ANALOGY.search(t) and ONLY_THE_IMAGE.search(why) and \
                not CONTRADICTS.search(why) and c.get("fact"):
            c.update(verdict="supported", overruled="unsupported",
                     note=f"a marked comparison; the fact under it is sourced ({why[:160]})")
    return claims


def loose_claims(claims, texts):
    """Indexes of the flagged claims that are only notes under strictness "loose" (Connor, 2026-12-17: "loosen the
    checker guardrails significantly"). Kept hard: a contradiction with no number to compare (a wrong event or cause),
    a number more than 10% off the source's, anything the code's own comparison check measured wrong, and an
    unsupported line that states a number of its own no other checked line backs (a made-up figure). Notes: an
    unsupported line with no number of its own (an analogy, a hedge, playful framing, common knowledge) and a
    contradicted number within 10% of the source's."""
    from studio import strictness
    backed = set()
    for c in claims:
        n = c.get("line")
        if c.get("verdict") in ("supported", "standard") and isinstance(n, int) and 1 <= n <= len(texts):
            backed |= _numbers(texts[n - 1])
    out = set()
    for i, c in enumerate(claims):
        n, v = c.get("line"), c.get("verdict")
        if v not in ("unsupported", "wrong") or c.get("by") == "comparison check" or \
                str(c.get("note") or "").startswith("comparison check:"):
            continue
        if not isinstance(n, int) or not 1 <= n <= len(texts):
            continue
        own = {x for x in _numbers(texts[n - 1]) if not (x.isdigit() and int(x) <= SMALL)}
        if v == "unsupported":
            if not own - backed:
                out.add(i)
            continue
        said = [float(x) for x in own]
        note = no_urls(c.get("note"))
        given = [float(x) for x in _numbers(note)]
        if said and given and not own & _numbers(note) and all(any(g and abs(x - g) <= strictness.NUMBER_TOLERANCE * abs(g) for g in given)
                                  for x in said):
            out.add(i)
    return out


SAY_INSTEAD = re.compile(r"\b(?:say|use|write)\s*:?\s*(?:\"([^\"]{4,90})\"|\u201c([^\u201d]{4,90})\u201d|"
                         r"['\u2018]((?:[^'\u2019]|['\u2019](?=\w)){4,90})['\u2019])", re.I)


def said_instead(text, note):
    """The line with the checker's own correction put in, or None when it doesn't fit plainly. "That's colder than any
    freezer." + "Say 'colder than any home freezer'." -> "That's colder than any home freezer." The correction must
    start and end on words of the line, add at most 3 words and bring no new number."""
    m = SAY_INSTEAD.search(str(note or ""))
    if not m:
        return None
    fix = " ".join(next(g for g in m.groups() if g).split()).strip(" .!?")
    norm = lambda w: re.sub(r"[^\w%°.-]+", "", w.lower()).strip(".-")
    old, new = str(text or "").split(), fix.split()
    low, want = [norm(w) for w in old], [norm(w) for w in new]
    if len(new) < 2 or want[0] not in low or _numbers(fix) - _numbers(text):
        return None
    a = low.index(want[0])
    ends = [i for i in range(a + 1, len(low)) if low[i] == want[-1]]
    if not ends or not -3 <= len(new) - (ends[-1] - a + 1) <= 3 or _numbers(" ".join(old[a:ends[-1] + 1])) - _numbers(fix):
        return None
    tail = re.search(r"[.,!?;:]*$", old[ends[-1]])[0]
    if a == 0:
        new[0] = new[0][0].upper() + new[0][1:]
    out = " ".join(old[:a] + new + old[ends[-1] + 1:])
    if tail:
        head = " ".join(old[:a] + new)
        out = head + tail + out[len(head):]
    return out if out != " ".join(old) else None


def correct_loose(draft, claims, soft):
    """Strictness "loose" lets a flagged line through as a note; when the checker also wrote the right words, they go
    in (Short 105 said "colder than any freezer", with "Say 'colder than any home freezer'" in its own notes).
    Never the hook or the last line. Changes the draft in place; returns [{"line", "before", "after"}]."""
    lines, done = draft.get("lines") or [], []
    for i in sorted(soft):
        n = claims[i].get("line")
        if not isinstance(n, int) or not 1 < n < len(lines) or any(d["line"] == n for d in done):
            continue
        before = str(lines[n - 1].get("text") or "")
        after = said_instead(before, claims[i].get("note"))
        if after:
            lines[n - 1]["text"] = after
            done.append({"line": n, "before": before, "after": after})
    return done


def _judged(draft, ans, video_id, rechecked=None, facts=None):
    """The code's half of the review: the checker's answer plus the hard rules the code checks itself. With
    judge_early on, the critic, core-rules and "answered" findings are notes (they were judged and fixed before this
    check); only facts, originality, a failed story check and the code's own rules stop the script."""
    early = judge_early_on()
    problems = []
    claims = [c for c in ans.get("claims") or [] if isinstance(c, dict)]
    texts = [str(ln.get("text") or "") for ln in draft.get("lines") or []]
    asks = {i for i, t in enumerate(texts, 1) if plain_question(t)}
    beats = [str(ln.get("beat") or "") for ln in draft.get("lines") or []]
    for i, t in enumerate(texts, 1):                 # the loop line hands back to the hook: no new claim of its own
        if (i == len(texts) or beats[i - 1] == "loop") and i > 1 and \
                not [n for n in _numbers(t) if not (n.isdigit() and int(n) <= SMALL)]:
            asks.add(i)
        elif i == len(texts) and i > 1 and rules.on() and rules.cta_type(t) and \
                all(n in " ".join(texts[:-1]).replace(",", "") for n in rules.numbers(t)):
            asks.add(i)                              # a CTA that only repeats the Short's own number claims nothing new
    claims = [c for c in claims if not (c.get("verdict") == "unsupported" and c.get("line") in asks)]
    fair_reading(claims, texts)
    if comparison_check_on():                    # ChatGPT directive 2, fix 2: analogies worked out again by code
        from studio import compare
        for p in compare.check([str(ln.get("text") or "") for ln in draft.get("lines") or []]):
            note = f"comparison check: {p['text']}"
            hit = [c for c in claims if c.get("line") == p["line"]]
            for c in hit:                          # the code's measurements win over a source page's paraphrase
                c.update(verdict="wrong", note=note, overruled=c.get("verdict"))
            if not hit:
                claims.append({"line": p["line"], "verdict": "wrong", "note": note, "by": "comparison check"})
    from studio import strictness
    soft_claims = loose_claims(claims, texts) if strictness.loose() else set()
    for i, c in enumerate(claims):
        if c.get("verdict") in ("unsupported", "wrong"):
            p = f"line {c.get('line')} is {c['verdict']}: {c.get('note', '')}".strip()
            problems.append(f"editor: (loose) {p}" if i in soft_claims else p)
    if soft_claims:
        strictness.remember("script", [f"line {claims[i].get('line')} is {claims[i]['verdict']}: "
                                       f"{claims[i].get('note', '')}" for i in sorted(soft_claims)], None, video_id)
        fixed = correct_loose(draft, claims, soft_claims)
        if fixed:
            texts = [str(ln.get("text") or "") for ln in draft.get("lines") or []]
            problems += [f"editor: line {f['line']} corrected: now says \"{f['after'][:120]}\"" for f in fixed]
    from studio import certainty                 # master upgrade fix 1: an estimate or theory gets its "about" / "think"
    narrowed = certainty.narrow(draft, claims, _wr()[1])   # Short 114, pick 4: "the biggest raindrops ..."
    if narrowed:
        texts = [str(ln.get("text") or "") for ln in draft.get("lines") or []]
        problems += [f"editor: line {h['line']} is only true for some cases: now says \"{h['after'][:120]}\""
                     for h in narrowed]
    from studio import calcledger                # upgrade 4: "a kilometer wide" -> "a kilometer on each side" (the cube assumed)
    shaped = calcledger.repair(draft)
    if shaped:
        problems += [f"editor: line {h['line']} now says the shape the maths assumes: \"{h['after'][:120]}\""
                     for h in shaped]
    hedged = certainty.apply(draft, claims)
    if hedged:
        texts = [str(ln.get("text") or "") for ln in draft.get("lines") or []]
        problems += [f"editor: line {h['line']} is a{'n' if h['status'] == 'estimate' else ''} {h['status']}: "
                     f"now says \"{h['after'][:120]}\"" for h in hedged]
    factual = sum(1 for c in claims if c.get("verdict") in ("supported", "unsupported", "wrong"))  # "standard" alone verifies nothing
    if factual == 0:
        problems.append("the fact-check found no checkable claims, so nothing was verified")
    calcs = check_calcs(draft.get("calcs"))
    problems += [c["problem"] for c in calcs if not c["ok"]]
    if not calcs:
        problems.append("no worked calculation, but this channel always shows the math")
    ratings = {}
    for k, v in (ans.get("hooks") or {}).items():
        if str(k).lstrip("H").isdigit() and isinstance(v, dict):
            ratings[int(str(k).lstrip("H"))] = v
    hi, hs = best_hook(draft["hooks"], ratings)
    if hi is None:
        problems.append("no hook passes the rules: " + "; ".join(f"\"{h}\": {', '.join(hook_checks(h))}"
                                                              for h in draft["hooks"][:3]))
    if hi is not None and not _wr()[0] <= len(text_of(draft, draft["hooks"][hi]).split()) <= _wr()[1]:
        fits = [(hook_score(ratings.get(i) or {}), i) for i, h in enumerate(draft["hooks"])
                if not hook_checks(h) and _wr()[0] <= len(text_of(draft, h).split()) <= _wr()[1]]
        if fits:                                  # a slightly lower-rated hook that keeps it in length
            hs, hi = max(fits)
    if hi is not None and rules.answer_in_hook(draft.get("lines"), draft["hooks"][hi]):
        # Short 113 (Connor's pick 1, 2026-12-20): the chosen hook said the answer. Another checked hook that
        # doesn't, and keeps the length, takes over for free; with none, the rule sends it to the one rewrite.
        clean = [(hook_score(ratings.get(i) or {}), i) for i, h in enumerate(draft["hooks"])
                 if not hook_checks(h) and not rules.answer_in_hook(draft.get("lines"), h)
                 and _wr()[0] <= len(text_of(draft, h).split()) <= _wr()[1]]
        if clean:
            hs, hi = max(clean)
    swapped = None
    if rules.on() and hi is not None:              # critic gate, free part: a stronger checked hook takes over
        s_hi = rules._score((ratings.get(hi) or {}).get("strength"))
        si = rules.strong_hook(draft["hooks"], ratings, hook_checks)
        if s_hi is not None and s_hi < rules.critic_min() and si is not None and si != hi and \
                _wr()[0] <= len(text_of(draft, draft["hooks"][si]).split()) <= _wr()[1]:
            swapped = (hi, si)
            hi, hs = si, hook_score(ratings.get(si) or {})
    hook = draft["hooks"][hi] if hi is not None else (draft["lines"][0]["text"] if draft["lines"] else "")
    proven = (ratings.get(hi) or {}).get("proven") if hi is not None else None
    if isinstance(proven, (int, float)) and proven < PROVEN_WEAK:
        problems.append(f"editor: the hook is weaker than the openings that held viewers best here (proven "
                        f"{proven}/10); open with the same kind of pull")
    body = text_of(draft, hook)
    words = len(body.split())
    if not _wr()[0] <= words <= _wr()[1]:
        off = _wr()[0] - words if words < _wr()[0] else words - _wr()[1]
        # Rules diet (Connor's pick 2, 2026-12-07): a few words either side is a note, not a binned Short; the
        # finished video's length in seconds is still checked before it can go out
        problems.append(("editor: " if off <= WORD_SLACK else "")
                        + f"{words} words; it must be {_wr()[0]}-{_wr()[1]} ({_secs()}): "
                        + ("cut about " + str(words - _wr()[1] + 8) if words > _wr()[1] else
                           "add about " + str(_wr()[0] - words + 8)) + " words")
    loop = ans.get("loop")
    crit, crit_probs, rule_probs = None, [], []
    if rules.on():                                 # Connor's core rules: the script checks and the critic gate
        last = texts[-1] if texts else ""
        crit_lines = [dict(ln) for ln in draft.get("lines") or [] if isinstance(ln, dict)]
        if crit_lines:
            crit_lines[0] = dict(crit_lines[0], text=hook)
        crit, crit_probs = rules.critic(ans, last, crit_lines)
        if hi is not None and (ratings.get(hi) or {}).get("strength") is not None:
            crit["hook"] = rules._score(ratings[hi]["strength"])      # the chosen hook's own strength
            crit_probs = rules.critic({"critic": dict(crit)}, last, crit_lines)[1]
        if swapped:
            crit["hook_swapped"] = {"from": swapped[0], "to": swapped[1]}
        # judge_early: the critic already had its say (and its one rewrite) before this check, so only a score under
        # the floor (5 or less, or a last line that isn't a CTA) still stops it; 6-7 is a note
        rewrites = _critic_rewrites(video_id)
        crit_probs = rules.critic_soften(crit, crit_probs, max(1, rewrites) if early else rewrites)
        rule_probs = rules.script_problems(draft.get("lines"), hook, words=False)
        hard_rules = rules.mode() == "block"
        problems += [p if hard_rules and not early or p.startswith("editor: ") else f"editor: {p}" for p in rule_probs]
        problems += [p if hard_rules or p.startswith("editor: ") else f"editor: {p}" for p in crit_probs]
        if isinstance(crit.get("cta"), (int, float)):
            loop = crit["cta"]                     # the ending is the CTA now: its clarity stands in for "loop"
    elif isinstance(loop, (int, float)) and loop < 5:
        problems.append(f"editor: the ending doesn't lead back into the hook (loop {loop}/10); make the last line set up the first")
    rehook = ans.get("rehook")                     # kept for the record; the re-hook is optional (rule clean-up 2026-12-12)
    answered = ans.get("answered")
    q = " ".join(str(ans.get("question") or "").split())[:200]
    if isinstance(answered, (int, float)) and answered < ANSWERED_MIN:
        problems.append(("editor: " if early else "") + f"one question: the payoff doesn't answer the hook's question ({q or 'unclear question'}; "
                        f"answered {answered}/10); make the payoff answer it plainly and cut what belongs elsewhere")
    elif isinstance(answered, (int, float)) and answered < 6:
        problems.append(f"editor: the answer to \"{q}\" could be plainer (answered {answered}/10)")
    bare = [str(b)[:40] for b in ans.get("bare_numbers") or [] if str(b).strip()][:1]   # the payoff's only
    if bare:
        problems.append("editor: give this number a plain comparison a viewer can picture (from the facts' own "
                        "numbers or a unit they can picture, never an unsourced object or animal): " + ", ".join(bare))
    orig = ans.get("originality")
    if isinstance(orig, (int, float)) and orig < original_min():
        tip = str(ans.get("originality_fix") or "").strip()
        problems.append(f"originality {orig}/10: needs its own explanation" + (f" ({tip[:300]})" if tip else ""))
    if str(ans.get("inauthentic_risk", "")).lower() == "high":
        problems.append("reads like mass-produced template content")
    sim, sim_vid = similar_script(body, video_id)
    if sim >= SIMILAR_SCRIPT:
        problems.append(f"too close to the script of video {sim_vid} ({sim:.0%} word overlap)")
    problems += [f"editor: {p}" for p in ans.get("problems") or [] if isinstance(p, str) and p.strip()][:5]
    nar = None
    if _narrative_on():                           # the Narrative Integrity Engine (studio/narrative.py)
        from studio import narrative
        try:
            nar = narrative.evaluate(dict(draft, hook=hook), ans.get("story"), facts)
        except Exception as e:
            print(f"(story check skipped: {str(e)[:120]})")
        if nar:
            nar["story"] = ans.get("story") if isinstance(ans.get("story"), dict) else None
            if narrative.mode() == "block":         # judge_early too: the QA gate rejects the finished video for these
                problems += nar["hard"]
            else:
                problems += [f"editor: {h[len('narrative: '):]}" for h in nar["hard"]]
            problems += [f"editor: story: {a}" for a in nar["advice"][:3]]
            if nar.get("loosened"):
                strictness.remember("script", [f"story: {t}" for t in nar["loosened"][:5]], None, video_id)
    hard = [p for p in problems if not p.startswith("editor: ")]
    return {"ok": not hard, "problems": problems, "hard_problems": hard, "claims": claims, "hook_ratings": ratings,
            "hook_index": hi, "hook_score": hs, "hook": hook, "body": body, "words": words, "calcs": calcs, "loop": loop, "rehook": rehook,
            "originality": orig, "inauthentic_risk": ans.get("inauthentic_risk"), "similar": [sim, sim_vid],
            "question": q or None, "answered": answered,
            **({"narrative": nar} if nar else {}),
            **({"critic": crit, "rules": rule_probs} if crit is not None else {}),
            **({"title_scores": {str(k): v for k, v in ans["titles"].items()}} if isinstance(ans.get("titles"), dict)
               else {}),
            **({"rechecked": rechecked} if rechecked else {}),
            **({"hedged": hedged} if hedged else {}),
            **({"narrowed": narrowed} if narrowed else {})}


# Lines whose change can move the hook, loop, re-hook or originality ratings: a fix there gets a full check.
RECHECK_FULL_BEATS = ("hook", "rehook", "payoff", "loop")


def recheck_plan(old_draft, new_draft, mapping, prior_checks):
    """{"changed": {new line numbers}, "kept": {new line: old line}, "prior": checks} when a partial re-check is
    safe, else None. Safe only when: the hooks are the same, every changed line is an ordinary setup or math line,
    the earlier check's only hard problems were flagged lines, and its ratings are all there."""
    if not mapping or new_draft.get("hooks") != old_draft.get("hooks"):
        return None
    hard = prior_checks.get("hard_problems") or []
    if not hard or not all(LINE_PROBLEM.match(h) for h in hard):
        return None
    if not prior_checks.get("hook_ratings") or prior_checks.get("loop") is None or prior_checks.get("originality") is None:
        return None
    flagged = {int(LINE_PROBLEM.match(h).group(1)) for h in hard}
    changed, kept = set(), {}
    for new_i, ln in enumerate(new_draft["lines"], 1):
        old_i = mapping.get(new_i)
        if old_i is None:
            return None
        if ln.get("text") == old_draft["lines"][old_i - 1].get("text") and old_i not in flagged:
            kept[new_i] = old_i                    # (a flagged line left as it was is checked again)
        else:
            changed.add(new_i)
    gone = set(range(1, len(old_draft["lines"]) + 1)) - set(mapping.values())
    for i in changed:
        if str(new_draft["lines"][i - 1].get("beat") or "") in RECHECK_FULL_BEATS:
            return None
    for i in gone:
        if str(old_draft["lines"][i - 1].get("beat") or "") in RECHECK_FULL_BEATS:
            return None
    if not changed and not gone:
        return None
    return {"changed": changed, "kept": kept, "prior": prior_checks}


def story_recheck_plan(old_draft, new_draft, prior_checks):
    """After a story repair (set-up lines added or a few lines reworded, the rest kept word for word): the same
    plan shape as recheck_plan, with lines matched by their exact words. Safe only when the hooks, the hook line,
    the re-hook and the loop line are unchanged and the earlier check's ratings are all there; the story itself
    (and whether the payoff answers the question) is always judged again."""
    if new_draft.get("hooks") != old_draft.get("hooks") or not new_draft.get("lines") or not old_draft.get("lines"):
        return None
    if not prior_checks.get("hook_ratings") or prior_checks.get("loop") is None or prior_checks.get("originality") is None:
        return None
    if new_draft["lines"][0].get("text") != old_draft["lines"][0].get("text"):
        return None
    flagged = {int(m.group(1)) for h in prior_checks.get("hard_problems") or [] for m in [LINE_PROBLEM.match(h)] if m}
    free = {}
    for i, ln in enumerate(old_draft["lines"], 1):
        free.setdefault(str(ln.get("text")), []).append(i)
    changed, kept = set(), {}
    for new_i, ln in enumerate(new_draft["lines"], 1):
        olds = free.get(str(ln.get("text"))) or []
        if olds and olds[0] not in flagged:
            kept[new_i] = olds.pop(0)
        else:
            if olds:
                olds.pop(0)
            changed.add(new_i)
    gone = set(range(1, len(old_draft["lines"]) + 1)) - set(kept.values()) - {
        i for i in range(1, len(old_draft["lines"]) + 1) if i in flagged}
    for i in changed:
        if str(new_draft["lines"][i - 1].get("beat") or "") in ("hook", "rehook", "loop"):
            return None
    for i in gone:
        if str(old_draft["lines"][i - 1].get("beat") or "") in ("hook", "rehook", "loop", "payoff"):
            return None
    if not changed and not gone:
        return None
    return {"changed": changed, "kept": kept, "prior": prior_checks, "story": True}


def _recheck(draft, topic, fact_list, lines, plan, unread=(), video_id=None):
    """The checker's answer for a fixed script, asking only about the changed lines (the whole script is shown, so
    each is judged in context). Kept lines keep their verdicts; hook, loop, re-hook and originality ratings carry
    over, since none of those lines changed. None if the answer is unusable (then the full check runs)."""
    from studio import claude
    prior = plan["prior"]
    story = bool(plan.get("story")) and _narrative_on()
    story_ask = story_shape = ""
    if story:                                     # after a story repair the story itself is judged again
        from studio import narrative
        m = draft.get("model") if isinstance(draft.get("model"), dict) else None
        story_ask = (("\nThe writer's model (the physics and maths the story rests on):\n" + json.dumps(m)[:2500] + "\n"
                      if m else "") + narrative.REVIEW_ASK + '\nAlso "question" (the one question the hook raises, in your words) and '
                     '"answered" 0-10 (does the payoff answer exactly that question plainly?).')
        story_shape = narrative.REVIEW_SHAPE + ', "question": "...", "answered": 0'
    if not plan["changed"] and not story:
        ans = {"claims": []}
    else:
        ask = ", ".join(f"L{i}" for i in sorted(plan["changed"])) or "no line (only the story questions below)"
        cited = {str(f) for i in plan["changed"] for f in (draft["lines"][i - 1].get("facts") or [])}
        # a story repair whose new lines only lean on pages already read here needs no web search
        web = not story or bool(cited & set(unread))
        ans = claude.ask_json(f"""You are a strict fact-checker for a science Shorts channel. A few lines of this script were just
reworded to fix problems an earlier check found; the other lines were already checked. Check ONLY {ask}, in the
context of the whole script. Each source below comes with text Jarvis just read from that page. Use it, and open the
page or search the web whenever that text doesn't clearly settle a claim. Do not trust the writer.

Sources:
{fact_list}

Script lines:
{lines}

{FAIR_READING}{EVENT_CHECK}{CERTAINTY_ASK}{rejected_ask(video_id)}
For each of {ask} that states a fact or number, give a verdict: "supported" (a source says it, or it follows by
arithmetic from sourced numbers), "unsupported" (no source backs it) or "wrong" (a source contradicts it; give the
correct statement and the URL). A line that only states standard textbook science (a named law or formula, or a
well-known physical constant, stated correctly in its usual form) gets "standard", and so does a correct comparison
with one of these well-known references: {WELL_KNOWN_TXT}; any number specific to this topic
never counts as standard. A value the line plainly presents as the narrator's own chosen example ("say the car is
4.5 m long") is "standard" when realistic and only used to work the example; stated as a fact it is "unsupported". Leave opinion and transition lines out. For "supported" or "wrong" give "quote" (the
source's own words, at most 25 words, copied exactly), "confidence" 0.0-1.0 and "source_date" (YYYY-MM-DD or "").
Give "note" only for "unsupported", "wrong" and "standard". "problems": anything a careful editor would fix in
those lines (confusing step, misleading simplification, unit mistake).
{story_ask}

JSON only: {{"claims": [{{"line": 3, "verdict": "supported", "fact": "F1", "quote": "...", "confidence": 0.9,
"source_date": ""}}], "problems": ["..."]{story_shape}}}""", timeout=900, web=web,
                              purpose=f"fact-check (changed lines{', story' if story else ''}): {topic['title']}")
        if not isinstance(ans, dict) or not isinstance(ans.get("claims"), list):
            return None
    new = [dict(c) for c in ans["claims"] if isinstance(c, dict) and c.get("line") in plan["changed"]]
    old_by_line = {c.get("line"): c for c in prior.get("claims") or [] if isinstance(c, dict)}
    for new_i, old_i in plan["kept"].items():
        c = old_by_line.get(old_i)
        if c is not None and c.get("verdict") not in ("unsupported", "wrong"):
            new.append(dict(c, line=new_i))
    new.sort(key=lambda c: c.get("line") or 0)
    editor = [p[len("editor: "):] for p in prior.get("problems") or [] if p.startswith("editor: ")]
    return {"claims": new, "hooks": {str(k): v for k, v in (prior.get("hook_ratings") or {}).items()},
            "loop": prior.get("loop"), "rehook": prior.get("rehook"), "originality": prior.get("originality"),
            "question": ans.get("question") if story and ans.get("question") else prior.get("question"),
            "answered": ans.get("answered") if story and isinstance(ans.get("answered"), (int, float))
            else prior.get("answered"),
            "inauthentic_risk": prior.get("inauthentic_risk"),
            "story": ans.get("story") if story and isinstance(ans.get("story"), dict)
            else (prior.get("narrative") or {}).get("story"),
            "problems": (editor + [p for p in ans.get("problems") or [] if isinstance(p, str)])[:5]}


# ---------- the whole step (resumable: each Claude call is its own step) ----------

def _check_topic(topic):
    from studio import topics
    if len(topics._working(_facts(topic))) < 2:
        from studio import lessons
        lessons.record("ideas", ["the topic has fewer than 2 working sources"], topic)
        raise ScriptRejected("the topic has fewer than 2 working sources")


def draft_step(topic, video_id=None, feedback=None, previous=None, draft=None):
    """Writes (or revises) a draft and saves it as the next version. Returns the scripts row id."""
    _check_topic(topic)
    if not draft and not feedback and not previous:
        from studio import topics
        try:
            topics.prepare(topic)                # more sourced numbers + the newcomer facts (free, once per topic)
        except Exception:
            pass                                 # the topic's own sources are always enough to go on
    if not draft:
        draft = write(topic, feedback, previous)
        if not feedback and not previous:
            draft = _pre_fix(draft, topic)
    v = db.one("SELECT MAX(version) v FROM scripts WHERE video_id IS ?", video_id)["v"] or 0
    hook = draft["hooks"][0] if draft["hooks"] else draft["lines"][0]["text"]
    return db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
                     "VALUES(?,?,?,?,?,?,?,?,?)", video_id, v + 1, json.dumps(draft["hooks"]), hook, text_of(draft),
                     json.dumps({"lines": draft["lines"], "calcs": draft.get("calcs") or [], "titles": draft.get("titles") or [],
                                 "by": draft.get("by") or "claude",
                                 **({"model": draft["model"]} if isinstance(draft.get("model"), dict) else {}),
                                 **({"picked": draft["picked"]} if draft.get("picked") else {}),
                                 **({"recheck": draft["recheck"]} if draft.get("recheck") else {}),
                                 **({"number_check": draft["number_check"]} if draft.get("number_check") else {}),
                                 **({"rules_fixed": draft["rules_fixed"]} if draft.get("rules_fixed") else {}),
                                 **({"story_fix": draft["story_fix"]} if draft.get("story_fix") else {}),
                                 **({k: draft[k] for k in ("newcomer_read", "editor", "pre_fix") if draft.get(k)}),
                                 **({"originality_fix": draft["originality_fix"]} if draft.get("originality_fix") else {})}),
                     "{}", "draft", time.time())


def _code_cta(draft):
    """A weak ending (the early judge's cta score under its bar) is swapped by the code for a specific one built
    from the Short's own numbers (rules.build_cta), so a weak CTA alone no longer costs a rewrite call (gaps review
    2026-12-04). The judge's old score is kept as "cta_was"; the new line is checked by the same CTA rules."""
    ed = draft.get("editor") if isinstance(draft.get("editor"), dict) else None
    lines = draft.get("lines") or []
    if not ed or not rules.on() or not judge_early_on() or len(lines) < 3:
        return draft
    score = ed.get("cta")
    if not isinstance(score, (int, float)) or score >= early_bar():
        return draft
    new = rules.build_cta(lines)
    old = " ".join(str(lines[-1].get("text") or "").split())
    if not new or new == old or rules.cta_problems(new):
        return draft
    d = rules.swap_cta(draft, new)
    n = len(text_of(d, d["hooks"][0] if d.get("hooks") else None).split())
    if not _wr()[0] <= n <= _wr()[1]:             # the swap must not break the length the writer just met
        return draft
    d["editor"] = dict(ed, cta=early_bar(), cta_was=score)
    d["rules_fixed"] = list(draft.get("rules_fixed") or []) + [f"weak ending (judge {score:g}/10) \"{old[:80]}\": "
                                                                f"now \"{new}\""]
    print(f"[studio] weak ending swapped by the code: \"{new}\"")
    return d


def one_source(draft, topic):
    """The lightning re-make (video 93) rested on one page, so its fact-check found one supporting source: a
    problem text when the draft's lines cite facts from a single page while the idea has facts from two or more,
    else ""."""
    try:
        facts = _facts(topic)
        urls = {f"F{i + 1}": str(f.get("url") or "") for i, f in enumerate(facts)}
        have = {u for u in urls.values() if u}
        used = {urls.get(str(fid)) for ln in draft.get("lines") or [] if isinstance(ln, dict)
                for fid in ln.get("facts") or [] if urls.get(str(fid))}
        if len(have) >= 2 and len(used) == 1:
            return ("sources: every fact comes from one page; use at least one fact from another listed page "
                    "(the facts list gives each one's source)")
    except Exception:
        pass
    return ""


def _pre_fix(draft, topic):
    """Pipeline order review (2026-11-27): what the editor and the newcomer read found in the picked first draft
    is repaired ONCE here, before the paid web fact-check, instead of after it (a fail there used to cost the
    check, a repair and a second check). An originality miss gets the originality-only rewrite; story gaps get the
    targeted story repair. Never more than one Claude call; the draft goes on unchanged when nothing is found."""
    if not editor_on() and not judge_early_on():
        return draft
    draft = _code_cta(draft)
    early = early_problems(draft)
    one = one_source(draft, topic)
    if one and early:                             # rides on the rewrite that runs anyway: no extra Claude call
        early.append(one)
    elif one:
        print(f"[studio] note: {one}")
    riders = retention_notes(draft.get("editor"))
    if riders and early:                          # line jobs ride on the rewrite too: never a call of their own
        early += riders
    for r in ([] if early else riders):
        print(f"[studio] note: {r}")
    if riders:                                    # the writer learns which kinds of line keep coming out idle
        try:
            from studio import lessons
            lessons.record("draft", [f"line jobs: {r[:200]}" for r in riders[:2]], topic)
        except Exception:
            pass
    probs = editor_problems(draft.get("editor"), draft.get("lines")) + read_problems(draft.get("newcomer_read")) + early
    if early:                                     # the writer learns what the early judge keeps finding
        try:
            from studio import lessons
            lessons.record("draft", [f"early judge: {p[:200]}" for p in early[:3]], topic)
        except Exception:
            pass
    if not probs:
        print("[studio] repair before the fact-check: not needed")
        return draft
    print(f"[studio] repair before the fact-check: {len(probs)} problem(s): " + "; ".join(probs)[:240])
    keep = {k: draft[k] for k in ("picked", "editor", "newcomer_read", "number_check") if draft.get(k)}
    try:
        if any(p.startswith("originality ") for p in probs):
            fixed = write(topic, probs, draft, only_originality=True)
            kind = "originality"
        elif early:                               # hook, pacing, CTA or core rules: a real rewrite, same image
            fixed = write(topic, probs, draft, keep_original=True)
            kind = "early judge"
            if fixed and len(_screen(fixed)) > len(_screen(draft)):
                print("[studio] repair before the fact-check: the rewrite broke a hard rule; keeping the first draft")
                fixed = None
        else:
            fixed = _fix_story(draft, topic, probs)
            kind = "story"
    except ScriptRejected:
        fixed = None
    except Exception as e:
        if type(e).__name__ in ("QuotaWait", "Transient"):
            raise
        print(f"(repair before the fact-check skipped: {str(e)[:120]})")
        fixed = None
    if not fixed:
        print("[studio] repair before the fact-check: no usable repair; the draft goes on as it was")
        return dict(draft, pre_fix={"kind": "none", "problems": [p[:200] for p in probs[:5]]})
    print(f"[studio] repair before the fact-check: done ({kind})")
    if isinstance(draft.get("model"), dict) and not isinstance(fixed.get("model"), dict):
        fixed["model"] = draft["model"]
    keep.pop("newcomer_read", None)               # the read was of the old wording
    sf = fixed.pop("story_fix", None)             # kept apart: the after-check story repair stays available
    fixed.pop("originality_fix", None)
    return dict(fixed, **keep, pre_fix={"kind": kind, "problems": [p[:200] for p in probs[:5]],
                                        **({"story_fix": sf} if sf else {})})


def partial_recheck_on():
    try:
        from studio import config
        return config.general().get("partial_recheck", True) is not False
    except Exception:
        return True


def _saved_recheck(st, video_id):
    """The partial re-check plan saved with a fixed draft, with the earlier check it builds on, or None."""
    r = st.get("recheck")
    if not r or not partial_recheck_on():
        return None
    prev = db.one("SELECT checks FROM scripts WHERE id=? AND video_id IS ?", r.get("from"), video_id)
    if not prev:
        return None
    return {"changed": set(r.get("changed") or []), "kept": {int(k): v for k, v in (r.get("kept") or {}).items()},
            "prior": json.loads(prev["checks"] or "{}"), **({"story": True} if r.get("story") else {})}


def _draft_of(row):
    st = json.loads(row["structure"] or "{}")
    d = {"hooks": json.loads(row["hooks"] or "[]"), "lines": st.get("lines") or [], "calcs": st.get("calcs") or [],
         "titles": st.get("titles") or []}
    if isinstance(st.get("model"), dict):
        d["model"] = st["model"]
    return d


def lookup_on():
    try:
        from studio import config
        return config.general().get("lookup_before_cut", True) is not False
    except Exception:
        return True


def _look_up_flagged(topic, video_id, row, draft, st, rev, checks):
    """Before cutting one or two unsupported lines: one search for a page that states each line's number. Lines it
    sources get that page as their fact and are checked again (only those lines). Returns the new draft row's id,
    or None when there was nothing to look up or nothing was found (then the usual cut or rewrite follows)."""
    hard = rev.get("hard_problems") or []
    if not hard or not lookup_on() or st.get("lookup_from"):
        return None
    flagged = {}
    for h in hard:
        m = LINE_PROBLEM.match(h)
        if not m or m.group(2) != "unsupported":
            return None
        flagged[int(m.group(1))] = h
    if len(flagged) > PRUNE_MAX:
        return None
    asked = {}
    for n in flagged:
        if 1 <= n <= len(draft["lines"]):
            text = " ".join(str(draft["lines"][n - 1].get("text", "")).split())
            nums = [x for x in _numbers(text) if not (x.isdigit() and int(x) <= SMALL)]
            if nums:
                asked[n] = {"what": text[:200], "value": nums[0]}
    found = look_up(asked, topic, PRUNE_MAX) if asked else {}
    if not found:
        return None
    lines = [dict(ln, facts=[f for f in ln.get("facts") or [] if str(f) not in ("needs", "none")] + [found[i]])
             if i in found else ln for i, ln in enumerate(draft["lines"], 1)]
    new = dict(draft, lines=lines)
    st2 = {"lines": lines, "calcs": st.get("calcs") or [], "titles": st.get("titles") or [], "by": st.get("by") or "claude",
           "lookup_from": row["id"], "looked_up": {str(i): f for i, f in found.items()},
           **({"model": st["model"]} if isinstance(st.get("model"), dict) else {})}
    plan = recheck_plan(draft, new, {i: i for i in range(1, len(lines) + 1)}, checks) if partial_recheck_on() else None
    if plan:
        st2["recheck"] = {"from": row["id"], "changed": sorted(plan["changed"]),
                          "kept": {str(k): v for k, v in plan["kept"].items()}}
    return db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
                     "VALUES(?,?,?,?,?,?,?,?,?)", video_id, row["version"] + 1, row["hooks"], row["hook"], row["body"],
                     json.dumps(st2), "{}", "draft", time.time())


def _critic_rewrites(video_id):
    """How many of this Short's failed versions were failed by the critic gate (so already rewritten for it)."""
    if video_id is None:
        return 0
    n = 0
    for r in db.q("SELECT checks FROM scripts WHERE video_id IS ? AND status='failed'", video_id):
        try:
            hard = json.loads(r["checks"] or "{}").get("hard_problems") or []
        except (TypeError, ValueError):
            continue
        n += any(str(h).startswith("critic: ") for h in hard)
    return n


def check_step(topic, video_id=None, max_revisions=MAX_REVISIONS):
    """Fact-checks the newest draft. Returns ("passed", row) or ("revise", row); raises ScriptRejected
    when the last allowed revision still fails."""
    from studio import topics
    row = db.one("SELECT * FROM scripts WHERE video_id IS ? AND status='draft' ORDER BY version DESC LIMIT 1", video_id)
    if not row:
        raise ScriptRejected("there's no draft to check")
    draft = _draft_of(row)
    st = json.loads(row["structure"] or "{}")
    rev = review(draft, topic, video_id, recheck=_saved_recheck(st, video_id))
    checks = {k: rev[k] for k in ("ok", "problems", "hard_problems", "claims", "hook_ratings", "hook_index",
                                  "hook_score", "words", "loop", "rehook", "originality", "inauthentic_risk", "similar",
                                  "question", "answered", "narrative", "originality_hold", "critic", "rules",
                                  "title_scores", "hedged", "narrowed")
              if k in rev}
    if rev.get("hedged") or rev.get("narrowed"):  # the added "about" / "scientists think" / narrowed words are kept
        st["lines"] = draft["lines"]
    if rev.get("rechecked"):
        checks["rechecked"] = rev["rechecked"]
    if rev["ok"]:
        polish = polish_problems(rev, video_id, max_revisions)
        if polish:
            checks["polish"] = True
            rev["ok"] = False
            rev["hard_problems"] = list(rev.get("hard_problems") or []) + polish
            checks.update(ok=False, hard_problems=rev["hard_problems"])
    if rev["ok"]:
        _opening_test(topic, draft, rev, checks)
    if rev["ok"]:
        back = explain_back(topic, draft, rev["hook"], video_id, max_revisions, read=st.get("newcomer_read"))
        if back:
            checks["explain_back"] = back
            if back.get("unclear") and not judge_early_on():   # judge_early: a note (every draft was read earlier)
                rev["ok"] = False
                rev["hard_problems"] = list(rev.get("hard_problems") or []) + [back["problem"]]
                rev["problems"] = list(rev.get("problems") or []) + [back["problem"]]
                checks.update(ok=False, hard_problems=rev["hard_problems"], problems=rev["problems"])
    st["calcs"] = rev["calcs"]
    db.run("UPDATE scripts SET hook=?, body=?, structure=?, checks=?, status=? WHERE id=?", rev["hook"], rev["body"],
           json.dumps(st), json.dumps(checks), "passed" if rev["ok"] else "failed", row["id"])
    row = dict(db.one("SELECT * FROM scripts WHERE id=?", row["id"]))
    _story_memory(topic, video_id, row, rev)
    if rev["ok"]:
        _trial_outcome(topic, video_id, True)
        _record_claims(topic, video_id, rev, draft["lines"])
        topics.set_status(topic["id"], script_status="passed")
        guard.audit("script.passed", True, {"topic": topic["id"], "video": video_id, "version": row["version"]})
        return "passed", row
    from studio import lessons
    lessons.record("script", rev["hard_problems"], topic, video_id)
    tries_now = db.one("SELECT COUNT(*) n FROM scripts WHERE video_id IS ? AND status='failed'", video_id)["n"]
    if tries_now < max_revisions or tries_now <= max_revisions and _prune(draft, rev):
        if _look_up_flagged(topic, video_id, row, draft, st, rev, checks):
            return check_step(topic, video_id, max_revisions)
    pruned = _prune(draft, rev)
    if pruned:                                    # one or two extra lines were the only problem: cut them, no new call
        draft2, gone, mapping = pruned
        st2 = dict(st, lines=draft2["lines"], pruned={"from_version": row["version"], "lines": gone,
                                                     "why": rev["hard_problems"][:4]})
        claims = [dict(c, line=mapping[c["line"]]) for c in rev["claims"]
                  if isinstance(c.get("line"), int) and c["line"] in mapping]
        body = text_of(draft2, rev["hook"])
        checks2 = dict(checks, ok=True, hard_problems=[], claims=claims, words=len(body.split()),
                       problems=[p for p in rev["problems"] if p.startswith("editor: ")]
                       + [f"cut line {n} (it was the only problem: {why[:120]})" for n, why in gone])
        back = explain_back(topic, draft2, rev["hook"], video_id, max_revisions)   # does it still make sense?
        if back:
            checks2["explain_back"] = back
        if back and back.get("unclear") and not judge_early_on():
            checks2.update(ok=False, hard_problems=[back["problem"]], problems=checks2["problems"] + [back["problem"]])
            db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", video_id, row["version"] + 1, json.dumps(draft2["hooks"]),
                      rev["hook"], body, json.dumps(st2), json.dumps(checks2), "failed", time.time())
            lessons.record("script", [back["problem"]], topic, video_id)
            return "revise", dict(db.one("SELECT * FROM scripts WHERE video_id IS ? ORDER BY version DESC LIMIT 1",
                                         video_id))
        rid = db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
                        "VALUES(?,?,?,?,?,?,?,?,?)", video_id, row["version"] + 1, json.dumps(draft2["hooks"]),
                        rev["hook"], body, json.dumps(st2), json.dumps(checks2), "passed", time.time())
        prow = dict(db.one("SELECT * FROM scripts WHERE id=?", rid))
        _trial_outcome(topic, video_id, True)
        _record_claims(topic, video_id, dict(rev, claims=claims), draft2["lines"])
        topics.set_status(topic["id"], script_status="passed")
        guard.audit("script.passed", True, {"topic": topic["id"], "video": video_id, "version": prow["version"],
                                            "pruned": [n for n, _ in gone]})
        return "passed", prow
    tries = db.one("SELECT COUNT(*) n FROM scripts WHERE video_id IS ? AND status='failed'", video_id)["n"]
    again = None if st.get("lookup_from") else _repeated(video_id, row["id"], rev["hard_problems"])
    if again and _story_repairable(rev["hard_problems"]) and not _story_fix_tried(video_id):
        again = None                              # the targeted story repair gets its one try before giving up
    if again == "originality" and _originality_due(video_id, rev["hard_problems"]):
        again = None                              # one originality-only rewrite with the checker's own idea first
    if again:                                     # the same kind of problem twice in a row: move on to the next idea
        held = hold_near_miss(topic, video_id, max_revisions)
        if held:                                  # only a point or two short: it waits for Connor's thumbs up
            return "passed", held
        if coach.ask(video_id):
            return "revise", row
        _trial_outcome(topic, video_id, False)
        topics.set_status(topic["id"], script_status="failed")
        guard.audit("script.failed", True, {"topic": topic["id"], "video": video_id, "repeated": again,
                                            "problems": rev["hard_problems"][:5]})
        _story_outcome(video_id, False)
        raise ScriptRejected(f"the same problem came back after a revision ({again.replace('_', ' ')}): "
                             + "; ".join(rev["hard_problems"][:3]))
    if tries > max_revisions and not (_story_repairable(rev["hard_problems"]) and not _story_fix_tried(video_id)) \
            and not _originality_due(video_id, rev["hard_problems"]):
        held = hold_near_miss(topic, video_id, max_revisions)
        if held:
            return "passed", held
        if coach.ask(video_id):
            return "revise", row
        _trial_outcome(topic, video_id, False)
        topics.set_status(topic["id"], script_status="failed")
        guard.audit("script.failed", True, {"topic": topic["id"], "video": video_id, "problems": rev["hard_problems"][:5]})
        _story_outcome(video_id, False)
        raise ScriptRejected("the script still failed the fact-check: " + "; ".join(rev["hard_problems"][:4]))
    return "revise", row


# ---------- explain it back: does a first-time viewer get the point? (local brain, free) ----------

EXPLAIN_MIN_MATCH = 2              # the local model's 1-5 "same point" rating at or under this sends it back once
EXPLAIN_SYSTEM = ("You are a curious 14-year-old who just watched a 45-second science Short once. You only know what "
                  "the narrator said. Answer in JSON.")


POLISH_WORDS = re.compile(r"\b(wrong|incorrect|misleading|confus\w*|hang\w*|dangl\w*|unclear|doesn'?t follow|"
                          r"never answer\w*|unanswered|no payoff|skips?|missing step)\b", re.I)


def polish_on():
    try:
        from studio import config
        return config.general().get("polish_rewrite", True) is not False
    except Exception:
        return True


def polish_problems(rev, video_id=None, max_revisions=MAX_REVISIONS):
    """Connor's choice (2026-11-25): a script that passed the facts but has a clear storytelling problem gets ONE
    rewrite. Clear means: a weak loop or re-hook (under 5/10), the payoff not quite answering the hook's question
    (under 6/10), surprising numbers with no comparison, or an editor note that says something is wrong, misleading,
    confusing or left hanging. Never twice for a Short, never on the last allowed try. Returns the problems ("polish: ...")
    or []."""
    if not polish_on() or judge_early_on():     # judge_early: story polish happened before the fact-check
        return []
    notes = [p[len("editor: "):] for p in rev.get("problems") or [] if str(p).startswith("editor: ")]
    clear = []
    for n in notes:
        if (re.search(r"\(loop [0-4](\.\d)?/10\)", n) or re.search(r"\(answered [0-5](\.\d)?/10\)", n)
                or n.startswith("give this number a plain comparison") or POLISH_WORDS.search(n)):
            clear.append("polish: " + n)
    if not clear:
        return []
    tries = db.one("SELECT COUNT(*) n FROM scripts WHERE video_id IS ? AND status='failed'", video_id)["n"]
    done = any(json.loads(r["checks"] or "{}").get("polish") for r in db.q("SELECT checks FROM scripts WHERE video_id IS ?",
                                                                           video_id))
    if done or tries >= max_revisions:
        return []
    return clear[:5]


def _opening_test(topic, draft, rev, checks):
    """The first-3-seconds test (studio/opening.py, local brain, no Claude call): a hook a viewer can't place from its
    first words is swapped for another fact-checked hook that reads clearly; else an editor note. Changes rev and
    checks in place. Never raises, never fails a script."""
    try:
        from studio import opening
        lo, hi = _wr()
        new, rep = opening.check(topic, draft, rev, hook_checks, hook_score,
                                 lambda h: lo <= len(text_of(draft, h).split()) <= hi)
    except Exception:
        return
    if not rep:
        return
    checks["opening"] = rep
    if new is not None:
        rev["hook_index"], rev["hook"] = new, draft["hooks"][new]
        rev["hook_score"] = hook_score((rev.get("hook_ratings") or {}).get(new) or {})
        rev["body"] = text_of(draft, rev["hook"])
        rev["words"] = len(rev["body"].split())
        checks.update(hook_index=rev["hook_index"], hook_score=rev["hook_score"], words=rev["words"])
    elif rep.get("note"):
        rev["problems"] = list(rev.get("problems") or []) + [rep["note"]]
        checks["problems"] = rev["problems"]


def explain_on():
    try:
        from studio import config
        return config.general().get("explain_back", True) is not False
    except Exception:
        return True


def explain_back(topic, draft, hook, video_id=None, max_revisions=MAX_REVISIONS, read=None):
    """The local model retells the Short in one sentence and rates (1-5) how well that matches the point the
    Short was meant to make. A clear miss (EXPLAIN_MIN_MATCH or lower) sends the script back once, with what the
    viewer took away, so the rewrite makes the point plainer. It also reads it as a confused newcomer: lines it
    really couldn't follow (a skipped step, an unexplained word) send it back the same way. Never more than once per Short, never on the last
    allowed try (so it can't cost a Short), and skipped when the local brain isn't ready. None when skipped."""
    if read and read.get("body") == text_of(draft, hook):
        out = read                                # this exact wording was already read before the fact-check
    else:
        out = newcomer_read(topic, draft, hook)
    if out is None:
        return None
    out = {k: v for k, v in out.items() if k != "body"}
    lines = [hook] + [ln["text"] for ln in draft["lines"][1:]] if draft.get("lines") else [hook]
    topic = dict(topic or {})
    point = f"{topic.get('title') or ''}. {topic.get('angle') or ''}".strip(". ")
    match = out["match"]
    tries = db.one("SELECT COUNT(*) n FROM scripts WHERE video_id IS ? AND status='failed'", video_id)["n"]
    asked = any("explain_back" in (json.loads(r["checks"] or "{}"))
                and (json.loads(r["checks"] or "{}")["explain_back"] or {}).get("unclear")
                for r in db.q("SELECT checks FROM scripts WHERE video_id IS ?", video_id))
    missed = match <= EXPLAIN_MIN_MATCH and out["takeaway"]
    if (missed or out["confusing"]) and not asked and tries < max_revisions:
        out["unclear"] = True
        said = []
        if missed:
            said.append(f"would come away with \"{out['takeaway']}\" instead of the intended point ({point[:160]})")
        if out["confusing"]:
            said.append("couldn't follow " + "; ".join(f"line {c['line']} (\"{lines[c['line'] - 1][:80]}\": {c['why']})"
                                                       for c in out["confusing"]))
        out["problem"] = ("clarity: a first-time viewer " + " and ".join(said)
                          + ". Keep every checked fact, but add the missing step or plain word, and tie each line to the "
                            "main point.")
    return out


def newcomer_read(topic, draft, hook=None):
    """The local model reads the narration once as a newcomer: {"takeaway", "match" 1-5, "confusing": [{line, why}],
    "body"}. Free (this computer). None when it's switched off, not ready or gives no usable answer."""
    if not explain_on() or not draft.get("lines"):
        return None
    local = _local()
    if not local or not local.ready("studio_json")[0]:
        return None
    hook = hook or (draft.get("hooks") or [None])[0] or draft["lines"][0]["text"]
    lines = [hook] + [ln["text"] for ln in draft["lines"][1:]]
    topic = dict(topic or {})
    point = f"{topic.get('title') or ''}. {topic.get('angle') or ''}".strip(". ")
    ans = local.chat_json([{"role": "system", "content": EXPLAIN_SYSTEM},
                           {"role": "user", "content":
                            "The narration, line by line:\n"
                            + "\n".join(f"{i}. {x}" for i, x in enumerate(lines, 1)) + "\n\n"
                            f"The point it was meant to make: {point}\n\n"
                            "You are new to this topic. Point out only lines you really could not follow: a word "
                            "you didn't know that wasn't explained, a step that was skipped, or a line that doesn't "
                            "connect to the one before. Most good scripts have none.\n"
                            'Reply as {"takeaway": "the one thing you learned, in one sentence", '
                            '"match": 1-5 (5 = exactly the intended point, 1 = something else), '
                            '"confusing": [{"line": 3, "why": "what you didn\'t get"}]}'}],
                          max_tokens=300, timeout=60, first_timeout=30, temperature=0.2)
    if not ans:
        return None
    try:
        match = int(float(ans.get("match")))
    except (TypeError, ValueError):
        return None
    confusing = []
    for c in ans.get("confusing") or []:
        try:
            n, why = int(c.get("line")), " ".join(str(c.get("why") or "").split())[:160]
        except (AttributeError, TypeError, ValueError):
            continue
        if 1 <= n <= len(lines) and len(why) >= 8:
            confusing.append({"line": n, "why": why})
    return {"takeaway": str(ans.get("takeaway") or "")[:240], "match": match, "confusing": confusing[:3],
            "body": text_of(draft, hook)}


PRUNE_MAX = 2                      # at most this many flagged lines are simply cut
PRUNE_MIN_LINES = 5                # and at least this many lines must stay
PRUNE_KEEP_BEATS = ("hook", "payoff", "loop")
REFERS_BACK = ("that", "this", "these", "those", "which", "it", "it's", "its", "they", "there", "same")


def _prune(draft, rev):
    """When the ONLY hard problems are one or two lines the fact-check flagged, and those lines aren't the hook,
    the payoff, the loop or the last step of the math, the script works without them: (pruned draft, [(line,
    why)], {old line: new line}). Every line that stays was checked in this very review, word for word, so no
    new fact-check is needed. None when cutting isn't safe (then the usual revision runs)."""
    hard = rev.get("hard_problems") or []
    if not hard:
        return None
    flagged = {}
    for h in hard:
        m = LINE_PROBLEM.match(h) or OFF_TOPIC.match(h)
        if not m:
            return None
        flagged[int(m.group(1))] = h
    lines = draft.get("lines") or []
    n = len(lines)
    if len(flagged) > PRUNE_MAX or n - len(flagged) < PRUNE_MIN_LINES:
        return None
    for k in flagged:
        if not 1 < k < n or str(lines[k - 1].get("beat") or "") in PRUNE_KEEP_BEATS:
            return None
    keep = [i for i in range(1, n + 1) if i not in flagged]
    if not any(str(lines[i - 1].get("beat")) == "math" for i in keep) and any(
            str(ln.get("beat")) == "math" for ln in lines):
        return None
    for k in flagged:                       # the line after a cut one mustn't lean on it ("That's why...")
        nxt = next((i for i in keep if i > k), None)
        if nxt:
            first = re.sub(r"[^a-z']", "", (str(lines[nxt - 1].get("text") or "").split() or [""])[0].lower())
            if first in REFERS_BACK:
                return None
        prev = max((i for i in keep if i < k), default=None)   # nor may the line before lead into it ("...is simple:")
        if prev and str(lines[prev - 1].get("text") or "").rstrip().endswith((":", "—", "-", "...", "…")):
            return None
    if any(str(ln.get("beat")) == "payoff" for ln in lines) and not any(
            str(lines[i - 1].get("beat")) == "payoff" for i in keep):
        return None
    if str(lines[keep[-1] - 1].get("text") or "").rstrip().endswith((":", "—", "...", "…")):
        return None                         # the Short can't end mid-thought
    out = dict(draft, lines=[lines[i - 1] for i in keep])
    words = len(text_of(out, rev.get("hook")).split())
    if not _wr()[0] <= words <= _wr()[1]:
        return None
    if _narrative_on():                     # a cut line may have been a step of the explanation
        from studio import narrative
        try:
            if narrative.evaluate(dict(out, hook=rev.get("hook")))["hard"]:
                return None
        except Exception:
            return None
    return out, sorted(flagged.items()), {old: new for new, old in enumerate(keep, 1)}


REPEAT_STOPS = ("unsupported", "wrong_fact", "originality", "missing_value", "story_math")


def _repeated(video_id, row_id, problems):
    """The problem category (e.g. "unsupported") that this failed version shares with the one just before it, or
    None. A revision that brings back the same kind of problem rarely passes on a third try, so the job stops
    there and the autopilot moves on to the next idea instead of spending more Claude calls."""
    from studio import lessons
    prev = db.one("SELECT checks FROM scripts WHERE video_id IS ? AND status='failed' AND id<? ORDER BY id DESC LIMIT 1",
                  video_id, row_id)
    if not prev:
        return None
    before = {lessons.categorize(p) for p in (json.loads(prev["checks"] or "{}").get("hard_problems") or [])}
    now = {lessons.categorize(p) for p in problems}
    same = [c for c in REPEAT_STOPS if c in before and c in now]
    return same[0] if same else None


LINE_PROBLEM = re.compile(r"^line (\d+) is (unsupported|wrong)\b")
OFF_TOPIC = re.compile(r"^narrative: line (\d+) is off the one question")   # directive 2, fix 5: cut, not reword


REJECTED_MAX = 6                   # earlier turned-down claims shown to the checker and the writer


def rejected_claims(video_id):
    """ChatGPT directive 2, fix 1: every claim the fact-check turned down in an earlier draft of this Short
    ([{"text", "why"}], newest first). Video 87's first check rejected "around another star"; a rewrite brought
    it back in other words ("some planets circle other stars, where three candidates appeared") and the fresh
    check passed it. Shown to the next checks and rewrites, a turned-down claim stays turned down."""
    if video_id is None:
        return []
    out, seen = [], set()
    for r in db.q("SELECT hook, structure, checks FROM scripts WHERE video_id IS ? AND status='failed' "
                  "ORDER BY version DESC", video_id):
        st = json.loads(r["structure"] or "{}")
        lines = [str(ln.get("text") or "") if isinstance(ln, dict) else str(ln) for ln in st.get("lines") or []]
        for h in json.loads(r["checks"] or "{}").get("hard_problems") or []:
            m = LINE_PROBLEM.match(str(h))
            if not m:
                continue
            n = int(m.group(1))
            text = (r["hook"] if n == 1 and r["hook"] else lines[n - 1] if 0 < n <= len(lines) else "")
            text = " ".join(str(text).split())
            why = " ".join(str(h).split(":", 1)[1].split())[:240] if ":" in str(h) else m.group(2)
            if text and text.lower() not in seen:
                seen.add(text.lower())
                out.append({"text": text[:200], "why": why})
    return out[:REJECTED_MAX]


def rejected_ask(video_id):
    """The checker's instruction about claims turned down earlier, or ""."""
    rej = rejected_claims(video_id)
    if not rej:
        return ""
    return ("\nEARLIER DRAFTS of this Short had these claims turned down by the fact-check:\n"
            + "\n".join(f'- "{r["text"]}" ({r["why"]})' for r in rej)
            + "\nA line that says the same thing again in other words, or still implies it (in a list, a \"where\" or "
              "\"which\" clause, a general statement that leads into it), gets the same verdict with the same note, "
              "unless a source now really backs it.\n")


def rejected_feedback(video_id):
    """The same, as a rewrite note: never bring a turned-down claim back, reworded or implied."""
    rej = rejected_claims(video_id)
    return [f'never bring back this turned-down claim, reworded or implied: "{r["text"]}" ({r["why"][:160]})'
            for r in rej]


def _best_failed(video_id):
    """The failed version closest to passing (no originality problem, fewest hard problems, newest), so a rewrite
    never starts from a version that went backwards."""
    rows = [dict(r) for r in db.q("SELECT * FROM scripts WHERE video_id IS ? AND status='failed'", video_id)]
    def key(r):
        hard = json.loads(r["checks"] or "{}").get("hard_problems") or []
        return (any(not LINE_PROBLEM.match(h) for h in hard), len(hard), -r["version"])
    return min(rows, key=key) if rows else None


def _fix_lines(draft, topic, problems):
    """Repairs only the lines the fact-check flagged (reword to what the facts say, or drop), keeping every other
    line word for word, so a near-miss doesn't lose what already passed."""
    from studio import claude
    facts = _facts(topic)
    fact_list = "\n".join(f"F{i + 1}. {s['claim']} (source: {s['url']})" for i, s in enumerate(facts))
    lines = "\n".join(f"L{i + 1}. {ln['text']}" for i, ln in enumerate(draft["lines"]))
    ans = claude.ask_json(f"""A fact-checker flagged some lines of this Short script. Fix ONLY those lines: reword each so it says
only what the facts below support (use the checker's correction), or delete it if the script reads fine without it.
When the flagged part is a comparison no fact backs ("slower than a snail", "as wide as your palm"), remove just
the comparison and keep the line's sourced number, said in a unit a viewer can picture; never swap in another
unbacked comparison. When the flagged part is a number no fact gives that the example needs as an input (a car's
length, a turn's radius), say it plainly as your own pick ("say the car is 4.5 m long") with a realistic round
value that isn't equal to any result; any other unbacked number is removed, or the line is deleted. Never add a new claim, caveat or framing line. Every other line stays exactly as it is, word for word.

Facts:
{fact_list}

Lines:
{lines}

Flagged:
""" + "\n".join(f"- {p}" for p in problems) + """

JSON only: {"lines": [{"line": 1, "text": "...", "delete": false}]} listing just the flagged lines.""",
                          timeout=300, web=False, purpose=f"fix lines: {topic['title']}")
    edits = {}
    for e in (ans.get("lines") if isinstance(ans, dict) else None) or []:
        if isinstance(e, dict) and str(e.get("line", "")).isdigit():
            edits[int(e["line"])] = e
    if not edits:
        return None
    out, mapping = [], {}
    for i, ln in enumerate(draft["lines"], 1):
        e = edits.get(i)
        if e and (e.get("delete") or not str(e.get("text", "")).strip()):
            continue
        out.append(dict(ln, text=str(e["text"]).strip()) if e else ln)
        mapping[len(out)] = i
    if not out:
        return None
    fixed = dict(draft, lines=out)
    n = len(text_of(fixed, fixed["hooks"][0] if fixed.get("hooks") else None).split())
    if not _wr()[0] <= n <= _wr()[1]:
        fitted = _fit_length(fixed, n)
        if fitted:
            fixed, mapping = fitted, None          # the length fix may touch any line: check it all again
    fixed["_mapping"] = mapping
    return fixed


def revise_step(topic, video_id=None):
    row = _best_failed(video_id)
    checks = json.loads(row["checks"] or "{}")
    hard = checks.get("hard_problems") or []
    never = rejected_feedback(video_id)           # claims turned down earlier stay out, reworded or not
    if coach.due(video_id):                       # stuck: one last rewrite, told what matters most and what was tried
        orig = checks.get("originality")
        fixed = write(topic, (checks.get("problems") or hard) + never, _draft_of(row), coaching=coach.advice(video_id, row),
                      keep_original=isinstance(orig, (int, float)) and orig >= original_min())
        coach.used(video_id)                      # after the call: a wait for Claude's limit doesn't use the try up
        return draft_step(topic, video_id, draft=fixed)
    if any(CRITIC_REWRITE.search(h) for h in hard):
        # Connor's critic gate (test 40): a narrow line or story repair keeps every other line word for word, so it
        # can't fix weak pacing or a weak hook. The full rewrite gets every problem, the critic's notes included.
        orig = checks.get("originality")
        fixed = write(topic, (checks.get("problems") or []) + never, _draft_of(row),
                      keep_original=isinstance(orig, (int, float)) and orig >= original_min())
        return draft_step(topic, video_id, draft=fixed)
    if hard and all(LINE_PROBLEM.match(h) for h in hard):     # a near-miss: repair just those lines
        old = _draft_of(row)
        fixed = _fix_lines(old, topic, hard + [p for p in never if p not in hard])
        if fixed:
            mapping = fixed.pop("_mapping", None)
            plan = recheck_plan(old, fixed, mapping, checks) if partial_recheck_on() else None
            if plan:
                fixed["recheck"] = {"from": row["id"], "changed": sorted(plan["changed"]),
                                    "kept": {str(k): v for k, v in plan["kept"].items()}}
            return draft_step(topic, video_id, draft=fixed)
    if _originality_due(video_id, hard):
        fixed = write(topic, hard, _draft_of(row), only_originality=True)
        fixed["originality_fix"] = {"from_version": row["version"], "problems": [p[:300] for p in hard[:4]]}
        return draft_step(topic, video_id, draft=fixed)
    if _story_repairable(hard) and not _story_fix_tried(video_id):
        old = _draft_of(row)
        fixed = _fix_story(old, topic, hard)               # a story gap: add the missing set-up, keep the rest
        if fixed:
            plan = story_recheck_plan(old, fixed, checks) if partial_recheck_on() else None
            if plan:                                       # only the new lines and the story are checked again
                fixed["recheck"] = {"from": row["id"], "changed": sorted(plan["changed"]),
                                    "kept": {str(k): v for k, v in plan["kept"].items()}, "story": True}
            return draft_step(topic, video_id, draft=fixed)
    orig = checks.get("originality")
    if isinstance(orig, (int, float)) and orig >= original_min():   # a full rewrite for other problems keeps the original image
        fixed = write(topic, (checks.get("problems") or []) + never, _draft_of(row), keep_original=True)
        return draft_step(topic, video_id, draft=fixed)
    return draft_step(topic, video_id, (checks.get("problems") or []) + never, _draft_of(row))


# story stops tied to one line (or one untold value), which a set-up line or a reworded line can fix
STORY_LINE = re.compile(r"^narrative: (line \d+ (leans on|relies on|says .* before)|the starting value|"
                        r"unexplained number: line \d+|the conclusion doesn't follow|"
                        # a demonstration or a named period said badly in one line (Short 35): reword that line
                        r"line \d+ (places the marker|says where the marker|turns |calls \S+ days|ties 29|"
                        r"says the marker is))")


LENGTH_PROBLEM = re.compile(r"^\d+ words; it must be")
CRITIC_REWRITE = re.compile(r"^critic: .*\b(hook|pacing|cta) \d")


def _story_repairable(hard):
    return bool(hard) and _narrative_on() and any(STORY_LINE.match(h) for h in hard) and \
        all(STORY_LINE.match(h) or LINE_PROBLEM.match(h) or LENGTH_PROBLEM.match(h) for h in hard)


def _originality_due(video_id, hard):
    """Connor's choice (2026-11-26): when "reads like the standard explainer" comes back after the normal rewrite,
    the writer gets ONE more rewrite aimed only at originality (the checker's own suggestion), before the repeat
    stop. Only when originality (plus at most a flagged line or the length) is what's left to fix."""
    if not any(str(p).startswith("originality ") for p in hard or []):
        return False
    if not all(str(p).startswith("originality ") or LINE_PROBLEM.match(p) or LENGTH_PROBLEM.match(p) for p in hard):
        return False
    rows = list(db.q("SELECT checks, structure FROM scripts WHERE video_id IS ?", video_id))
    if any(json.loads(r["structure"] or "{}").get("originality_fix") for r in rows):
        return False
    return sum(any(str(p).startswith("originality ") for p in json.loads(r["checks"] or "{}").get("hard_problems") or [])
               for r in rows) >= 2


HOLD_MAX = 3                   # Shorts waiting for Connor's thumbs up at once; past this a near miss fails as before
HOLD_GAPS = 1                  # "leans on something never established" lines a held script may still have
HOLD_LISTEN_SHORT = 2          # how far under the one-listen bar a held script may be
HOLD_SHORT = 1                 # how far under the critic floor / originality bar a held script may be


def review_hold_on():
    try:
        from studio import config
        g = config.general()
        return g.get("review_hold", g.get("originality_hold", True)) is not False
    except Exception:
        return True


originality_hold_on = review_hold_on


def _num(pattern, text):
    m = re.search(pattern, text)
    return float(m.group(1)) if m else None


def near_misses(hard, crit=None):
    """The thumbs up (Connor, 2026-12-08: "yes a thumbs up would work"): the hard problems of a script that is only
    a point or two short on style scores, or None when any problem is something else or misses by more. Near
    misses: the critic's scores at most one under its floor and originality one under the bar.
    ChatGPT directive 2, fix 6 (Connor, 2026-12-12): a wrong fact or a broken story is never a near miss, so it
    can't be held and made anyway (video 87 was held with "line 3 leans on something never established" and a
    7/10 one-listen score). Those stop the script; set config "hold_story_misses": true for the old rule."""
    if not hard:
        return None
    from studio import narrative, rules
    story_ok = _hold_story_misses()
    gaps = 0
    for p in hard:
        p = str(p)
        if p.startswith("originality "):
            o = _num(r"^originality (\d+(?:\.\d+)?)/10", p)
            if o is None or o < original_min() - HOLD_SHORT:
                return None
        elif p.startswith("critic: ") and not p.startswith("critic: virality gate"):
            scores = [(crit or {}).get(k) for k in rules.CRITIC]
            scores = [v for v in scores if isinstance(v, (int, float))]
            if not scores or min(scores) < rules.critic_floor() - HOLD_SHORT:
                return None
        elif story_ok and p.startswith("narrative: hard to follow in one listen"):
            o = _num(r"in one listen \((\d+(?:\.\d+)?)/10\)", p)
            if o is None or o < narrative.LISTEN_MIN - HOLD_LISTEN_SHORT:
                return None
        elif story_ok and re.match(r"narrative: line \d+ leans on something never established", p):
            gaps += 1
            if gaps > HOLD_GAPS:
                return None
        else:
            return None
    return [str(p) for p in hard]


def _hold_story_misses():
    try:
        from studio import config
        return config.general().get("hold_story_misses", False) is True
    except Exception:
        return False


def held_count(video_id=None):
    return sum(1 for r in db.q("SELECT id FROM videos WHERE id IS NOT ? AND state NOT IN ('published','failed','rejected')",
                               video_id) if _near_miss_hold(r["id"]))


def _hold_summary(items):
    out = []
    for p in items:
        p = re.sub(r"^narrative: ", "", str(p))
        out.append(re.split(r" \(fix: |: (?=[A-Z'\"])|; ", p, 1)[0][:140])
    return "; ".join(out)


def hold_near_miss(topic, video_id, max_revisions=MAX_REVISIONS):
    """When a script runs out of rewrites only a point or two short, its best near-miss version waits for Connor's
    thumbs up instead of being thrown away. Returns the passed (held) row, or None."""
    if not review_hold_on() or video_id is None or held_count(video_id) >= HOLD_MAX:
        return None
    best = None
    for r in db.q("SELECT * FROM scripts WHERE video_id IS ? AND status='failed' ORDER BY version DESC", video_id):
        ck = json.loads(r["checks"] or "{}")
        if ck.get("polish") or ck.get("explain_back", {}).get("unclear") and not judge_early_on():
            continue
        items = near_misses(ck.get("hard_problems"), ck.get("critic"))
        if items and (best is None or len(items) < len(best[1])):
            best = (r, items, ck)
    if not best:
        return None
    r, items, ck = best
    nar = ck.get("narrative")
    if isinstance(nar, dict):
        nar = dict(nar, hard=[h for h in nar.get("hard") or [] if h not in items], held=[h for h in items
                                                                                         if h.startswith("narrative: ")])
    why = _hold_summary(items)
    hold = {"originality": ck.get("originality"), "story": (nar or {}).get("score"), "items": items, "why": why[:600],
            "version": r["version"]}
    checks = dict(ck, ok=True, hard_problems=[], originality_hold=hold,
                  problems=[f"editor: held for Connor's review: {p}" if p in items else p for p in ck.get("problems") or []],
                  **({"narrative": nar} if nar is not None else {}))
    db.run("UPDATE scripts SET checks=?, status='passed' WHERE id=?", json.dumps(checks), r["id"])
    row = dict(db.one("SELECT * FROM scripts WHERE id=?", r["id"]))
    from studio import topics
    _trial_outcome(topic, video_id, True)
    _record_claims(topic, video_id, checks, json.loads(row["structure"] or "{}").get("lines"))
    topics.set_status(topic["id"], script_status="passed")
    guard.audit("script.held", True, {"topic": topic["id"], "video": video_id, "version": row["version"],
                                      "items": items[:5]})
    try:
        from studio import health
        health.notify(f"held_{video_id}", f"A YouTube Short about {topic.get('title') or 'a new idea'} is a point or two "
                      f"short ({why[:200]}). It's finished and waiting for your thumbs up; say \"approve the held "
                      f"Short\" to let it go out, or leave it and it never goes out by itself.", "info")
    except Exception:
        pass
    return row


def _near_miss_hold(video_id):
    """Why its script was a near miss that waits for a thumbs up, or ""."""
    row = latest(video_id, "passed")
    hold = json.loads(row["checks"] or "{}").get("originality_hold") if row else None
    return (hold.get("why") or f"originality {hold.get('originality')}/10") if hold else ""


BROKEN_PICTURE = re.compile(r"glitch|melted|warped|deformed|distorted|garbled|malformed|smeared|broken (?:ai|image|picture|photo)",
                            re.I)


def broken_hold_on():
    """Config "hold_broken_pictures" (on, Connor's choice 2026-12-22): a Short that passed but still shows a clearly broken
    picture waits for their thumbs up."""
    try:
        from studio import config
        return config.general().get("hold_broken_pictures", True) is not False
    except Exception:
        return True


def _broken_picture(v):
    """What the final review called a badly broken picture in a finished Short, or "". The loose rules pass any Short of 5
    out of 10, whatever is wrong in it: Short 131 (2026-12-22) showed a glitched slab for an asteroid for 3 seconds."""
    if (v or {}).get("state") != "ready" or not broken_hold_on():
        return ""
    bad = broken_issues(json.loads(v.get("meta") or "{}").get("final_review"))
    return f"a picture came out broken ({bad[0][:120]})" if bad else ""


def broken_issues(fr):
    """What a final review said about each clearly broken picture."""
    return [str(p.get("issue") or "") for p in (fr or {}).get("problems") or [] if isinstance(p, dict) and
            p.get("severity") == "major" and p.get("frame") and (p["kind"] == "broken" if p.get("kind") else BROKEN_PICTURE.search(str(p.get("issue") or "")))]


def remakes_itself(video_id):
    """True for a Short held only for a broken picture that the studio settles alone (Connor's pick, 2026-12-28; Short 131
    waited five days for a thumbs up): its picture is made again once, and if it is still broken the Short is dropped.
    Only the autopilot's own Shorts; a test, or a script held for a near miss, still waits for Connor. Config
    "remake_broken_pictures": false = every one waits."""
    from studio import config
    v = db.video(video_id) or {}
    return (config.general().get("remake_broken_pictures", True) is not False
            and str(v.get("idem_key") or "").startswith("auto-") and bool(_broken_picture(v))
            and not json.loads(v.get("meta") or "{}").get("review_ok") and not _near_miss_hold(video_id))


def held_for_review(video_id):
    """Why this Short is held for Connor (a near miss, or a broken picture, without a thumbs up yet), or None."""
    v = db.video(video_id) or {}
    if json.loads(v.get("meta") or "{}").get("review_ok"):
        return None
    why = _near_miss_hold(video_id) or _broken_picture(v)
    if not why:
        return None
    return (f"held for Connor's review: {why}, so it never goes out by itself; "
            f"approve with: studio approve --video {video_id}")


def held_videos():
    """[(video id, why)] of Shorts waiting for Connor's thumbs up, oldest first."""
    return [(r["id"], why) for r in db.q("SELECT id FROM videos WHERE state NOT IN ('published','failed','rejected') "
                                          "ORDER BY id") for why in [held_for_review(r["id"])] if why]


def approve(video_id):
    """Connor's thumbs up for a held Short: it goes out like any other finished Short. True if it was held."""
    if not held_for_review(video_id):
        return False
    v = db.video(video_id)
    meta = json.loads(v.get("meta") or "{}")
    meta["review_ok"] = {"t": time.time()}
    db.set_video(video_id, meta=json.dumps(meta))
    guard.audit("script.review_ok", True, {"video": video_id})
    return True


def _story_fix_tried(video_id):
    return any(json.loads(r["structure"] or "{}").get("story_fix")
               for r in db.q("SELECT structure FROM scripts WHERE video_id IS ?", video_id))


PLAN_KEYS = ("learn", "uses", "tells", "needs")


def _carry_plan(new, old):
    """A rewrite often drops the per-line storyboard ("learn", "uses", "tells", "needs"; test 39). A new line
    without it takes it from the old line it most resembles (half or more of the old line's own words kept)."""
    olds = [ln for ln in (old or {}).get("lines") or [] if isinstance(ln, dict)]
    out = []
    for ln in new.get("lines") or []:
        missing = [k for k in PLAN_KEYS if ln.get(k) in (None, "")]
        if missing and olds:
            words = _content_words(ln.get("text"))
            best = max(olds, key=lambda o: len(_content_words(o.get("text")) & words) /
                       max(1, len(_content_words(o.get("text")))))
            if _keeps_image(best.get("text"), ln.get("text")):
                ln = dict(ln, **{k: best[k] for k in missing if best.get(k) not in (None, "")})
        out.append(ln)
    return dict(new, lines=out)


def _content_words(t):
    return {w for w in re.findall(r"[a-z']+", str(t or "").lower()) if len(w) > 3}


def _keeps_image(old, new):
    """A story-repair rewording must keep most of the line's own words (its picture): test 31's repair swapped
    "One more floor: the Sun's center" for a bare division and the hook's question for a statement, and the
    originality score fell. A rewording that keeps under half the old words is dropped (the line stays)."""
    a = _content_words(old)
    return not a or len(a & _content_words(new)) / len(a) >= 0.5


TOO_LATE = re.compile(r"^narrative: line (\d+) relies on .* only hears it in line (\d+)")
NO_MOVE_BEATS = ("hook", "payoff", "loop")


def _reorder(draft, problems):
    """Free first try for "a value is heard a line or two too late" (test 34b: "25% reflectivity" used two lines
    before the line that says it): move the line that introduces it up to just before the first line that needs
    it. Kept only when the code's own story checks then find fewer problems. None if nothing could be moved."""
    lines = [dict(ln) for ln in draft.get("lines") or []]
    moved = False
    for p in problems:
        m = TOO_LATE.match(p)
        if not m:
            continue
        need, said = int(m.group(1)), int(m.group(2))
        if not 1 < need < said <= len(lines) or said - need > 3:
            continue
        if str(lines[said - 1].get("beat")) in NO_MOVE_BEATS:
            continue
        lines.insert(need - 1, lines.pop(said - 1))
        moved = True
        break                                          # one move at a time: line numbers change after it
    if not moved:
        return None
    out = dict(draft, lines=lines)
    return out if _story_hard(out) < _story_hard(draft) else None


def _fix_story(draft, topic, problems):
    """Repairs story gaps the way an editor would: a short set-up line ADDED before the line that needs it (what
    a term means, a value with its unit, why an assumption is fair), or the line reworded in plain words, with
    every other line kept word for word. Rewriting the whole script fixed none of 25 such stops (tests 21-23):
    each rewrite made new gaps of its own. The fixed script then gets a full check. None if it can't be used."""
    moved, todo = draft, problems
    for _ in range(3):                                 # free: move introducing lines up before asking Claude
        nxt = _reorder(moved, todo)
        if not nxt:
            break
        moved, todo = nxt, narrative_hard(nxt)         # line numbers changed: re-read the code's own stops
    if moved is not draft:
        left = narrative_hard(moved)
        if not [h for h in problems if not TOO_LATE.match(h)] and not left:
            moved["story_fix"] = {"problems": [p[:200] for p in problems[:5]], "edits": 0, "moved": True}
            return moved
        draft = moved
    from studio import claude
    facts = _facts(topic)
    fact_list = "\n".join(f"F{i + 1}. {s['claim']} (source: {s['url']})" for i, s in enumerate(facts))
    lines = "\n".join(f"L{i + 1}. [{ln.get('beat')}] {ln['text']}  [uses: {', '.join(map(str, ln.get('facts') or []))}]"
                      for i, ln in enumerate(draft["lines"]))
    n = len(text_of(draft, draft["hooks"][0] if draft.get("hooks") else None).split())
    ans = claude.ask_json(f"""A story editor found places in this Short script where a first-time viewer gets lost. Fix ONLY those
places, every one of them: each problem below needs its own edit on (or just before) the line it names. Keep the Short's image: a reworded line keeps its picture words (the elevator, the floor,
the everyday object) and adds the missing value INTO that picture ("One more floor: the Sun's center, about 15.7
million kelvin"), never swaps the picture for a bare number. The hook (line 1) only ever gains a missing value
or unit; its question and picture stay. For each:
either add ONE short set-up line (under 14 words) just before the flagged line that gives what is
missing in plain words (what a term means, a value with its unit, why an assumption is fair, a step the viewer
would otherwise have to work out, like "two steps up means 32 times 32"; when the problem says what is missing,
the set-up line says exactly that), or reword the
flagged line so it no longer needs it (plain words instead of jargon like a band name or an abbreviation). A
line the fact-checker marked wrong is reworded to its correction. If the conclusion doesn't follow, reword the
payoff line (the line before the last) so it answers the opening question plainly from the lines before it. A
value you add must come from the facts below; never a new number. Every other line stays exactly as it is,
word for word. The script is {n} words; when you are done it must be {_aim()} words
(count them, the hook included: a script over {_wr()[1]} is stopped). If an added line would push it over,
shorten or delete a line that explains nothing (a teaser or a restatement), never a step of the explanation,
the payoff or the last line.

Facts:
{fact_list}

Lines:
{lines}

Problems:
""" + "\n".join(f"- {p}" for p in problems) + """

JSON only: {"edits": [{"op": "insert_before|replace|delete", "line": 5, "text": "...", "facts": ["F2"], "beat": "setup"}]}""",
                          timeout=300, web=False, purpose=f"fix story gaps: {topic['title']}")
    edits = [e for e in (ans.get("edits") if isinstance(ans, dict) else None) or []
             if isinstance(e, dict) and str(e.get("line", "")).isdigit() and e.get("op") in ("insert_before", "replace",
                                                                                           "delete")]
    if not edits:
        return None
    by = {}
    for e in edits:
        by.setdefault(int(e["line"]), []).append(e)
    wrong = {int(m.group(1)) for p in problems for m in [LINE_PROBLEM.match(p)] if m}
    out = []
    for i, ln in enumerate(draft["lines"], 1):
        keep = dict(ln)
        for e in by.get(i, []):
            text = " ".join(str(e.get("text") or "").split())
            if e["op"] == "insert_before" and text and i > 1:
                out.append({"text": text, "facts": [str(f) for f in e.get("facts") or []] or ["none"],
                            "beat": str(e.get("beat") or "setup"), "visual": "", "learn": "the missing set-up"})
            elif e["op"] == "replace" and text and (i in wrong or _keeps_image(ln.get("text"), text)):
                keep = dict(keep, text=text, **({"facts": [str(f) for f in e["facts"]]} if e.get("facts") else {}))
            elif e["op"] == "delete" and str(ln.get("beat")) not in PRUNE_KEEP_BEATS and i > 1:
                keep = None
        if keep is not None:
            out.append(keep)
    fixed = _clean(dict(draft, lines=out))
    words = len(text_of(fixed, fixed["hooks"][0] if fixed.get("hooks") else None).split())
    if not _wr()[0] <= words <= _wr()[1]:
        fixed = _kept_story(fixed, _fit_length(fixed, words))
    if _story_hard(fixed) > _story_hard(draft):
        return None                                    # the repair broke something the code can see
    named = {int(m) for p in problems for m in re.findall(r"^narrative: (?:unexplained number: )?line (\d+)", p)}
    touched = {int(e["line"]) for e in edits} | {int(e["line"]) + 1 for e in edits}
    fixed["story_fix"] = {"problems": [p[:200] for p in problems[:5]], "edits": len(edits),
                          "missed_lines": sorted(named - touched)}
    return fixed


def make(topic, video_id=None, progress=print, max_revisions=MAX_REVISIONS):
    """Write -> fact-check -> (revise -> fact-check). Returns the passed script row."""
    guard.allow("claude.ask", f"script for topic {topic['id']}", record=False)
    progress("Writing the script")
    draft_step(topic, video_id)
    while True:
        progress("Fact-checking every claim and number")
        result, row = check_step(topic, video_id, max_revisions)
        if result == "passed":
            return row
        progress(f"Revising ({len(json.loads(row['checks'])['problems'])} problems found)")
        revise_step(topic, video_id)


def _story_outcome(video_id, worked):
    try:
        from studio import storymemory
        storymemory.outcome(video_id, worked)
    except Exception:
        pass


def _story_memory(topic, video_id, row, rev):
    """Story failures go to the narrative_failures table (exact line, what was missing, root cause, prevention
    rule); a pass marks this Short's earlier failures as fixed. Never stops a script."""
    try:
        from studio import storymemory
        nar = rev.get("narrative") or {}
        if rev["ok"]:
            storymemory.outcome(video_id, True)
        elif nar.get("issues"):
            storymemory.record(nar["issues"], topic, video_id, row.get("version") if hasattr(row, "get") else row["version"])
    except Exception as e:
        print(f"(couldn't save the story lesson: {str(e)[:120]})")


def _confidence(v):
    try:
        return max(0.0, min(1.0, float(v)))
    except (TypeError, ValueError):
        return None


def _record_claims(topic, video_id, rev, lines=None):
    """One sources row per checked claim: the line, its verdict, the fact's URL, the source's own words that
    settle it, the checker's confidence and the source's date (as far as the checker could see them)."""
    facts = _facts(topic)
    now = time.time()
    for c in rev["claims"]:
        if c.get("verdict") not in ("supported", "unsupported", "wrong"):
            continue
        m = re.match(r"F(\d+)", str(c.get("fact") or ""))
        src = facts[int(m.group(1)) - 1] if m and 0 < int(m.group(1)) <= len(facts) else {}
        n = c.get("line")
        text = ""
        if lines and isinstance(n, int) and 0 < n <= len(lines):
            text = str((lines[n - 1] or {}).get("text") or "")[:400]
        date = str(c.get("source_date") or "").strip()
        db.insert("INSERT INTO sources(video_id, topic_id, claim, url, title, retrieved, verdict, note, domain, tier, http_status, "
                  "line_text, passage, confidence, source_date) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  video_id, topic["id"], f"line {n}", src.get("url"), src.get("title"), now, c["verdict"],
                  str(c.get("note", ""))[:400], src.get("domain"), src.get("tier"), src.get("http_status"), text,
                  str(c.get("quote") or "")[:300] or None, _confidence(c.get("confidence")),
                  date if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", date) else None)


def spoken_lines(row):
    """The script's lines as the narrator SAYS them: line 1 is the picked hook (row["hook"]). The hook picker and the
    free hook swap change row["hook"] but leave structure.lines[0] as first written, so a reader of the structure
    alone sees an old opening (2026-12-20: the final review was told an old hook in Shorts 114-116 and flagged a
    voice-vs-screen mismatch that wasn't there). Video rendering and the retention view already do this."""
    if not row:
        return []
    lines = [str(ln.get("text", "")) for ln in (json.loads(row.get("structure") or "{}") or {}).get("lines") or []
             if isinstance(ln, dict)]
    if lines and row.get("hook"):
        lines[0] = str(row["hook"])
    return lines


def latest(video_id, status="passed"):
    r = db.one("SELECT * FROM scripts WHERE video_id IS ? AND status=? ORDER BY version DESC LIMIT 1", video_id, status)
    return dict(r) if r else None


def report(video_id):
    """A readable Markdown page of the passed script, its checks and sources."""
    row = latest(video_id, "passed")
    if not row:
        return ""
    st, ck = json.loads(row["structure"]), json.loads(row["checks"])
    lines = [f"# {db.video(video_id)['title']}", "", f"**Hook** (score {ck.get('hook_score')}): {row['hook']}", "",
             "## Script", ""]
    for i, ln in enumerate(st["lines"], 1):
        text = row["hook"] if i == 1 else ln["text"]
        lines.append(f"{i}. {text}  \n   _screen: {ln.get('visual', '')}_")
    lines += ["", f"{ck.get('words')} words. Originality {ck.get('originality')}/10, template risk {ck.get('inauthentic_risk')}.",
              "", "## Calculations (re-run by Jarvis)", ""]
    lines += [f"- {c.get('says', '')}: `{c.get('expr')}` = {c.get('actual')} {c.get('unit', '')} {'✓' if c.get('ok') else '✗'}"
              for c in st.get("calcs") or []]
    lines += ["", "## Fact-check", ""]
    for c in ck.get("claims") or []:
        extra = (f' Source says: "{c["quote"]}"' if c.get("quote") else "") + (
            f" (confidence {_confidence(c['confidence']):.0%})" if _confidence(c.get("confidence")) is not None else "")
        lines.append(f"- line {c.get('line')}: **{c.get('verdict')}** {c.get('note', '')}{extra}")
    lines += ["", "## Title ideas", ""] + [f"- {t}" for t in st.get("titles") or []]
    lines += ["", "## Other hooks", ""] + [f"- {h}" for h in json.loads(row["hooks"]) if h != row["hook"]]
    nar = ck.get("narrative")
    if nar:
        from studio import narrative
        lines += ["", "## Story check", "", narrative.summary(nar) + "."]
        m = st.get("model") or {}
        if m:
            lines += [f"- Question: {m.get('question', '')}", f"- What happens: {m.get('premise', '')}",
                      f"- Formula: `{(m.get('formula') or {}).get('expr', '') if isinstance(m.get('formula'), dict) else m.get('formula')}`",
                      f"- Answer: {m.get('answer', '')}"]
        lines += [f"- {a}" for a in nar.get("advice") or []]
    if ck.get("problems"):
        lines += ["", "## Editor notes", ""] + [f"- {p}" for p in ck["problems"]]
    return "\n".join(lines) + "\n"


def hook_checks_title(title):
    """Problems with a video title (empty list = fine): honest, short, no clickbait."""
    t = " ".join(str(title).split())
    problems = []
    if not t:
        return ["empty"]
    if len(t) > 70:
        problems.append(f"{len(t)} characters (max 70)")
    low = t.lower()
    problems += [f"clickbait phrase \"{c}\"" for c in CLICKBAIT if c in low]
    if t.isupper() and len(t) > 12:
        problems.append("all capitals")
    return problems
