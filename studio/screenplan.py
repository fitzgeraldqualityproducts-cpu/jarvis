"""One plan for every piece of text on screen (upgrade 4, Short 117, 2026-12-21).

Short 117 showed the answer card "7,000 of you / more" while the caption said "than 7,000 of you!": the captions
(video._bold_caption_props), the number header (video.huds), the answer card (video.answer_card), the diagrams
(edit.overlay) and the end card (rules.end_card) were each placed by their own code and nothing compared them.
Now they all go on one timeline here before the render, each with its time span and its box on the 1080x1920 frame,
and one set of rules decides what shows:

  - the same information is never shown twice at once: the payoff's answer card takes over the caption that says
    its number (a counter that just holds a number beside its caption, "150 lb", is the number hold Connor approved
    and stays);
  - at most one caption and one supporting graphic: a diagram scene has no counter (video.no_double_numbers),
    and a graphic whose box runs into the caption moves up, or steps aside when there is no room;
  - every box stays inside the phone-safe area (clear of YouTube's title and buttons);
  - a label or card reads as a phrase from the script: its words in the order the voice says them, never ending
    on a dangling word ("MORE THAN, IN" or "7,000 of you more"); a label that doesn't is dropped, its number stays;
  - captions break at phrase ends (break_cost: never after "than", "of", "a" or a number, best after punctuation).

timeline(...) -> items, resolve(items, lines) -> (items, fixes), problems(items, lines) -> what is still wrong.
Plain Python, 0 Claude calls. The finished video is still read back independently (screentext.check)."""
import re

W, H = 1080, 1920
SAFE = {"x0": 60, "x1": W - 130, "y0": 200, "y1": H - 260}     # YouTube's title/buttons: bottom 260 px, right 130 px
GAP = 24                                                       # space kept between a graphic and the caption

# ---------- words ----------

# a caption page or a label never ends on one of these: the phrase goes on in the next words
GLUE = {"a", "an", "the", "this", "that", "these", "those", "your", "my", "our", "their", "its", "his", "her",
        "of", "to", "in", "on", "at", "for", "with", "from", "by", "into", "onto", "about", "than", "as", "per",
        "and", "or", "but", "nor", "more", "less", "fewer", "nearly", "almost", "roughly", "around", "over",
        "under", "just", "only", "very", "so", "too", "is", "are", "was", "were", "be", "been", "will", "would",
        "can", "could", "has", "have", "had", "do", "does", "did", "not", "no", "each", "every", "one", "some"}
# a new page may start well on these: they open a new part of the sentence
OPENERS = {"and", "but", "so", "because", "while", "when", "where", "which", "who", "that", "if", "until",
           "then", "or", "yet", "since", "though", "although"}
NUM = re.compile(r"\d")


def _bare(w):
    return re.sub(r"[^\w%°'-]", "", str(w or "")).lower()


def break_cost(before, after):
    """How bad it is to end a caption page on the word `before` with `after` starting the next one: 0 after
    punctuation, 1 before a word that opens a new part of the sentence, 3 for an ordinary break, 6 after a word that
    needs the next one ("more | than", "of | you", "7,000 | of you")."""
    b = str(before or "")
    if re.search(r"[.,;:!?]['\")]*$", b):
        return 0
    if _bare(b) in GLUE or NUM.search(b):
        return 6
    if _bare(after) == "than":
        return 6
    return 1 if _bare(after) in OPENERS else 3


def dangling(text):
    """True when a label or card ends on a word that needs another one after it ("MORE THAN, IN", "Rising air
    holds the")."""
    ws = [w for w in re.split(r"\s+", str(text or "").strip()) if re.search(r"\w", w)]
    if len(ws) < 2:
        return False
    return _bare(ws[-1]) in GLUE - {"one", "no", "not"} and not re.search(r"[.!?]$", ws[-1])


