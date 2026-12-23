"""Content intelligence (Phase 5): finds, scores and picks Short topics inside the chosen niche.

discover()       per pillar, Claude (with web search) proposes evergreen topics, recent developments
                 and real audience questions, each with at least two sources. When the research key
                 is there, the top Shorts for the pillar on YouTube are shown to Claude as GAPS to
                 beat (never to copy). Every source URL is opened once to check it's real.
score_one()      deterministic score from 10 factors. Claude rates 8 of them (0-10, one reason
                 each); source reliability comes from the checked sources; audience interest is
                 blended with measured YouTube views for the best candidates when possible.
is_duplicate()   word-overlap check against every topic ever kept and every video ever made.
pick_next()      the best fresh idea, keeping pillars balanced and trending topics a minority.
maybe_discover() runs discovery in the background when the idea pool runs low (studio on only).

Everything lands in the topics / sources / discovery_runs tables of studio_data/studio.db."""
import json
import math
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from studio import config, db, guard

SCORING_VERSION = 1
WEIGHTS = {"relevance": 0.12, "interest": 0.12, "curiosity": 0.12, "value": 0.08, "novelty": 0.08,
           "feasibility": 0.08, "source_reliability": 0.10, "story": 0.06, "originality": 0.06,
           "copyright_safety": 0.04, "fun": 0.14}     # "fun": Connor, 2026-12-06 ("ideas should be simple and more fun")
LABELS = {"relevance": "Relevance to the niche", "interest": "Audience interest", "curiosity": "Viewer curiosity",
          "value": "Educational value", "novelty": "Novelty", "feasibility": "Free production feasibility",
          "source_reliability": "Source reliability", "story": "Storytelling potential",
          "originality": "Originality", "copyright_safety": "Copyright safety", "fun": "Simple and fun"}
KINDS = ("evergreen", "trending", "question")
TRENDING_DAYS = 10            # a trending idea is only used while it's fresh
MIN_POOL = 12                 # ideas ready before background discovery stops
DISCOVER_EVERY_HOURS = 6
TRENDING_SHARE = 0.3          # at most this share of recent picks may be trending
DUPLICATE_AT = 0.5            # word overlap at which two topics count as the same
ORIGINAL_AT = 5               # an idea rated under this for originality is dropped before any script is written
                              # (Connor, 2026-12-08: "require less originality?"; it was 6)

TIER3 = ("nasa.gov", "esa.int", "noaa.gov", "nist.gov", "nih.gov", "usgs.gov", "cern.ch", "nature.com",
         "science.org", "arxiv.org", "aps.org", "iop.org", "royalsocietypublishing.org", "pnas.org", "cell.com",
         "springer.com", "sciencedirect.com", "jpl.nasa.gov", "who.int", "britannica.com", "physics.info",
         "hyperphysics.phy-astr.gsu.edu", "ocw.mit.edu", "khanacademy.org")
TIER2 = ("wikipedia.org", "scientificamerican.com", "newscientist.com", "phys.org", "space.com",
         "quantamagazine.org", "nationalgeographic.com", "smithsonianmag.com", "bbc.com", "bbc.co.uk",
         "reuters.com", "apnews.com", "sciencenews.org", "livescience.com", "skyandtelescope.org", "nytimes.com",
         "theconversation.com", "eurekalert.org", "sciencedaily.com", "howstuffworks.com", "engineeringtoolbox.com")
STOP = set("a an the of to in on for and or is are was were be been it its this that these those how why what "
           "when where who which with without from by at as into than then so if do does did can could would "
           "should will just about your you we our they their there here not no yes more most very really "
           "actually real really vs versus".split())


# ---------- the idea database ----------

def _words(text):
    out = set()
    for w in re.findall(r"[a-z0-9]+", str(text).lower()):
        if w in STOP or (len(w) < 2 and not w.isdigit()):
            continue
        for suf in ("ing", "es", "ed", "s"):
            if len(w) > 4 and w.endswith(suf):
                w = w[: -len(suf)]
                break
        out.add(w)
    return out


def fingerprint(title):
    return " ".join(sorted(_words(title)))


def _overlap(a, b):
    a, b = _words(a), _words(b)
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b)) if min(len(a), len(b)) >= 2 else len(a & b) / len(a | b)


def is_duplicate(title, angle=""):
    """(True, existing topic id or video title) when this topic was already kept or made."""
    fp = fingerprint(title)
    if not fp:
        return True, None
    for r in db.q("SELECT id, title, angle FROM topics"):
        if r["title"] and (fingerprint(r["title"]) == fp or _overlap(title, r["title"]) >= DUPLICATE_AT + 0.2
                           or _overlap(f"{title} {angle}", f"{r['title']} {r['angle'] or ''}") >= DUPLICATE_AT + 0.25):
            return True, r["id"]
    for r in db.q("SELECT id, title FROM videos WHERE title IS NOT NULL AND title<>''"):
        if _overlap(title, r["title"]) >= DUPLICATE_AT + 0.2:
            return True, f"video {r['id']}"
    from studio import trends
    sim, what = trends.same_meaning(title, angle)       # the same idea in other words
    if what and sim >= trends.threshold():
        return True, what
    return False, None


def _same_as_batch(c, cands):
    from studio import trends
    if not cands:
        return False
    sim, _ = trends.same_meaning(c["title"], c.get("angle", ""), [(k["title"], f"{k['title']}. {k.get('angle', '')}")
                                                                    for k in cands])
    return sim >= trends.threshold()


def niche():
    d = db.get("niche_decision")
    if not d:
        return None
    return json.loads(d) if isinstance(d, str) else d


def pillars():
    return [dict(r) for r in db.q("SELECT name, description FROM pillars WHERE active=1 ORDER BY id")]


def pool(now=None):
    """Ideas ready to make: kept, not used, and still fresh if trending."""
    now = now or time.time()
    rows = [dict(r) for r in db.q("SELECT * FROM topics WHERE status='idea' AND (fresh_until IS NULL OR fresh_until>?) "
                                  "ORDER BY score DESC", now)]
    return [r for r in rows if not _too_many_steps(r)]


def _too_many_steps(r):
    """An idea rated before the simpler bar (Connor, 2026-12-06) whose answer chains too many worked-out numbers:
    it stays in the list of ideas but isn't picked."""
    try:
        n = (json.loads(r.get("scores") or "{}") or {}).get("steps")
        return n is not None and int(n) >= _idea("steps_max", STEPS_MAX)
    except (TypeError, ValueError, AttributeError):
        return False


def topic(tid):
    r = db.one("SELECT * FROM topics WHERE id=?", tid)
    if not r:
        return None
    t = dict(r)
    t["sources"] = [dict(s) for s in db.q("SELECT * FROM sources WHERE topic_id=? ORDER BY id", tid)]
    t["scores"] = json.loads(t.get("scores") or "{}")
    return t


def set_status(tid, status=None, **kw):
    """Production / script / publish status, video link and performance live on the topic row."""
    cols = dict(kw)
    if status:
        cols["status"] = status
    for k in ("performance",):
        if k in cols and not isinstance(cols[k], str):
            cols[k] = json.dumps(cols[k])
    cols["updated"] = time.time()
    db.run(f"UPDATE topics SET {', '.join(f'{k}=?' for k in cols)} WHERE id=?", *cols.values(), tid)


# ---------- sources ----------

def domain(url):
    try:
        host = urllib.parse.urlparse(url).hostname or ""
    except ValueError:
        return ""
    return host.lower().removeprefix("www.")


def tier(url):
    d = domain(url)
    if not d:
        return 0
    if d.endswith(".gov") or d.endswith(".edu") or d.endswith(".mil") or any(d == t or d.endswith("." + t) for t in TIER3):
        return 3
    if any(d == t or d.endswith("." + t) for t in TIER2):
        return 2
    return 1


FETCH = None        # tests swap this: url -> HTTP status


def check_url(url):
    """Opens a source once (public page, read-only). Returns the HTTP status, or 0 if unreachable."""
    if not str(url).startswith(("http://", "https://")):
        return 0
    guard.allow("web.read", url[:200], record=False)
    if FETCH:
        return FETCH(url)
    from clipper import youtube
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) research-check",
                                               "Accept": "text/html,application/pdf,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=15, context=youtube._ctx()) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0


PAGE = None         # tests swap this: url -> the page's plain text


def page_text(url, limit=600_000):
    """The readable text of a public web page ("" if it can't be read, e.g. a PDF or a blocked site)."""
    if not str(url).startswith(("http://", "https://")):
        return ""
    guard.allow("web.read", url[:200], record=False)
    if PAGE:
        return PAGE(url)
    hit = _cached(url)
    if hit is not None:
        return hit
    text = _download(url, limit)
    if text:
        _save(url, text)
    return text


# ---------- saved pages: a page read once is kept for PAGE_DAYS, so re-checks and fix rounds don't download it again

PAGE_DAYS = 7
PAGE_KEEP_DAYS = 30      # older saved pages are deleted
_SWEPT = []


