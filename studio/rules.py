"""Connor's rules for every Short, in one place: the core rules (2026-11-27) as updated by his viral Shorts
directive (2026-12-04, "stop the scroll, 'wait... what?', watch time and comments").

Most of them are plain Python checks on what the studio already makes, so they cost no Claude calls. The few that
need judgement (the critic scores, the virality gate, the phone check) ride inside calls that already happen: the
pick-a-draft call (judge early), the fact-check and the final-cut review.

1 Hook        delivered by 1.5 s: the whole question is on screen from the first frame (read in about a second)
              and its spoken grab (the number or the question word) comes in the first 4 words. The spoken line
              stays natural and conversational: at most 12 words (13 when numbers are read out), said by 5 s.
              Only three shapes: a shock claim plus a question, a direct challenge question, or an
              impossible-sounding number with its question. A statement with no question is banned.
2 Script      52-57 words (see WORDS for why not 65-85); hook -> quick setup -> the
              payoff (the big answer, which is also the peak, by about halfway) -> one or two lines that make it
              hit harder -> CTA; one primary big number; at most three numbers said; punchy spoken English.
3 Mind-blown  at least one "no way" moment: an extreme scale comparison, a counter-intuitive reveal, or a
              surprisingly huge or tiny number. It must still be true and sourced: accuracy is never traded away.
4 CTA         the last line is one of four types only: a binary choice to comment ("Comment HOLD or FALL
              APART", the fourth directive's favourite), comment the number/answer, "over or under?", or a Part 2
              tease that also asks for a comment ("Part 2 explains why it collapses first: comment your guess").
              A tease alone, "would you rather", "bet you can't", or any soft or vague ending, is banned.
5 Visuals     strong motion in the opening shot; scale shown where possible; big numbers large and held 2-2.5 s;
              never two similar shots in a row; camera movement on most shots; a clean end card readable on pause.
6 Audio       expressive voice; a light ambient bed that ducks under the voice; only 1-2 subtle sound effects.
7 Timing      18-24 s is the target, 25 s the hard maximum; a pattern interrupt between 8 and 14 s; no dead air.
8 Virality    five yes/no questions, asked inside the pick-a-draft call (no extra call): would a stranger stop in
  gate        1.5 s? is there a clear, extreme "holy shit" peak the viewer can feel? is the middle tight? can the
              idea be retold in one sentence? is there a reason to rewatch? Any "no" sends the draft back for its
              one rewrite; after it, a "no" is a note. (The hook and the ending are judged by the critic's scores
              and the code's own checks, so the gate doesn't ask about them again.)
9 Metadata    3 titles, the strongest picked; the cover shows the big number and a short question; the
              description has a one-sentence hook, the key fact and a comment prompt.
10 Feedback   after a Short is measured: average view duration and engagement (comments counted) are kept with the
              hook shape, the CTA type and the structure, and the writer is told which did best.

Config "core_rules": "block" (default: a broken rule stops or fixes the Short), "advise" (notes only) or "off".
The rendering changes (sound effects cut to 1-2, the end card, number hold, caption lead, shot variety) follow
the new looks (--new-looks / "shots" on), like every other new style, until Connor approves a sample; config
"core_rules_look": true switches them on for every Short."""
import re

# Connor's viral directive (2026-12-04) asks for 65-85 words AND 18-28 s (hard max 35 s). Both can't be true at this
# narrator's pace: measured 2.44 words a second (test 36: 101 words in 41.4 s), nearer 2.0 when long numbers are
# said (Short 51: 49 words in 27 s), plus the end card (1.2 s+). 85 words is 36-44 s: over the hard maximum.
# The time is what the viewer feels, so it wins: 55-65 words is about 23-31 s with the end card. Connor's second
# directive (2026-12-08) asked for 65-85 words again and a 32 s hard maximum; he chose to keep 55-65 words. The third
# (2026-12-10, "sharper hooks + stronger peaks") asks 18-26 s with a 28 s hard maximum: Connor chose 50-60 words
# (about 22-26 s with the end card at the measured pace). The fourth (2026-12-10, "maximum virality + strong
# emotional peaks", after the Saturn sample) asks 65-85 words, 18-25 s ideal and a 27 s hard maximum: Connor chose
# 55-65 words with the 27 s maximum (narration.fit_length trims pauses and speeds up a little to fit). The seventh
# (2026-12-10, after the Starship sample: 65 words, 27 s) asks 18-24 s ideal with a 26 s hard maximum: 65 words is
# about 26.6 s of speech alone, so Connor chose 55-60 words (about 22.5-24.6 s + the end card). The ninth
# (2026-12-10, after the Europa Clipper sample) asks 65-85 words with a 25 s hard maximum: 60 words is already about
# 25.8 s with the end card, so Connor chose 52-57 words (about 21.3-23.4 s + the end card) and the 25 s maximum.
WORDS = (52, 57)
HOOK_GRAB_WORDS = 4                 # the number or the question in the first 4 words: heard by about 1.5 s
# The whole hook line. Connor's 2026-12-08 directive: "hook fully delivered by 1.5 s", but also "clean, natural,
# conversational, not stiff", and its own example hooks are 9-11 words ("How high can you actually stack LEGO before
# it crushes?" is about 4 s said aloud). The 5-word cap (2026-12-04) forced stiff hooks ("How high can LEGO
# stack?", the LEGO sample's hook scored a point short). So the hook is delivered by 1.5 s ON SCREEN (the whole
# question is the title from the first frame) and by its spoken grab (first 4 words); the spoken line may run to 10
# written words (11 once numbers are read out, "1,670" is five spoken words), said by 4.5 s. narration.fit_hook
# speeds a long hook up a little.
HOOK_MAX_WORDS = 12                 # the third directive's own examples run 12 words ("How far do you actually
HOOK_SPOKEN_MAX = 13                # travel through space during a coffee break?"), 2026-12-10
HOOK_GRAB_BY = 1.5
HOOK_BY = 5.0
SECONDS = (18.0, 25.0)              # outside this the Short is held: 25 s is the ninth directive's hard maximum
TARGET = (18.0, 24.0)               # the directive's ideal: past 24 s is a note, not a block
INTERRUPT = (8.0, 14.0)
CRITIC_MIN = 8                      # the strict bar; strictness "loose" (default) uses 6: see critic_min()
CRITIC = ("hook", "pacing", "cta")
NUMBER_HOLD = (2.0, 2.5)
CAPTION_LEAD = 0.12                 # captions appear this much before the word is said
SFX_MAX = 2
STILL_MAX = 3.5                     # no still hold longer than this
MOVING_SHARE = 0.6                  # most shots move
PACE = 2.44                         # words a second (test 36: 101 words in 41.4 s)
NUMBERS_MAX = 4                     # one primary big number; the rest only the inputs and comparison it needs
END_CARD = (1.2, 3.0)               # the end card's time on screen: at least, at most

# A test Connor starts (studio/experiments.py, "very_short") may use another length for its Shorts. The jobs
# worker sets it around each stage of such a Short; every other Short keeps WORDS and SECONDS.
import contextvars
_LENGTH = contextvars.ContextVar("studio_length", default=None)


def length_override():
    """{"words": (lo, hi), "seconds": (lo, hi)} while a length test's Short is being made, else None."""
    return _LENGTH.get()


def words():
    o = _LENGTH.get()
    return tuple(o["words"]) if o and o.get("words") else WORDS


def seconds():
    o = _LENGTH.get()
    return tuple(o["seconds"]) if o and o.get("seconds") else SECONDS

CATEGORIES = ("wide surface", "close detail", "orbital/diagram", "scale reference", "lighting change", "starfield")
CTA_TYPES = {"natural": "natural yes/no question", "comment": "comment the number or answer", "overunder": "\"over or under?\" question",
             "series": "series tease (with a comment ask)", "binary": "binary choice question",
             "challenge": "challenge question",
             "opinion": "opinion question",
             "loop": "ending that lands the answer (restates the surprise or loops back to the hook)"}       # "opinion": older Shorts only (the directive allows a binary choice)

ROBOTIC = ("delve", "fascinating", "in conclusion", "it's important to note", "it is important to note",
           "it's worth noting", "it is worth noting", "let's explore", "let's dive", "dive into", "embark",
           "testament to", "in the realm of", "unveil", "intricate", "tapestry", "ever wondered", "imagine a world",
           "buckle up", "in today's video", "without further ado", "furthermore", "moreover", "additionally",
           "one must", "remarkable", "captivating", "the answer may surprise you", "stay tuned", "journey through",
           "a myriad", "plethora", "in essence", "ultimately,", "it is evident", "notably,", "thus,", "hence,",
           "serves as a reminder", "nestled", "boasts",
           # the lightning sample (video 91, 2026-12-16): "my pick, so about 1,100 flashes!" sounded robotic
           "my pick", "i'll pick", "i picked", "my choice")
GENERIC_CTA = ("like and subscribe", "subscribe for more", "follow for more", "hit the like", "smash that",
               "don't forget to", "let me know in the comments", "thanks for watching",
               # upgrade 4 (Short 117 ended "Did you guess that? Comment yes or no."): an ask that says nothing
               "comment yes or no", "yes or no?", "did you guess that?", "did you know that?")
STIFF = (("it is", "it's"), ("do not", "don't"), ("does not", "doesn't"), ("you are", "you're"),
         ("that is", "that's"), ("there is", "there's"), ("cannot", "can't"), ("we are", "we're"),
         ("is not", "isn't"), ("would not", "wouldn't"), ("will not", "won't"))
SMALL = 12


def mode():
    try:
        from studio import config
        v = config.general().get("core_rules", "block")
    except Exception:
        v = "block"
    if v is False or str(v).lower() in ("off", "false", "0", "no"):
        return "off"
    return "advise" if str(v).lower() == "advise" else "block"


def on():
    return mode() != "off"


def look_on():
    """The rendering changes: with the new looks (Connor approves a sample first), or "core_rules_look": true."""
    if not on():
        return False
    try:
        from studio import art, config
        return art.shots_on() or config.general().get("core_rules_look", False) is True
    except Exception:
        return False


def _t(x):
    return " ".join(str(x or "").split())


def numbers(text):
    """The numbers in a line that a viewer would notice (not "two steps", not the 2 in "Part 2")."""
    t = re.sub(r"\bpart\s+\d+\b", " ", str(text or ""), flags=re.I)
    out = []
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?", t):
        try:
            v = float(m.replace(",", ""))
        except ValueError:
            continue
        if "." in m or v > SMALL:
            out.append(m.replace(",", ""))
    return out


# ---------- 1: the hook ----------

HOOK_SHAPES = {"shock": "shock claim + question", "challenge": "direct challenge question",
               "number": "impossible-sounding number", "answer": "the surprising answer first + \"here's why\""}
# The Iteration 2 upgrade (Connor, 2026-12-17) asked for "At 36,000 feet, the air outside a passenger jet is nearly
# -70°F. Here's why.": the answer said first, then a promise to explain. The curiosity gap is the "why".
ANSWER_FIRST = re.compile(r"[.!]\s+(here'?s|here is|this is) (why|how|what happens|the reason)\b|"
                          r"\b(and|but) (here'?s|this is) (why|how)\b", re.I)


def hook_shape(hook):
    """"shock", "challenge", "number" or None (a pure statement, which the directive bans)."""
    h = _t(hook)
    first = " ".join(h.split()[:HOOK_GRAB_WORDS])
    if "?" not in h and ANSWER_FIRST.search(h) and re.search(r"\d", h):
        return "answer"
    if "?" in h:
        before = h[:h.index("?")]
        return "shock" if re.search(r"[.!:;,]\s+\S", before) or re.search(r"\d", before.split()[0] if before.split()
                                                                           else "") else "challenge"
    if re.search(r"\d", first) or re.search(r"\b(million|billion|trillion|thousand|hundred)\b", first.lower()):
        return "number"
    return None


def hook_shape_problems(hook):
    """[] when the hook is one of the directive's three shapes and its grab comes in the first 4 words."""
    if not on():
        return []
    h = _t(hook)
    kind = hook_shape(h)
    if not kind:
        return ["a pure statement (the hook must be a shock claim + question, a challenge question, an "
                "impossible-sounding number with its question, or the surprising answer with its number followed by "
                "\"Here's why.\")"]
    if kind == "number" and "?" not in h:
        # Connor's third directive (2026-12-10): a question or curiosity gap, never a flat factual opening. The Earth
        # sample opened "You're moving 30 kilometers every second." and its question only came 7 s later.
        return ["a bare number statement: give it its question (\"Moving 30 km a second... how long to "
                "cross Earth?\")"]
    first = " ".join(h.split()[:HOOK_GRAB_WORDS]).lower()
    if kind == "challenge" and len(h.split()) > HOOK_GRAB_WORDS and not (
            re.search(r"\d", first) or re.search(r"\b(how|why|what|which|could|can|would|guess|is|are|do|does|"
                                                 r"did|will|you|your|rank|survive)\b", first)):
        return [f"the question starts too late (it must be clear in the first {HOOK_GRAB_WORDS} words, by "
                f"{HOOK_GRAB_BY:g} s)"]
    return []


# ---------- 1: the script ----------

