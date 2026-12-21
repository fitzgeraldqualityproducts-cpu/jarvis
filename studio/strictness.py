"""How hard the studio's judges are (Connor, 2026-12-17: "loosen the checker guardrails significantly. this channel
should be entertaining too"). Over 14 days 12 real Shorts failed: 9 at the script/fact-check and 3 at QA gates.

Config studio "strictness": "loose" (the default) or "strict" (the rules as they were before).

Loose:
- fact-check: a line fails only when a source contradicts it with a number more than 10% off, or contradicts it
  outright with no number to compare; an unsupported line that states no number of its own (an analogy, a hedge,
  playful framing, common knowledge) is a note
- idea finder: fun needs 4/10 (strict: 6), originality 4/10 (3 for a really fun idea; strict: 5), a 2-step
  answer and up to 2 terms a viewer hasn't heard are fine
- critic: hook, pacing and CTA need 6/10 (strict: 8); originality needs 4/10 (strict: 5)
- story check: only a maths or physics mistake (the formula's answer, units, a wrong model) stops a script
- QA: the phone check and the story check advise; the final-cut review fails only under 5/10; one supporting
  source of any kind passes the sources check
Wrong facts or maths, the guarded channel-safety files, the technical video checks (black or blank frames,
missing pictures, sync, decoding, captions, resolution) and the daily Claude-call cap stay exactly as strict.
What a strict check would have stopped is saved as a lesson ("advisory (loose): ...") so the writer still learns."""

DEFAULT = "loose"             # used when the config doesn't say
STRICT_CRITIC_MIN, LOOSE_CRITIC_MIN = 8, 6
STRICT_ORIGINAL_MIN, LOOSE_ORIGINAL_MIN = 5, 4
# the idea finder (topics.reasons), loose values (Connor's "loosen the checker guardrails", 2026-12-17: the idea pool
# ran dry, 0 of 9 ideas kept): fun 6 -> 4; a 2-step answer is fine (dropped at 3, strict at 2); up to 2 unfamiliar
# terms (dropped at 3, strict at 2); originality 5 -> 4 (3 for a really fun idea)
IDEA_LOOSE = {"fun_min": 4, "steps_max": 3, "jargon_max": 3, "original_at": 4, "original_floor": 3}
LOOSE_REVIEW_MIN = 5          # the final-cut review's overall score a loose Short needs
NUMBER_TOLERANCE = 0.10       # a contradicted number this close to the source's is a note when loose
STORY_KINDS_STRICT = ("model_result", "units", "model")    # story-check kinds that still stop a loose script
# upgrade 4: a volume said as one length ("shape") stops only a strict script; a loose one gets it fixed for free
# (calcledger.repair: "a kilometer wide" -> "a kilometer on each side") and a note for the rewrite
LESSON = "advisory (loose): "


def mode():
    try:
        from studio import config
        m = str(config.general().get("strictness", DEFAULT)).strip().lower()
    except Exception:
        m = DEFAULT
    return "strict" if m == "strict" else "loose"


def loose():
    return mode() == "loose"


def critic_min():
    return LOOSE_CRITIC_MIN if loose() else STRICT_CRITIC_MIN


def original_min():
    return LOOSE_ORIGINAL_MIN if loose() else STRICT_ORIGINAL_MIN


def remember(stage, findings, topic=None, video_id=None):
    """Saves what a strict check would have stopped as lessons, so the writer keeps learning from it."""
    items = [LESSON + str(f)[:380] for f in findings or [] if str(f).strip()]
    if not items:
        return []
    try:
        from studio import lessons
        return lessons.record(stage, items, topic, video_id)
    except Exception:
        return []
