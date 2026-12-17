"""How sure science is about each claim (ChatGPT master upgrade, fix 1, Connor 2026-12-17: "do all 6").

The fact-check (the same Claude call, no extra one) now labels every checked claim:
  established   measured, observed or textbook: say it plainly
  estimate      a best figure with a range (ages, counts, populations, future drift): "about", "roughly"
  theory        a leading idea, early finding or debated hypothesis: "scientists think", "may"
  hypothetical  the Short's own what-if or thought experiment: already framed as one

When an estimate or a theory is said as a flat fact, Jarvis adds the missing word himself ("about 887 years",
"Scientists think ..."), for free. This never stops a Short and never changes a verdict: strictness "loose"
(PR 216) decides what fails, exactly as before. The labels are saved with the claims, so each Short's notes
(studio/pack.py) show them.

Config studio "certainty_words": true (default) adds the words; false only records the labels."""
import re

STATUSES = ("established", "estimate", "theory", "hypothetical")

ASK = """
For every claim also give "status": "established" (measured, observed or textbook), "estimate" (a best figure with a
real range or uncertainty, e.g. an age, a count, a future amount), "theory" (a leading idea, early finding or debated
hypothesis, not confirmed) or "hypothetical" (the script's own what-if or thought experiment)."""

# words that already tell the viewer a figure or idea isn't exact or certain
HEDGED = re.compile(r"\b(about|roughly|around|near|nearly|almost|approximately|some|over|under|more than|less than|up to|"
                    r"at least|at most|close to|estimated?|perhaps|maybe|may|might|could|likely|probably|possibly|"
                    r"thought|think|thinks|believe[sd]?|suggests?|seems?|appears?|if|imagine|picture|say|what if|"
                    r"theory|idea|guess|predict\w*|expected|should)\b|~|≈", re.I)
NUMBER = re.compile(r"(?<![\w.,])(\d[\d,]*(?:\.\d+)?)")
# a sentence that starts with one of these is lowercased after "Scientists think " (anything else is a name)
LOWER_OK = {"the", "a", "an", "this", "that", "it", "its", "it's", "there", "these", "those", "most", "some", "each",
            "every", "our", "your", "we", "you", "they", "their", "all", "one", "life", "water", "ice", "light"}


def on():
    try:
        from studio import config
        return config.general().get("certainty_words", True) is not False
    except Exception:
        return True


def status_of(claim):
    s = str((claim or {}).get("status") or "").strip().lower()
    return s if s in STATUSES else None


def hedge_line(text, status):
    """The line with the one word it is missing, or the line as it was."""
    t = str(text or "")
    if not t.strip() or HEDGED.search(t):
        return t
    if status == "estimate":
        m = NUMBER.search(t)
        if not m:
            return t
        return t[:m.start()] + "about " + t[m.start():]
    if status == "theory":
        lead = t.lstrip()
        first = lead.split(" ", 1)[0]
        if first.lower().strip(",.") in LOWER_OK:
            lead = lead[0].lower() + lead[1:]
        return "Scientists think " + lead
    return t


def apply(draft, claims):
    """Adds the missing words to the draft's lines in place (never the hook, line 1, or the last line, the call to
    action). Returns [{"line", "status", "before", "after"}] for every line changed."""
    if not on():
        return []
    lines = draft.get("lines") or []
    changed, done = [], set()
    for c in claims or []:
        n, st = c.get("line"), status_of(c)
        if st not in ("estimate", "theory") or not isinstance(n, int) or n in done:
            continue
        if not 1 < n < len(lines) or not isinstance(lines[n - 1], dict):
            continue
        if c.get("verdict") == "wrong":
            continue                           # a wrong line is the fact-check's business, not a word to add
        before = str(lines[n - 1].get("text") or "")
        after = hedge_line(before, st)
        if after != before:
            lines[n - 1]["text"] = after
            done.add(n)
            changed.append({"line": n, "status": st, "before": before, "after": after})
    return changed