def _page_dir():
    from studio import engines
    return engines.outputs_dir("pages")      # D:\Jarvis\studio\pages on the PC


def _page_file(url):
    import hashlib
    return _page_dir() / (hashlib.sha256(str(url).encode("utf-8")).hexdigest()[:40] + ".json.gz")


def _cached(url):
    import gzip
    try:
        f = _page_file(url)
        if not f.exists() or time.time() - f.stat().st_mtime > PAGE_DAYS * 86400:
            return None
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            d = json.load(fh)
        return d["text"] if d.get("url") == url and d.get("text") else None
    except Exception:
        return None


def _save(url, text):
    import gzip
    import os
    try:
        f = _page_file(url)
        tmp = f.with_name(f.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump({"url": url, "at": time.time(), "text": text}, fh)
        os.replace(tmp, f)
        _sweep()
    except Exception:
        pass


def _sweep():
    """Deletes saved pages older than PAGE_KEEP_DAYS (once per run)."""
    if _SWEPT:
        return
    _SWEPT.append(1)
    cut = time.time() - PAGE_KEEP_DAYS * 86400
    for f in _page_dir().glob("*.json.gz"):
        try:
            if f.stat().st_mtime < cut:
                f.unlink()
        except OSError:
            pass


def _download(url, limit):
    from clipper import youtube
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) research-check",
                                               "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=12, context=youtube._ctx()) as r:
            if "html" not in (r.headers.get("Content-Type") or "html").lower():
                return ""
            raw = r.read(limit).decode(r.headers.get_content_charset() or "utf-8", "replace")
    except Exception:
        return ""
    import html as _html
    raw = re.sub(r"(?is)<(script|style|noscript|svg|head)\b.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", _html.unescape(raw)).strip()


def _nums(text):
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", str(text)) if len(n.replace(",", "")) >= 2}