def toks(text):
    """Lower-case words and numbers ("7,000 of you!" -> ["7000", "of", "you"])."""
    t = re.sub(r"(?<=\d),(?=\d{3})", "", str(text or "").lower().replace("’", "'"))
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?(?:\.\d+)?", t)


NAMED = re.compile(r"\b([A-Z][a-z]+)[- ](\d+)\b(?![.,]\d)(?:\s*([%°]|[A-Za-z]+))?")   # "Voyager 1 messages"
COUNTERS = {"day", "week", "month", "year", "part", "step", "level", "chapter", "phase", "page", "number", "no",
            "round", "lap", "game", "season", "episode", "test", "video", "short", "line", "scene", "figure"}
UNIT_AFTER = {"d", "day", "days", "h", "hr", "hrs", "hour", "hours", "min", "mins", "minute", "minutes", "s", "sec",
              "second", "seconds", "km", "m", "cm", "mm", "mi", "mile", "miles", "ft", "feet", "kg", "g", "lb", "lbs",
              "ton", "tons", "mph", "kph", "times", "x", "percent", "light", "au"}


WORD_SCALE = re.compile(r"\b([a-z]+)\s+(hundred|thousand|million|billion|trillion)\b", re.I)
HALF_A = re.compile(r"\bhalf\s+an?\s+(?=[a-z])", re.I)


def in_digits(text):
    """The text with its number words in digits, so the same number matches however it is written: "a hundred" and
    "100", "93 million" and "93,000,000", "half a gram" and "0.5 gram" (Shorts 85 and 116 showed each pair at once)."""
    from studio import rules

    def scaled(m):
        if not m.group(2):
            return m.group(0)
        return f"{float(m.group(1).replace(',', '')) * rules.SCALE_WORDS[m.group(2).lower()]:.0f}" + (m.group(3) or "")

    def worded(m):
        w = m.group(1).lower()
        n = 1 if w in ("a", "an") else rules.WORD_NUM.get(w)
        return m.group(0) if not n else f"{n * rules.SCALE_WORDS.get(m.group(2).lower(), 100.0):.0f}"
    return HALF_A.sub("0.5 ", WORD_SCALE.sub(worded, rules.HEARD_DIGITS.sub(scaled, str(text or ""))))


def numbers(text):
    """The quantities a text shows. A number that is part of a name ("Voyager 1", "Apollo 11", "Falcon 9": a
    capitalised word right before it, no unit after it) isn't one (Short 118's false "same number twice")."""
    t = in_digits(text)
    named = [m.group(2) for m in NAMED.finditer(t) if m.group(1).lower() not in COUNTERS
             and (m.group(3) or "").lower() not in UNIT_AFTER and m.group(3) not in ("%", "°")]
    out = {w for w in toks(t) if NUM.search(w)}
    for n in named:
        if len(re.findall(rf"(?<![\d.,]){re.escape(n)}(?![\d.,])", t)) == named.count(n):
            out.discard(n)
    return out


def twice(a, b):
    """True when two texts on screen say the same number and both add words of their own ("sound: 761 miles an hour"
    over the caption "travels at 761 miles an hour"). A bare number with its unit ("150 lb") beside the caption is
    the number hold and is fine. The finished-video check (screentext) uses this same rule, so what the plan lets
    through is what the check accepts."""
    def words(t):                                # ("million" belongs to its number)
        return sum(1 for w in toks(in_digits(t)) if not NUM.search(w))
    return bool(numbers(a) & numbers(b)) and words(a) >= 2 and words(b) >= 2


def _subseq(small, big):
    it = iter(big)
    return all(any(w == x for x in it) for w in small)


def out_of_order(text, lines):
    """True when the text's words all come from one spoken line but in a different order ("7,000 of you more" from
    "That water weighs more than 7,000 of you"): a jumbled phrase. Needs 3+ words shared with that line."""
    ws = toks(text)
    if len(ws) < 3:
        return False
    jumbled = False
    for ln in lines or []:
        lw = toks(ln.get("text") if isinstance(ln, dict) else ln)
        if len(set(ws)) < 3 or not all(w in lw for w in ws):
            continue
        if _subseq(ws, lw):
            return False                     # some line says these words in this order
        jumbled = True
    return jumbled


