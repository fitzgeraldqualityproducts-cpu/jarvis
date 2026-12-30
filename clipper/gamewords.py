"""Reads the words the game itself puts on the screen, to find the action nobody talks about.

Moments were picked from what is said, so on a game stream the clipper only found what the streamer talked about
(Connor's Fortnite stream of 2026-12-29: a clip of him watching team mates while dead, another of him looking down
a scope). The game announces its own big moments in writing: "ELIMINATION", "KNOCKED", "ENEMY TEAM WIPED!",
"ELIMINATED BY", "YOU PLACED", "VICTORY ROYALE". On that stream the 8 strongest spots found from those words were
all real kills, knocks or deaths (the stream's sound, tried first, got 2 of 10).

How: a small copy of the whole stream (480p, acquire.overview) is looked at every 2 seconds. Only the parts of the
picture where the game writes its banners are read, with the free text reader Jarvis already has (RapidOCR on the
processor), set not to enlarge the picture first (that made the first version take 46 minutes for a 2h21m stream).
While the game isn't on screen (no compass, no banner: a lobby, another game) it looks every 10 seconds only.
No Claude call. scan() -> {"events", "spots", "watching"}:
  events    [[seconds, kind, weight]]   kind: win, wipe, kill, knock, death, placed
  spots     [{"start", "end", "score", "what"}]   events close together, starting ~14 s before the first banner
            (the banner comes after the action)
  watching  [[start, end]]   he is out and watching team mates ("SPECTATING", "WAITING TO BE REBOOTED")

What it changes (moments.find): the lines spoken at an event are marked for the moment finder (GAME: ...), the
strongest spots become moments of their own when the finder passed them over, and a moment gets points for the
events in it and loses points when he is only watching. The look at the screen (clipper.eyes) still decides.
The words and places are Fortnite's (GAMES); another game needs its own entry. "read_the_game": false
(config.json "clipper") turns it off."""
import difflib
import re
import time

EVERY = 2.0               # seconds between looks (the team-wipe banner stays about 2 seconds)
HEIGHT = 480              # the picture is read at this height: at 300 only the biggest banners could still be read
SLOW = 5                  # while the game isn't on screen: one look in this many
AWAY_AFTER = 30.0         # seconds without any sign of the game before looking slowly
READ_SIDE = 480           # the reader's own size limit (its usual 736 enlarges these small cut-outs: twice the time)
LEAD, TAIL = 14.0, 5.0    # a spot starts this long before its first event and ends this long after its last
JOIN = 25.0               # events closer than this belong to one spot

# Where the game writes (x0, y0, x1, y1 as shares of the picture) and what it writes there. Measured on Connor's
# stream of 2026-12-29 (D:\Jarvis\Clips\_hud test 2026-12-30\stream_words.json on the old PC).
GAMES = {"fortnite": {
    "areas": {"top": (0.28, 0.0, 0.72, 0.34),       # the compass, ELIMINATED BY, SPECTATING, YOU PLACED, VICTORY ROYALE
              "mid": (0.28, 0.54, 0.72, 0.80),      # ENEMY TEAM WIPED!, ELIMINATION!, KNOCKED!, WAITING TO BE REBOOTED
              "list": (0.56, 0.22, 0.86, 0.40)},    # the points list: ELIMINATION X2, KNOCKED, ASSIST
}}
WEIGHT = {"win": 10, "wipe": 9, "kill": 8, "knock": 5, "death": 5, "placed": 2}
SAY = {"win": "a win", "wipe": "enemy team wiped", "kill": "an elimination", "knock": "a knock",
       "death": "he is eliminated", "placed": "the match ends"}


def available():
    try:
        from studio import screentext
        return screentext.available()
    except Exception:
        return False


def _tokens(text):
    return re.findall(r"[a-z0-9]+", str(text).lower())


def _like(tokens, word, least=0.8):
    return any(t == word or (len(t) >= 4 and difflib.SequenceMatcher(None, t, word).ratio() >= least) for t in tokens)


