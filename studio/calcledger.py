"""Claim and calculation ledger (upgrade 4, Short 117, 2026-12-21).

Short 117's maths was right (0.5 g of water per cubic meter x 1 billion cubic meters = 500,000 kg = about 1.1 million
lb = about 7,300 people at 150 lb), but the narration said "a cloud a kilometer wide fills a billion of them": a width
alone is not a volume. The maths assumed a 1 km x 1 km x 1 km cube and never said so, and it gave the water content
(which varies a lot between clouds) as if every cloud held exactly that.

This module writes every number of the writer's model into one ledger, re-runs the calculation on its own and finds
explanations that don't match a correct calculation:

ledger(model, lines, claims=None) -> [{"claim", "value", "unit", "formula", "inputs", "assumptions", "source",
                                       "confidence", "status"}]
    status: "said" / "hidden" (an input), "verified" (re-run, dimensions agree, rounding OK), "mismatch",
            "unchecked" (no formula to re-run)
shape_check(model, lines) -> issues    a volume or area built from one length ("a kilometer wide") must say its shape
                                       ("a cube a kilometer on each side", "a cubic kilometer"): hard (maths)
typical_check(model, lines) -> issues  a value that varies (a content, density or average from a source) is said as
                                       typical ("a typical puffy cloud", "about"): advice for the rewrite
check(draft) -> issues                 both, in narrative.evaluate's format

Plain Python on the model the writer already returns: 0 Claude calls. Nothing here is about clouds: any volume,
area, density or average in any subject goes through the same checks."""
import ast
import re

LENGTH_WORDS = (r"nanometers?|micrometers?|millimeters?|centimeters?|kilometers?|kilometres?|meters?|metres?|"
                r"inch(?:es)?|feet|foot|yards?|miles?|mm|cm|km|m|ft|mi")
ONE_SIDE = re.compile(rf"\b(?:\d[\d,.]*|a|an|one|half a|two|three|four|five|ten|hundred)[\s-]*(?:{LENGTH_WORDS})"
                      r"[\s-]+(wide|across|long|tall|high|deep|thick|in diameter|around)\b", re.I)
SHAPE = re.compile(r"\b(cubes?|cubic|box(?:es)?|blocks?|squares?|spheres?|balls?|on (?:each|every|a) side|each side|"
                   r"(?:wide|tall|high|deep|long),? (?:and|by) (?:tall|high|deep|wide|long)|by \d|\d\s*[x×]\s*\d|"
                   r"cylinders?|columns?|slabs?|layers? \S+ (?:thick|deep))", re.I)
HEDGE = re.compile(r"\b(typical(?:ly)?|about|around|roughly|average|on average|usually|often|some|can|up to|"
                   r"nearly|almost|approximately|estimated?|varies|or so|say|imagine|picture|if)\b|~|≈", re.I)
VARIES = re.compile(r"\b(content|density|concentration|average|typical|per cubic|per square|per (?:liter|litre)|"
                    r"varies|range|estimate|usually|about)\b", re.I)
ROUND_TOL = 0.12             # a said number may be rounded this much from the re-run result ("about 7,000" for 7,349)


def _dims(unit):
    from studio import narrative
    pu = narrative.parse_unit(unit)
    return pu[0] if pu else None


def _qs(model):
    return [q for q in (model or {}).get("quantities") or [] if isinstance(q, dict) and str(q.get("name") or "").strip()]


def _texts(lines):
    return [str(ln.get("text") if isinstance(ln, dict) else ln or "") for ln in lines or []]


def _said_in(val, texts):
    """The 1-based line that says val, or None."""
    from studio import narrative
    if val is None:
        return None
    for i, t in enumerate(texts, 1):
        if narrative.heard(val, narrative.spoken(t)) or narrative.heard(abs(val), narrative.spoken(t)):
            return i
    return None