def reads_on(text, lines):
    """True when a label that ends on a joining word reads on into its number as the voice says it ("MORE THAN" +
    "7,000 of you" is "more than 7,000 of you"); "WATER IN" + "Half a gram" is said nowhere."""
    ws = toks(text)
    return bool(ws) and any(_subseq(ws, toks(ln.get("text") if isinstance(ln, dict) else ln)) for ln in lines or [])


# ---------- the timeline ----------

def _caption_box(text, caption, size=None):
    """The box a caption page takes: about 0.56 x font size per character, wrapped to the caption width."""
    size = size or caption.get("size", 66)
    per_line = max(1, int(caption.get("width", 850) / (0.56 * size)))
    n, cur = 1, 0
    for w in str(text or "").split():
        if cur and cur + 1 + len(w) > per_line:
            n, cur = n + 1, len(w)
        else:
            cur = cur + (1 if cur else 0) + len(w)
    h = int(n * size * caption.get("lineHeight", 1.15))
    y = int(caption.get("y", 0.66) * H - h / 2)
    x = int(caption.get("left", 80))
    return (x, y, x + int(caption.get("width", 850)), y + h)


def _hud_box(hud, top=270, left=90, width=850):
    h = (54 if hud.get("label") else 0) + (int(1.15 * (150 if hud.get("answer") else 88)) *
                                          (2 if len(str(hud.get("value") or "")) > 14 else 1))
    h += 50 if hud.get("sub") else 0
    return (left, top, left + width, top + h)


def timeline(pages, caption, starts, hud_list=None, overlays=None, card=None, title=""):
    """Every text on screen as {"kind", "text", "s", "e", "box", "scene", "ref"}: caption pages, the hook title,
    counters and the answer card, diagram cards and the end card. ref points back at the thing to change."""
    items = []
    for i, p in enumerate(pages or []):
        txt = str(p.get("text") or "")
        if txt:
            items.append({"kind": "caption", "text": txt, "s": float(p["s"]), "e": float(p["e"]),
                          "box": _caption_box(txt, caption, caption.get("size", 66) * (1.12 if p.get("reveal") else 1)),
                          "ref": ("page", i)})
    n = max(0, len(starts or []) - 1)
    if title and n:
        items.append({"kind": "title", "text": str(title), "s": float(starts[0]), "e": float(starts[1]),
                      "box": (80, 600, 930, 860), "scene": 0, "ref": ("title", 0)})
    for k, h in enumerate(hud_list or []):
        if k >= n or not isinstance(h, dict) or h.get("hidden"):
            continue
        text = " ".join(x for x in (str(h.get("label") or ""), str(h.get("value") or "")) if x)
        s = float(starts[k]) + float(h.get("textAt") or 0)
        e = float(starts[k + 1])
        if h.get("holdFor"):
            e = min(e, s + float(h["holdFor"]))
        items.append({"kind": "answer" if h.get("answer") else "counter", "text": text, "label": str(h.get("label") or ""),
                      "value": str(h.get("value") or ""), "s": s, "e": e, "box": _hud_box(h), "scene": k,
                      "ref": ("hud", k)})
    for k, ov in (overlays or {}).items():
        if not isinstance(ov, dict) or not 0 <= k < n or not {"x", "y", "w", "h"} <= set(ov):
            continue
        vals = [str(ov.get(f) or "") for f in ("label", "value", "right", "side", "sub")]
        items.append({"kind": "answer" if ov.get("answer") else "diagram", "text": " ".join(v for v in vals if v),
                      "label": str(ov.get("label") or ""), "value": str(ov.get("value") or ov.get("right") or ""),
                      "s": float(starts[k]), "e": float(starts[k + 1]), "scene": k,
                      "box": (ov["x"], ov["y"], ov["x"] + ov["w"], ov["y"] + ov["h"]), "ref": ("overlay", k)})
    if card:
        items.append({"kind": "end", "text": f"{card.get('text', '')} {card.get('sub', '')}".strip(),
                      "s": float(card.get("start", 0)), "e": float(card.get("start", 0)) + float(card.get("seconds", 1.5)),
                      "box": (80, 640, 930, 1200), "ref": ("card", 0)})
    return sorted(items, key=lambda it: (it["s"], it["kind"]))


