"""Free idea top-up: new Shorts ideas without a Claude web search.

Where the ideas come from (all free, no keys):
  * what people are reading: the most-read English Wikipedia articles yesterday (trends.reading_now)
  * what's about to happen in space: upcoming launches from Launch Library 2 (thespacedevs.com, cached a day)
  * what people search: YouTube's own search suggestions for question openings (studio/searches.py), each
    matched to its Wikipedia article, so the idea answers a question people really type
  * the pillar itself: a Wikipedia search on the pillar's name, a different page of results each run

For each seed the code reads the Wikipedia article and keeps sentences that state numbers, and adds one or two
agency pages (.gov, NASA, ESA ...) the article links to as second sources. The local brain (Ollama on this
computer) turns those facts into a working title, angle and hook. Nothing here asks Claude: the ideas then go
through the same rating call (one Claude call per batch, no web search) and the same gates as every other idea,
so a weak or ordinary one is rejected exactly as before.

propose(pillar, n) returns candidates in the same shape topics.propose() does, or [] when the local brain isn't
ready (the studio then falls back to the usual Claude search). Config "studio.free_ideas": false turns it off."""
import datetime
import json
import re
import urllib.parse

from studio import config, db

LAUNCH_API = "https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=12"
MAX_SEEDS = 14            # articles read per run (each is one or two free Wikipedia requests)
SEARCHED = "people search YouTube for "
LOCAL = None              # tests swap this: messages -> dict (the local brain's JSON answer) or None


def on():
    try:
        return config.general().get("free_ideas", True) is not False
    except Exception:
        return True


def _brain():
    """The local brain module when it's ready to answer, else None."""
    if LOCAL:
        return LOCAL
    from studio import claude
    lb = claude._local()
    if not lb:
        return None
    try:
        ok, _ = lb.ready()
    except Exception:
        return None
    return lb.chat_json if ok else None


def _ask(messages, **kw):
    brain = _brain()
    if not brain:
        return None
    try:
        return brain(messages, **kw) if not LOCAL else brain(messages)
    except Exception:
        return None


def ready():
    return on() and _brain() is not None


# ---------- seeds ----------

def launches(today=None):
    """Mission names of upcoming launches (cached for the day); [] when unreachable."""
    from studio import topics
    today = today or datetime.date.today()
    key = f"launches_{today.isoformat()}"
    hit = db.get(key)
    if hit:
        return json.loads(hit)
    out = []
    try:
        ans = json.loads(topics._api(LAUNCH_API))
        for r in ans.get("results") or []:
            mission = (r.get("mission") or {}).get("name") or str(r.get("name") or "").split("|")[-1]
            rocket = ((r.get("rocket") or {}).get("configuration") or {}).get("name") or str(r.get("name") or "").split("|")[0]
            when = str(r.get("net") or "")[:10]
            for name in (mission, rocket):
                name = str(name or "").strip()
                if name and name not in [o["name"] for o in out]:
                    out.append({"name": name, "when": when})
    except Exception:
        return []
    db.put(key, json.dumps(out[:20]))
    return out[:20]


def _pick_relevant(titles, pillar):
    """The local brain picks which titles fit the niche and pillar (keeps the order). [] if it can't answer."""
    if not titles:
        return []
    from studio import topics
    d = topics.niche() or {}
    lines = "\n".join(f"{i}. {t}" for i, t in enumerate(titles[:120]))
    ans = _ask([{"role": "system", "content": "You sort Wikipedia article titles for a science Shorts channel. Answer JSON only."},
                {"role": "user", "content": f"Channel niche: {d.get('name', '')}. Pillar: {pillar['name']}: "
                 f"{pillar.get('description', '')}\nWhich of these articles are about science, space, nature, "
                 f"engineering or the human body AND fit this pillar? Skip people, films, sport, TV, politics, "
                 f"companies and dates.\n{lines}\nJSON: {{\"keep\": [numbers]}}"}],
               max_tokens=200, timeout=60.0, first_timeout=30.0, temperature=0.1)
    keep = (ans or {}).get("keep") if isinstance(ans, dict) else None
    if not isinstance(keep, list):
        return []
    out = []
    for k in keep:
        try:
            t = titles[int(k)]
        except (TypeError, ValueError, IndexError):
            continue
        if t not in out:
            out.append(t)
    return out


def _search(query, n=5, offset=0):
    from studio import topics
    try:
        ans = json.loads(topics._api(topics.WIKI_API + "?" + urllib.parse.urlencode(
            {"action": "query", "list": "search", "srsearch": query[:200], "srlimit": n, "sroffset": offset,
             "format": "json"})))
    except Exception:
        return []
    return [str(h.get("title") or "") for h in ((ans.get("query") or {}).get("search") or []) if h.get("title")]