def classify(text, area):
    """What one line of writing in one area means: (kind, weight), ("watching", 0) or None. The reader gets a letter
    wrong now and then ("ENEMV TEAM WIPEDI", "VOU PLACED"), so words are matched loosely."""
    tk = _tokens(text)
    if not tk:
        return None
    if _like(tk, "victory") and _like(tk, "royale"):
        return "win", WEIGHT["win"]
    if area == "top":
        if _like(tk, "spectating"):
            return "watching", 0
        if _like(tk, "placed"):
            return "placed", WEIGHT["placed"]
        if any(t.startswith("eliminated") or difflib.SequenceMatcher(None, t, "eliminated").ratio() >= 0.9 for t in tk):
            return "death", WEIGHT["death"]                    # "ELIMINATED BY" over the killer's name
        return None
    if area == "mid" and _like(tk, "rebooted") and _like(tk, "waiting"):      # not "Boosted Sprite Chests", "REBOOT SQUAD"
        return "watching", 0
    if area == "mid" and (_like(tk, "wiped") or "wiped" in "".join(tk)):       # also "ENEMVTEAMWIPED!", "TEANWIPED!"
        return "wipe", WEIGHT["wipe"]
    more = 3 if re.search(r"x\s?[2-9]\b", str(text).lower()) else 0   # "ELIMINATION X2"
    for t in tk:                                                # his own: the points list and the centre banner
        if t.startswith("eliminated") or len(t) < 6:
            continue
        if t.startswith("eliminati") or difflib.SequenceMatcher(None, t, "elimination").ratio() >= 0.88:
            return "kill", WEIGHT["kill"] + more
        if t in ("knocked", "knockedi") or difflib.SequenceMatcher(None, t, "knocked").ratio() >= 0.85:     # "ANOCKED"
            return "knock", WEIGHT["knock"] + more
    return None


def canvas(frame, game="fortnite"):
    """The areas the game writes in, cut out of one picture and put under each other (one read instead of three).
    -> (picture, [(area name, first row, last row)])"""
    import cv2
    import numpy as np
    h, w = frame.shape[:2]
    if h != HEIGHT:
        frame = cv2.resize(frame, (max(2, int(round(w * HEIGHT / h))), HEIGHT),
                           interpolation=cv2.INTER_AREA if h > HEIGHT else cv2.INTER_LINEAR)
        h, w = frame.shape[:2]
    cuts = [(name, frame[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)])
            for name, (x0, y0, x1, y1) in GAMES[game]["areas"].items()]
    wide = max(c.shape[1] for _, c in cuts)
    rows, parts, y = [], [], 0
    for name, c in cuts:
        if c.shape[1] < wide:
            c = np.hstack([c, np.zeros((c.shape[0], wide - c.shape[1], 3), c.dtype)])
        parts += [c, np.zeros((8, wide, 3), c.dtype)]            # a gap, so two areas never read as one line
        rows.append((name, y, y + c.shape[0]))
        y += c.shape[0] + 8
    return np.vstack(parts), rows


_ENGINE = []
COMPASS = re.compile(r"^(N|NE|E|SE|S|SW|W|NW|\d{1,3})$")


def _reader(pic):
    """[(text, (x0, y0, x1, y1), score)] with Jarvis's text reader, at the picture's own size."""
    if not _ENGINE:
        import logging
        from rapidocr import RapidOCR
        logging.getLogger("RapidOCR").setLevel(logging.WARNING)
        _ENGINE.append(RapidOCR(params={"Det.limit_side_len": READ_SIDE}))
    r = _ENGINE[0](pic, use_cls=False)
    txts, boxes, scores = getattr(r, "txts", None), getattr(r, "boxes", None), getattr(r, "scores", None)
    if txts is None or boxes is None:
        return []
    return [(str(t), (float(min(p[0] for p in b)), float(min(p[1] for p in b)), float(max(p[0] for p in b)),
                      float(max(p[1] for p in b))), float(s)) for t, b, s in zip(txts, boxes, scores)]


def read(frame, game="fortnite", reader=None):
    """[(kind, weight)] for one picture of the stream. ("game", 0) is added when the game is plainly on screen (its
    compass at the top), whether or not anything happens."""
    pic, rows = canvas(frame, game)
    out, compass = [], 0
    for text, (_, y0, _, y1), score in (reader or _reader)(pic):
        mid = (y0 + y1) / 2
        area = next((name for name, a, b in rows if a <= mid < b), None)
        if area == "top" and mid < HEIGHT * 0.09 and COMPASS.match(str(text).strip().upper()):
            compass += 1
        if score < 0.6 or len(str(text)) < 4:
            continue
        got = classify(text, area) if area else None
        if got:
            out.append(got)
    if compass >= 2 or out:
        out.append(("game", 0))
    return out