def _source(q, claims):
    src = str(q.get("from") or "")
    m = re.match(r"F(\d+)", src)
    if m and claims:
        k = int(m.group(1)) - 1
        if 0 <= k < len(claims) and isinstance(claims[k], dict):
            c = claims[k]
            return c.get("url") or c.get("source") or src, c.get("confidence")
    if src.lower().startswith(("calc", "result")):
        return "worked out", 1.0
    if src.lower().startswith("example"):
        return "an example value (said as one)", None
    return src or "unknown", None


def rerun(model):
    """(value in the result's unit, dims OK, note) for the model's own formula, re-run with units; (None, False, why)
    when it can't be."""
    from studio import narrative
    f = model.get("formula") if isinstance(model.get("formula"), dict) else {"expr": model.get("formula")}
    expr = narrative.last_step(str((f or {}).get("expr") or "").strip())
    expr = re.split(r"(?<![=<>!])=(?!=)", expr)[-1].strip() if expr else ""
    if not expr:
        return None, False, "no formula"
    env = {}
    for q in _qs(model):
        val, pu = narrative._num(q.get("value")), narrative.parse_unit(q.get("unit"))
        if val is not None and pu is not None:
            env[re.sub(r"\W", "_", str(q["name"]).strip())] = (val * pu[1], pu[0])
    try:
        node = narrative._parse(expr)
        narrative._alias({n.id for n in ast.walk(node) if isinstance(n, ast.Name)}, _qs(model), env)
        val, dims = narrative._dim_eval(node, env, [])
    except Exception as e:
        return None, False, f"couldn't re-run {expr!r} ({str(e)[:60]})"
    res = model.get("result") if isinstance(model.get("result"), dict) else {}
    ru = narrative.parse_unit(res.get("unit")) if res.get("unit") else None
    if ru is None:
        return val, True, expr
    if ru[0] != dims:
        return val / ru[1], False, f"{expr} gives {narrative._dims_txt(dims)}, the answer is in {res.get('unit')}"
    return val / ru[1], True, expr


def ledger(model, lines, claims=None):
    """Every number of the model, with where it comes from and whether it checks out."""
    from studio import narrative
    model = model if isinstance(model, dict) else {}
    texts = _texts(lines)
    assumptions = [str(a.get("what") if isinstance(a, dict) else a) for a in model.get("assumptions") or []]
    out = []
    for q in _qs(model):
        val = narrative._num(q.get("value"))
        src, conf = _source(q, claims)
        line = _said_in(val, texts)
        out.append({"claim": str(q.get("means") or q["name"]), "value": val, "unit": str(q.get("unit") or ""),
                    "formula": "", "inputs": [], "assumptions": [], "source": src, "confidence": conf,
                    "status": "said" if line else "hidden", "line": line})
    res = model.get("result") if isinstance(model.get("result"), dict) else {}
    if res or model.get("formula"):
        got, ok, note = rerun(model)
        rv = narrative._num(res.get("value"))
        status = "unchecked" if got is None else "mismatch" if not ok else "verified"
        if got is not None and ok and rv is not None and not narrative._close(got, rv, ROUND_TOL):
            status, note = "mismatch", f"{note} works out to {narrative.fmt(got)}, the script says {narrative.fmt(rv)}"
        # the voice may round the result, at most ROUND_TOL ("more than 7,000" for 7,349)
        line = next((i for i, t in enumerate(texts, 1) if rv is not None and
                     any(narrative._close(x, rv, ROUND_TOL) for x in narrative.spoken(t))), None)
        f = model.get("formula") if isinstance(model.get("formula"), dict) else {"expr": model.get("formula")}
        names = re.findall(r"[A-Za-z_]\w*", str((f or {}).get("expr") or ""))
        out.append({"claim": str(model.get("answer") or "the result"), "value": rv if rv is not None else got,
                    "unit": str(res.get("unit") or ""), "formula": str((f or {}).get("expr") or ""),
                    "inputs": [n for n in dict.fromkeys(names) if any(re.sub(r"\W", "_", str(q["name"])) == n
                                                                       for q in _qs(model))],
                    "assumptions": assumptions, "source": "worked out", "confidence": 1.0 if status == "verified" else None,
                    "status": status, "recalculated": got, "note": note, "line": line})
    return out