def _windows(piece, width):
    """A long sentence, or a table read as one endless line, cut into overlapping pieces of up to `width` characters
    at spaces: [(where it starts, text)]."""
    if len(piece) <= width:
        return [(0, piece)]
    out, at = [], 0
    while at < len(piece):
        end = min(len(piece), at + width)
        if end < len(piece):
            end = max(piece.rfind(" ", at + width // 2, end), at + width // 2)
        out.append((at, piece[at:end].strip()))
        if end >= len(piece):
            break
        nxt = piece.find(" ", at + width // 2)
        at = nxt + 1 if 0 <= nxt < end else end
    return out


def _same_nums(text):
    """The numbers in a text, with 9.820 and 9.82 counted as the same."""
    return {n.rstrip("0").rstrip(".") if "." in n else n for n in _nums(text)}


TAIL = 40                # a cut stretch runs on this far, so a label at its end keeps its value ("gravity (m/s 2 ) 9.820")
HEADING = 160            # characters of a table's heading shown with a row of it


def _heading(piece, at, words, shown):
    """The last stretch of a table before position `at` that says what its columns are: it holds two or more of the
    claim's words that the row itself doesn't ("Radius (km) Mass (10^20 kg)" for a row that only has numbers)."""
    need = words - set(re.findall(r"[a-z]{4,}", shown.lower()))
    hits = [m for m in re.finditer(r"[a-z]{4,}", piece[:at].lower()) if m.group() in need]
    for j in range(len(hits) - 1, 0, -1):
        near = [m for m in hits[:j + 1] if hits[j].end() - m.start() <= HEADING]
        if len({m.group() for m in near}) >= 2:
            return piece[near[0].start():near[0].start() + HEADING].strip()
    return ""


def excerpt(text, claim, n=3, width=300):
    """Up to n stretches of the page that share the claim's numbers or words, in page order ("" if none). A sentence
    longer than `width` is shown around the part that matches. A table has no full stops, so it reads as one endless
    sentence: it used to be left out, and Short 123 (2026-12-21) was thrown away because the checker never saw
    Titan's row in the very NASA table its numbers came from. A row now comes with its columns' heading."""
    if not text:
        return ""
    nums, words = _same_nums(claim), {w for w in re.findall(r"[a-z]{4,}", str(claim).lower())}
    pieces = [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if len(x.strip()) >= 20]
    scored = []
    for i, x in enumerate(pieces):
        for at, w in _windows(x, width):
            got = len(nums & _same_nums(w))
            sc = 3 * got + len(words & set(re.findall(r"[a-z]{4,}", w.lower())))
            if sc >= 2:
                scored.append((sc, i, -at, w, got))
    keep = []
    for sc, i, at, w, got in sorted(scored, reverse=True):
        if all(i != j or abs(at - other) >= width for j, other, _w, _g in keep):
            keep.append((i, at, w, got))
        if len(keep) >= n:
            break
    out = []
    for i, at, w, got in sorted(keep, key=lambda k: (k[0], -k[1])):
        head = _heading(pieces[i], -at, words, w) if got and at and len(pieces[i]) > 1200 else ""
        if len(pieces[i]) > width:                       # whole words only
            stop = -at + len(w) + TAIL
            w = pieces[i][-at:stop].rsplit(" ", 1)[0] if stop < len(pieces[i]) else pieces[i][-at:]
        out.append(f"[table heading: {head}] {w}" if head else w)
    return " … ".join(out)


def excerpts(facts):
    """The source text behind each fact (same order), read from the pages at the same time."""
    from concurrent.futures import ThreadPoolExecutor
    if not facts:
        return []

    def one(f):
        try:
            return excerpt(page_text(f.get("url")), f.get("claim", ""))
        except Exception:
            return ""
    with ThreadPoolExecutor(max_workers=min(8, len(facts))) as pool:
        return list(pool.map(one, facts))



# ---------- more facts: free reference sources added to a topic before its first draft (fewer scripts fail) ----------

WIKI_API = "https://en.wikipedia.org/w/api.php"
ARXIV_API = "https://export.arxiv.org/api/query"
ENRICH_MAX = 8            # new facts at most per topic (keeps the writer's prompt small)
ENRICH_NOTE = "added from a free reference source"
API = None                # tests swap this: url -> the answer's text (JSON or XML)


def enrich_on():
    try:
        return config.general().get("enrich_facts", True) is not False
    except Exception:
        return True


def _api(url):
    guard.allow("web.read", url[:200], record=False)
    if API:
        return API(url)
    from clipper import youtube
    req = urllib.request.Request(url, headers={"User-Agent": "JarvisStudio/1.0 (science Shorts fact research)"})
    with urllib.request.urlopen(req, timeout=15, context=youtube._ctx()) as r:
        return r.read(3 << 20).decode("utf-8", "replace")


def _sentences(text):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", str(text or "")) if 30 <= len(x.strip()) <= 320]


# a page's contact block, a list page's own preface or film trivia, never a fact
PAGE_NOTE = re.compile(r"\S@\S+\.\w|\bmail code\b|\bNASA official\b|^this (?:article|list|page) |^for all other |"
                       r"\bstarring\b|\bbox office\b", re.I)


def fact_sentences(text, keys, have_nums, n, min_hits=2, core=None):
    """Up to n sentences of a source that state a number about this topic and add a number it doesn't have yet,
    best first. With `core` (the idea's subject words) a sentence has to use one of them, not just "one" or "years"."""
    scored, seen = [], set()
    for i, x in enumerate(_sentences(text)):
        nums = _nums(x)
        if not nums or nums <= have_nums or "{" in x or "\\" in x or x.lower().startswith(("see also", "for other")):
            continue
        if PAGE_NOTE.search(x) or (core and not core & _roots(x)):
            continue
        hits = len(keys & _words(x))
        if hits >= min_hits and x not in seen:
            seen.add(x)
            scored.append((hits + min(len(nums - have_nums), 2), -i, x))
    return [x for _, _, x in sorted(scored, reverse=True)[:n]]


# Is a found page really about the idea? (2026-12-23, Connor: keep unrelated facts out.) Wikipedia used to be searched
# with the idea's whole headline, which matched any page sharing its everyday words: 'Lightning Strikes Earth 100 Times
# a Second?' brought facts about the superhero Black Lightning, 'Space Is a One-Hour Drive Straight Up' the Volkswagen
# Up, 'Light Laps the Whole Earth 7.5 Times Every Second' Game of Thrones. Now the idea's own search words are looked
# up, and a page only counts when its name, or its opening, says what the idea is about. This only leaves facts out:
# it never rejects an idea or a script.

OFF_TOPIC = "off topic"                   # verdict of a stored fact that is no longer shown to the writer
FACT_RULES = 2                            # ideas looked up under older rules are looked up once more
WIKI_SEARCHES, WIKI_PAGES = 4, 4          # free requests at most per idea
LEAD = 700                                # characters of a page's opening that say what it is about


def _roots(text):
    """_words() with a last "e" dropped too, so "strikes" and "strike" are one word."""
    return {w[:-1] if len(w) > 3 and w.endswith("e") else w for w in _words(text)}


# words that say nothing about a subject: they match any page
GENERIC = _roots(
    "one two three four five six seven eight nine ten hundred thousand million billion trillion half double twice "
    "second minute hour day night week month year time times today tonight ago per rate every each about almost "
    "big bigger biggest small smaller smallest long longer tall high higher low far farther fast faster fastest slow "
    "heavy wide thick thin deep old new first last next only never always enough many much how number count compute "
    "divide multiply times sum math maths formula check show draw drawn line step way thing kind part piece myth fact "
    "people person everyone everything someone viewer world whole inside outside past near away back down over under "
    "up through across between after before against than same own like need take make get give use run come see look feel "
    "stay keep know find work happen reach hit turn miles mile km kilometre kilometer metre meter feet foot inch cm mm "
    "pound kg ton tonne degree percent physics science scale size comparison example answer question angle retell idea "
    "short video exactly exact barely maybe out off again")
# "(physics)" in a page's name only sorts it; "(film)", "(band)" or "(element)" makes it another thing
PAGE_FIELDS = _roots("physics astronomy chemistry biology geology mathematics geometry optics mechanics engineering "
                     "electronics meteorology oceanography planet moon star spacecraft unit length mass")


def _subject(text):
    """The words of a text that can name a subject (no numbers, units or everyday words)."""
    return {w for w in _roots(text) if not w.isdigit() and w not in GENERIC}


def _core(t):
    """The idea's subject words, from its title and search words."""
    return _subject(f"{t.get('title', '')} {' '.join(_keywords(t))}")


def _keywords(t):
    k = t.get("keywords") or []
    if isinstance(k, str):
        try:
            k = json.loads(k)
        except ValueError:
            k = []
    return [str(x) for x in k if str(x).strip()] if isinstance(k, list) else []


def _name_fits(title, t):
    """True when every word of a page's name is one of the idea's ("Speed of sound", not "New Horizons" for an idea on
    the horizon), False when it can't be about it ("Interstellar (film)"), None when the name alone doesn't say."""
    core = _core(t)
    said = _roots(f"{t.get('title', '')} {t.get('angle', '')} {' '.join(_keywords(t))}")
    title = re.sub(r"^Wikipedia: ", "", str(title))
    extra = re.findall(r"\(([^)]*)\)", title)
    if any(_roots(x) - PAGE_FIELDS - said for x in extra):
        return False
    name = _roots(re.sub(r"\([^)]*\)", " ", title))
    return True if name <= said and _subject(title) & core else None


def _lead_fits(text, t, core):
    """The page's opening uses one of the idea's own search phrases ("terminal velocity"), its subject words side by
    side."""
    lead = [w for w in re.findall(r"[a-z0-9]+", str(text)[:LEAD].lower()) if w not in STOP]
    lead = [next(iter(_roots(w)), "") for w in lead]
    for k in _keywords(t):
        want = [next(iter(_roots(w)), "") for w in re.findall(r"[a-z0-9]+", k.lower()) if w not in STOP]
        want = [w for w in want if w and w not in GENERIC]
        if len(want) >= 2 and any(lead[i:i + len(want)] == want for i in range(len(lead) - len(want) + 1)):
            return True
    return False


# a page about a work or a performer can carry a subject's exact name: "Edge of Space is a 2024 short film"
WORK = re.compile(r"\b(?:is|was|are|were) (?:an?|the)\b[^.]{0,120}?\b(film|movie|album|song|single by|rock band|pop band|"
                  r"musical group|novel|comic|superhero|video game|board game|tv series|television|sitcom|anime|manga|"
                  r"episode|singer|rapper|actor|actress|footballer|politician)\b", re.I)


def _is_work(text, t):
    """The page opens by saying it is a film, a song, a singer...; fine only when the idea names that itself."""
    m = WORK.search(str(text)[:400])
    said = f"{t.get('title', '')} {t.get('angle', '')} {' '.join(_keywords(t))}".lower()
    return bool(m) and m.group(1).lower() not in said


def _page(title):
    """A Wikipedia page's plain text, without its section headings."""
    pages = (json.loads(_api(WIKI_API + "?" + urllib.parse.urlencode(
        {"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title,
         "format": "json"}))).get("query") or {}).get("pages") or {}
    text = " ".join(str(p.get("extract") or "") for p in pages.values())
    return re.sub(r"\s*^=+[^=\n]+=+\s*$\s*", "\n", text, flags=re.M)


def _wiki_titles(query, n):
    ans = json.loads(_api(WIKI_API + "?" + urllib.parse.urlencode(
        {"action": "query", "list": "search", "srsearch": query[:200], "srlimit": n, "format": "json"})))
    return [str(h.get("title") or "") for h in ((ans.get("query") or {}).get("search") or [])[:n] if h.get("title")]


def _wiki(t, keys, have, n):
    core = _core(t)
    asks = [k for k in _keywords(t) if _subject(k)] or [str(t.get("title") or "")]
    sure, unsure = [], []
    for q in asks[:WIKI_SEARCHES]:
        if len(sure) >= 3:                         # enough pages to read; no need to ask again
            break
        try:
            titles = _wiki_titles(q, 3)
        except Exception:
            if not sure + unsure:
                raise
            break                                  # it asks us to slow down: go on with the pages found so far
        for title in titles:
            fits = _name_fits(title, t)
            if fits is not False and title not in sure + unsure:
                (sure if fits else unsure).append(title)
    # the page named after most of the idea comes first ("Speed of sound" before "Sound")
    in_title = _subject(t.get("title"))
    sure.sort(key=lambda x: -(len(_subject(x) & in_title) + 0.5 * len(_subject(x))))
    out = []
    for title in (sure + unsure)[:WIKI_PAGES]:
        if len(out) >= n:
            break
        text = _page(title)
        if _is_work(text, t) or title in unsure and not _lead_fits(text, t, core):
            continue
        url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
        for x in fact_sentences(text, keys, have, n - len(out), core=core):
            out.append({"claim": x, "url": url, "title": f"Wikipedia: {title}", "_text": text})
            have |= _nums(x)
    return out


def _agency(sources, keys, have, n, core=None):
    """More numbers from the NASA (and other agency) pages the topic already cites."""
    out = []
    for s in sources:
        if len(out) >= n or tier(s.get("url")) < 3 or "arxiv.org" in domain(s.get("url")):
            continue
        text = page_text(s["url"])
        for x in fact_sentences(text, keys, have, min(2, n - len(out)), core=core):
            out.append({"claim": x, "url": s["url"], "title": s.get("title") or domain(s["url"])})
            have |= _nums(x)
    return out


def _paper_fits(title, abstract, t, core):
    """A preprint is about the idea: its name has two of the idea's subject words (one at least from the idea's title or
    search words), or its abstract uses one of the idea's search phrases."""
    name = _roots(title)
    angle = _subject(str(t.get("angle") or "").split("(Our own angle")[0])
    return bool(core & name) and len((core | angle) & name) >= 2 or _lead_fits(abstract, t, core)


def _arxiv(t, keys, have, n):
    import xml.etree.ElementTree as ET
    query = f"{t.get('title', '')} {t.get('angle', '')}"
    core = _core(t)
    words = [w for w in re.findall(r"[A-Za-z]{4,}", query) if w.lower() not in STOP][:5]
    if len(words) < 2:
        return []
    xml = _api(ARXIV_API + "?" + urllib.parse.urlencode(
        {"search_query": " AND ".join(f"all:{w}" for w in words[:4]), "max_results": 3}))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for e in ET.fromstring(xml).findall("a:entry", ns):
        url = (e.findtext("a:id", "", ns) or "").strip().replace("http://", "https://", 1)
        abstract = re.sub(r"\s+", " ", e.findtext("a:summary", "", ns) or "").strip()
        title = re.sub(r"\s+", " ", e.findtext("a:title", "", ns) or "").strip()
        if not url.startswith("https://arxiv.org/abs/") or len(out) >= n:
            continue
        if not _paper_fits(title, abstract, t, core):
            continue
        for x in fact_sentences(abstract, keys, have, 1, min_hits=3, core=core):   # stricter: a preprint
            out.append({"claim": x, "url": url, "title": f"arXiv preprint: {title[:150]}", "_text": abstract})
            have |= _nums(x)
    return out


def drop_off_topic(t, progress=lambda s: None):
    """Hides the unrelated facts older look-ups added to an idea (the row stays, marked OFF_TOPIC). Returns how many.
    Left alone while a script of this idea is being worked on: its lines name the facts by their place in the list."""
    if db.one(f"SELECT v.id FROM videos v JOIN scripts s ON s.video_id=v.id WHERE v.topic_id=? AND v.state IN "
              f"({','.join('?' * len(db.WORK_STATES))})", t["id"], *db.WORK_STATES):
        return 0
    core = _core(t)
    n = 0
    for s in t.get("sources") or []:
        if s.get("note") != ENRICH_NOTE or s.get("verdict") != "reachable":
            continue
        title, text = str(s.get("title") or ""), _cached(s.get("url")) or ""
        if title.startswith("Wikipedia: "):
            fits = _name_fits(title, t)
            ok = not _is_work(text, t) and (fits or (fits is None and _lead_fits(text, t, core)))
        elif title.startswith("arXiv preprint: "):
            ok = _paper_fits(title[len("arXiv preprint: "):], text or s.get("claim"), t, core)
        else:
            ok = True                              # a page the idea itself cites
        if not ok or PAGE_NOTE.search(str(s.get("claim"))):
            s["verdict"] = OFF_TOPIC
            db.run("UPDATE sources SET verdict=? WHERE id=?", OFF_TOPIC, s["id"])
            n += 1
    if n:
        progress(f"more facts: {n} unrelated ones taken out")
    return n


def enrich(t, progress=lambda s: None):
    """Adds up to ENRICH_MAX facts with numbers to a topic from free reference sources: Wikipedia (its API), the
    NASA/agency pages it already cites, and arXiv abstracts. Each fact is a sentence copied word for word from the
    source, so the fact-check can find it; nothing is reworded by AI. Only pages about the idea count. Runs once per
    topic. Returns how many."""
    if not t or not _enrich_due(t):
        return 0
    if "enriched" in (t.get("scores") or {}) and not drop_off_topic(t, progress):
        return 0                                   # looked up before, and everything it got is on topic
    core = _core(t)
    keys = _words(f"{t.get('title', '')} {t.get('angle', '')}")
    have = set()
    for s in t.get("sources") or []:
        if s.get("verdict") != OFF_TOPIC:
            have |= _nums(s.get("claim"))
    found = []
    for name, step in (("Wikipedia", lambda n: _wiki(t, keys, have, min(4, n))),
                       ("agency pages", lambda n: _agency(t.get("sources") or [], keys, have, min(2, n), core)),
                       ("arXiv", lambda n: _arxiv(t, keys, have, min(2, n)))):
        left = ENRICH_MAX - len(found)
        if left <= 0:
            break
        try:
            found += step(left)
        except Exception as e:
            progress(f"more facts: {name} didn't answer ({str(e)[:80]})")
    now = time.time()
    for f in found:
        if f.get("_text"):
            _save(f["url"], f["_text"])            # the fact-check reads the same text, without downloading again
        row = {"topic_id": t["id"], "claim": f["claim"][:400], "url": f["url"][:500], "title": f["title"][:200],
               "domain": domain(f["url"]), "tier": tier(f["url"]), "http_status": 200, "verdict": "reachable",
               "note": ENRICH_NOTE}
        row["id"] = db.insert("INSERT INTO sources(topic_id, claim, url, title, retrieved, verdict, note, domain, tier, "
                              "http_status) VALUES(?,?,?,?,?,?,?,?,?,?)", t["id"], row["claim"], row["url"],
                              row["title"], now, "reachable", ENRICH_NOTE, row["domain"], row["tier"], 200)
        t.setdefault("sources", []).append(row)         # same order as topic() reloads them (by id)
    # marked even when nothing was found, so a topic is only looked up once
    sc = dict(t.get("scores") or {})
    sc["enriched"], sc["fact_rules"] = len(found), FACT_RULES
    db.run("UPDATE topics SET scores=? WHERE id=?", json.dumps(sc), t["id"])
    t["scores"] = sc
    if found:
        progress(f"more facts: {len(found)} added from free reference sources")
    return len(found)


# ---------- background facts a newcomer needs (pipeline order review, 2026-11-27) ----------
# enrich() only keeps sentences with numbers, so plain set-up facts ("the Moon always shows Earth the same face")
# never reached the writer and most stopped scripts left one out. The idea's rating lists them (free, same call);
# here each is found word for word on the topic's own pages or Wikipedia, before a script is written.

BACKGROUND_NOTE = "background fact for a newcomer, from a free reference source"
BACKGROUND_SKIP = 2            # this many newcomer facts that no page states skip the idea before writing


def background_sentence(fact, text):
    """The sentence of text that best states this background fact (most shared words), or None."""
    want = _words(fact)
    if len(want) < 2:
        return None
    best = None
    for x in _sentences(text):
        if "{" in x or "\\" in x or x.lower().startswith(("see also", "for other")):
            continue
        hit = len(want & _words(x))
        if hit >= max(2, math.ceil(0.6 * len(want))) and (best is None or hit > best[0]):
            best = (hit, x)
    return best[1] if best else None


def _wiki_background(fact, t):
    """(sentence, url, page text) from the best Wikipedia page for this fact; None when none states it;
    raises when Wikipedia can't be reached. False when only an unrelated page has such a sentence (a video game's page
    for "a transistor is a switch"): it isn't used, and the fact isn't counted as missing either."""
    both = dict(t, angle=f"{t.get('angle') or ''} {fact}")
    near = _core(t) | _subject(fact)
    unrelated = None
    for title in _wiki_titles(fact, 2):
        text = _page(title)
        x = background_sentence(fact, text)
        if x and (_name_fits(title, both) is False or _is_work(text, both)
                  or not near & _subject(title) and len(near & _subject(text[:LEAD])) < 2):
            unrelated = False
        elif x:
            return x, "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")), title, text
    return unrelated


def background(t, progress=lambda s: None):
    """Finds a source sentence for each newcomer fact the idea's rating listed, adds it to the topic's facts, and
    returns {"found": {fact: claim}, "missing": [facts no page states]}. Free (no Claude), once per topic. A fact
    Wikipedia couldn't be asked about (offline) is never counted as missing."""
    sc = dict(t.get("scores") or {})
    if isinstance(sc.get("background"), dict):
        return sc["background"]
    need = [str(f) for f in sc.get("newcomer") or []][:NEWCOMER_MAX]
    out = {"found": {}, "missing": []}
    if not need or not enrich_on():
        print(f"[studio] newcomer facts: none to fetch for idea {t.get('id')} "
              + ("(fact lookups are switched off)" if need else "(its rating has no newcomer list; ideas rated "
                 "before 2026-11-27 don't)"))
        return out
    now = time.time()
    for fact in need:
        got = None
        for s in t.get("sources") or []:                   # already one of the facts
            if s.get("verdict") != OFF_TOPIC and background_sentence(fact, s.get("claim")):
                got = s["claim"]
                break
        if got is None:
            for s in t.get("sources") or []:               # stated on a page the idea already cites
                if tier(s.get("url")) < 3 or s.get("note") == BACKGROUND_NOTE or s.get("verdict") == OFF_TOPIC:
                    continue
                x = background_sentence(fact, page_text(s["url"]))
                if x:
                    got = _add_source(t, x, s["url"], s.get("title") or domain(s["url"]), now)
                    break
        if got is None:
            try:
                hit = _wiki_background(fact, t)
            except Exception as e:
                progress(f"background facts: Wikipedia didn't answer ({str(e)[:80]})")
                continue
            if hit is False:
                continue
            if hit:
                x, url, title, text = hit
                _save(url, text)
                got = _add_source(t, x, url, f"Wikipedia: {title}", now)
        if got is None:
            out["missing"].append(fact)
        else:
            out["found"][fact] = got
    sc["background"] = out
    db.run("UPDATE topics SET scores=? WHERE id=?", json.dumps(sc), t["id"])
    t["scores"] = sc
    msg = (f"newcomer facts: {len(out['found'])} of {len(need)} found word for word"
           + (f"; not found: {'; '.join(out['missing'])[:200]}" if out["missing"] else ""))
    progress(msg)
    print(f"[studio] {msg} (idea {t.get('id')})")
    return out


def _add_source(t, claim, url, title, now):
    row = {"topic_id": t["id"], "claim": claim[:400], "url": url[:500], "title": str(title)[:200],
           "domain": domain(url), "tier": tier(url), "http_status": 200, "verdict": "reachable", "note": BACKGROUND_NOTE}
    row["id"] = db.insert("INSERT INTO sources(topic_id, claim, url, title, retrieved, verdict, note, domain, tier, "
                          "http_status) VALUES(?,?,?,?,?,?,?,?,?,?)", t["id"], row["claim"], row["url"], row["title"],
                          now, "reachable", BACKGROUND_NOTE, row["domain"], row["tier"], 200)
    t.setdefault("sources", []).append(row)
    return row["claim"]


def prepare(t, progress=lambda s: None):
    """Free research before any script is written: more sourced numbers, then the newcomer facts. Returns a reason
    to skip the idea (too much background no page states), or None."""
    try:
        enrich(t, progress)
    except Exception:
        pass
    try:
        bg = background(t, progress)
    except Exception as e:
        progress(f"background facts skipped ({str(e)[:80]})")
        return None
    if len(bg.get("missing") or []) >= BACKGROUND_SKIP:
        return ("a newcomer needs background no source states (" + "; ".join(bg["missing"][:3])[:200] + ")")
    return None


def _enrich_due(t):
    sc = t.get("scores") or {}
    return enrich_on() and ("enriched" not in sc or sc["enriched"] and sc.get("fact_rules", 1) < FACT_RULES)


def _reachable(status):
    # 401/403/429 mean the site exists but turns away robots (common for journals): still a real source
    return 200 <= status < 400 or status in (401, 403, 429)


def _working(sources):
    """Reachable sources, each URL counted once."""
    seen, out = set(), []
    for s in sources:
        u = str(s.get("url") or "").rstrip("/").lower()
        if u and u not in seen and _reachable(s.get("http_status") or 0):
            seen.add(u)
            out.append(s)
    return out


def check_all(facts):
    """_check for many facts at once (up to 8 pages opened at the same time; same order back)."""
    facts = [f for f in facts if isinstance(f, dict)]
    if len(facts) < 2:
        return [_check(f) for f in facts]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(8, len(facts))) as pool:
        return list(pool.map(_check, facts))