# A series tease must also ask for a comment (Connor, 2026-12-08: "soft series teases alone are no longer enough";
# his example: "Part 2 explains why it would actually collapse first, guess the reason"). A lone "Guess." tacked on
# the end doesn't count (the Earth sample, 2026-12-10: the phone check called it AI-sounding).
ASKS = re.compile(r"\bcomments?\b|\bguess(es|ed)? (the|your|why|how|what|which|who|where|when|it|below|in|first|"
                  r"before|right)\b|\byour guess\b|\btell me\b|\bvote\b|\bdrop (your|a|it)\b|\bpredict\b|"
                  r"\bbelow\b", re.I)
LONE_ASK = re.compile(r"[.!?,]\s*(guess|comment|vote)[.!?]*$", re.I)
# Connor's third directive (2026-12-10) allows three endings only: a direct "guess" / "comment your answer", over or
# under, and a Part 2 curiosity gap that invites a guess. The fourth (2026-12-10, after the Saturn sample) puts a
# binary choice to comment first ("Comment HOLD or FALL APART"); "would you rather" and "bet you can't" stay out.
ALLOWED_CTA = ("binary", "comment", "overunder", "series", "natural", "loop")
# Upgrade 4 (Connor picked it, 2026-12-21): "only include a call to action when it naturally contributes; prefer endings
# that reinforce the surprising result or loop back to the opening". A last line that lands the answer as a statement
# ("So that fluffy cloud is carrying more than 7,000 people's worth of water.") is an ending of its own, no ask needed.
LOOP_END = re.compile(r"^(?!.*\?)(?=.*(\d|\b(so|that's why|that's how|which is why|next time|now you know|every time|"
                      r"and that's|so yes|so no|the answer|one|half|twice|million|billion|thousand|hundred)\b))"
                      r"[^?]{8,120}[.!]$", re.I)
VAGUE_OBJECT = re.compile(r"\b(guess|expect|know|think|believe)(ed)?\s+(that|it|this)\s*\?", re.I)
# The Iteration 2 upgrade (Connor, 2026-12-17): "No unnecessary engagement requests"; his example ending is "Would you
# have guessed it gets that cold?". A short yes/no question about the viewer's own guess or expectation is a natural
# ending (it still invites a one-word comment). Open questions ("what do you think?") stay banned.
NATURAL_END = re.compile(r"^(would|did|could|do) you (have )?(guess|guessed|expect|expected|think|thought|believe|"
                         r"know|knew|have guessed|have expected|have thought|picture|imagine)\b[^?]{3,90}\?$", re.I)
# Rule clean-up (2026-12-12, fix 5): one wording of the ending rule, used word for word by the writer, the judge,
# the critic and the code's own message (the judge still called a lone series tease fine, and the writer was told
# "under 14 words" while the code allowed 16).
CTA_MAX_WORDS = 16
CTA_RULE = (f"under {CTA_MAX_WORDS} words. Best: an ending that lands the answer to the hook's question, restating the "
            "surprise or looping back to the opening (\"So that fluffy cloud carries over 7,000 people's worth of "
            "water.\"); a call to action only when it adds something specific: a binary choice with two short picks "
            "the script already set up (\"Comment HOLD or FALL APART\"), a direct guess ask (\"How many did you guess? Comment it\"), over "
            "or under with the real number (\"Over or under 1,000? Comment your guess\"), a Part 2 curiosity gap that also asks for a guess in "
            "real words, or a natural question naming what was surprising (\"Would you have guessed it gets that "
            "cold?\")")
CTA_BANNED = ("a Part 2 tease alone or with a lone \"Guess.\", \"would you rather\", \"bet you can't\", \"which one "
              "shocked you more\", a soft or open question (\"what do you think?\", \"let me know\"), a generic "
              "ask (\"Did you guess that?\", \"Comment yes or no\"), \"like and subscribe\" or \"follow for more\"")
# What both judges are asked about the last line. They used to be asked for "one clear call to action", so plain
# endings, which the writer is told to write, were marked 4 for having no ask, and the advice was often the banned
# "Comment yes or no" (Short 128 stopped for it after two rewrites; 121 and 126 lost a rewrite to it).
ENDING_ASK = ("does the LAST line close the Short well? It should be " + CTA_RULE + " A plain statement that lands the "
              "answer, or what it means, is a complete ending: never mark it down for having no call to action, "
              "question or comment ask. Give 5 or less only when the line leaves the answer hanging, brings in "
              "something new that it doesn't explain, contradicts the line before, or is a joke or an order; and 4 "
              "for " + CTA_BANNED + ". If you suggest a better last line, make it a plain sentence that lands the "
              "answer, never one of those")
# "Comment HOLD or FALL APART." / "Hold or fall apart? Comment which." : two short picks to type back
BINARY_ASK = re.compile(r"^(comment|vote|type|drop)\s+(?:\S+\s+){0,3}?\S+\s+or\s+(?:\S+\s*){1,4}[.!]*$", re.I)
BINARY_Q = re.compile(r"\bor\b[^?]{0,40}\?\s*(comment|vote|type|drop)\b", re.I)
CHALLENGE = re.compile(r"^(i )?bet you\b|^try (to|and)\b|^think you can\b|^can you (guess|name|beat|figure|spot|work)\b|"
                       r"^could you (guess|name|beat|figure|spot|work)\b|^guess (how|what|which|why|who|where|when)\b|"
                       r"^name (one|a|the|any)\b|^first (one|person) to\b", re.I)


def binary_picks(text):
    """The two picks of a "Comment HOLD or FALL APART." ending (["HOLD", "FALL APART"]), or []."""
    t = _t(text)
    m = re.match(r"^(?:comment|vote|type|drop)\s+(.+?)\s+or\s+(.+?)[.!?]*$", t, re.I)
    if not m or not BINARY_ASK.match(t):
        return []
    return [" ".join(m.group(1).split()), " ".join(m.group(2).split())]


def _stem(w):
    return re.sub(r"(ing|ed|es|s)$", "", w.lower())[:5]


def picks_unset(lines):
    """The picks of a binary ending that nothing before it sets up (Grok's tenth directive, 2026-12-10: the asteroid
    sample ended "Comment NAP or WATCH." though the script never talked about napping or watching). A pick is set up
    when one of its words (4+ letters, or any short word) was said earlier."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    if len(lines) < 2:
        return []
    said = {_stem(w) for w in re.findall(r"[A-Za-z']+", " ".join(_t(ln.get("text")) for ln in lines[:-1]))}
    out = []
    for pick in binary_picks(lines[-1].get("text")):
        words = [w for w in re.findall(r"[A-Za-z']+", pick) if len(w) >= 3] or re.findall(r"[A-Za-z']+", pick)
        if words and not any(_stem(w) in said for w in words):
            out.append(pick)
    return out


def tease_asks(text):
    """True when a series tease also asks the viewer to comment or guess, in real words (not a lone "Guess.")."""
    t = _t(text)
    return bool(ASKS.search(t)) and not LONE_ASK.search(t)


# The rule's own example "How many did you guess? Comment it" was turned down by this code (test Short 111, 2026-12-19:
# all three script versions ended like this, were capped at 4/10 and the Short was binned; Short 110 lost a rewrite to
# it). A question about the viewer's own guess, then what to comment, is a direct guess ask.
GUESS_THEN_COMMENT = re.compile(r"^[^.!?]*\byou(r)?\b[^.!?]*\b(guess(ed)?|expect(ed)?)\b[^.!?]*\?\s*comment "
                                r"(it|which|yes or no|your (guess|number|answer))[.!]*$", re.I)


def cta_type(text):
    """"comment", "overunder", "series", "binary", "challenge" or None for a last line."""
    t = _t(text)
    low = t.lower()
    if not t:
        return None
    if re.search(r"\bpart\s*(2|two|ii|3|three)\b|\bnext (short|time|episode|up)\b|\bcoming next\b|\bin the next one\b",
                 low):
        return "series"
    if re.search(r"\bover or under\b|\bhigher or lower\b|\bmore or less\b", low):
        return "overunder"
    if BINARY_ASK.match(t) or BINARY_Q.search(t):
        return "binary"
    if re.match(r"guess (how|what|which|why|who|where|when)\b", low):
        return "comment"                            # "Guess how tall it gets. Comment below." is a direct guess
    if CHALLENGE.search(t):
        return "challenge"
    if re.match(r"(comment|type|drop)\b", low) or re.search(r"\bin the comments\b|\bcomment (your|a|the|if|below|\d)",
                                                            low):
        return "comment"
    if GUESS_THEN_COMMENT.match(t):
        return "comment"
    if NATURAL_END.match(t):
        return "natural"
    if LOOP_END.match(t) and not re.match(r"(comment|type|drop|vote|like|subscribe|follow)\b", low):
        return "loop"
    if t.endswith("?") and re.search(r"\b(would you|which would|do you|could you|will you|are you|which one|"
                                     r"you rather|your pick|you'd)\b", low) and re.search(r"\bor\b", low):
        return "binary"
    from studio import writer
    if writer.on() and writer.lands(t):            # the new writer ends on a plain statement that lands the answer
        return "loop"
    return None


def cta_problems(text):
    """Problems with the CTA line: [] when it is one of Connor's four types, specific and short."""
    t = _t(text)
    low = t.lower()
    probs = [f"generic call to action \"{g}\"" for g in GENERIC_CTA if g in low]
    kind = cta_type(t)
    if not kind or kind not in ALLOWED_CTA:
        probs.append("the last line must be an ending or a CTA, " + CTA_RULE + "; never " + CTA_BANNED)
    elif kind == "binary" and (re.search(r"\bwould you rather\b", low) or not ASKS.search(t)):
        probs.append("a binary choice must ask for a comment with two short picks the viewer can type back "
                     "(\"Comment HOLD or FALL APART\"), never \"would you rather\"")
    elif kind == "series" and not tease_asks(t):
        probs.append("a Part 2 tease alone isn't enough: it must also ask for a guess in real words (\"...comment "
                     "your guess\"), not a lone \"Guess.\"")
    elif kind == "natural" and VAGUE_OBJECT.search(t):
        probs.append("\"Did you guess that?\" says nothing: name what was surprising (\"Would you have guessed a "
                     "cloud outweighs 7,000 people?\") or end on the answer itself")
    elif kind == "comment" and not (re.search(r"\d", t) or re.search(r"[\"“'‘][^\"”'’]+[\"”'’]", t) or
                                    re.search(r"\b(if|your guess|guess|guessed|yes or no|which)\b", low) or
                                    GUESS_THEN_COMMENT.match(t)):
        probs.append("the comment challenge must say exactly what to comment (a number, a word, or \"if...\")")
    if len(t.split()) > CTA_MAX_WORDS:
        probs.append(f"the CTA is {len(t.split())} words; keep it under {CTA_MAX_WORDS} so it's clear at a glance")
    return probs


def comment_challenge(number):
    return f"Comment {number} if this surprised you."


ANSWER_INPUT = {"your", "during", "in", "over", "for", "after", "within", "every", "per", "each", "those", "same"}


def answer_in_hook(lines, hook=None):
    """The payoff's answer as the hook already says it, else "". Short 113 opened on "Could you sleep through five
    sunrises on the space station?" and its payoff was "That's about five sunrises". A number in the payoff that
    restates an input ("during your eight hours", "every 90 minutes") isn't the answer; the others are."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    if not lines:
        return ""
    head = _t(hook if hook is not None else lines[0].get("text"))
    pay = next((ln for ln in lines[1:] if str(ln.get("beat") or "") == "payoff"), None)
    if not head or pay is None:
        return ""
    said = heard(head)
    toks = re.findall(r"[A-Za-z']+|\d[\d,]*(?:\.\d+)?", _t(pay.get("text")))
    for k, tok in enumerate(toks):
        vals = heard(tok)
        if not vals or (tok.isalpha() and tok.lower() not in WORD_NUM):
            continue
        if ANSWER_INPUT & {w.lower() for w in toks[max(0, k - 3):k]}:
            continue                                  # an input said again, not the answer
        if any(is_heard(v, said) for v, _ in vals):
            return tok
    return ""


def primary_number(lines):
    """The Short's one big number: the payoff line's, else the hook's, else the last worked-out one."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    for beat in ("payoff", "hook"):
        for ln in lines:
            if str(ln.get("beat") or "") == beat and numbers(ln.get("text")):
                return numbers(ln["text"])[0]
    for ln in reversed(lines[:-1]):
        if numbers(ln.get("text")):
            return numbers(ln["text"])[0]
    return None


GUESS_ASK = re.compile(r"\bguess(es|ed)?\b|\bhigher or lower\b|\bover or under\b|\bhow (many|much|far|long|big)\b", re.I)


