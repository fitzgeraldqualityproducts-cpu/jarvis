"""Fun formats (Connor's pick 3, 2026-12-07): new kinds of Short mixed in with the normal explainer.

  guess     "Guess first": the viewer is asked to guess the number before it is shown, then the reveal
  survive   "Would you survive...?": the viewer is put inside an extreme place or moment, one number decides it
  rank      "Rank these 3": three things the viewer knows, ranked by one surprising number

Every format keeps every rule (facts, one calculation, word limits, hook shapes, CTA types); it only changes how
the story is told. Ships OFF (CLAUDE.md habit): config "fun_formats" false until Connor approves a sample.
  "fun_formats": true            all three take turns
  "fun_formats": ["guess", ...]  only these
  "fun_formats_every": 2         one Short in this many gets a format (default 2: every other Short)
A sample: `python -m studio test --format guess` (this run only, config untouched).

A topic keeps the format it was given (kv "studio_formats"), so its rewrites are told the same way."""
from studio import db

KEY = "studio_formats"
FORMATS = {
    "guess": {
        "name": "Guess first",
        "say": "FORMAT \"Guess first\": the hook dares the viewer to guess the Short's big number (\"Guess how heavy "
               "a cloud is?\"). Line 2 gives them a second to guess with two plain choices to pick between (\"A car? "
               "A hundred elephants?\"). Then the setup and the one calculation build to the reveal, which is the "
               "payoff. End with the over-or-under CTA: \"Did you guess higher or lower? Comment which.\"",
    },
    "survive": {
        "name": "Would you survive?",
        "say": "FORMAT \"Would you survive?\": the hook asks the viewer if THEY could survive one extreme place or "
               "moment (\"Could you survive Venus for a minute?\"). Put them there in the second person (\"you step "
               "out...\"), then one number from the facts decides it, worked out in the one calculation (how long "
               "they'd last, how far they'd fall, how hot it gets). The payoff is the verdict in plain words. End with "
               "a binary CTA: \"Would you stay or run?\" Stay honest: no gore, no made-up symptoms; "
               "only what the facts say.",
    },
    "rank": {
        "name": "Rank these 3",
        "say": "FORMAT \"Rank these 3\": the hook asks the viewer to rank three things they already know by one "
               "measure (\"Rank these three by heat?\"). Name the three plainly in line 2, then reveal them from "
               "least to most, each with its number from the facts and a quick everyday comparison. The surprise is "
               "the order: the one most people put last comes first (the payoff). The one calculation compares the "
               "top and the bottom (\"that's 40 times hotter\"). End with \"Comment your ranking before the reveal.\" "
               "All three numbers must be in the facts.",
    },
}
force = None                 # set by `--format NAME` for one run (a sample); never saved to config


def chosen():
    """The formats switched on in config ([] when off)."""
    try:
        from studio import config
        v = config.general().get("fun_formats", False)
    except Exception:
        v = False
    if v is True:
        return list(FORMATS)
    if isinstance(v, (list, tuple)):
        return [f for f in v if f in FORMATS]
    if isinstance(v, str) and v in FORMATS:
        return [v]
    return []


def _every():
    try:
        from studio import config
        return max(1, int(config.general().get("fun_formats_every", 2)))
    except Exception:
        return 2


def _assigned():
    got = db.get(KEY, {}) or {}
    return got if isinstance(got, dict) else {}


def for_topic(topic, assign=True):
    """The format name for this topic ("" = the normal explainer). A topic keeps what it was given."""
    tid = (topic or {}).get("id")
    got = _assigned()
    if tid is not None and str(tid) in got and not force:
        return got[str(tid)] if got[str(tid)] in FORMATS else ""
    if force in FORMATS:
        name = force
    else:
        on = chosen()
        if not on or not assign:
            return ""
        n = len(got)                                       # Shorts assigned so far: formats take turns with normal ones
        made = [v for v in got.values() if v in FORMATS]
        name = on[len(made) % len(on)] if n % _every() == _every() - 1 else ""
    if tid is not None:
        got[str(tid)] = name
        db.put(KEY, got)
    return name


def instruction(topic):
    """The writer's extra block for this topic's format, or ""."""
    try:
        name = for_topic(topic)
    except Exception:
        return ""
    return FORMATS[name]["say"] if name else ""