def _check(fct):
    url = str(fct.get("url") or "")
    return {"claim": str(fct.get("claim", ""))[:400], "url": url[:500], "title": str(fct.get("source", ""))[:200],
            "domain": domain(url), "tier": tier(url), "http_status": check_url(url)}


def more_sources(items):
    """One Claude call (web on) that finds extra sources for topics with fewer than 2 working ones.
    items: [{"title", "angle", "_checked"}]. Adds the checked new sources to each item's "_checked"."""
    from studio import claude
    if not items:
        return 0
    lines = "\n".join(f"{i}. {c['title']}: {c.get('angle', '')} (already have: "
                      f"{', '.join(s['url'] for s in _working(c['_checked'])) or 'nothing that works'})"
                      for i, c in enumerate(items))
    ans = claude.ask_json(
        "Use web search. For each Shorts topic below, find 2 MORE reliable sources (primary sources such as NASA, "
        "universities, journals or standards bodies first, then reputable science media or Wikipedia) that support its "
        "key numbers. Only URLs you actually opened, different from the ones it already has.\n\n" + lines +
        '\n\nJSON object keyed by the number: {"0": [{"claim": "the fact this page supports", "url": "https://...", '
        '"source": "publisher"}], ...}', timeout=600, web=True, purpose="more sources")
    added = 0
    for k, facts in (ans.items() if isinstance(ans, dict) else []):
        if not str(k).isdigit() or int(k) >= len(items) or not isinstance(facts, list):
            continue
        have = {str(s["url"]).rstrip("/").lower() for s in items[int(k)]["_checked"]}
        new = [f for f in facts[:3] if isinstance(f, dict) and str(f.get("url") or "").rstrip("/").lower() not in have]
        items[int(k)]["_checked"] += check_all(new)
        added += len(new)
    return added