def asks_given(lines):
    """The number the last line asks viewers to guess when the Short already said it ("Did you guess higher or lower
    than 560,000 km?" after "That's about 560,000 km"), else ""."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    if len(lines) < 2:
        return ""
    last = _t(lines[-1].get("text"))
    if not GUESS_ASK.search(last):
        return ""
    said = " ".join(_t(ln.get("text")) for ln in lines[:-1])
    heard_before = heard(said)
    for v, shown in _screen_values(last):
        if (v > SMALL or "." in shown) and is_heard(v, heard_before):
            return shown
    return ""


def fix_cta(draft):
    """A draft whose last line isn't a clear CTA gets a comment challenge on its own big number (free). Returns
    (draft, note or "")."""
    lines = draft.get("lines") or []
    if not on() or len(lines) < 3:
        return draft, ""
    last = lines[-1]
    given = asks_given(lines)
    if given:
        new = build_cta(lines)
        if new and not cta_problems(new):
            return swap_cta(draft, new), (f"the ending \"{_t(last.get('text'))[:80]}\" asked viewers to guess {given}, "
                                          f"which the Short already said: now \"{new}\"")
    unset = picks_unset(lines)
    if unset:
        new = build_cta(lines)
        if new and not cta_problems(new):
            return swap_cta(draft, new), (f"the ending \"{_t(last.get('text'))[:80]}\" offered "
                                          f"{' and '.join(unset)}, which the Short never set up: now \"{new}\"")
    if not cta_problems(last.get("text")):
        return draft, ""
    text = _t(last.get("text"))
    if cta_type(text) == "series" and not tease_asks(text):
        base = re.sub(r"[.!?,]\s*(guess|comment|vote)[.!?]*$", "", text, flags=re.I).rstrip(" .!")
        new = base + ". Comment your guess."
        if not cta_problems(new):
            return swap_cta(draft, new), (f"the Part 2 tease \"{text[:80]}\" didn't ask for a comment: now \"{new}\"")
    new = build_cta(lines)
    if not new:
        return draft, ""
    return swap_cta(draft, new), (f"the last line \"{_t(last.get('text'))[:80]}\" wasn't one of the CTA types: "
                                  f"now \"{new}\"")


EXCLAIM_MAX = 1                      # "!" in a whole Short, and only on the peak (fifth directive, 2026-12-10)


def _no_bang(text):
    t = re.sub(r"\?!+|!+\?", "?", str(text or ""))
    return re.sub(r"!+", ".", t)


SEMI = re.compile(r"(?<=[A-Za-z0-9'\u2019%)])\s*;\s+([a-z])?")


def _no_semi(text):
    return SEMI.sub(lambda m: ". " + (m.group(1).upper() if m.group(1) else ""), str(text or ""))


def no_semicolons(draft):
    """Grok's fourteenth round (2026-12-12): the sun-yell sample said "It's 93 million miles; sound travels 761 miles
    an hour" and "It yells as you're born; kindergarten's still silent": a semicolon is written, not spoken. Every
    one becomes a full stop (two short spoken sentences, a natural pause between them). Free, no Claude call.
    Returns (draft, note or "")."""
    lines = draft.get("lines") or [] if isinstance(draft, dict) else []
    if not on() or not lines:
        return draft, ""
    n = sum(len(SEMI.findall(str(ln.get("text") or ""))) for ln in lines if isinstance(ln, dict))
    if not n:
        return draft, ""
    new = [dict(ln, text=_no_semi(ln.get("text"))) if isinstance(ln, dict) else ln for ln in lines]
    return dict(draft, lines=new), f"{n} semicolon(s) turned into full stops (said as two sentences)"


def calm(draft):
    """At most one "!" in the Short, kept only on the payoff (the peak); every other one becomes a full stop
    (the Rhode Island sample had "A second copy of everyone fits too!" and "...more than twice!", which the
    reviewer called forced). Free, no Claude call. Returns (draft, note or "")."""
    lines = draft.get("lines") or [] if isinstance(draft, dict) else []
    if not on() or not lines:
        return draft, ""
    bangs = sum(str(ln.get("text") or "").count("!") for ln in lines if isinstance(ln, dict))
    bangs += sum(str(h).count("!") for h in draft.get("hooks") or [])
    if not bangs:
        return draft, ""
    keep = next((i for i, ln in enumerate(lines[:-1]) if isinstance(ln, dict)
                 and str(ln.get("beat") or "") == "payoff" and "!" in str(ln.get("text") or "")), None)
    new_lines = []
    for i, ln in enumerate(lines):
        if not isinstance(ln, dict):
            new_lines.append(ln)
            continue
        t = str(ln.get("text") or "")
        if i == keep:
            t = re.sub(r"!!+", "!", t)
            first = t.find("!")
            t = t[:first + 1] + _no_bang(t[first + 1:]) if first >= 0 else t
        else:
            t = _no_bang(t)
        new_lines.append(dict(ln, text=t))
    out = dict(draft, lines=new_lines, hooks=[_no_bang(h) for h in draft.get("hooks") or []])
    left = 1 if keep is not None else 0
    if bangs <= left:
        return draft, ""
    return out, f"{bangs} exclamation marks cut to {left} (only the peak gets one)"


def swap_cta(draft, new):
    """The draft with its last line replaced by the CTA `new`."""
    d = dict(draft, lines=[dict(ln) for ln in draft.get("lines") or []])
    d["lines"][-1] = dict(d["lines"][-1], text=new, facts=["general"], beat="loop",
                          visual="end card: the answer and the CTA")
    return d


# A specific ending made by the code from the Short's own numbers (gaps review 2026-12-04: the judge kept scoring
# endings 6/10 as "generic", and "Comment 14.8 if this surprised you" was the generic one). Two of the Short's own
# numbers, with their units, become a binary choice; one number becomes a comment challenge with a stake.
NOT_UNIT = {"and", "or", "of", "the", "a", "an", "to", "is", "are", "was", "were", "in", "on", "at", "for", "it",
            "that", "which", "so", "but", "if", "than", "as", "by", "from", "with", "you", "your", "this"}


def number_phrase(text, num):
    """"1,670 km" for num "1670" in "Earth spins 1,670 km an hour": the number as written plus its unit word."""
    # the unit word never stops inside a contraction: "122 wouldn't" has no unit, not "wouldn" (2026-12-11, the
    # Neptune draft's ending came out "Did you guess higher or lower than 122 wouldn?")
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)(\s*%|\s+[A-Za-z][\w/-]*(?![\w'\u2019]))?", str(text or "")):
        if m[1].replace(",", "") != str(num):
            continue
        unit = (m[2] or "").strip()
        if unit.lower().strip(".,?!") in NOT_UNIT:
            unit = ""
        shown = _fmt_num(m[1].replace(",", ""))
        return (shown + ("%" if unit == "%" else " " + unit.strip(".,?!;:") if unit else "")).strip()
    return _fmt_num(num)


def build_cta(lines):
    """A specific CTA line from the Short's own numbers, or None when it has no number to build on."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    body = lines[:-1] if len(lines) > 1 else lines
    main = primary_number(lines)
    if not main:
        return None
    a = next((number_phrase(ln.get("text"), main) for ln in body if main in numbers(ln.get("text"))), _fmt_num(main))
    # Not "Which one shocked you more, A or B?": the critic scored it 4-5/10 ("vague") on every Short that got it
    # (2026-12-05: 3 of the 5 Shorts after the gaps review), so it cost the rewrite it was meant to save. Not "Did
    # you guess higher or lower than 560,000 km?" either: the Starship sample (2026-12-10) asked viewers to guess a
    # number it had just given away. An A-or-B reaction to the answer itself (Grok's seventh directive).
    # Not "1,000: no way, or knew it? Comment which." either: Grok's twelfth directive (2026-12-11) called it clunky;
    # a CTA must be clean and easy to say. The number stays in the Short; the ending just asks for the reaction.
    return "Was that more or less than you guessed? Comment which." if a else None


YEAR_WORDS = ("ad", "ce", "bc", "bce")


def commas(text, label=""):
    """On-screen text with thousands separators: "375000" -> "375,000", "3600 m" -> "3,600 m" (the LEGO sample,
    2026-12-08). A year stays as it is ("1969", "in 2023"): a whole number from 1000 to 2100 with no unit, a year
    word after it, or "year" in its label. So does a decade ("1970s": Short 124 showed "1,970s")."""
    s = str(text if text is not None else "")

    def one(m):
        n, after = m.group(1), s[m.end():]
        if "." in n:
            whole, dec = n.split(".", 1)
        else:
            whole, dec = n, ""
        if len(whole) < 4:
            return n
        unit = re.match(r"\s*([A-Za-z%°]+)", after)
        unit = unit.group(1).lower() if unit else ""
        if len(whole) == 4 and not dec and whole[3] == "0" and 1000 <= int(whole) <= 2100 and \
                re.match(r"['\u2019]?s\b", after):
            return n
        if len(whole) == 4 and not dec and 1000 <= int(whole) <= 2100 and (
                not unit or unit in YEAR_WORDS or "year" in str(label).lower()):
            return n
        return f"{int(whole):,}" + (("." + dec) if dec else "")
    return re.sub(r"(?<![\d,.])(\d+(?:\.\d+)?)(?![\d,])", one, s)


def no_comma_numbers(texts):
    """[text] of on-screen numbers still missing their commas (a backstop check after commas())."""
    out = []
    for t in texts or []:
        for x in re.findall(r"(?<![\d,.])\d{4,}(?![\d,])", str(t or "")):
            if commas(x) != x and commas(str(t)) != str(t):
                out.append(x)
    return out


# The kind of unit a number on screen is in, so the screen can be checked against the narration ("about two
# miles" was said while "3,600 m" was shown in the LEGO sample).
UNIT_KINDS = {"length": r"m|meters?|metres?|km|kilometers?|kilometres?|miles?|mi|ft|feet|foot|inch(?:es)?|in|cm|mm|yards?|yd",
              "mass": r"kg|kilograms?|g|grams?|lbs?|pounds?|tons?|tonnes?|ounces?|oz",
              "speed": r"km/h|kph|mph|m/s"}


UNIT_SAME = {"lbs": "lb", "pound": "lb", "pounds": "lb", "meter": "m", "meters": "m", "metre": "m", "metres": "m",
             "kilometer": "km", "kilometers": "km", "kilometre": "km", "kilometres": "km", "mile": "mi",
             "miles": "mi", "feet": "ft", "foot": "ft", "inch": "in", "inches": "in", "yard": "yd", "yards": "yd",
             "kilogram": "kg", "kilograms": "kg", "gram": "g", "grams": "g", "ounce": "oz", "ounces": "oz",
             "tons": "ton", "tonne": "ton", "tonnes": "ton", "kph": "km/h"}


def _unit_name(u):
    u = _t(u).lower().strip(".,")
    return UNIT_SAME.get(u, u)


def _unit_kind(u):
    u = _t(u).lower().strip(".,")
    for kind, pat in UNIT_KINDS.items():
        if re.fullmatch(pat, u):
            return kind
    return None


def screen_unit_mismatch(line, scene):
    """A note when a scene's number is in a different unit from the one its line says out loud (same kind of
    thing: "two miles" said, "3,600 m" shown), else ""."""
    if not isinstance(scene, dict):
        return ""
    shown = _t(scene.get("unit"))
    if not shown:
        m = re.search(r"\d[\d,.]*\s*([A-Za-z/]+)", _t(scene.get("value")))
        shown = m.group(1) if m else ""
    kind = _unit_kind(shown)
    if not kind:
        return ""
    said = [w for w in re.findall(r"[A-Za-z/]+", _t(line)) if _unit_kind(w) == kind]
    if said and not any(_unit_name(w) == _unit_name(shown) for w in said):
        return f"the screen shows {shown} but the narration says {said[0]}: show the number the viewer hears"
    return ""


SAID_CLOSE = 0.05                   # a number on screen within 5% of one the line says is shown as the one said


PCT_SAID = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(?:%|per\s*cent\b)", re.I)


def _said_numbers(line):
    """[(as written, value, said as a percent)] for each number the line says."""
    t = _t(line)
    pct = {m.start(1) for m in PCT_SAID.finditer(t)}
    out = []
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", t):
        try:
            out.append((m.group(0), float(m.group(0).replace(",", "")), m.start() in pct))
        except ValueError:
            pass
    return out


def _said_form(shown, said, shown_pct=False):
    """(as written, as a percent) for the number the line says that `shown` stands for, rounded or as a fraction
    (0.313 on screen, "31 percent" said); None when the line says it exactly or says nothing close."""
    cands = []
    for x, v, pct in said:
        if abs(v - shown) < 1e-9:
            return None                             # the screen already shows what is said
        if v and abs(v - shown) / abs(v) <= SAID_CLOSE:
            cands.append((abs(v - shown) / abs(v), x, False))
        if pct and not shown_pct and abs(v / 100 - shown) / (v / 100 or 1) <= SAID_CLOSE:
            cands.append((abs(v / 100 - shown) / (v / 100 or 1), x, True))
    if not cands:
        return None
    _, x, frac = min(cands)
    return x, frac