def _together(a, b):
    return min(a["e"], b["e"]) - max(a["s"], b["s"]) > 0.05


def _hits(a, b, gap=0):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def _inside(box):
    return box[0] >= SAFE["x0"] - 30 and box[2] <= SAFE["x1"] + 30 and box[1] >= SAFE["y0"] - 30 and \
        box[3] <= SAFE["y1"]


GRAPHICS = ("counter", "answer", "diagram")
READABLE = 0.4         # seconds two texts share the screen before a repeat counts (the video check reads every 0.5 s)


def resolve(items, lines=None):
    """Settle every clash before the render. Returns (items, fixes); each fix is {"do", "ref", "why"}:
    hide (a caption the answer card already says, a jumbled label), move (a graphic up, clear of the caption)
    or relabel (a label dropped, its number kept)."""
    items = [dict(it) for it in items]
    fixes = []
    for it in items:
        whole = f"{it.get('label', '')} {it.get('value', '')}".strip()
        if it["kind"] in GRAPHICS and it.get("label") and (dangling(whole) or out_of_order(whole, lines) or
                                                           (dangling(it["label"]) and not reads_on(whole, lines))):
            fixes.append({"do": "relabel", "ref": it["ref"], "to": "",
                          "why": f"label \"{it['label']}\" doesn't read as a phrase from the script"})
            it["text"], it["label"] = it["value"], ""
        if it["kind"] in GRAPHICS and it.get("value") and out_of_order(it["value"], lines):
            fixes.append({"do": "hide", "ref": it["ref"],
                          "why": f"\"{it['value']}\" puts the script's words in the wrong order"})
            it["hidden"] = True
    for a in items:
        if a.get("hidden") or a["kind"] not in ("answer",):
            continue
        nums = numbers(a["value"] or a["text"])
        for c in items:
            if c["kind"] != "caption" or c.get("hidden") or not _together(a, c):
                continue
            if nums and nums & numbers(c["text"]):
                c["hidden"] = True
                fixes.append({"do": "hide", "ref": c["ref"],
                              "why": f"caption \"{c['text']}\" repeats the answer card \"{a['text']}\""})
    # a counter's or diagram's own words beside a caption with the same number (Shorts 85, 94 and 120 were rendered,
    # then failed for it): the label goes and the number stays; when the number itself comes with a phrase the caption
    # says, a counter steps aside, and a diagram stays and takes over the caption, as the answer card does
    for g in items:
        if g.get("hidden") or g["kind"] not in GRAPHICS:
            continue
        for c in items:
            if c["kind"] not in ("caption", "title") or c.get("hidden") or \
                    min(g["e"], c["e"]) - max(g["s"], c["s"]) < READABLE:
                continue
            label, value = g.get("label", ""), g.get("value", "")
            if c["kind"] == "title" and g["kind"] == "counter" and numbers(g["text"]) & numbers(c["text"]):
                g["hidden"] = True                 # the opening question is big already ("25 seconds" over "Count to 25")
                fixes.append({"do": "hide", "ref": g["ref"], "why": f"the opening says \"{g['text']}\" itself"})
                break
            if label and (twice(label, c["text"]) or twice(f"{label} {value}", c["text"])):
                fixes.append({"do": "relabel", "ref": g["ref"], "to": "",
                              "why": f"label \"{label}\" repeats the caption \"{c['text']}\""})
                g["text"], g["label"] = value, ""
            if twice(value, c["text"]):
                if g["kind"] == "counter":
                    g["hidden"] = True
                    fixes.append({"do": "hide", "ref": g["ref"],
                                  "why": f"counter \"{value}\" repeats the caption \"{c['text']}\""})
                    break
                if c["kind"] == "caption":
                    c["hidden"] = True
                    fixes.append({"do": "hide", "ref": c["ref"],
                                  "why": f"caption \"{c['text']}\" repeats the diagram \"{value}\""})
    for g in items:
        if g.get("hidden") or g["kind"] not in GRAPHICS:
            continue
        for c in items:
            if c["kind"] != "caption" or c.get("hidden") or not _together(g, c) or not _hits(g["box"], c["box"], GAP):
                continue
            up = g["box"][3] + GAP - c["box"][1]
            nb = (g["box"][0], g["box"][1] - up, g["box"][2], g["box"][3] - up)
            if nb[1] >= SAFE["y0"] and not any(o is not g and not o.get("hidden") and o["kind"] in GRAPHICS and
                                               _together(o, g) and _hits(nb, o["box"]) for o in items):
                fixes.append({"do": "move", "ref": g["ref"], "dy": -up,
                              "why": f"{g['kind']} ran into the caption \"{c['text']}\""})
                g["box"] = nb
            else:
                g["hidden"] = True
                fixes.append({"do": "hide", "ref": g["ref"], "why": f"{g['kind']} had no room above the caption"})
            break
    for i, a in enumerate(items):
        if a.get("hidden") or a["kind"] not in GRAPHICS:
            continue
        for b in items[i + 1:]:
            if b.get("hidden") or b["kind"] not in GRAPHICS or not _together(a, b):
                continue
            # two graphics at once: the counter steps aside for the diagram or answer (one supporting graphic)
            loser = a if a["kind"] == "counter" else b if b["kind"] == "counter" else None
            if loser is not None and (_hits(a["box"], b["box"]) or numbers(a["text"]) & numbers(b["text"])):
                loser["hidden"] = True
                fixes.append({"do": "hide", "ref": loser["ref"], "why": "two graphics at once; the counter steps aside"})
    return items, fixes