def retry_rejected(progress=print):
    """Ideas rejected ONLY for too few working sources get one more search for sources."""
    rows = [dict(r) for r in db.q("SELECT * FROM topics WHERE status='rejected' AND reject_reason LIKE 'only % working source%' "
                                  "AND reject_reason NOT LIKE '%;%' AND (scores NOT LIKE '%\"retried\": true%')")]
    if not rows:
        return []
    for t in rows:
        t["_checked"] = [dict(s) for s in db.q("SELECT claim, url, title, domain, tier, http_status FROM sources WHERE topic_id=?",
                                                t["id"])]
        t["_before"] = len(t["_checked"])
    progress(f"Looking for more sources for {len(rows)} earlier ideas")
    more_sources(rows)
    revived = []
    now = time.time()
    for t in rows:
        for s in t["_checked"][t["_before"]:]:
            db.insert("INSERT INTO sources(topic_id, claim, url, title, retrieved, verdict, note, domain, tier, http_status) "
                      "VALUES(?,?,?,?,?,?,?,?,?,?)", t["id"], s["claim"], s["url"], s["title"], now,
                      "reachable" if _reachable(s["http_status"]) else "unreachable", "", s["domain"], s["tier"], s["http_status"])
        sc = json.loads(t["scores"] or "{}")
        sc["retried"] = True
        f = sc.get("factors") or {}
        r = {k: (v or {}).get("score") for k, v in f.items() if k not in ("source_reliability", "copyright_safety")}
        if (f.get("copyright_safety") or {}).get("score") is not None:
            r["copyright_risk"] = 10 - f["copyright_safety"]["score"]
        n = len(_working(t["_checked"]))
        if n >= 2:
            overall, factors = score_one(r, reliability(t["_checked"]))
            sc.update(factors=factors, version=SCORING_VERSION)
            db.run("UPDATE topics SET status='idea', reject_reason=NULL, score=?, scores=?, sources=?, updated=?, "
                   "fresh_until=CASE WHEN kind='trending' THEN ? ELSE fresh_until END WHERE id=?",
                   overall, json.dumps(sc), json.dumps([s["url"] for s in t["_checked"]]), now,
                   now + TRENDING_DAYS * 86400, t["id"])
            revived.append({"id": t["id"], "title": t["title"], "score": overall})
        else:
            db.run("UPDATE topics SET scores=?, updated=? WHERE id=?", json.dumps(sc), now, t["id"])
    progress(f"Brought back {len(revived)} of {len(rows)}")
    return revived


def reliability(sources):
    """0-10 from the checked sources: the best two reachable ones, by publisher tier."""
    tiers = sorted((s["tier"] for s in _working(sources)), reverse=True)[:2]
    if not tiers:
        return 0.0
    return round(10 * sum(tiers) / (3 * 2), 1)


# ---------- discovery ----------

def _existing_titles(limit=80):
    return [r["title"] for r in db.q("SELECT title FROM topics ORDER BY id DESC LIMIT ?", limit)]


def gaps(pillar, limit=12):
    """Titles and views of this pillar's top recent Shorts (official API, research key). [] without a key."""
    from studio import ytpublic
    if not ytpublic.available():
        return []
    try:
        found = ytpublic.search_shorts(pillar, days=60, limit=25)
        stats = ytpublic.videos([f["video_id"] for f in found])
    except Exception:
        return []
    rows = sorted(({"title": s["title"], "views": s["views"]} for s in stats.values() if s["seconds"] <= 180),
                  key=lambda r: -r["views"])
    return rows[:limit]


def propose(pillar, n=6, competitor=()):
    """Claude (web search on) proposes topics for one pillar, each with sources."""
    from studio import claude
    d = niche() or {}
    plan = d.get("plan") or {}
    avoid = "; ".join(plan.get("avoid") or [])
    comp = ""
    if competitor:
        comp = ("\nTop Shorts in this area right now (views). Treat them as GAPS: find angles they missed or got "
                "wrong. Never copy a title, script or idea:\n" + "\n".join(f"- {c['title']} ({c['views']:,})" for c in competitor))
    taken = "\n".join(f"- {t}" for t in _existing_titles()) or "- (none yet)"
    from studio import analytics
    learned = analytics.hint()
    if learned:
        comp += "\n" + learned
    from studio import lessons
    mistakes = lessons.advice("ideas")
    if mistakes:
        comp += "\n" + mistakes
    from studio import searches, trends
    comp += trends.hint()
    comp += searches.hint(pillar)                 # real YouTube searches: no extra call, proven demand
    try:
        from studio import taste
        liked = taste.advice("ideas")
    except Exception:
        liked = ""
    if liked:
        comp += "\n" + liked
    prompt = f"""You find topics for a YouTube Shorts channel (18-27 s, US English, narrated, original graphics).
Niche: {d.get('name', '')}. Positioning: {plan.get('positioning', '')}. Audience: {plan.get('audience', '')}.
Pillar: {pillar['name']}: {pillar.get('description', '')}
Never: {avoid or 'medical or financial advice'}; anything that needs film footage, celebrities or copyrighted clips.

Use web search. Propose {n} topics: at least 2 "evergreen", at least 1 "trending" (a real development or
discovery from the last 30 days, with its date) and at least 1 "question" (something people actually ask:
search suggestions, forums, Q&A sites; say where). Each must work with diagrams, charts, maps or simple
animation made in code, and must have a concrete number or calculation to show. Prefer ONE surprising number and
at most one calculation step (one multiply or divide a viewer can follow in 40 s); never an answer that needs a
chain of worked-out numbers.
SIMPLE AND FUN (Connor, 2026-12-06): playful questions a 14-year-old would send a friend: a "what if", an everyday
thing at a crazy scale, a myth checked with one number (how heavy is a cloud, how far away is thunder). Plain
words in the title, no formulas or symbols, no unit conversions as the point, nothing a viewer needs a lesson for.{comp}

Already covered (do NOT repeat or rephrase these):
{taken}

JSON array of objects: {{"title": "short working title", "kind": "evergreen|trending|question",
"angle": "the specific claim or calculation the Short shows", "hook": "first spoken line",
"why": "why viewers care now (for trending: the date and what happened)",
"keywords": ["3-6 search words"], "facts": [{{"claim": "one checkable fact", "url": "https://...",
"source": "publisher"}}] (2-4 facts, real URLs you opened, primary or reputable sources)}}"""
    ans = claude.ask_json(prompt, timeout=600, web=True, purpose=f"topic ideas: {pillar['name']}")
    return [a for a in ans if isinstance(a, dict) and a.get("title")] if isinstance(ans, list) else []