def said_number(line, scene):
    """The scene with its big number swapped for the one its line says out loud when the two are the same thing
    rounded (the Earth sample, 2026-12-10: the voice said 30 km/s, the screen showed "29.78 km/s, exact") or the
    same share written as a fraction (the Saturn sample, 2026-12-10: the voice said "31 percent", the screen showed
    0.313 and the working "1 - 0.687 = 0.313"), plus a note; else (scene, ""). A "number" scene gets the said
    number; an "equation" whose result the line says another way becomes a "number" card with the said form (the
    viewer sees what they hear, not the sum). A number the line doesn't round to stays as it is."""
    if not isinstance(scene, dict) or scene.get("type") not in ("number", "equation"):
        return scene, ""
    eq = scene.get("type") == "equation"
    val = _t(scene.get("right" if eq else "value"))
    m = re.search(r"\d[\d,]*(?:\.\d+)?", val)
    if not m:
        return scene, ""
    try:
        shown = float(m.group(0).replace(",", ""))
    except ValueError:
        return scene, ""
    shown_pct = bool(re.match(r"\s*(%|per\s*cent\b)", val[m.end():], re.I))
    said = _said_numbers(line)
    if not said:
        return scene, ""
    form = _said_form(shown, said, shown_pct)
    if not form:
        return scene, ""
    x, frac = form
    lab = _t(scene.get("label"))
    if frac:
        new_val = x + "%"
        lab = " ".join(re.sub(r"[≈~=]?\s*(about\s+)?\d[\d,.]*\s*(%|per\s*cent)", "", lab, flags=re.I).split())
    else:
        new_val = val[:m.start()] + x + val[m.end():]
    if eq:
        new = {k: v for k, v in scene.items() if k not in ("left", "right")}
        new.update(type="number", value=new_val, label=lab)
        if frac:
            new.pop("unit", None)
        note = f"showed the working \"{_t(scene.get('left'))} = {val}\" while the voice says {x}" + \
            ("%" if frac else "") + f": now {new_val}"
    else:
        new = dict(scene, value=new_val, label=lab)
        if frac:
            new.pop("unit", None)
        note = f"showed {m.group(0)} while the voice says {x}" + ("%" if frac else "") + f": now {new_val}"
    if re.search(r"\bexact(ly)?\b", _t(new.get("label")), re.I):
        new["label"] = " ".join(re.sub(r"\bexact(ly)?\b[,:]?", "", new["label"], flags=re.I).split()).strip(" ,;:") \
            or "about"
    return new, note


# ---------- the screen shows only what the voice says (fifth directive, 2026-12-10) ----------
# The Rhode Island sample showed "8.18 billion × 0.125 m² ≈ 395 sq mi", bars of 1,034 / 395 / 395 sq mi, the label
# "≈2.6× tight, ≈2.2× roomier" and "2+ ×" on the end card, and the voice said none of them. Connor (2026-12-10,
# fix 1): a number reaches the screen only once the narrator has said it, in this line or an earlier one. The
# working stays in "calcs" (checked, and kept in the Short's notes), never on screen. This replaces the third
# directive's "the screen shows the sum, the voice says only the answer".

WORD_NUM = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
            "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
            "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
            "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000,
            "dozen": 12}
MULTIPLE = {"twice": 2, "double": 2, "doubled": 2, "triple": 3, "tripled": 3, "half": 0.5, "halves": 0.5,
            "quarter": 0.25, "third": 1 / 3}
SCALE_WORDS = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
QUALIFIER = r"(?:more than|over|under|less than|almost|nearly|about|roughly|around|at least|just over|just under)"
HEARD_WORD = re.compile(r"\b(?:(" + QUALIFIER + r")\s+)?(" + "|".join(sorted(set(WORD_NUM) | set(MULTIPLE),
                                                                          key=len, reverse=True)) + r")\b", re.I)
HEARD_DIGITS = re.compile(r"(\d[\d,]*(?:\.\d+)?)(?:\s*(thousand|million|billion|trillion)\b)?(\s*(?:%|per\s*cent\b))?",
                          re.I)


DECADES = {w: 1900 + 10 * i for i, w in enumerate(
    "twenties thirties forties fifties sixties seventies eighties nineties".split(), 2)}
DECADE_WORD = re.compile(r"\b(" + "|".join(DECADES) + r")\b", re.I)


def decades(text):
    """[1970.0] for a line that says "seventies": the screen may show it as "1970s" (Short 124 failed for it)."""
    return [float(DECADES[m.group(1).lower()]) for m in DECADE_WORD.finditer(_t(text))]


def heard(text):
    """[(value, phrase)] for every number a line says: digits (with "billion" and the like applied, and kept as
    written too), percents (also as a share), number words and multiples ("twice", "half"). phrase is the
    multiple or qualified word as said ("more than twice") when the number was said in words, else ""."""
    t = _t(text)
    out = []
    for m in HEARD_DIGITS.finditer(t):
        try:
            v = float(m.group(1).replace(",", ""))
        except ValueError:
            continue
        out.append((v, ""))
        if m.group(2):
            out.append((v * SCALE_WORDS[m.group(2).lower()], ""))
        if m.group(3):
            out.append((v / 100, ""))
    # "a billion joules", "a million years", "one thousand": the lightning sample (2026-12-10) said "a billion
    # joules", which wasn't heard, so the billion came off the screen and the last counter stayed up
    for m in re.finditer(r"\b(a|an|one)\s+(hundred|thousand|million|billion|trillion)\b", t, re.I):
        w = m.group(2).lower()
        out.append((SCALE_WORDS.get(w, 100.0), ""))
    # upgrade 4: "a kilometer wide", "each cubic meter", "per liter" say one of that unit (a drawing's "1 km" side)
    if re.search(r"\b(a|an|one|each|every|per)\s+(?:(?:cubic|square)\s+)?(?:kilo|centi|milli)?(?:met(?:er|re)|mile|foot|"
                 r"inch|lit(?:er|re)|gram|pound|ton(?:ne)?|second|minute|hour|day|week|year|yard)s?\b", t, re.I):
        out.append((1.0, ""))
    for m in HEARD_WORD.finditer(t):
        w = m.group(2).lower()
        if w in MULTIPLE:
            v, phrase = MULTIPLE[w], " ".join(x for x in (m.group(1), m.group(2)) if x)
        else:
            v, phrase = WORD_NUM[w], (f"{m.group(1)} {m.group(2)}" if m.group(1) else "")
            nxt = re.match(r"\s*(hundred|thousand|million|billion|trillion)\b", t[m.end():], re.I)
            if nxt:
                out.append((v * SCALE_WORDS.get(nxt.group(1).lower(), 100.0), ""))
        out.append((float(v), phrase))
        if w == "half":
            out.append((50.0, ""))                  # "half" stands for 50% as well
    return out + [(v, "") for v in decades(t)]


SMALL_NUM = {w: v for w, v in WORD_NUM.items() if v < 100 and w != "dozen"}
SPELLED = re.compile(r"\b(?:" + "|".join(sorted(list(SMALL_NUM) + ["hundred"] + list(SCALE_WORDS), key=len, reverse=True)) +
                     r")\b(?:(?:[\s-]+|\s+and\s+)(?:" + "|".join(sorted(list(SMALL_NUM) + ["hundred", "point"] +
                                                                   list(SCALE_WORDS), key=len, reverse=True)) +
                     r")\b)+", re.I)


def spelled(text):
    """[(value, "")] for each number of several words, read whole: "twenty-five thousand" is 25,000, "one point five
    million" 1,500,000. (heard() reads them word by word, plus one word and its scale.)"""
    out = []
    for m in SPELLED.finditer(_t(text)):
        total, part, dec = 0.0, 0.0, None
        for w in re.findall(r"[a-z]+", m.group(0).lower()):
            if w == "and":
                continue
            if w == "point":
                dec = 1
            elif w in SCALE_WORDS:
                total, part, dec = total + (part or 1) * SCALE_WORDS[w], 0.0, None
            elif w == "hundred":
                part = (part or 1) * 100
            elif dec:
                part, dec = part + SMALL_NUM[w] / 10 ** dec, dec + 1
            else:
                part += SMALL_NUM[w]
        out.append((round(total + part, 6), ""))
    return out


def is_heard(value, said):
    """True when the number `value` (a float) is one of the heard [(value, phrase)], within SAID_CLOSE."""
    for v, _ in said:
        if abs(v - value) < 1e-9 or (v and abs(v - value) / abs(v) <= SAID_CLOSE):
            return True
    return False


SCREEN_NUM = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?(?:\s*(?:thousand|million|billion|trillion)\b)?", re.I)


def _screen_values(text):
    """[(value, as written)] for each number a piece of screen text shows ("8.18 billion" -> 8.18e9)."""
    out = []
    for m in SCREEN_NUM.finditer(_t(text)):
        num = re.match(r"[-+]?\d[\d,]*(?:\.\d+)?", m.group(0)).group(0)
        try:
            v = abs(float(num.replace(",", "")))
        except ValueError:
            continue
        sc = re.search(r"(thousand|million|billion|trillion)", m.group(0), re.I)
        out.append((v * SCALE_WORDS[sc.group(1).lower()] if sc else v, m.group(0)))
    return out


def _text_heard(text, said):
    """The text with every comma-separated part that shows a number nobody said removed ("≈2.6× tight, ≈2.2×
    roomier" -> ""); text without numbers is kept."""
    # a thousands comma ("36,000 ft") is not a break between parts (it took "air at 36,000 ft" off the screen)
    parts = [p for p in re.split(r"\s*;\s*|\s*,(?!\d{3}\b)\s*|(?<!\d),\s*", _t(text)) if p]
    keep = [p for p in parts if all(is_heard(v, said) for v, _ in _screen_values(p))]
    return ", ".join(keep) if len(keep) != len(parts) else _t(text)


def _said_phrase(value, line_said):
    """The words the narrator used for `value` when said as a multiple or with a qualifier ("more than twice"),
    else ""."""
    for v, phrase in line_said:
        if phrase and (abs(v - value) < 1e-9 or (v and abs(v - value) / abs(v) <= SAID_CLOSE)):
            return phrase
    return ""


def spoken_scale(line, scene):
    """The scene with a big number written the way the voice says it: "93 million", not "93,000,000", when the line says
    "93 million miles" (Short 85, 2026-12-21, had both on screen at once)."""
    if not isinstance(scene, dict):
        return scene
    said = [(float(m.group(1).replace(",", "")) * SCALE_WORDS[m.group(2).lower()], f"{m.group(1)} {m.group(2).lower()}")
            for m in HEARD_DIGITS.finditer(_t(line)) if m.group(2)]
    said += [(SCALE_WORDS[m.group(1).lower()], f"1 {m.group(1).lower()}")         # "a billion" (Short 116)
             for m in re.finditer(r"\b(?:an?|one)\s+(million|billion|trillion)\b", _t(line), re.I)]
    sc = dict(scene)
    for f in ("value", "right"):
        for v, written in _screen_values(sc.get(f)) if said and isinstance(sc.get(f), (str, int, float)) else []:
            words = next((w for x, w in said if abs(x - v) < 1e-6 * x), None)
            if words and not re.search(r"[a-z]", written, re.I):
                sc[f] = _t(sc[f]).replace(written.strip(), words, 1)
    return sc


def times_unit(unit):
    """Are these bars "so many times" something? "times", "x", and "times as far" (Short 133: "1 times as far" was shown,
    with bars that made 173 times look like 8)."""
    return re.match(r"(?:times|x)(?:\s|$)", _t(unit).lower()) is not None


_ONE = {"feet": "foot", "people": "person", "men": "man", "women": "woman", "children": "child", "lives": "life",
        "leaves": "leaf", "halves": "half", "teeth": "tooth", "mice": "mouse"}
_NOT_PLURAL = {"times", "celsius", "always", "species", "series", "news", "hertz", "gas", "lens", "canvas", "perhaps"}


def unit_for(value, unit):
    """The unit as it reads after this value: "8 trips (about)" but "1 trip (about)" (Short 139, 2026-12-29: the card said
    "1 trips"). Only the thing counted changes: "school buses" -> "school bus", "miles per hour" -> "mile per hour"."""
    unit = _t(unit)
    try:
        if float(str(value).replace(",", "")) != 1:
            return unit
    except (TypeError, ValueError):
        return unit
    m = re.match(r"[A-Za-z][A-Za-z-]*(?: (?!(?:per|of|a|an|to|in|on|from|at|for|as|with|and|or|away|across|long|wide|tall|high|"
                 r"deep|farther|further)\b)[A-Za-z][A-Za-z-]*)*", unit)
    if not m:
        return unit
    head, _, last = m.group(0).rpartition(" ")
    low = last.lower()
    if low in _ONE:
        one = _ONE[low]
    elif low in _NOT_PLURAL or len(low) < 4 or not low.endswith("s") or low.endswith(("ss", "us", "is")):
        return unit
    elif low.endswith("ies") and len(low) > 5:
        one = last[:-3] + "y"
    elif low.endswith(("ches", "shes", "sses", "xes", "buses")):
        one = last[:-2]
    else:
        one = last[:-1]
    return f"{head} {one}".strip() + unit[m.end():]