def problems(items, lines=None):
    """What is still wrong on the plan (the tests use this; video.render keeps the list in its report)."""
    out = []
    live = [it for it in items if not it.get("hidden")]
    for i, a in enumerate(live):
        if a["kind"] != "caption" and not _inside(a["box"]):
            out.append(f"{a['kind']} \"{a['text'][:30]}\" is outside the safe area")
        if a["kind"] in GRAPHICS and (dangling(f"{a.get('label', '')} {a.get('value', '')}") or
                                      out_of_order(a["text"], lines)):
            out.append(f"{a['kind']} \"{a['text'][:30]}\" doesn't read as a phrase")
        for b in live[i + 1:]:
            if not _together(a, b):
                continue
            if _hits(a["box"], b["box"]):
                out.append(f"\"{a['text'][:24]}\" and \"{b['text'][:24]}\" overlap at {max(a['s'], b['s']):.1f} s")
            if "caption" in (a["kind"], b["kind"]) and "answer" in (a["kind"], b["kind"]) and \
                    numbers(a["text"]) & numbers(b["text"]):
                out.append(f"\"{a['text'][:24]}\" and \"{b['text'][:24]}\" say the same number at once")
            elif {a["kind"], b["kind"]} & {"caption", "title"} and {a["kind"], b["kind"]} & set(GRAPHICS) and \
                    min(a["e"], b["e"]) - max(a["s"], b["s"]) >= READABLE and twice(a["text"], b["text"]):
                out.append(f"\"{a['text'][:24]}\" and \"{b['text'][:24]}\" say the same number twice")
        same_time = [b for b in live if b["kind"] in GRAPHICS and _together(a, b)]
        if a["kind"] in GRAPHICS and len(same_time) > 1:
            out.append(f"{len(same_time)} graphics at once at {a['s']:.1f} s")
    return sorted(set(out))