def rate(cands):
    """Claude rates each candidate 0-10 on 8 factors with a short reason (no web). {index: {...}}"""
    from studio import claude
    d = niche() or {}
    lines = "\n".join(f"{i}. [{c.get('kind')}] {c['title']}: {c.get('angle', '')} (sources: "
                      f"{', '.join(domain(f.get('url', '')) for f in c.get('facts') or [])})" for i, c in enumerate(cands))
    prompt = f"""Rate these Shorts topic ideas for the niche "{d.get('name', '')}" (positioning: {(d.get('plan') or {}).get('positioning', '')}).
Be strict and honest; 5 is average. For each give integers 0-10:
relevance (fits the niche and pillar), interest (how many US viewers would want this), novelty (fresh vs
over-covered), curiosity (does the title/hook make you need the answer), value (viewer learns something real),
story (a clear setup, tension, payoff in 40 s), feasibility (doable with code-made graphics, no footage),
originality (our own angle, not a remake of a known video: the usual textbook example or analogy for this
fact is a 5, and the script's fact-checker rejects anything under 6; a surprising everyday comparison or a
calculation few would think to do is an 8+), fun (simple and fun: would a 14-year-old send it to a friend? a
playful "what if" or everyday thing at a crazy scale with one easy number is 8+; a formula, a unit conversion or a
space-mission detail is 4 or less), copyright_risk (0 = none, 10 = needs others' footage/music/characters).
Also "avoid": true if it touches medical/financial advice, partisan politics or the niche's banned areas, and
"note": one sentence on the main strength or problem.
FAMOUS EXPLAINER: if this idea's answer is already a well-known explainer (a Space.com, NASA, Wikipedia or popular
video page that asks and answers the same question, e.g. "how long to walk around the Moon", "how many Earths fit
in the Sun"), set "famous" to that page in a few words (publisher: question), else "". For a famous one, "twist" is
one sentence with our own angle the famous page doesn't do (a personal, everyday calculation a viewer would never
find there, still using the same sourced facts), or "" if you can't think of a real one. Not famous: "twist": "".
NEWCOMER TERMS: "jargon" lists the terms a curious viewer with no science background has never heard that the
calculation can't be done without (a specialist unit like parsecs or magnitudes, a named quantity like absolute
magnitude, a log or exponent formula), each a few words; [] when everyday words carry it all. Everyday units
(km, hours, degrees, kg, light-years) and ideas explained in one short phrase don't count.
NEWCOMER FACTS: "newcomer" lists the plain background facts (not numbers) a curious 14-year-old must be told
before the answer makes sense, each one short sentence a reference page would state ("the Moon always shows Earth
the same face", "sound is air vibrating"); [] when nothing is needed beyond everyday knowledge. At most 4: if the
answer needs more set-up than that, list them all anyway (the idea is dropped: 40 s can't teach it).
DRAWABLE: "drawable" 0-10, how cleanly a picture AI can draw what the Short is about. Picture AIs draw places,
skies, planets, weather, water, rocks, plants and simple shapes well (8-10); they break machines, vehicles, gadgets,
hands, faces and anything with many precise parts (a jet, a car engine, a phone: 1-3) unless the idea can show it
as a distant silhouette or as a diagram. "draw_subject": the main thing the pictures would have to show, 1-3 words.
STEPS: "steps" is how many worked-out numbers the answer needs in a chain (each calculated from the facts or from
an earlier result): 1 for "384,400 km at 100 km/h is 160 days", 3 for speed, then force, then the grip it needs.
A unit change (seconds into days or years, km into miles, a fraction into a percent) is NOT a step: it's shown on
screen, not worked out aloud. "A billion seconds is about 32 years" is 1 step.

{lines}

JSON object keyed by the number: {{"0": {{"relevance":..,"interest":..,"novelty":..,"curiosity":..,"value":..,
"story":..,"feasibility":..,"originality":..,"fun":..,"copyright_risk":..,"avoid":false,"note":"..","famous":"",
"twist":"","jargon":[],"newcomer":[],"steps":1,"drawable":8,"draw_subject":".."}}, ...}}"""
    ans = claude.ask_json(prompt, timeout=300, web=False, purpose="rate topic ideas")
    out = {}
    if isinstance(ans, dict):
        for k, v in ans.items():
            if str(k).isdigit() and isinstance(v, dict):
                out[int(k)] = v
    return out


def _num(v):
    try:
        return max(0.0, min(10.0, float(v)))
    except (TypeError, ValueError):
        return None