def heard_only(line, scene, before=""):
    """(scene, notes): the scene with every number the narrator hasn't said yet (in `line` or in `before`, the
    lines already heard) taken off the screen. A number card or equation whose answer isn't said becomes a plain
    picture (a "headline" scene: in the HUD look that is the picture alone); an equation whose answer is said but
    whose working isn't shows the answer alone; bars keep their lengths but hide values nobody said; labels lose
    the parts with unsaid numbers. A number said as a multiple ("more than twice") is shown in those words."""
    if not isinstance(scene, dict):
        return scene, []
    said = heard(f"{_t(before)} {_t(line)}")
    line_said = heard(line)
    t = scene.get("type")
    notes = []
    sc = dict(scene)

    def plain(what):
        notes.append(f"took {what} off the screen: the voice never says it")
        new = {k: v for k, v in sc.items() if k not in ("value", "unit", "left", "right", "items", "label",
                                                       "from", "to", "count_from")}
        new.update(type="headline", text=" ".join(_t(line).split()[:9]) or "…",   # the line's own words: all said
                   no_carry=True)            # and no earlier counter stays up over it (the lightning sample)
        return new

    if t == "number":
        vals = _screen_values(sc.get("value"))
        if not vals:
            return sc, notes
        v = vals[0][0]
        if not is_heard(v, said):
            return plain(f"\"{_t(sc.get('value'))} {_t(sc.get('unit'))}\"".replace(" \"", "\"")), notes
        phrase = _said_phrase(v, line_said)
        if phrase and not any(abs(x - v) < 1e-9 and not p for x, p in line_said):
            notes.append(f"showed \"{_t(sc.get('value'))} {_t(sc.get('unit'))}\" while the voice says \"{phrase}\"")
            sc.update(value=phrase[:1].upper() + phrase[1:], unit="")
            sc.pop("count_from", None)
    elif t == "equation":
        right = _screen_values(sc.get("right"))
        if not right or not is_heard(right[0][0], said):
            return plain(f"the working \"{_t(sc.get('left'))} = {_t(sc.get('right'))}\""), notes
        if not all(is_heard(v, said) for v, _ in _screen_values(sc.get("left"))):
            notes.append(f"took the working \"{_t(sc.get('left'))}\" off the screen: the voice never says it")
            m = re.match(r"\s*[≈~=]?\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*(.*)$", _t(sc.get("right")))
            sc = {k: v for k, v in sc.items() if k not in ("left", "right")}
            sc.update(type="number", value=m.group(1) if m else _t(scene.get("right")),
                      unit=(m.group(2) if m else "")[:20])
    elif t == "count":
        vals = _screen_values(sc.get("value"))
        if not vals or not is_heard(vals[0][0], said):
            return plain(f"the count \"{_t(sc.get('value'))}\""), notes
    elif t == "crowd":
        vals = _screen_values(sc.get("value"))
        if not vals or not is_heard(vals[0][0], said):
            return plain(f"the crowd \"{_t(sc.get('value'))}\""), notes
    elif t == "shape":
        # the size must be said; a number about it that nobody says comes off, the shape stays
        side = _screen_values(sc.get("side"))
        if side and not all(is_heard(v, said) for v, _ in side):
            return plain(f"the shape \"{_t(sc.get('side'))}\""), notes
        vals = _screen_values(sc.get("value"))
        if vals and not all(is_heard(v, said) for v, _ in vals):
            notes.append(f"took \"{_t(sc.get('value'))}\" off the shape diagram: the voice never says it")
            sc = dict(sc, value="")
        from studio import edit
        vol = edit.cube_volume(sc.get("side")) if str(sc.get("shape") or "cube").lower() == "cube" else None
        if vol and is_heard(vol[0], said):            # upgrade 4: "fills a billion of them" -> "1 billion m³"
            sc = dict(sc, volume=vol[1])
    elif t == "journey":
        from studio import journey
        new, dropped = journey.heard(sc, line, line_said)
        if not new:
            return plain("the distance diagram"), notes
        sc, notes = new, notes + dropped
    elif t == "inside":
        # the cube's size and what fills it must be said (upgrade 4); an unsaid amount comes off, the drawing stays
        side = _screen_values(sc.get("side"))
        if side and not all(is_heard(v, said) for v, _ in side):
            return plain(f"the drawing \"{_t(sc.get('side'))}\""), notes
        vals = _screen_values(sc.get("value"))
        if vals and not all(is_heard(v, said) for v, _ in vals):
            notes.append(f"took \"{_t(sc.get('value'))}\" off the drawing: the voice never says it")
            sc = dict(sc, value="")
    elif t == "forces":
        # the arrows need no number; a number shown with them must be said, else it comes off
        vals = _screen_values(sc.get("value"))
        if vals and not all(is_heard(v, said) for v, _ in vals):
            notes.append(f"took \"{_t(sc.get('value'))}\" off the forces diagram: the voice never says it")
            sc = dict(sc, value="")
    elif t in ("temperature", "level"):
        # the thermometer / gauge (Iteration 2 upgrade): its end value must be said; a start or milestone nobody
        # says comes off (the liquid then moves from the scale's end, and the milestone isn't drawn)
        key = "value" if t == "temperature" else "to"
        vals = _screen_values(sc.get(key))
        if not vals or not is_heard(vals[0][0], said):
            return plain(f"\"{_t(sc.get(key))} {_t(sc.get('unit'))}\"".replace(" \"", "\"")), notes
        fv = _screen_values(sc.get("from"))
        if fv and not is_heard(fv[0][0], said) and not (t == "level" and abs(fv[0][0]) < 1e-9):
            notes.append(f"took the start {_t(sc.get('from'))} off the screen: the voice never says it")
            sc.pop("from", None)
        if isinstance(sc.get("marks"), list):
            keep = []
            for m in sc["marks"]:
                mv = _screen_values(m.get("value")) if isinstance(m, dict) else []
                if mv and is_heard(mv[0][0], said):
                    keep.append(m)
                elif isinstance(m, dict):
                    notes.append(f"took the milestone {_t(m.get('value'))} off the screen: the voice never says it")
            sc["marks"] = keep
    elif t in ("compare", "scale"):
        items = []
        for it in sc.get("items") or []:
            if isinstance(it, dict):
                vals = _screen_values(it.get("value"))
                if vals and not is_heard(vals[0][0], said):
                    it = dict(it, hide=True)
                    notes.append(f"hid the bar value {_t(it.get('value'))} {_t(sc.get('unit'))}: the voice never says it")
                elif vals and vals[0][0] == 1 and times_unit(sc.get("unit")) and not it.get("hide"):
                    it = dict(it, hide=True)      # the thing compared with: "1 times" (Short 124)
                    notes.append("hid the bar value 1 times: it is what the other bar is compared with")
            items.append(it)
        sc["items"] = items
    for f in ("label", "sub", "text"):
        if f in sc and isinstance(sc.get(f), str) and not (t == "headline" and f == "text"):
            new = _text_heard(sc[f], said)
            if new != _t(sc[f]):
                notes.append(f"took \"{_t(sc[f])}\" off the screen: the voice never says it")
                sc[f] = new
    return sc, notes


