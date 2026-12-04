"""What people really type into YouTube search: free search suggestions as proven demand for ideas.

YouTube's search box suggests the searches people make most ("how long would it take to walk to the moon").
For each pillar Jarvis asks for the suggestions that follow a few question openings plus the pillar's own words,
once a day (cached), and keeps the ones that read like a question a Short can answer.

They're used two ways, neither costing a Claude call:
  * the free idea finder (studio/freeideas.py) starts ideas from them, so an idea answers something people search
  * the usual Claude idea search gets them as a hint line ("real searches people make")

It's the same public suggestion list the YouTube search box shows (no key, no sign-in; nothing is posted).
If it's unreachable or changes shape, the list is just empty. Config "studio.yt_searches": false turns it off."""
import datetime
import json
import re
import urllib.parse

from studio import config, db

SUGGEST = "https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=en&q="
OPENINGS = ("how long would it take to", "what if", "why is the", "how big is", "how fast is", "what happens if",
            "how many")
QUESTION = re.compile(r"^(how|what|why|can|could|is|are|does|do|would|will|which|when|where)\b", re.I)
SKIP = re.compile(r"\b(song|lyrics|meme|minecraft|roblox|fortnite|gta|movie|trailer|episode|season|tiktok|asmr|"
                  r"prank|reaction|music|full|live|vs\.?\s*\w+ fight|anime|ft\.?|feat\.?)\b", re.I)
GET = None            # tests swap this: query -> [suggestions]


def on():
    try:
        return config.general().get("yt_searches", True) is not False
    except Exception:
        return True


def _fetch(query):
    if GET:
        return GET(query)
    from studio import topics
    raw = topics._api(SUGGEST + urllib.parse.quote(query))
    m = re.search(r"\[.*\]", raw, re.S)                     # ["query", ["suggestion", ...], ...]
    ans = json.loads(m.group(0)) if m else []
    out = ans[1] if isinstance(ans, list) and len(ans) > 1 and isinstance(ans[1], list) else []
    return [s if isinstance(s, str) else (s[0] if isinstance(s, list) and s else "") for s in out]


def suggestions(query, today=None):
    """YouTube's search suggestions for this text (cached for the day); [] when off or unreachable."""
    if not on():
        return []
    today = today or datetime.date.today()
    key = f"ytsuggest_{today.isoformat()}_{query.lower()[:80]}"
    hit = db.get(key)
    if hit is not None:
        return hit
    try:
        out = [str(s).strip() for s in _fetch(query) if str(s).strip()][:10]
    except Exception:
        return []
    db.put(key, out)
    return out


def _words(pillar):
    from studio import topics
    text = f"{pillar.get('name', '')} {pillar.get('description', '')}"
    return [w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in topics.STOP][:3]


def good(s):
    """A search that reads like a question a science Short can answer."""
    s = str(s).strip()
    return 4 <= len(s.split()) <= 14 and bool(QUESTION.match(s)) and not SKIP.search(s)


def for_pillar(pillar, limit=12, today=None):
    """Real searches for one pillar: the openings alone and with the pillar's words, questions only, newest
    ideas first, nothing already covered by an idea or a video."""
    from studio import topics
    queries = list(OPENINGS) + [f"{o} {w}" for w in _words(pillar) for o in OPENINGS[:3]]
    seen, out = set(), []
    for q in queries:
        for s in suggestions(q, today):
            k = s.lower()
            if k in seen or not good(s):
                continue
            seen.add(k)
            if topics.is_duplicate(s)[0]:
                continue
            out.append(s)
            if len(out) >= limit:
                return out
    return out


def hint(pillar, limit=12):
    """A line for the Claude idea prompt, or ""."""
    try:
        found = for_pillar(pillar, limit)
    except Exception:
        return ""
    if not found:
        return ""
    return ("\nReal searches people type into YouTube right now (proven demand; prefer topics that answer one, "
            "only if it fits this pillar and has a real number to show): " + "; ".join(found))