def shape_check(model, lines):
    """A volume or area that the narration only gives one length for. [{"hard", "kind": "shape", "line", "text"}]"""
    model = model if isinstance(model, dict) else {}
    texts = _texts(lines)
    big = [q for q in _qs(model) if (_dims(q.get("unit")) or {}).get("L") in (2, 3) and len(_dims(q.get("unit"))) == 1]
    if not big:
        return []
    said_shape = any(SHAPE.search(re.sub(r"\bcubic (?:meter|metre|foot|inch|centimeter)s? of\b", "", t, flags=re.I))
                     for t in texts)
    # "each cubic meter of cloud holds..." is the density's unit, not the shape of the whole thing
    if said_shape:
        return []
    for i, t in enumerate(texts, 1):
        m = ONE_SIDE.search(t)
        if m:
            kind = "volume" if any((_dims(q.get("unit")) or {}).get("L") == 3 for q in big) else "area"
            fix = ("a cube a kilometer on each side" if kind == "volume" else "a square a kilometer on each side")
            return [{"hard": True, "kind": "shape", "line": i,
                     "text": f"line {i} gives only one size (\"{m.group(0)}\") but the maths uses a {kind}: say the "
                             f"shape you assume, with every side (e.g. \"{fix}\"), or say the {kind} itself"}]
    return []


def repair(draft):
    """Free fix for a shape gap: "a cloud a kilometer wide" -> "a cloud a kilometer on each side" (the cube the maths
    assumed). Changes draft["lines"] in place; returns [{"line", "before", "after"}]."""
    model = draft.get("model") if isinstance(draft.get("model"), dict) else None
    lines = draft.get("lines") or []
    out = []
    for it in shape_check(model, lines) if model else []:
        k = it["line"] - 1
        ln = lines[k] if 0 <= k < len(lines) else None
        text = str(ln.get("text") if isinstance(ln, dict) else ln or "")
        m = ONE_SIDE.search(text)
        if not m or m.group(1).lower() not in ("wide", "across", "long", "tall", "high", "deep"):
            continue
        new = text[:m.start(1)] + "on each side" + text[m.end(1):]
        if isinstance(ln, dict):
            lines[k] = dict(ln, text=new)
        else:
            lines[k] = new
        out.append({"line": it["line"], "before": text, "after": new})
    if out:
        draft["lines"] = lines
    return out


def typical_check(model, lines):
    """A sourced value that varies (a content, density, average) said as if exact. Advice only."""
    from studio import narrative
    model = model if isinstance(model, dict) else {}
    texts = _texts(lines)
    out = []
    for q in _qs(model):
        src = str(q.get("from") or "").lower()
        if src.startswith(("calc", "result", "example", "standard")) or narrative.is_conversion(q):
            continue
        if not (VARIES.search(f"{q.get('means') or ''} {q.get('name') or ''}") or "/" in str(q.get("unit") or "")
                or " per " in f" {q.get('unit') or ''} "):
            continue
        line = _said_in(narrative._num(q.get("value")), texts)
        if line and not HEDGE.search(texts[line - 1]):
            out.append({"hard": False, "kind": "typical", "line": line,
                        "text": f"line {line} gives {q.get('means') or q['name']} as exact, but it varies: say it is "
                                "typical (\"a typical puffy cloud holds about...\")"})
    return out


def check(draft):
    model = draft.get("model") if isinstance(draft.get("model"), dict) else None
    if not model:
        return []
    lines = draft.get("lines") or []
    return shape_check(model, lines) + typical_check(model, lines)


ROOT = {"shape": ("a volume or area was worked out from one length the narration said",
                  "when the maths needs a volume or area, say the shape and every side you assume (\"a cube a "
                  "kilometer on each side\")"),
        "typical": ("a value that varies was said as if it were exact",
                    "say a varying value as typical or about (\"a typical puffy cloud holds about...\")")}