def measured_interest(keywords):
    """0-10 from the median views of recent Shorts for these words (None without a key)."""
    from studio import ytpublic
    if not ytpublic.available() or not keywords:
        return None, None
    try:
        found = ytpublic.search_shorts(" ".join(keywords[:4]), days=90, limit=15)
        stats = ytpublic.videos([f["video_id"] for f in found])
    except Exception:
        return None, None
    views = sorted(s["views"] for s in stats.values() if s["seconds"] <= 180)
    if not views:
        return 0.0, 0
    med = views[len(views) // 2]
    return round(max(0.0, min(10.0, (math.log10(max(med, 1)) - 3) * 3)), 1), med    # 1k=0, 10k=3, 100k=6, 1M=9


def score_one(r, src_reliability, measured=None):
    """Deterministic overall score (0-100) from Claude's ratings, checked sources and measured views."""
    f = {}
    for k in ("relevance", "interest", "curiosity", "value", "novelty", "feasibility", "story", "originality", "fun"):
        f[k] = {"score": _num(r.get(k)), "basis": "estimate"}
    risk = _num(r.get("copyright_risk"))
    f["copyright_safety"] = {"score": None if risk is None else 10 - risk, "basis": "estimate"}
    f["source_reliability"] = {"score": src_reliability, "basis": "measured"}
    if measured is not None and f["interest"]["score"] is not None:
        f["interest"] = {"score": round(0.5 * f["interest"]["score"] + 0.5 * measured, 1), "basis": "estimate + measured"}
    have = {k: v["score"] for k, v in f.items() if v["score"] is not None}
    wsum = sum(WEIGHTS[k] for k in have)
    overall = round(10 * sum(WEIGHTS[k] * v for k, v in have.items()) / wsum, 1) if wsum else 0.0
    return overall, f


def gate(c, r, src_reliability, factors):
    """Reasons to reject outright (empty list = keep)."""
    why = []
    if r.get("avoid"):
        why.append("touches a banned area")
    if (factors["relevance"]["score"] or 0) < 5:
        why.append("not relevant enough to the niche")
    if (factors["copyright_safety"]["score"] if factors["copyright_safety"]["score"] is not None else 10) < 4:
        why.append("copyright risk")
    if (factors["feasibility"]["score"] or 0) < 4:
        why.append("can't be made with code-made graphics")
    orig = factors["originality"]["score"]
    fun = factors.get("fun", {}).get("score")
    if orig is not None and orig < original_bar(fun):
        # the script review rejects an ordinary angle after spending 4-8 Claude calls on it; drop it here for free
        why.append(f"angle too ordinary (originality {orig:g}/10)")
    if fun is not None and fun < _idea("fun_min", FUN_MIN):
        why.append(f"not simple or fun enough (fun {fun:g}/10)")    # Connor, 2026-12-06
    famous, twist = famous_of(r)
    if famous and not twist:
        # Connor's choice (2026-11-26): 22 scripts failed at originality 4-5 as "reads like the standard explainer";
        # an idea whose answer is already a famous page needs our own twist, or it isn't written at all
        why.append(f"the answer is already a famous explainer ({famous}) and there's no twist of our own")
    terms = jargon_of(r)
    if len(terms) >= _idea("jargon_max", JARGON_MAX):
        # test 29 (2026-11-26): a supernova distance-modulus Short stopped on 8 unexplained terms; 40 s can't teach
        # several new terms and the maths too, so such an idea is dropped before writing
        why.append("needs too many terms a viewer hasn't heard (" + ", ".join(terms[:4]) + ")")
    need = newcomer_of(r)
    if len(need) > NEWCOMER_MAX:
        # pipeline order review (2026-11-27): most stopped scripts left out a background fact; an idea that needs
        # more set-up than a Short can say is dropped here, before any script is written
        why.append(f"needs too much background for a newcomer ({len(need)} set-up facts)")
    steps = steps_of(r)
    if steps is not None and steps >= _idea("steps_max", STEPS_MAX):
        # Connor's choice (2026-11-26): after 32 tests, multi-step physics was what the writer couldn't fit in 40 s
        why.append(f"the answer needs a chain of {steps} worked-out numbers (at most "
                   f"{_idea('steps_max', STEPS_MAX) - 1} fit a Short)")
    draw = drawable_of(r)
    if draw is not None and draw <= DRAWABLE_MIN:
        # the jet Short (2026-12-04): the picture AI broke every plane, so half the Short was blank backgrounds;
        # an idea whose main subject can't be drawn is dropped before any script is written (Connor's pick 1)
        why.append(f"the pictures can't show its main subject cleanly ({r.get('draw_subject') or 'machines'}: "
                   f"drawable {draw:g}/10)")
    good = _working(c.get("_checked", []))
    if len(good) < 2:
        why.append(f"only {len(good)} working source{'s' if len(good) != 1 else ''}")
    return why


DRAWABLE_MIN = 3               # an idea rated this drawable or less is dropped before writing (config "drawability")


def drawable_of(r):
    """0-10: how cleanly the picture AI can draw an idea's main subject, from its rating; None when absent or the
    check is switched off (config "drawability": false)."""
    try:
        from studio import config
        if config.general().get("drawability", True) is False:
            return None
    except Exception:
        pass
    return _num(r.get("drawable"))


STEPS_MAX = 2                  # an idea whose answer chains this many worked-out numbers is dropped before writing
#                                (Connor, 2026-12-06: "ideas should be simple"; it was 3)
FUN_MIN = 6                    # an idea rated less fun than this is dropped before writing
FUN_FAMILIAR = 8               # an idea this fun may be a familiar question (originality 5): Connor, 2026-12-07
ORIGINAL_FLOOR = 5             # no idea goes under this, however fun


def original_bar(fun):
    """The originality an idea needs: ORIGINAL_AT, or one less for a really fun idea ("how long to count to a
    billion?" is well known, and fun because it is; Connor: "yes, allow the fun ones")."""
    at, floor = _idea("original_at", ORIGINAL_AT), _idea("original_floor", ORIGINAL_FLOOR)
    return max(floor, at - 1) if fun is not None and fun >= FUN_FAMILIAR else at


def _idea(key, strict):
    """An idea-finder bar: the strict value, or the loose one under strictness "loose" (studio/strictness.py)."""
    from studio import strictness
    return strictness.IDEA_LOOSE[key] if strictness.loose() else strict


def _fun(t):
    try:
        return _num(((json.loads(t.get("scores") or "{}") or {}).get("factors") or {}).get("fun", {}).get("score"))
    except (TypeError, ValueError, AttributeError):
        return None


def steps_of(r):
    """How many chained worked-out numbers an idea's answer needs, from its rating, or None."""
    try:
        n = int(float(r.get("steps")))
    except (TypeError, ValueError):
        return None
    return n if 0 <= n <= 20 else None


JARGON_MAX = 2                 # an idea whose maths needs this many unfamiliar terms is dropped before writing


def jargon_of(r):
    """The unfamiliar terms an idea's calculation needs, from its rating ([] when absent)."""
    got = r.get("jargon")
    if isinstance(got, str):
        got = [t for t in re.split(r"[;,]", got)]
    if not isinstance(got, list):
        return []
    terms = [" ".join(str(t).split())[:60] for t in got]
    return [t for t in terms if t and t.lower() not in ("none", "n/a")]


NEWCOMER_MAX = 4               # an idea needing more background facts than this is dropped before writing


def newcomer_of(r):
    """The plain background facts a newcomer must hear first, from an idea's rating ([] when absent)."""
    got = r.get("newcomer")
    if isinstance(got, str):
        got = [t for t in re.split(r"[;\n]", got)]
    if not isinstance(got, list):
        return []
    facts = [" ".join(str(t).split())[:160] for t in got if not isinstance(t, (dict, list))]
    return [f for f in facts if len(f) >= 8 and f.lower() not in ("none", "n/a")]


def famous_of(r):
    """(famous explainer, our twist) from an idea's rating, each "" when absent."""
    clip = lambda v: " ".join(str(v or "").split())[:200]
    famous, twist = clip(r.get("famous")), clip(r.get("twist"))
    if famous.lower() in ("", "none", "no", "n/a", "false"):
        return "", ""
    return famous, twist


def with_twist(angle, famous, twist):
    """The angle the writer gets for a famous idea: our twist first, and the page not to retell."""
    if not (famous and twist):
        return angle
    return f"{twist} (Our own angle: don't retell {famous}.) {angle}".strip()


def discover(pillar_names=None, per_pillar=6, measure_top=4, progress=print, free=False):
    """One discovery run over the given pillars (default: the 2 with the fewest ready ideas).
    free=True: ideas come from free sources written by the local brain (studio/freeideas.py) instead of a Claude
    web search; only the rating call goes to Claude, and ideas with too few sources are dropped, not searched for.
    Returns {"added": [...], "duplicates": n, "rejected": [...]}."""
    if not niche():
        raise RuntimeError("no niche has been chosen yet")
    all_p = {p["name"]: p for p in pillars()}
    if not all_p:
        raise RuntimeError("the niche has no pillars")
    if pillar_names is None:
        ready = {name: 0 for name in all_p}
        for t in pool():
            if t["pillar"] in ready:
                ready[t["pillar"]] += 1
        pillar_names = sorted(ready, key=lambda n: (ready[n], n))[:2]
    summary = {"added": [], "duplicates": 0, "rejected": [], "revived": [] if free else retry_rejected(progress)}
    for name in pillar_names:
        p = all_p.get(name)
        if not p:
            continue
        t0, searches, calls = time.time(), 0, 2
        if free:
            from studio import freeideas
            comp, calls = (), 0
            progress(f"{name}: finding free ideas (Wikipedia, launches, local brain)")
            proposed = freeideas.propose(p, per_pillar, progress)
        else:
            comp = gaps(p["name"])
            searches += 1 if comp else 0
            progress(f"{name}: asking for ideas" + (f" ({len(comp)} top Shorts as gaps)" if comp else ""))
            proposed = propose(p, per_pillar, comp)
        cands, dups = [], 0
        for c in proposed:
            c["kind"] = c.get("kind") if c.get("kind") in KINDS else "evergreen"
            dup, _ = is_duplicate(c["title"], c.get("angle", ""))
            if dup or any(_overlap(c["title"], k["title"]) >= DUPLICATE_AT + 0.2 for k in cands) or \
                    _same_as_batch(c, cands):
                dups += 1
                continue
            cands.append(c)
        progress(f"{name}: {len(cands)} new ideas ({dups} repeats dropped); checking sources")
        wanted = [(c, fct) for c in cands for fct in (c.get("facts") or [])[:4] if isinstance(fct, dict)]
        done = check_all([fct for _, fct in wanted])           # all the ideas' sources opened together
        for c in cands:
            c["_checked"] = []
        for (c, _), chk in zip(wanted, done):
            c["_checked"].append(chk)
        checked = [f["http_status"] for c in cands for f in c["_checked"]]
        if len(checked) >= 3 and not any(checked):
            from studio.jobs import Transient            # offline: keep nothing rather than reject good ideas
            raise Transient("couldn't reach any source website to check the facts (is the Mac offline?)")
        thin = [c for c in cands if len(_working(c["_checked"])) < 2]
        if thin and free:                                # no paid search for free ideas: drop the thin ones
            cands = [c for c in cands if c not in thin]
        elif thin:
            progress(f"{name}: finding more sources for {len(thin)} ideas")
            more_sources(thin)
            calls += 1
        ratings = rate(cands) if cands else {}
        calls += 1 if (free and cands) else 0
        scored = []
        for i, c in enumerate(cands):
            r = ratings.get(i) or {}
            rel = reliability(c["_checked"])
            overall, factors = score_one(r, rel)
            scored.append((overall, i, c, r, rel, factors))
        scored.sort(key=lambda x: -x[0])
        added, rejected = [], []
        for rank, (overall, i, c, r, rel, factors) in enumerate(scored):
            measured = med = wiki = None
            if rank < measure_top and not gate(c, r, rel, factors):
                from studio import trends
                kw = [str(k) for k in c.get("keywords") or []]
                measured, med = measured_interest(kw)
                if measured is not None:
                    searches += 1
                w_score, wiki = trends.wiki_interest(c["title"], kw)
                both = [x for x in (measured, w_score) if x is not None]
                if both:                                 # YouTube views and Wikipedia readers, as measured
                    overall, factors = score_one(r, rel, round(sum(both) / len(both), 1))
                    if wiki:
                        factors["interest"]["basis"] += " (incl. Wikipedia views)"
            why = gate(c, r, rel, factors)
            now = time.time()
            status = "rejected" if why else "idea"
            famous, twist = famous_of(r)
            scores = {"version": SCORING_VERSION, "factors": factors, "note": str(r.get("note", ""))[:300],
                      "median_views": med, **({"wikipedia": wiki} if wiki else {}),
                      **({"famous": famous, "twist": twist} if famous else {}),
                      **({"jargon": jargon_of(r)} if jargon_of(r) else {}),
                      **({"newcomer": newcomer_of(r)} if newcomer_of(r) else {}),
                      **({"steps": steps_of(r)} if steps_of(r) is not None else {})}
            tid = db.insert(
                "INSERT INTO topics(title, fingerprint, pillar, kind, sources, score, scores, status, discovered, updated, "
                "angle, hook, why, keywords, origin, fresh_until, reject_reason) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                str(c["title"])[:200], fingerprint(c["title"]),
                name, c["kind"], json.dumps([s["url"] for s in c["_checked"]]), overall, json.dumps(scores), status, now, now,
                with_twist(str(c.get("angle", "")), famous, twist)[:600], str(c.get("hook", ""))[:300], str(c.get("why", ""))[:600],
                json.dumps([str(k) for k in c.get("keywords") or []][:8]),
                "free+wiki+local" if free else "claude+web" + ("+youtube" if comp else ""),
                now + TRENDING_DAYS * 86400 if c["kind"] == "trending" else None, "; ".join(why) or None)
            for s in c["_checked"]:
                db.insert("INSERT INTO sources(topic_id, claim, url, title, retrieved, verdict, note, domain, tier, http_status) "
                          "VALUES(?,?,?,?,?,?,?,?,?,?)", tid, s["claim"], s["url"], s["title"], now,
                          "reachable" if _reachable(s["http_status"]) else "unreachable", "", s["domain"], s["tier"],
                          s["http_status"])
            (rejected if why else added).append({"id": tid, "title": c["title"], "score": overall, "why": why})
        db.insert("INSERT INTO discovery_runs(t, pillar, found, added, duplicates, rejected, claude_calls, youtube_searches, detail) "
                  "VALUES(?,?,?,?,?,?,?,?,?)", t0, name, len(cands) + dups, len(added), dups, len(rejected), calls, searches,
                  json.dumps({"seconds": round(time.time() - t0)}))
        guard.audit("topics.discover", True, {"pillar": name, "added": len(added), "rejected": len(rejected)})
        famous_n = sum(any("famous explainer" in w for w in r["why"]) for r in rejected)
        jargon_n = sum(any("terms a viewer hasn't heard" in w for w in r["why"]) for r in rejected)
        steps_n = sum(any("worked-out numbers" in w for w in r["why"]) for r in rejected)
        note = (f"{name}: kept {len(added)}, rejected {len(rejected)} (famous explainer {famous_n}, jargon {jargon_n}, "
                f"too many steps {steps_n})")
        progress(note)
        print(f"[studio] ideas {note}")                  # in jarvis.log too, even when discovery runs in the background
        summary["added"] += added
        summary["rejected"] += rejected
        summary["duplicates"] += dups
    db.put("topics_last_discovery", time.time())
    return summary


IDLE_POOL = 3                 # with the autopilot stopped: only keep a few ideas for test Shorts


def _line_running():
    """True when the autopilot is on, not halted, and the studio isn't paused. Bug scan 2026-12-14: with the autopilot
    halted since Dec 5, background discovery still topped the list up to 12 every 6 hours and spent up to half of the
    40 daily Claude calls (Dec 13: 19 of 37), leaving fewer for test Shorts."""
    try:
        from studio import autopilot, jobs
        return bool(config.general().get("autopilot")) and not autopilot.halted() and not jobs.paused()
    except Exception:
        return True


def tested_only():
    """Ids of ideas that only ever became held test Shorts (nothing of them was posted or is in the works)."""
    from studio.__main__ import TEST_HOLD
    return {r["topic_id"] for r in db.q(
        "SELECT topic_id FROM videos WHERE topic_id IS NOT NULL GROUP BY topic_id "
        "HAVING SUM(CASE WHEN state='rejected' AND error=? THEN 0 ELSE 1 END)=0", TEST_HOLD)}


def _kept_by_held(now=None):
    """Ids of ideas that belong to a held Short waiting to be re-made (pipeline.keeping_idea)."""
    from studio import pipeline
    holding = pipeline.keeping_idea(now)
    return {r["topic_id"] for r in db.q("SELECT id, topic_id FROM videos WHERE topic_id IS NOT NULL")
            if r["id"] in holding}


def release_tested(now=None):
    """A held test Short used to keep its idea "in production" for good (2026-12-21: 25 of the best evergreen ideas were
    locked that way, with 5 left to pick from, while new idea searches used 159 Claude calls in three weeks). Those
    ideas go back on the list for a real Short; a news idea past its date stays put. Returns how many came back."""
    now = now or time.time()
    n = 0
    ids = tested_only() - _kept_by_held(now)
    for r in db.q("SELECT id, fresh_until FROM topics WHERE status='in_production'"):
        if r["id"] in ids and (r["fresh_until"] is None or r["fresh_until"] > now):
            set_status(r["id"], "idea", script_status=None, publish_status=None)
            n += 1
    if n:
        print(f"[studio] {n} idea(s) used only by test Shorts are back on the list")
    return n


def maybe_discover(now=None):
    """Background top-up: only with the studio on, a niche chosen, few ideas left and not too often. With the
    autopilot off, halted or the studio paused, only when fewer than IDLE_POOL ideas are left (for test Shorts)."""
    now = now or time.time()
    if not config.enabled() or not niche() or not pillars():
        return None
    release_tested(now)                               # free ideas first
    want = MIN_POOL if _line_running() else IDLE_POOL
    if len(pool(now)) >= want:
        return None
    if now - float(db.get("topics_last_discovery", 0) or 0) < DISCOVER_EVERY_HOURS * 3600:
        return None
    db.put("topics_last_discovery", now)              # even if it fails, don't retry every tick
    from studio import freeideas
    if freeideas.ready():                             # free first: only the rating call goes to Claude
        try:
            got = discover(progress=lambda s: None, free=True)
            if got["added"]:
                return got
        except Exception as e:
            print(f"[studio] free ideas failed, using the usual search: {type(e).__name__}: {str(e)[:150]}")
    return discover(progress=lambda s: None)


# ---------- picking ----------

def _originality(t):
    try:
        return ((json.loads(t.get("scores") or "{}").get("factors") or {}).get("originality") or {}).get("score")
    except (ValueError, AttributeError):
        return None


def pick_next(now=None, mark=True, later=()):
    """The best ready idea, nudged so pillars take turns and trending stays a minority. Marks it 'selected'.
    later: ideas only used when nothing else is ready (a test Short leaves the ones already tested alone)."""
    from studio import analytics, lessons, viewers
    now = now or time.time()
    ideas = []
    kept = _kept_by_held(now)
    for t in pool(now):
        if t["id"] in kept:                                   # put back on the list before 2026-12-22's fix
            continue
        orig = _originality(t)
        if orig is not None and orig < original_bar(_fun(t)):   # kept from before the topic-stage check
            if mark:
                set_status(t["id"], "rejected", reject_reason=f"angle too ordinary (originality {orig:g}/10)")
            continue
        if lessons.usable(t):
            ideas.append(t)
        elif mark:                                            # would fail for sure: don't spend a job on it
            set_status(t["id"], "rejected", reject_reason="fewer than 2 working sources (skipped before writing)")
            lessons.record("ideas", ["fewer than 2 working sources (skipped before writing)"], t)
    if not ideas:
        return None
    ideas = [t for t in ideas if t["id"] not in set(later)] or ideas
    recent = [dict(r) for r in db.q("SELECT pillar, kind FROM topics WHERE selected IS NOT NULL ORDER BY selected DESC LIMIT 10")]
    last3 = [r["pillar"] for r in recent[:3]]
    trending_share = sum(r["kind"] == "trending" for r in recent) / len(recent) if recent else 0

    def effective(t):
        s = t["score"] or 0
        s -= 8 * last3.count(t["pillar"])                   # pillars take turns
        s += analytics.nudge(t["pillar"])                   # learned from real results (capped, 0 until measured)
        s += viewers.nudge(t)                               # what real viewers stayed for (capped at 3, 0 until measured)
        s -= lessons.risk(t, now)                           # learned from rejections (capped, fades after 30 days)
        if t["kind"] == "trending":
            if trending_share >= TRENDING_SHARE:
                s -= 15                                       # don't lean on trends
            elif t["fresh_until"]:
                s += 4 * max(0.0, (t["fresh_until"] - now) / (TRENDING_DAYS * 86400))   # use news while it's news
        return s

    best = max(ideas, key=lambda t: (effective(t), t["score"] or 0, -t["id"]))
    best["effective_score"] = round(effective(best), 1)
    if mark:
        set_status(best["id"], "selected", selected=now)
        db.insert("INSERT INTO decisions(t, area, decision, evidence) VALUES(?,?,?,?)", now, "topic",
                  f"picked #{best['id']}: {best['title']}",
                  json.dumps({"score": best["score"], "effective": best["effective_score"], "pillar": best["pillar"],
                              "kind": best["kind"], "recent_pillars": last3, "nudge": analytics.nudge(best["pillar"])}))
    return best


def expire(now=None):
    """Trending ideas that went stale are marked 'expired' (kept, so they never come back)."""
    now = now or time.time()
    return db.run("UPDATE topics SET status='expired', updated=? WHERE status='idea' AND fresh_until IS NOT NULL "
                  "AND fresh_until<=?", now, now)


def summary_text(limit=15):
    rows = pool()[:limit]
    out = [f"{len(pool())} ideas ready ({sum(1 for t in pool() if t['kind'] == 'trending')} trending)."]
    for t in rows:
        out.append(f"{t['score']:5.1f}  [{t['pillar']} / {t['kind']}] {t['title']}")
    return "\n".join(out)