def _fmt_num(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return str(s)
    if v == int(v):
        return f"{int(v):,}"
    return str(s)


def robotic(text):
    """Stiff or robotic phrasing in the narration: [phrase]."""
    low = " " + _t(text).lower() + " "
    found = [p for p in ROBOTIC if re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", low)]
    stiff = [a for a, _ in STIFF if re.search(r"\b" + a + r"\b", low)]
    if len(stiff) >= 3:
        found.append("no contractions (" + ", ".join(f"\"{a}\"" for a in stiff[:3]) + "): say it the way people talk")
    found += [f"stacked possessives (\"{s_[:70]}\"): say it the simple way" for s_ in stacked_possessives(text)]
    found += [f"explainer filler (\"{m.group(0)[:60]}\"): cut it, or say it as part of the story"
              for m in EXPLAINER.finditer(_t(text))]
    return found


# Grok's twelfth directive (2026-12-11): "Watch the straps, since weight is just gravity's pull." A textbook aside
# tacked onto a line ("since X is just Y", "because that's simply how gravity works") breaks the flow.
EXPLAINER = re.compile(r"\b(?:since|because|as) [\w' ]{1,30}?\b(?:is|are|'s) (?:just|simply|basically|only) "
                       r"[\w' ]{1,30}?(?:pull|force|physics|math|science|gravity|how [\w ]{1,20}works?)\b", re.I)


# Grok's eleventh directive (2026-12-10, the bed sample): "Your bed's continent rides a moving plate of Earth's
# shell" sounds stiff. Two possessive "'s" in one sentence (not contractions like "it's", "that's").
NOT_POSSESSIVE = {"it", "that", "there", "here", "what", "he", "she", "who", "let", "where", "how", "when", "why",
                  "this", "everyone", "everything", "nothing", "something", "one", "today", "now"}


def stacked_possessives(text):
    """[sentence] for each sentence with two or more possessive "'s"."""
    out = []
    for sent in re.split(r"(?<=[.!?])\s+", _t(text)):
        owners = [w for w in re.findall(r"\b([A-Za-z]+)['\u2019]s\b", sent) if w.lower() not in NOT_POSSESSIVE]
        if len(owners) >= 2:
            out.append(sent.strip())
    return out


# The lightning sample (video 91, 2026-12-16) said "This Short runs 25 seconds" and ran 22.5 s. A Short's length is
# only known after the voice is recorded, so a line never states it.
SELF_LENGTH = re.compile(
    r"\b(?:this|the|our|my) (?:short|video|clip|reel)\b[^.!?]{0,40}?\b(?:runs?|lasts?|is|takes?|goes)\b[^.!?]{0,20}?"
    r"\b\d[\d,.]*\s*(?:seconds?|secs?|minutes?)\b"
    r"|\b\d[\d,.]*\s*(?:seconds?|secs?)\b[^.!?]{0,20}?\b(?:of|in|during) (?:this|the) (?:short|video|clip)\b"
    r"|\b(?:during|by the end of|in) (?:this|the) (?:short|video|clip)\b[^.!?]{0,30}?\b\d[\d,.]*\s*(?:seconds?|secs?)\b",
    re.I)


def self_length(lines):
    """[line text] for each line that states the Short's own length ("This Short runs 25 seconds")."""
    return [_t(ln.get("text") if isinstance(ln, dict) else ln) for ln in lines or []
            if SELF_LENGTH.search(_t(ln.get("text") if isinstance(ln, dict) else ln))]


def script_problems(lines, hook=None, words=True):
    """The rule checks on a finished draft (the hook as line 1): [str], each starting "rule: " (it blocks in
    "block" mode) or "editor: rule: " (a note). words=False leaves the word count to the caller's own check."""
    if not on():
        return []
    lines = [dict(ln) for ln in lines or [] if isinstance(ln, dict)]
    if hook and lines:
        lines[0] = dict(lines[0], text=hook)
    if not lines:
        return []
    probs = []
    n = sum(len(_t(ln.get("text")).split()) for ln in lines)
    lo, hi = globals()["words"]()
    if words and not lo <= n <= hi:
        probs.append(f"rule: {n} words; Connor's limit is {lo}-{hi}")
    beats = [str(ln.get("beat") or "") for ln in lines]
    if "payoff" not in beats:
        probs.append("rule: no punchline answer (a payoff line that answers the hook)")
    probs += [f"rule: {p}" for p in answer_problems(lines)]
    if not any(b == "math" for b in beats):
        probs.append("editor: rule: no line marked as the key insight or calculation")
    leak = answer_in_hook(lines)
    if leak:
        probs.append(f"rule: the hook gives away the answer (\"{leak}\") before the payoff: ask the question and say "
                     "the answer only in the payoff (Short 113)")
    if len(lines) > 2:
        probs += [f"rule: {p}" for p in cta_problems(lines[-1].get("text"))]
    body = [ln for ln in lines[:-1]]
    nums = []
    for ln in body:
        for n in numbers(ln.get("text")):
            if n not in nums:
                nums.append(n)
    if len(nums) > NUMBERS_MAX:
        probs.append(f"rule: {len(nums)} different numbers ({', '.join(nums[:6])}); keep ONE primary big number "
                     "and only the inputs it needs")
    said = spoken_working(body)
    if said:
        probs.append(f"rule: the working is said out loud (\"{said[0]}\"): say only the answer (Connor's directive: "
                     "no dry explanation in the middle)")
    asks = mid_questions(lines)
    if asks:
        probs.append(f"rule: a little question in the middle (\"{asks[0]}\") sounds AI-written: questions go only in "
                     "the hook and the ending; say it as a statement that keeps the tension (Grok's sixth directive)")
    notes = note_lines(lines)
    if notes:
        probs.append(f"rule: a line written like a note (\"{notes[0]}\") sounds robotic: say it as one normal "
                     "spoken sentence, no colons or semicolons (Grok's ninth directive)")
    chop = choppy(lines)
    if chop:
        probs.append(f"rule: choppy, robotic run of tiny sentences (\"{chop[0]}\"): join them into one flowing "
                     "sentence, the way an excited friend would say it (Connor's fourth directive)")
    own = self_length(lines)
    if own:
        probs.append(f"rule: a line states the Short's own length (\"{own[0][:80]}\"): its real length is only known "
                     "after the voice is recorded, so say a plain time span instead (\"in 25 seconds\")")
    rob = robotic(" ".join(ln.get("text", "") for ln in lines))
    hard = [r for r in rob if not r.startswith("no contractions")]
    if hard:
        probs.append("rule: stiff or robotic phrasing: " + "; ".join(hard[:4]))
    if len(hard) < len(rob):
        probs.append("editor: rule: " + rob[-1])
    return probs


# ---------- the Short answers the question it asks (Iteration 2 upgrade, 2026-12-17) ----------
# Short 103 asked "how cold is the air jets fly through?" and only ever said "71.5 degrees colder" (a difference) and
# "6.5 degrees per kilometer" (a rate): the viewer never heard the temperature (-56.5 °C / about -70 °F).
ASKED = re.compile(r"\bhow (cold|hot|warm|cool|fast|quick|slow|far|high|deep|tall|big|wide|heavy|old|long|loud|"
                   r"bright|strong|much|many)\b", re.I)
RELATIVE_AFTER = re.compile(r"^\W*(?:\S+\s+){0,3}?(colder|hotter|warmer|cooler|faster|slower|more|less|fewer|"
                            r"bigger|smaller|larger|higher|lower|heavier|lighter|longer|shorter|farther|further|"
                            r"closer|older|younger|deeper|taller|wider|times|x|per|every|each|a|an)\b", re.I)


def asked_quantity(hook):
    """"cold", "fast", "far"... when the hook asks for an amount ("how cold is..."), else ""."""
    m = ASKED.search(_t(hook))
    return m[1].lower() if m else ""


def absolute_numbers(text):
    """The numbers in a line said as a value of their own, not as a difference, a ratio or a rate
    ("71.5 degrees colder", "3 times", "6.5 degrees per kilometer" are not)."""
    t = _t(text)
    out = []
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", t):
        raw = m[0].replace(",", "")
        if raw not in numbers(m[0]):
            continue
        if re.search(r"\b(every|per|each|for|in|over|across)\s*$", t[:m.start()], re.I):
            continue                                    # "3.6°F every 1,000 feet": 1,000 is the rate's step
        tail = t[m.end():]
        word_after = re.match(r"^\s*(°\s*[CF]\b|%|[A-Za-z]+)?\s*(\w+)?", tail)
        rel = RELATIVE_AFTER.match(tail)
        if rel and rel[1].lower() in ("a", "an") and not (word_after and word_after[2] and
                                                         word_after[2].lower() in ("a", "an")):
            rel = None                                  # "a" only counts as "per" right after the unit
        if not rel:
            out.append(raw)
    return out


def answer_problems(lines):
    """[problem] when the hook asks for an amount (how cold, how fast, how far...) and no line after it says one as a
    value of its own: a difference ("71.5 degrees colder") or a rate never answers "how cold"."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    if len(lines) < 3:
        return []
    q = asked_quantity(lines[0].get("text"))
    if not q or q in ("much", "many") and not re.search(r"\d", " ".join(_t(ln.get("text")) for ln in lines[1:-1])):
        return []
    temp = q in ("cold", "hot", "warm", "cool")
    for ln in lines[1:-1]:
        t = _t(ln.get("text"))
        for n in absolute_numbers(t):
            # "how cold" is answered by a temperature: the number comes with degrees (or °F / °C)
            if not temp or re.search(re.escape(_fmt_num(n)) + r"\s*(°|degrees?\b|deg\b)", t.replace(n, _fmt_num(n)), re.I) \
                    or re.search(re.escape(n) + r"\s*(°|degrees?\b)", t.replace(",", ""), re.I):
                return []
    return [f"the hook asks \"how {q}\" but no line gives the actual value: say the real {q} amount itself (e.g. "
            "\"that's about -70°F\"), then the difference as the wow if it helps; a difference (\"71.5 degrees "
            "colder\") or a rate alone never answers the question"]


# Grok's ninth directive (2026-12-10, the Europa Clipper sample): "Moon: 384,400 kilometers off; Clipper's plan:
# within 3,450" reads like notes, not speech: two or more colons or semicolons in one spoken line between the hook and
# the CTA. One colon before an answer ("Divide one by the other: about three quarters") is normal speech.
NOTE_MARK = re.compile(r"[A-Za-z0-9'\u2019)]\s*[:;]\s+\S")


def note_lines(lines):
    """[line text] for each line between the hook and the CTA written like a note ("Moon: 384,400 km off;
    Clipper's plan: within 3,450"): two or more colons or semicolons in one line. Times like 9:30 don't count."""
    body = [ln for ln in lines or [] if isinstance(ln, dict)]
    return [_t(ln.get("text")) for ln in body[1:-1] if len(NOTE_MARK.findall(_t(ln.get("text")))) >= 2]


MID_QUESTION_WORDS = 10             # a question this short in the middle is a rhetorical filler


def mid_questions(lines):
    """Short rhetorical questions in the middle of the script, between the hook and the CTA: [question]. The
    lightning sample (2026-12-10) asked "Is it dead by morning?" mid-way, which the reviewer called AI-sounding."""
    out = []
    body = [ln for ln in lines or [] if isinstance(ln, dict)]
    for ln in body[1:-1]:
        for q in re.findall(r"[^.!?]*\?", _t(ln.get("text"))):
            q = q.strip(" ,;:-")
            if q and len(q.split()) <= MID_QUESTION_WORDS:
                out.append(q)
    return out


# Connor's fourth directive (2026-12-10, after the Saturn sample): "natural, flowing language, avoid choppy, robotic,
# or overly short sentences". The Saturn middle was "Less dense floats. Saturn is 687 kilograms per cubic meter.
# Water is 1,000.": three sentences, 13 words. Three sentences in a row that short is a choppy run.
CHOPPY_RUN = 3                      # sentences in a row
CHOPPY_WORDS = 13                   # at most this many words between them
CHOPPY_EACH = 7                     # and none longer than this


def choppy(lines):
    """[the run's text] for each choppy run of tiny sentences in the body (the hook and the CTA are left alone)."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    body = lines[1:-1] if len(lines) > 2 else []
    sents = []
    for ln in body:
        sents += [x.strip() for x in re.split(r"(?<=[.!?])\s+", _t(ln.get("text"))) if x.strip(" .!?")]
    out, i = [], 0
    while i + CHOPPY_RUN <= len(sents):
        run = sents[i:i + CHOPPY_RUN]
        n = [len(x.split()) for x in run]
        if sum(n) <= CHOPPY_WORDS and max(n) <= CHOPPY_EACH:
            out.append(" ".join(run)[:90])
            i += CHOPPY_RUN
        else:
            i += 1
    return out


# The working of a sum said out loud ("Distance divided by speed gives time: 12,756 over 30" in the Earth sample,
# 2026-12-10): the screen shows it, the voice says the answer.
WORKING = re.compile(r"\bdivided by\b|\bmultiplied by\b|\d[\d,.]*\s*(?:[a-z/]+\s+)?(?:over|times|x|×|÷)\s+\d"
                     r"|\bgives (?:you )?(?:time|distance|speed)\b", re.I)


def spoken_working(lines):
    """[the phrase] for each narrated line that reads a sum's working aloud."""
    out = []
    for ln in lines or []:
        t = _t(ln.get("text") if isinstance(ln, dict) else ln)
        m = WORKING.search(t)
        if m:
            out.append(t[max(0, m.start() - 20):m.end() + 10].strip())
    return out


def est_seconds(words, pace=None):
    return round(words / (pace or PACE), 1)


# ---------- 8: the virality gate ----------

# Rule clean-up (Connor, 2026-12-12, fix 3): the gate had grown to 11 questions over the directives, and any "no"
# cost the one rewrite. Three asked the same thing about the peak ("scale", "physical", "extreme": now one "wow"),
# two repeated the free hook checks the code already makes ("question": rules.hook_shape_problems; "natural": the
# critic's hook score), and "comments" repeated the critic's CTA score and cta_problems. Five questions are left;
# nothing they checked is gone, it is just asked once.
VIRAL = ("stops", "wow", "tight", "one_line", "rewatch")
OLD_VIRAL = ("question", "natural", "scale", "physical", "extreme", "comments")   # older answers: ignored
PEAK_BY = 0.6                       # the peak line comes by this share of the lines before the CTA (about halfway)
VIRAL_LABELS = {"stops": "a stranger stops scrolling in the first 1.5 s",
                "tight": "a tight middle with no dry explanation",
                "wow": "a clear \"holy shit\" peak: the most extreme true comparison or number, one the viewer can "
                       "feel or picture",
                "one_line": "the idea retold in one simple sentence",
                "rewatch": "a reason to rewatch",
                # older Shorts' answers (shown in their notes only)
                "question": "a hook that is a question", "natural": "a clean, natural hook",
                "scale": "a size the viewer can feel", "physical": "a peak the viewer can feel or do",
                "extreme": "the most extreme peak", "comments": "the ending strongly pushes comments"}
VIRAL_FIX = {"stops": "open on the most shocking true number or a direct question to the viewer, in 4 words",
             "tight": "cut any line that explains how the sum works; the voice says only the answer",
             "wow": "swap the peak for the biggest, most shocking TRUE comparison the facts allow, said as something "
                    "the viewer can feel or do (\"tap your desk every 1.6 seconds: each tap, another Great Pyramid "
                    "gone\", \"like driving nonstop for 8 months\"), not just the number or a count of laps",
             "one_line": "cut everything that isn't the one idea",
             "rewatch": "plant a detail early that the reveal pays off, so a second watch rewards it, or make the "
                        "peak extreme enough to share"}
VIRAL_ASK = """VIRALITY GATE (yes or no each, honestly, as a stranger scrolling past): "stops": would a stranger stop
scrolling in the first 1.5 seconds? "wow": is there a clear "holy shit" peak, already the most extreme TRUE
comparison or number the facts allow (if a bigger one exists in the facts, the answer is no), that a viewer can
FEEL or picture (a bodily action like "tap your desk every 1.6 seconds", or an everyday comparison like "driving
nonstop for 8 months"), not just a big number? "tight": is the middle tight, with no line that only explains (no
working of a sum read out)? "one_line": can the core idea be retold in one simple sentence? "rewatch": does it give
a reason to rewatch? Also "idea": that one sentence, "wow_line": the line number of the holy-shit moment (0 if
none), "mechanism": one short sentence on why it would spread (the viral mechanism)."""
VIRAL_SHAPE = ('"viral": {"stops": true, "wow": true, "tight": true, "one_line": true, "rewatch": true, '
               '"idea": "...", "wow_line": 0, "mechanism": "..."}')


def viral(v, n_lines=None):
    """({five yes/no + idea, wow_line, mechanism}, [problems]) from a "viral" answer. n_lines: the script's line
    count, so a peak that comes late is a problem too (Connor's third directive). A missing answer isn't a
    failure (an older answer); any "no" is a problem the one rewrite fixes."""
    v = v if isinstance(v, dict) else {}
    out = {}
    for k in VIRAL:
        x = v.get(k)
        if isinstance(x, str):
            x = {"yes": True, "true": True, "no": False, "false": False}.get(x.strip().lower())
        if isinstance(x, bool):
            out[k] = x
    for k in ("idea", "mechanism"):
        if _t(v.get(k)):
            out[k] = _t(v.get(k))[:200]
    try:
        if int(v.get("wow_line") or 0) > 0:
            out["wow_line"] = int(v["wow_line"])
    except (TypeError, ValueError):
        pass
    no = [k for k in VIRAL if out.get(k) is False]
    probs = []
    if no and on():
        probs.append("critic: virality gate failed: no " + "; no ".join(VIRAL_LABELS[k] for k in no) + ". Fix: "
                     + "; ".join(VIRAL_FIX[k] for k in no))
    late = peak_late(out.get("wow_line"), n_lines)
    if late and on():
        probs.append("critic: " + late)
    return out, probs


def peak_late(wow_line, n_lines):
    """A note when the holy-shit line comes after about the halfway point (lines before the CTA), else ""."""
    try:
        w, n = int(wow_line or 0), int(n_lines or 0)
    except (TypeError, ValueError):
        return ""
    if w < 2 or n < 4:
        return ""
    # lines between the hook and the CTA that come before the peak, as a share of those lines. The old sum,
    # (w - 1) / (n - 2), called the middle line of a 5-line Short (line 3 of 5) "late": it was the most common script
    # complaint (15 times, Shorts 91-111, mostly line 3 of 5 / 3 of 4 / 4 of 6) and each one forced a rewrite.
    if (w - 2) / max(1, n - 2) > PEAK_BY:
        return (f"the peak comes late (line {w} of {n}): reach the holy-shit moment by about halfway, then pay it "
                "off; cut setup lines before it")
    return ""


# ---------- 2: the critic gate ----------

CRITIC_ASK = """CRITIC (1-10 each, against this scale, not against perfection: 9-10 = one of the best Shorts you have
read, 8 = clean and ready to film (follows the brief, nothing a viewer would trip on), 7 = one small fix you can
name, 6 = one clear flaw, 5 or less = it doesn't work yet. A script that does what the brief asks is an 8; don't
mark down for things the brief rules out, like length or a missing second idea): "critic": {"hook": how hard
the best hook stops a scrolling thumb in its first 4 words, "pacing": does every line move on at a spoken
rhythm with no dead or stiff spot, natural flowing spoken English (a run of tiny choppy sentences is a 6),
"cta": """ + ENDING_ASK + """, "note": for any score under 8, quote the exact line
and say the fix in one sentence; otherwise ""}.
Also rate each title option: "titles": {"0": 0-10} (would it make a viewer tap, honestly?).
""" + VIRAL_ASK
CRITIC_SHAPE = ', "critic": {"hook": 0, "pacing": 0, "cta": 0, "note": "..."}, "titles": {"0": 0}, ' + VIRAL_SHAPE


def _score(v):
    try:
        return max(0.0, min(10.0, float(v)))
    except (TypeError, ValueError):
        return None


def critic(ans, last_line="", lines=None):
    """({"hook", "pacing", "cta", "note"}, [problems]) from the fact-check's critic answer. A missing score isn't
    a failure (an older checker answer); a last line that isn't a CTA at all caps "cta" at 4."""
    c = (ans or {}).get("critic") if isinstance(ans, dict) else None
    c = c if isinstance(c, dict) else {}
    out = {k: _score(c.get(k)) for k in CRITIC}
    if cta_problems(last_line):
        out["cta"] = min(out["cta"] if out["cta"] is not None else 4.0, 4.0)
    out["note"] = _t(c.get("note"))[:200]
    vr, vprobs = viral((ans.get("viral") if isinstance(ans, dict) else None) or c.get("viral"),
                       len(lines) if lines else None)
    if vr:
        out["viral"] = vr
    probs = []
    pacing = pacing_notes(lines) if lines else []
    if on():
        bar = critic_min()
        low = [k for k in CRITIC if out[k] is not None and out[k] < bar]
        if low:
            probs.append("critic: " + ", ".join(f"{k} {out[k]:g}/10" for k in low) + f" (every score must be "
                         f"{bar:g}+)" + (f": {out['note']}" if out["note"] else "") +
                         ("; make the hook stop a scroller in its first 4 words" if "hook" in low else "") +
                         ("; tighten the rhythm: every line one new thing, short spoken sentences" if "pacing" in low
                          else "") +
                         ("; " + "; ".join(pacing) if pacing and ("pacing" in low or "cta" in low) else "") +
                         ("; fix the last line: it should be " + CTA_RULE if "cta" in low else ""))
    return out, probs + vprobs


def critic_min():
    from studio import strictness
    return strictness.critic_min()


CRITIC_FLOOR = 6                    # after one critic rewrite, scores this high go ahead as notes (config critic_floor)


def critic_floor():
    try:
        from studio import config
        v = float(config.general().get("critic_floor", CRITIC_FLOOR))
    except Exception:
        v = CRITIC_FLOOR
    return max(0.0, min(float(critic_min()), v))


def critic_soften(crit, probs, rewrites):
    """Test 40 / 2026-12-03: rewrites kept landing on 6-7 and the gate went 0 for 4. After one rewrite for the
    critic, scores at the floor or above no longer stop the Short: the problem becomes an editor note. A score
    under the floor (or a last line that isn't a CTA at all, capped at 4) still blocks."""
    if not probs or rewrites < 1 or not isinstance(crit, dict):
        return probs
    after = f"after {rewrites} rewrite{'s' if rewrites > 1 else ''}"
    # the virality gate had its rewrite: a "no" left after it is a note for Connor, never a binned Short
    probs = ["editor: " + p + f" (let through {after})" if p.startswith("critic: virality gate") else p for p in probs]
    scores = [crit.get(k) for k in CRITIC if isinstance(crit.get(k), (int, float))]
    if scores and min(scores) >= critic_floor():
        return ["editor: " + p + f" (let through {after}: every score is {critic_floor():g}+)"
                if p.startswith("critic: ") else p for p in probs]
    return probs


PACE_LINE_MAX = 15                  # words in one spoken line before it drags
PAYOFF_MAX = 14                     # the punchline answer, said plainly


def pacing_notes(lines):
    """Concrete, line-level pacing fixes the code can see (fed to the rewrite with the critic's own note)."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    out = []
    seen = set()
    for i, ln in enumerate(lines, 1):
        t = _t(ln.get("text"))
        n = len(t.split())
        beat = str(ln.get("beat") or "")
        if beat == "payoff" and n > PAYOFF_MAX:
            out.append(f"line {i} (the answer) is {n} words: say the answer in {PAYOFF_MAX} or fewer, first")
        elif n > PACE_LINE_MAX:
            out.append(f"line {i} is {n} words: split it or cut it to {PACE_LINE_MAX}")
        stems = {w[:4] for w in re.findall(r"[a-z]{5,}", t.lower())}
        if 1 < i < len(lines) and beat not in ("rehook",) and not numbers(t) and n <= 9 and \
                not t.endswith("?") and not (stems - seen):
            out.append(f"line {i} (\"{t[:60]}\") adds nothing new: cut it")
        if i < len(lines):
            seen |= stems
    out += [f"choppy run of tiny sentences (\"{c[:60]}\"): join them into one flowing sentence" for c in choppy(lines)]
    if len(lines) > 2:
        last = _t(lines[-1].get("text"))
        new = {w for w in re.findall(r"[a-z]{6,}", last.lower()) if w[:4] not in seen} - {
            "comment", "surprised", "rather", "would", "happens", "number"}
        if cta_type(last) == "series" and new:
            out.append(f"the series tease uses a term the viewer never heard ({', '.join(sorted(new)[:2])}): tease a "
                       "follow-up question in plain words")
    return out


def strong_hook(hooks, ratings, checks_fn):
    """The index of the hook the checker rated strongest (strength 8+) that passes the hard rules, or None."""
    best = None
    for i, h in enumerate(hooks or []):
        r = ratings.get(i) or {}
        s = _score(r.get("strength"))
        if s is None or s < critic_min() or checks_fn(h):
            continue
        if best is None or s > best[0]:
            best = (s, i)
    return best[1] if best else None


def title_order(titles, scores):
    """The titles, highest-rated first (a stable sort: unrated keep their order behind the rated ones)."""
    def key(it):
        i, _ = it
        s = _score((scores or {}).get(str(i)))
        return -(s if s is not None else -1)
    return [t for _, t in sorted(enumerate(titles or []), key=key)]


# ---------- 3: visuals ----------

_CAT_WORDS = (
    ("starfield", r"\b(stars?|starfield|milky way|galaxy|night sky|cosmos|nebula)\b"),
    ("orbital/diagram", r"\b(orbit|diagram|from above|top-down|seen from space|globe|planet from space|"
                        r"satellite view|cross-section|cutaway)\b"),
    ("scale reference", r"\b(next to|beside|compared|scale|tiny|towering|dwarf|stadium|football field|bus|"
                        r"skyscraper|person standing|human figure)\b"),
    ("lighting change", r"\b(sunrise|sunset|dawn|dusk|shadow|terminator|eclipse|glow|lit|darkness|night falls|"
                        r"half lit|light and dark)\b"),
    ("close detail", r"\b(close-up|close up|macro|detail|surface texture|crater rim|grain|up close|closer)\b"),
    ("wide surface", r"\b(landscape|surface|plain|horizon|desert|ocean|field|valley|terrain|ground|vista|"
                     r"wide|panorama)\b"),
)
DIAGRAMS = ("equation", "compare", "scale", "steps", "measure", "wave", "temperature", "level", "orbit", "number",
            "count", "forces", "shape", "crowd", "inside", "journey")


def category(sc, shot=None):
    """The asset category of a scene (or one of its shots): the planner's own "category" when it gave one,
    else read from its picture words and type."""
    src = shot if isinstance(shot, dict) else sc if isinstance(sc, dict) else {}
    given = _t(src.get("category")).lower()
    if given in CATEGORIES:
        return given
    if shot is None and isinstance(sc, dict) and sc.get("type") in ("orbit", "equation", "steps", "wave"):
        return "orbital/diagram"
    if shot is None and isinstance(sc, dict) and sc.get("type") in ("scale", "compare", "measure"):
        return "scale reference"
    text = " ".join([_t(src.get("art")), _t(src.get("shows")), _t(src.get("camera"))]).lower()
    for cat, pat in _CAT_WORDS:
        if re.search(pat, text):
            return cat
    return "wide surface" if text else "close detail"


def vary_shots(scenes):
    """Never two similar wide surface shots in a row: the second becomes a close detail of the same subject
    (its picture words and camera). Returns (scenes, [what changed])."""
    out, changed, prev = [], [], None
    for k, sc in enumerate(scenes or []):
        if not isinstance(sc, dict):
            out.append(sc)
            continue
        sc = dict(sc)
        shots = [dict(s) for s in sc.get("shots") or [] if isinstance(s, dict)]
        if shots:
            for j, sh in enumerate(shots):
                cat = category(sc, sh)
                if cat == "wide surface" and prev == "wide surface":
                    sh["art"] = _closer(sh.get("art"))
                    sh["camera"] = "close-up"
                    cat = "close detail"
                    changed.append(f"scene {k + 1} shot {j + 1}: a second wide surface shot in a row is now a close "
                                   "detail")
                    if j == 0 and sc.get("art"):
                        sc["art"] = sh["art"]
                sh["category"] = cat
                prev = cat
            sc["shots"] = shots
            sc["category"] = shots[0]["category"]
        else:
            cat = category(sc)
            if cat == "wide surface" and prev == "wide surface" and sc.get("art"):
                sc["art"] = _closer(sc["art"])
                cat = "close detail"
                changed.append(f"scene {k + 1}: a second wide surface shot in a row is now a close detail")
            sc["category"] = cat
            prev = cat
        out.append(sc)
    return out, changed


def _closer(art):
    a = _t(art)
    a = re.sub(r"\b(wide|panorama(ic)?|landscape|vista|horizon)\b", "", a, flags=re.I)
    return ("close-up detail of " + " ".join(a.split()))[:160] if a else "close-up detail of the surface"


def first_diagram(scenes):
    """The first scene (1-based) that draws a diagram, or None."""
    for k, sc in enumerate(scenes or []):
        if isinstance(sc, dict) and k > 0 and sc.get("type") in DIAGRAMS and sc.get("type") != "number":
            return k + 1
    return None


def visual_problems(scenes, moves=None):
    """[str] notes on Connor's visual rules for a plan (and, after render, which scenes had a camera move)."""
    probs = []
    cats = [category(sc) for sc in scenes or []]
    for k in range(1, len(cats)):
        if cats[k] == cats[k - 1] == "wide surface":
            probs.append(f"scenes {k} and {k + 1} are both wide surface shots")
    fd = first_diagram(scenes)
    if scenes and len(scenes) > 3 and (fd is None or fd > max(3, len(scenes) // 2)):
        probs.append("the key diagram comes late" if fd else "no key diagram")
    if moves is not None and scenes:
        share = len(moves) / len(scenes)
        if share < MOVING_SHARE:
            probs.append(f"only {len(moves)} of {len(scenes)} shots have a camera move")
    return probs


def hud_hold(hud_list):
    """Big numbers on screen 2-2.5 s: each number gets "holdFor" (it fades after 2.5 s; Short.tsx)."""
    return [dict(h, holdFor=NUMBER_HOLD[1]) if isinstance(h, dict) and h.get("value") else h for h in hud_list or []]


def end_card(lines, speech_end, huds=None, diagrams=None):
    """The final frame (clean and readable on pause): the answer's number and the CTA, on its own backing.
    {"text", "sub", "start", "seconds"}: on screen after the last word, long enough to reach 18 s (1.2-3 s)."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    if not lines:
        return None
    num = primary_number(lines)
    cta = _t(lines[-1].get("text"))
    if not cta:
        return None
    # the payoff's number with its unit and commas ("375,000 bricks"), never the bare "375000" (LEGO sample).
    # The answer, not the hook's number: the Earth sample (2026-12-10) said "Seven minutes" in words, so the
    # card fell back to the hook's "30". The number on screen during the payoff ("≈ 7 min") is the answer.
    sub = _answer_on_screen(lines, huds, diagrams)
    pay = next((ln for ln in lines[:-1] if str(ln.get("beat") or "") == "payoff"), None)
    if not sub and pay is not None and not numbers(pay.get("text")):
        num = None                                  # the answer was said in words: no stray number on the card
    if not sub and num:
        body = lines[:-1] if len(lines) > 1 else lines
        src = next((ln for ln in reversed(body) if num in numbers(ln.get("text"))), None)
        sub = number_phrase(src.get("text"), num) if src else _fmt_num(num)
        sub = " ".join(sub.split()[:3])
        if src:                                   # "71.5 degrees colder": the difference stays a difference
            after = re.search(re.escape(str(sub).split()[-1]) + r"\s+(\w+)", _t(src.get("text")))
            if after and COMPARATIVE.match(after[1]):
                sub = f"{sub} {after[1].lower()}"
    seconds = max(END_CARD[0], min(END_CARD[1], globals()["seconds"]()[0] - speech_end))
    return {"text": cta[:90], "sub": sub, "start": round(speech_end, 3), "seconds": round(seconds, 2)}


def _answer_on_screen(lines, huds, diagrams=None):
    """The number shown on screen while the payoff is said ("≈ 7 min"), else "". diagrams: {scene: overlay}; a
    payoff shown on a diagram (a thermometer at "-70 °F") has no counter, and the card used to fall back to an
    earlier line's counter (Short 105 ended on "6.5 °C per km")."""
    k = next((i for i, ln in enumerate(lines[:-1]) if str(ln.get("beat") or "") == "payoff"), None)
    own = huds[k] if huds and k is not None and k < len(huds) and isinstance(huds[k], dict) else None
    if k is not None and (not own or own.get("carried") or not _t(own.get("value"))):
        ov = (diagrams or {}).get(k) or {}
        shown = _t(ov.get("right") if ov.get("kind") == "equation" else ov.get("value"))
        if shown and re.search(r"\d", shown):
            return relative_answer(commas(shown, "")[:24], ov.get("label") or "", _t(lines[k].get("text")))
    if not huds:
        return ""
    if k is not None and (heard(lines[k].get("text")) or (diagrams or {}).get(k)):
        # Short 114 (2026-12-20): the payoff "rain tops out at about 20 mph" was shown on a bar chart (no single
        # value), so the card took an earlier line's counter and read "440 mph". A payoff that says its own number
        # or has its own diagram is never answered by another line's counter: end_card uses the payoff's number.
        own_ok = isinstance(own, dict) and _t(own.get("value")) and not own.get("carried")
        return relative_answer(commas(_t(own["value"]), own.get("label") or "")[:24], own.get("label") or "",
                               _t(lines[k].get("text"))) if own_ok else ""
    order = ([k] if k is not None else []) + list(range(len(lines) - 2, 0, -1))
    for i in order:
        h = huds[i] if 0 <= i < len(huds) else None
        if isinstance(h, dict) and _t(h.get("value")) and not h.get("carried"):
            return relative_answer(commas(_t(h["value"]), h.get("label") or "")[:24], h.get("label") or "",
                                   _t(lines[i].get("text")) if 0 <= i < len(lines) else "")
    return ""


# A counter labelled "COLDER THAN THE GROUND" shows a difference, not the thing itself. The end card dropped the label,
# so Short 103's biggest number, "71.5 °C", read as the air's temperature (the Iteration 2 upgrade, 2026-12-17).
COMPARATIVE = re.compile(r"^(colder|hotter|warmer|cooler|faster|slower|more|less|fewer|bigger|smaller|larger|higher|"
                         r"lower|heavier|lighter|longer|shorter|farther|further|closer|older|younger|deeper|taller|"
                         r"wider|brighter|louder|stronger|weaker|cheaper)\b", re.I)
PER = re.compile(r"^(per|each|every|a|an)\s+(\w+)", re.I)


THAN = re.compile(r"^(\w+)\s+than\b", re.I)


def _counts_things(value, line=""):
    """True when value is a count of things ("7,000 of you", "100 elephants"), not an amount in a unit ("71.5 °C"),
    or when the spoken line puts the comparison before the number ("more than 7,000")."""
    v = _t(value)
    m = re.match(r"^[-+]?[\d.,]+\s*(\S*)", v)
    if not m:
        return False
    from studio import video
    tail = m.group(1).strip(" ,.;:").lower()
    if tail and tail not in video.UNITS:
        return True
    num = re.escape(v.split()[0]) if v.split() else ""
    return bool(num) and bool(re.search(rf"\b(?:{COMPARATIVE.pattern[1:]})\s+than\s+(?:about\s+|nearly\s+)?{num}",
                                       str(line or ""), re.I))


def relative_answer(value, label, line=""):
    """The end card's number with the word that says what kind of number it is: "71.5 °C colder" for a counter
    labelled "colder than the ground", "6.5 °C per km" for "per kilometer climbed"; else the value as it is.
    Short 117 (cloud weight, 2026-12-20): "That water weighs more than 7,000 of you!" came out as "7,000 of you more":
    a count of things ("7,000 of you", "100 elephants") compared with "more than" is said that way round: "more than
    7,000 of you". line: the spoken line (it also decides for a bare number: "more than 7,000")."""
    v, lab = _t(value), " ".join(str(label or "").split()).lower()
    m = COMPARATIVE.match(lab)
    if m and THAN.match(lab) and _counts_things(v, line) and m[1] not in v.lower():
        return f"{m[1]} than {v}"
    if m and m[1] not in v.lower():
        return f"{v} {m[1]}"
    m = PER.match(lab)
    if m and lab.startswith("per ") and "per" not in v.lower():
        return f"{v} per {m[2][:10]}"
    return v


# ---------- 4: audio ----------

def sfx_cues(cue_list, scenes, beats, overlays=None):
    """Only 1-2 subtle sound effects, on the key moments: the diagram reveal, the big number, the final answer.
    The picture keeps every cue; this is the list the sound effects are made from."""
    pick = []
    payoff = next((c for c in cue_list if c.get("kind") == "payoff"), None)
    if payoff:
        pick.append(dict(payoff, subtle=True))
    reveal = None
    ovs = overlays or {}
    for c in cue_list:
        k = c.get("scene", -1)
        if c.get("kind") == "cut" and (k in ovs or (0 <= k < len(scenes or []) and isinstance(scenes[k], dict) and
                                                    scenes[k].get("type") in DIAGRAMS and
                                                    scenes[k].get("type") != "number")):
            reveal = dict(c, sfx="pop", subtle=True)
            break
    if reveal and not (payoff and abs(reveal["t"] - payoff["t"]) < 1.0):
        pick.append(reveal)
    if not pick:
        pop = next((c for c in cue_list if c.get("kind") == "pop"), None)
        if pop:
            pick.append(dict(pop, subtle=True))
    return sorted(pick[:SFX_MAX], key=lambda c: c["t"])


SFX_LEVELS = {"whoosh": 0.08, "tick": 0.0, "pop": 0.08, "riser": 0.0, "hit": 0.16}   # subtle: about half as loud


# ---------- 5: timing ----------

def interrupt_cue(starts, beats, words=None):
    """A visual pattern interrupt between 8 and 14 s: the re-hook's flash when the re-hook starts in that window,
    else one at the scene cut (or word) nearest 11 s. Returns a cue or None (the re-hook already does it)."""
    mid = (INTERRUPT[0] + INTERRUPT[1]) / 2
    n = len(starts) - 1
    for k in range(n):
        if beats[k] == "rehook" and INTERRUPT[0] <= starts[k] <= INTERRUPT[1]:
            return None
    end = starts[-1] if starts else 0
    if end < INTERRUPT[0] + 1:
        return None
    cuts = [(abs(starts[k] - mid), k, starts[k]) for k in range(1, n) if INTERRUPT[0] <= starts[k] <= INTERRUPT[1]]
    if cuts:
        _, k, t = min(cuts)
        return {"t": round(t, 3), "kind": "rehook", "scene": k, "interrupt": True}
    ws = [float(w["s"]) for w in words or [] if INTERRUPT[0] <= float(w.get("s") or 0) <= INTERRUPT[1]]
    t = min(ws, key=lambda x: abs(x - mid)) if ws else mid
    k = max([i for i in range(n) if starts[i] <= t] or [0])
    return {"t": round(t, 3), "kind": "rehook", "scene": k, "interrupt": True}


def lead_pages(pages, lead=CAPTION_LEAD):
    """Caption pages shown slightly before their words (never before the page in front of them starts)."""
    out = [dict(p) for p in pages or []]
    for i, p in enumerate(out):
        if not p.get("text"):
            continue
        floor = out[i - 1]["s"] + 0.05 if i else 0.0
        s = max(floor, float(p["s"]) - lead)
        if i and out[i - 1].get("e", 0) > s:
            out[i - 1]["e"] = round(s, 3)
        p["s"] = round(s, 3)
    return out


GRAB_LOOSE_SLACK = 0.75     # loose: a hook grab up to this late (after HOOK_GRAB_BY) is a note, not a failed Short


def _loose():
    try:
        from studio import strictness
        return strictness.loose()
    except Exception:
        return False


def timing(words, lines, starts, duration, cues=None):
    """Connor's timing rules measured on the finished edit: {"hook_end", "interrupt", "duration", "problems"}."""
    probs, notes = [], []
    n_hook = len(_t(lines[0]).split()) if lines else 0
    hook_end = float(words[n_hook - 1]["e"]) if words and 0 < n_hook <= len(words) else None
    if hook_end is not None and hook_end > HOOK_BY + 0.05:
        probs.append(f"the hook ends at {hook_end:.1f} s (it must be said by {HOOK_BY:g} s)")
    n_grab = min(HOOK_GRAB_WORDS, n_hook)
    grab_end = float(words[n_grab - 1]["e"]) if words and 0 < n_grab <= len(words) else None
    if grab_end is not None and grab_end > HOOK_GRAB_BY + 0.25:
        msg = f"the hook's first {n_grab} words end at {grab_end:.1f} s (the grab must land by {HOOK_GRAB_BY:g} s)"
        # Short 108 (2026-12-19) failed for good after its 90-minute render with the grab at 2.0 s ("Lightning,
        # then fifteen seconds": the comma's pause). Under strictness "loose" half a second or so late is a note.
        (notes if _loose() and grab_end <= HOOK_GRAB_BY + GRAB_LOOSE_SLACK else probs).append(msg)
    beats = [c for c in cues or [] if c.get("kind") == "rehook"]
    at = next((c["t"] for c in beats if INTERRUPT[0] <= c["t"] <= INTERRUPT[1]), None)
    if duration >= INTERRUPT[1] and at is None:
        probs.append(f"no pattern interrupt between {INTERRUPT[0]:g} and {INTERRUPT[1]:g} s")
    lo, hi = seconds()
    if not lo <= duration <= hi:
        probs.append(f"{duration:.1f} s long (it must be {lo:g}-{hi:g} s)")
    elif length_override() is None and duration > TARGET[1]:
        notes.append(f"{duration:.1f} s long: over the {TARGET[0]:g}-{TARGET[1]:g} s target (fine up to {hi:g} s)")
    return {"hook_end": None if hook_end is None else round(hook_end, 2), "interrupt": at,
            "grab_end": None if grab_end is None else round(grab_end, 2),
            "duration": round(duration, 2), "problems": probs, "notes": notes}


# ---------- 6: metadata ----------

def description_parts(hook, lines):
    """(one-sentence hook, the key fact, the comment prompt) for the description."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    h = _t(hook)
    if h and h[-1] not in ".?!":
        h += "."
    pay = next((_t(ln.get("text")) for ln in lines if str(ln.get("beat") or "") == "payoff"), "")
    if not pay and len(lines) > 2:
        pay = _t(lines[-2].get("text"))
    last = _t(lines[-1].get("text")) if lines else ""
    kind = cta_type(last)
    if kind in ("binary", "comment", "opinion", "challenge") and re.search(r"\bcomment|\?", last, re.I):
        prompt = last
    else:
        num = primary_number(lines)
        prompt = ("Comment your guess below." if kind == "series" else
                  f"Comment {_fmt_num(num)} if this surprised you." if num else
                  "Comment the one thing that surprised you most.")
        if kind == "series":           # the tease goes after the plain comment prompt (Earth sample, 2026-12-10:
            prompt += " " + last       # "Part 2 answers... Guess." alone had no comment prompt, so the check failed)
    return h, pay, prompt


def description_problems(desc, lines, hook):
    h, pay, prompt = description_parts(hook, lines)
    d = str(desc or "")
    probs = []
    if h and h not in d:
        probs.append("no one-sentence hook")
    if pay and pay not in d:
        probs.append("no key fact")
    if not re.search(r"\bcomment\b|\?", d.split("Sources:")[0], re.I):
        probs.append("no comment prompt")
    return probs


def cover_question(hook, titles):
    """A short question for the cover (at most 8 words, like the hook), from the hook or a title, else ""."""
    for t in [hook] + list(titles or []):
        t = _t(re.sub(r"#\w+", "", str(t or "")))
        if t.endswith("?") and len(t.split()) <= 8:
            return t
    for t in [hook] + list(titles or []):
        t = _t(t)
        m = re.search(r"([^.!?]*\?)", t)
        if m and len(m.group(1).split()) <= 8:
            return m.group(1).strip()
    return ""


# ---------- 8: feedback ----------

def structure_of(lines):
    """The shape of a script, as kept for learning: hook style, CTA type and the beat order."""
    lines = [ln for ln in lines or [] if isinstance(ln, dict)]
    hook = _t(lines[0].get("text")) if lines else ""
    style = {"shock": "question", "challenge": "question"}.get(hook_shape(hook), hook_shape(hook) or "statement")
    beats = []
    for ln in lines:
        b = str(ln.get("beat") or "")
        if not beats or beats[-1] != b:
            beats.append(b)
    return {"hook": style, "cta": cta_type(lines[-1].get("text")) if lines else None,
            "shape": "-".join(b for b in beats if b)}


ADVICE_MIN = 2          # Shorts per kind before the writer is told which did best
ADVICE_GAP = 8.0        # index points between the best and the rest before it counts


def feedback_advice(groups):
    """One writer line from studio_insights (analytics.learn): the CTA types, hook styles and structures that
    did best and worst here. Empty until there's enough real evidence."""
    parts = []
    for g, name in (("cta", "CTA types"), ("hook", "hook styles"), ("shape", "structures")):
        d = {k: v for k, v in (groups or {}).get(g, {}).items() if isinstance(v, dict) and v.get("n", 0) >= ADVICE_MIN}
        if len(d) < 2:
            continue
        best = max(d, key=lambda k: d[k]["mean"])
        worst = min(d, key=lambda k: d[k]["mean"])
        if d[best]["mean"] - d[worst]["mean"] < ADVICE_GAP:
            continue
        label = (lambda k: CTA_TYPES.get(k, k)) if g == "cta" else (lambda k: k)
        parts.append(f"{name}: prefer {label(best)} (index {d[best]['mean']:g} over {d[best]['n']} Shorts); "
                     f"avoid {label(worst)} ({d[worst]['mean']:g}, {d[worst]['n']} Shorts)")
    if not parts:
        return ""
    return "What real viewers rewarded on this channel (average view duration, retention, engagement): " + \
        "; ".join(parts) + "."


def remember_tease(video_id, text):
    """A series tease is a promise: it is kept on a list of follow-up ideas (kv "studio_series_teases") so a
    Part 2 can be made, and shown in the Short's pack."""
    from studio import db
    if cta_type(text) != "series":
        return False
    teases = db.get("studio_series_teases", []) or []
    if any(t.get("video") == video_id for t in teases if isinstance(t, dict)):
        return False
    teases.append({"video": video_id, "tease": _t(text)[:160]})
    db.put("studio_series_teases", teases[-50:])
    return True