def scan(path, every=EVERY, game="fortnite", reader=None, progress=lambda f, d="": None, stop=lambda: False):
    """Reads the whole video. -> {"events", "spots", "watching", "frames", "seconds", "game"}"""
    import cv2
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total = (cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) / fps
        step = max(1, int(round(every * fps)))
        began, n, k, raw, watching, last_game, looks = time.time(), 0, 0, [], [], -1e9, []
        while not stop():
            ok, frame = cap.read()
            if not ok:
                break
            t = k * step / fps
            for kind, weight in read(frame, game, reader):
                last_game = t
                if kind == "watching":
                    watching.append(round(t, 1))
                elif kind != "game":
                    raw.append((round(t, 1), kind, weight))
            n += 1
            looks.append(t)
            if n % 30 == 0 and total:
                progress(min(1.0, t / total), f"reading the game's words ({int(t // 60)} of {int(total // 60)} min)")
            skip = step * (SLOW if t - last_game > AWAY_AFTER else 1)
            for _ in range(skip - 1):                            # grab() passes a frame without making a picture of it
                if not cap.grab():
                    break
            k += skip // step
    finally:
        cap.release()
    events = merge(raw)
    away = spans(sorted(set(watching)), every)
    return {"game": game, "events": events, "spots": spots(events, away), "watching": away, "frames": n,
            "seconds": round(time.time() - began, 1)}


def worth(events):
    """(points, what) for events that belong together. A team wipe with no kill or knock of his own was most
    likely a team mate's (he was gliding or running in both such spots on the test stream): 3 points, not 9."""
    ev = [e for e in events if e[1] != "placed"]
    own = any(k in ("kill", "knock", "win") for _, k, _ in ev)
    pts = sum(3 if k == "wipe" and not own else w for _, k, w in ev)
    return pts, describe(ev) + (" (by team mates)" if ev and not own and any(k == "wipe" for _, k, _ in ev) else "")


def merge(raw, within=6.0):
    """A banner stays up for a few seconds and is read more than once: one event per kind per `within` seconds, at
    its first sight, with the biggest weight seen."""
    out = []
    for t, kind, weight in sorted(raw):
        last = next((e for e in reversed(out) if e[1] == kind), None)
        if last and t - last[3] <= within:
            last[2], last[3] = max(last[2], weight), t
        else:
            out.append([t, kind, weight, t])
    return [[t, kind, weight] for t, kind, weight, _ in out]


def spans(times, every):
    """Times seen (every `every` seconds) -> [[start, end]] stretches, short gaps closed."""
    out = []
    for t in times:
        if out and t - out[-1][1] <= every * 3 + 0.1:
            out[-1][1] = t
        else:
            out.append([t, t])
    return [[a, round(b + every, 1)] for a, b in out]


def share_watching(away, start, end):
    """How much of start..end he spends out of the game, watching (0-1)."""
    if end <= start:
        return 0.0
    return min(1.0, sum(max(0.0, min(end, b) - max(start, a)) for a, b in away or []) / (end - start))


def spots(events, away=(), most=30):
    """Events close together -> the stretches worth a clip, strongest first. A match ending by itself ("placed") is
    no spot, and neither is one he mostly watches from outside."""
    groups = []
    for e in sorted(events):
        if groups and e[0] - groups[-1][-1][0] <= JOIN:
            groups[-1].append(e)
        else:
            groups.append([e])
    out = []
    for g in groups:
        kinds = [k for _, k, _ in g]
        if not any(k in ("win", "wipe", "kill", "knock") for k in kinds) and kinds.count("death") == 0:
            continue
        main = [e for e in g if e[1] != "placed"]              # the match-end screen comes later and adds nothing to watch
        start, end = max(0.0, main[0][0] - LEAD), main[-1][0] + TAIL
        if set(kinds) <= {"death", "placed"}:
            start = max(0.0, g[0][0] - LEAD - 6.0)               # a death alone: what led to it is the clip
        if share_watching(away, start, end) > 0.5:
            continue
        pts, what = worth(g)
        out.append({"start": round(start, 1), "end": round(end, 1), "score": min(30, pts), "what": what,
                    "last": main[-1][0]})
    return sorted(out, key=lambda s: -s["score"])[:most]


def describe(events):
    """[[t, kind, weight]] -> "2 eliminations, a knock, enemy team wiped, then he is eliminated"."""
    order, count = [], {}
    for _, k, w in sorted(events):
        if k not in count:
            order.append(k)
        count[k] = count.get(k, 0) + (2 if w > WEIGHT[k] else 1)
    plural = {"kill": "eliminations", "knock": "knocks"}
    return ", ".join(f"{count[k]} {plural[k]}" if count[k] > 1 and k in plural else SAY[k] for k in order)


def inside(game, start, end):
    """The events between start and end."""
    return [e for e in (game or {}).get("events", []) if start <= e[0] <= end]


def bonus(game, start, end):
    """Points for a moment from what the game shows in it: (points, note). Up for his own kills, knocks, wipes and
    wins (at most +9), down when he is out and only watching (-8)."""
    if not game:
        return 0.0, ""
    pts, note = worth(inside(game, start, end))
    pts = min(9.0, pts * 0.45)
    away = share_watching(game.get("watching"), start, end)
    if away > 0.5:
        pts -= 8.0
        note = (note + "; " if note else "") + "he is out and watching team mates"
    return round(pts, 1), note