def apply(fixes, pages, hud_list, overlays):
    """Carry the plan's fixes back to what Remotion draws: a hidden caption page keeps its words (timing) with no
    text; a hidden counter becomes None; a relabelled one loses its label; a moved diagram card moves."""
    pages = [dict(p) for p in pages or []]
    hud_list = list(hud_list or [])
    overlays = dict(overlays or {})
    for f in fixes:
        kind, k = f["ref"]
        if kind == "page" and k < len(pages) and f["do"] == "hide":
            pages[k]["text"], pages[k]["hidden"] = "", True
        elif kind == "hud" and k < len(hud_list) and isinstance(hud_list[k], dict):
            if f["do"] == "hide":
                hud_list[k] = None
            elif f["do"] == "relabel":
                hud_list[k] = dict(hud_list[k], label="")
        elif kind == "overlay" and k in overlays:
            if f["do"] == "hide":
                overlays.pop(k)
            elif f["do"] == "relabel":
                overlays[k] = dict(overlays[k], label="")
            elif f["do"] == "move":
                overlays[k] = dict(overlays[k], y=int(overlays[k]["y"] + f["dy"]))
    return pages, hud_list, overlays


def plan(pages, caption, starts, hud_list=None, overlays=None, card=None, title="", lines=None):
    """The whole step: timeline, resolve, apply. Returns (pages, hud_list, overlays, report)."""
    items = timeline(pages, caption, starts, hud_list, overlays, card, title)
    items, fixes = resolve(items, lines)
    pages, hud_list, overlays = apply(fixes, pages, hud_list, overlays)
    return pages, hud_list, overlays, {"items": len(items), "fixes": [f["why"] for f in fixes][:12],
                                       "left": problems(items, lines)[:8]}


def value_time(ov, words, s0, s1):
    """Seconds after s0 when the voice says the diagram's number (its answer: an equation's right side, else its
    value), from the voice's own word timings; None when it isn't said in [s0, s1). Short 118: "= 173" popped in on
    the card's timer about 2 s before the narrator said "173" (one line held both the sunlight time and the answer)."""
    from studio import rules
    if not isinstance(ov, dict):
        return None
    vals = rules._screen_values(in_digits(ov.get("right") if ov.get("kind") == "equation" else ov.get("value")))
    if not vals:
        return None
    target = vals[0][0]
    ws = [w for w in words or [] if s0 - 0.05 <= float(w.get("s") or 0) < s1]
    def says(a, b):
        return rules.is_heard(target, rules.heard(" ".join(str(w.get("w") or "") for w in ws[a:b])))
    for n in (1, 2, 3, 4):                 # the shortest run of words that says it ("173", "a billion"), earliest first
        for i in range(len(ws) - n + 1):
            if says(i, i + n) and (n == 1 or not says(i + 1, i + n)):
                return round(max(0.0, float(ws[i]["s"]) - s0), 3)
    return None


SAID_LEAD = 0.15         # a number comes in this many seconds before its word starts
MIN_SHOWN = 1.2          # and is on screen at least this long before the scene ends


def wait_for_voice(hud_list, words, starts):
    """The counters, each with "textAt" (seconds into its scene) when the voice says its number later in the line: the
    re-made Short 94 showed "1,100 flashes" while the voice was still at "tap your desk once a second to 25". The
    opening's counter, and one whose number isn't said, stay as they are."""
    out = list(hud_list or [])
    for k, h in enumerate(out):
        if not 0 < k < len(starts) - 1 or not isinstance(h, dict) or h.get("carried") or not h.get("value"):
            continue
        at = value_time({"value": h["value"]}, words, starts[k], starts[k + 1])
        if at is None:
            continue
        at = min(at - SAID_LEAD, starts[k + 1] - starts[k] - MIN_SHOWN)
        if at > 0.6:
            out[k] = dict(h, textAt=round(at, 3))
    return out


def mode():
    """Config "screen_plan": on (default) | off."""
    try:
        from studio import config
        return str(config.general().get("screen_plan", "on")).lower() != "off"
    except Exception:
        return True