def seeds(pillar, today=None):
    """[(article title, kind, why)] for one pillar: real YouTube searches, trending reads, upcoming launches, then
    evergreen pages."""
    from studio import searches, trends
    out = []
    asked = _pick_relevant(searches.for_pillar(pillar, today=today), pillar) if searches.on() else []
    for q in asked[:5]:
        hit = _search(q, n=1)
        if hit:
            out.append((hit[0], "question", f'{SEARCHED}"{q}"'))
    reading = _pick_relevant(trends.reading_now(120, today=today), pillar)
    out += [(t, "trending", "one of the most-read Wikipedia articles yesterday") for t in reading[:5]]
    for ln in launches(today)[:6]:
        hit = _search(ln["name"], n=1)
        if hit:
            out.append((hit[0], "trending", f"an upcoming launch ({ln['name']}, {ln['when']})"))
    turn = int(db.get(f"free_ideas_page_{pillar['name']}", 0) or 0)
    db.put(f"free_ideas_page_{pillar['name']}", (turn + 1) % 10)
    query = f"{pillar['name']} {pillar.get('description', '')}"
    out += [(t, "evergreen", "") for t in _search(query, n=6, offset=turn * 6)]
    seen, uniq = set(), []
    for t, kind, why in out:
        if t.lower() not in seen:
            seen.add(t.lower())
            uniq.append((t, kind, why))
    return uniq[:MAX_SEEDS]


# ---------- facts for one article ----------

def _article(title):
    """(plain text, agency links) of a Wikipedia article."""
    from studio import topics
    try:
        pages = (json.loads(topics._api(topics.WIKI_API + "?" + urllib.parse.urlencode(
            {"action": "query", "prop": "extracts|extlinks", "explaintext": 1, "redirects": 1, "titles": title,
             "ellimit": 200, "format": "json"}))).get("query") or {}).get("pages") or {}
    except Exception:
        return "", []
    text, links = "", []
    for p in pages.values():
        text += str(p.get("extract") or "")
        for el in p.get("extlinks") or []:
            url = str(el.get("*") or el.get("url") or "")
            if url.startswith("https://") and topics.tier(url) >= 3 and "arxiv.org" not in url and url not in links:
                links.append(url)
    return text, links


def facts_for(title, pillar):
    """2-4 numbered facts with sources for one article, or []."""
    from studio import topics
    text, links = _article(title)
    if not text:
        return []
    keys = topics._words(title) | topics._words(pillar["name"])
    url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
    facts, have = [], set()
    for x in topics.fact_sentences(text, keys, have, 3, min_hits=1):
        facts.append({"claim": x, "url": url, "source": "Wikipedia"})
        have |= topics._nums(x)
    if not facts:
        return []
    for link in links[:4]:                       # a second, primary source the article itself cites
        if sum(1 for f in facts if f["url"] != url) >= 1:
            break
        page = topics.page_text(link)
        found = topics.fact_sentences(page, keys, have, 1, min_hits=1) if page else []
        if found:
            facts.append({"claim": found[0], "url": link, "source": topics.domain(link)})
            have |= topics._nums(found[0])
    return facts[:4] if any(f["url"] != url for f in facts) else []


# ---------- the local brain writes the idea ----------

def _idea(title, kind, why, facts, pillar):
    from studio import topics
    taken = "; ".join(topics._existing_titles(40))
    asked = why[len(SEARCHED):] if why.startswith(SEARCHED) else ""
    ask = (f"The Short must answer this real YouTube search, using the facts: {asked}\n" if asked else "")
    lines = "\n".join(f"- {f['claim']}" for f in facts)
    ans = _ask([{"role": "system", "content": "You pitch YouTube Shorts ideas for a science channel. Answer JSON only."},
                {"role": "user", "content": f"Pillar: {pillar['name']}. Article: {title}.\nFacts (use ONLY these):\n{lines}\n\n"
                 + ask + "Pitch ONE 20-second Short built on the single most surprising number above, with at most one easy "
                 "calculation a viewer can follow. Not a famous textbook example. Not one of these: " + taken + "\n"
                 "JSON: {\"title\": \"short working title\", \"angle\": \"the claim or calculation the Short shows\", "
                 "\"hook\": \"first spoken line, at most 7 words, a shock claim with a question or an impossible number\", "
                 "\"keywords\": [\"3-6 search words\"], \"skip\": false}  Set skip true if no fact here is surprising."}],
               max_tokens=220, timeout=60.0, first_timeout=30.0, temperature=0.5)
    if not isinstance(ans, dict) or ans.get("skip") or not str(ans.get("title") or "").strip():
        return None
    return {"title": str(ans["title"]).strip()[:120], "kind": kind if kind in topics.KINDS else "evergreen",
            "angle": str(ans.get("angle") or "")[:400], "hook": str(ans.get("hook") or "")[:200],
            "why": why or f"from the Wikipedia article {title}",
            "keywords": [str(k) for k in (ans.get("keywords") or [])][:6] or re.findall(r"[A-Za-z]{4,}", title)[:4],
            "facts": facts, "_free": True}


def propose(pillar, n=6, progress=lambda s: None, today=None):
    """Up to n ideas for one pillar from free sources, written by the local brain. [] when it isn't ready."""
    if not ready():
        return []
    out = []
    for title, kind, why in seeds(pillar, today):
        if len(out) >= n:
            break
        facts = facts_for(title, pillar)
        if len(facts) < 2:
            continue
        idea = _idea(title, kind, why, facts, pillar)
        if idea:
            out.append(idea)
            progress(f"{pillar['name']}: free idea from {title}")
    return out
