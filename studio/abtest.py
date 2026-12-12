"""Title and cover tests: two titles and two covers for a Short, swapped day by day, the one that did better kept
(Connor's pick 2, 2026-12-12). Ships OFF: `python -m studio titletest on` (config "studio": {"title_test": true}).

Why swaps: YouTube's own "Test & compare" for titles and thumbnails lives only in YouTube Studio, not in the API,
and the API has no click-through rate for Shorts (thumbnail impressions are only in the bulk Reporting API, and
the Shorts feed shows no thumbnail at all). So each side gets whole Pacific days (YouTube Analytics counts in
Pacific days) and is judged on what the API does have:

  clicks   views from everywhere except the Shorts feed (search, the channel page, subscriptions, suggested...),
           where people see the title and cover BEFORE they choose to watch: the closest thing to clicks
  views    all views, used instead while a Short has fewer than MIN_CLICKS of those
  stayed   engaged views / views (didn't swipe away), shown for both sides, never the deciding number

Schedule, from the Pacific day it went public (day 0, always title A, the writer's pick):
  days 1-4 alternate A/B as ABBA or BAAB (Shorts take turns), so the drop in views as a Short ages hits both
  sides about the same; with 3+ earlier tests the channel's own day-by-day drop is also corrected for.
  day 5 on: title A until the numbers for day 4 are in (YouTube lags ~2 days), then the winner is kept for good.
B is kept only when it beat A by WIN_MARGIN (20%); otherwise the writer's pick stays. No Claude calls: the second
title is the writer's runner-up (it already writes 3) and the second cover is drawn locally (cover.make_variant).

YouTube quota: a title change is 50 units and a cover change 50, at most 4 changes per Short (~400 of the
10,000 daily units for a Short with both). Only the locked business channel's own Shorts are ever changed, after
the same destination check as uploads (publish._destination: never Connor's own channel).

  maybe_run()    background chore (every SWEEP_MINUTES): starts tests for new public Shorts, swaps, evaluates
  text()         the weekly report section;  advice()  a line for the writer once a title style keeps winning"""
import datetime
import json
import os
import statistics
import time
import urllib.parse

from studio import config, db, guard

DAYS = 4                    # test days after day 0
LAG_DAYS = 2                # YouTube Analytics' daily numbers settle about this late
START_WITHIN_H = 30         # only Shorts that went public this recently start a test (day 0 must be real)
MIN_CLICKS = 20             # non-feed views (both sides together) before they decide instead of all views
MIN_VIEWS = 20              # views (both sides together) before anything is decided
WIN_MARGIN = 1.20           # B is kept only when it did at least 20% better than A
MIN_HISTORY = 3             # finished tests before the channel's own day-by-day drop is corrected for
SWEEP_MINUTES = 30
ADVICE_MIN = 3              # clear wins for a title style before the writer hears about it
ORDERS = ("ABBA", "BAAB")


def on():
    return bool(config.general().get("title_test", False))


def _pacific(t):
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.fromtimestamp(t, ZoneInfo("America/Los_Angeles")).date()
    except Exception:                       # no time-zone data on this computer: standard time is close enough
        return (datetime.datetime.fromtimestamp(t, datetime.timezone.utc) - datetime.timedelta(hours=8)).date()


def _iso_ts(s):
    try:
        return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def _meta(video_id):
    v = db.video(video_id)
    return json.loads((v or {}).get("meta") or "{}") if v else {}


def _save(video_id, test):
    meta = _meta(video_id)
    meta["abtest"] = test
    db.set_video(video_id, meta=json.dumps(meta))


def test_of(video_id):
    return _meta(video_id).get("abtest")


# ---------- setting a test up ----------

def second_title(first, options):
    """The writer's runner-up, a different kind of title when there is one (so the test teaches something)."""
    from studio import packaging
    first_l = str(first or "").strip().lower()
    rest = [t.strip()[:100] for t in options or [] if isinstance(t, str) and t.strip() and t.strip().lower() != first_l]
    if not rest:
        return None
    mine = set(packaging.style(first))
    other = [t for t in rest if set(packaging.style(t)) != mine]
    return (other or rest)[0]


def setup(video_id, youtube_id, published_at):
    """Plans a test for one public Short. Returns the plan, or a {"state": "skipped"} note."""
    meta = _meta(video_id)
    up = meta.get("upload") or {}
    a = up.get("title")
    b = second_title(a, up.get("title_options") or [])
    if not a or not b:
        test = {"state": "skipped", "why": "only one title was written for this Short"}
        _save(video_id, test)
        return test
    covers = None
    cov = meta.get("cover") or {}
    if (cov.get("youtube") or {}).get("ok") and cov.get("path") and os.path.isfile(cov["path"]):
        try:
            from studio import cover
            covers = [cov["path"], str(cover.make_variant(video_id, b))]
        except Exception as e:                # a cover problem only narrows the test to titles
            covers = None
            meta.setdefault("cover", {})["variant_error"] = str(e)[:200]
    start = _pacific(_iso_ts(published_at) or time.time())
    test = {"state": "running", "titles": [a, b], "covers": covers, "order": ORDERS[int(video_id) % 2],
            "start_day": start.isoformat(), "showing": 0, "youtube_id": youtube_id, "changes": [],
            "started": time.time()}
    _save(video_id, test)
    db.insert("INSERT INTO decisions(t, area, decision, evidence) VALUES(?,?,?,?)", time.time(), "title test",
              f"Short {video_id}: testing \"{a}\" against \"{b}\"" + (" (and two covers)" if covers else ""),
              json.dumps({"order": test["order"], "start_day": test["start_day"]}))
    return test


def side_for(test, day):
    """0 (A) or 1 (B) to show on this Pacific day, before the result is known."""
    k = (day - datetime.date.fromisoformat(test["start_day"])).days
    if 1 <= k <= DAYS:
        return 0 if test["order"][k - 1] == "A" else 1
    return 0


# ---------- changing the live Short ----------

def _apply(video_id, test, side):
    """Sets the live Short's title (and cover) to side 0/1. Only on the locked channel's own video."""
    from clipper import youtube
    from studio import publish
    yid = test["youtube_id"]
    guard.allow("youtube.set_video", f"title test: video {video_id} -> side {'AB'[side]}")
    lock = guard.locked_channel()
    if not lock or publish._destination() != lock["youtube_channel_id"]:
        raise guard.WrongChannel("the signed-in channel isn't the locked business channel; title test stopped")
    r = publish._get("videos", {"part": "snippet", "id": yid})
    items = r.get("items") or []
    if not items:
        raise RuntimeError("YouTube has no video with that id")
    sn = items[0]["snippet"]
    if sn.get("channelId") != lock["youtube_channel_id"] or sn.get("channelId") in guard.protected_channels():
        raise guard.WrongChannel("a title-test video reports a different channel; refusing to change it")
    old, new = sn.get("title") or "", test["titles"][side]
    if old != new:
        desc = sn.get("description") or ""
        if desc.startswith(old + "\n"):          # the description opens with the title (video.metadata)
            desc = new + desc[len(old):]
        snippet = {"title": new, "description": desc, "categoryId": sn.get("categoryId") or "27"}
        for k in ("tags", "defaultLanguage", "defaultAudioLanguage"):
            if sn.get(k):
                snippet[k] = sn[k]
        youtube._spend("update")
        body = json.dumps({"id": yid, "snippet": snippet}).encode()
        status, _, out = publish._http("PUT", f"{publish.API}/videos?part=snippet", dict(
            publish._auth(), **{"Content-Type": "application/json"}), body)
        publish._check(status, out, "title test")
        db.run("UPDATE published SET title=? WHERE video_id=?", new, video_id)
    cover_ok = None
    if test.get("covers") and os.path.isfile(test["covers"][side]):
        guard.allow("youtube.set_thumbnail", f"title test: video {video_id} -> cover {'AB'[side]}")
        youtube._spend("thumbnail")
        with open(test["covers"][side], "rb") as f:
            data = f.read()
        status, _, out = publish._http("POST", f"{publish.THUMB}?videoId={urllib.parse.quote(yid)}&uploadType=media",
                                       dict(publish._auth(), **{"Content-Type": "image/jpeg",
                                                                "Content-Length": str(len(data))}), data)
        cover_ok = status in (200, 201)
    guard.audit("youtube.set_video", True, {"video": video_id, "youtube_id": yid, "title_test_side": "AB"[side],
                                             "cover": cover_ok})
    test["showing"] = side
    test["changes"].append({"t": time.time(), "side": side, "cover": cover_ok})
    return test


# ---------- reading the result ----------

def _rows(params):
    from studio import analytics
    r = analytics._report(params)
    heads = [h.get("name") for h in r.get("columnHeaders") or []]
    return [dict(zip(heads, row)) for row in r.get("rows") or []]


def daily(test):
    """{day offset (1-4): {"views", "engaged", "clicks"}} from YouTube Analytics (missing days left out)."""
    start = datetime.date.fromisoformat(test["start_day"])
    span = {"ids": "channel==MINE", "startDate": (start + datetime.timedelta(days=1)).isoformat(),
            "endDate": (start + datetime.timedelta(days=DAYS)).isoformat(), "filters": f"video=={test['youtube_id']}"}
    guard.allow("youtube.analytics", f"title test {test['youtube_id']}", record=False)
    out = {k: {"views": 0, "engaged": 0, "clicks": None} for k in range(1, DAYS + 1)}   # a day with no row had no views
    for row in _rows(dict(span, metrics="views,engagedViews", dimensions="day")):
        k = (datetime.date.fromisoformat(str(row.get("day"))) - start).days
        if k in out:
            out[k] = {"views": int(row.get("views") or 0), "engaged": row.get("engagedViews"), "clicks": None}
    try:
        for row in _rows(dict(span, metrics="views", dimensions="day,insightTrafficSourceType")):
            k = (datetime.date.fromisoformat(str(row.get("day"))) - start).days
            if k in out and row.get("insightTrafficSourceType") != "SHORTS":
                out[k]["clicks"] = (out[k]["clicks"] or 0) + int(row.get("views") or 0)
        for k in out:
            out[k]["clicks"] = out[k]["clicks"] or 0
    except Exception:                               # no traffic-source split: judged on views
        for k in out:
            out[k]["clicks"] = None
    return out


def decay(exclude=None):
    """The channel's typical share of days 1-4 views on each day, from finished tests ({} until MIN_HISTORY)."""
    shares = {k: [] for k in range(1, DAYS + 1)}
    n = 0
    for r in db.q("SELECT id, meta FROM videos WHERE meta LIKE '%\"abtest\"%'"):
        if r["id"] == exclude:
            continue
        t = (json.loads(r["meta"] or "{}") or {}).get("abtest") or {}
        d = t.get("daily") or {}
        tot = sum((d.get(str(k)) or {}).get("views", 0) for k in range(1, DAYS + 1))
        if t.get("state") != "done" or tot <= 0 or len(d) < DAYS:
            continue
        n += 1
        for k in range(1, DAYS + 1):
            shares[k].append((d.get(str(k)) or {}).get("views", 0) / tot)
    if n < MIN_HISTORY:
        return {}
    return {k: statistics.median(v) for k, v in shares.items()}


def judge(test, days, curve=None):
    """{"metric", "a", "b", "ratio", "winner": 0|1, "clear": bool, ...} from the day-by-day numbers."""
    have = [k for k in range(1, DAYS + 1) if k in days]
    sides = {0: [k for k in have if test["order"][k - 1] == "A"], 1: [k for k in have if test["order"][k - 1] == "B"]}
    clicks = sum(days[k]["clicks"] or 0 for k in have) if all(days[k]["clicks"] is not None for k in have) else None
    metric = "clicks" if clicks is not None and clicks >= MIN_CLICKS else "views"
    val = {s: sum(days[k][metric] or 0 for k in ks) for s, ks in sides.items()}
    exp = {s: sum((curve or {}).get(k, 1.0 / DAYS) for k in ks) for s, ks in sides.items()}
    rate = {s: (val[s] / exp[s]) if exp[s] else 0.0 for s in (0, 1)}
    views = sum(days[k]["views"] for k in have)
    stay = {}
    for s, ks in sides.items():
        v = sum(days[k]["views"] for k in ks)
        e = [days[k]["engaged"] for k in ks if days[k]["engaged"] is not None]
        stay[s] = round(sum(e) / v, 3) if v and len(e) == len(ks) else None
    ratio = (rate[1] / rate[0]) if rate[0] > 0 else (float("inf") if rate[1] > 0 else 1.0)
    enough = views >= MIN_VIEWS and sides[0] and sides[1]
    clear = bool(enough and (ratio >= WIN_MARGIN or ratio <= 1 / WIN_MARGIN))
    winner = 1 if enough and ratio >= WIN_MARGIN else 0
    return {"metric": metric, "a": val[0], "b": val[1], "ratio": None if ratio == float("inf") else round(ratio, 2),
            "winner": winner, "clear": clear, "views": views, "stayed_a": stay[0], "stayed_b": stay[1],
            "corrected": bool(curve), "days": len(have)}


def evaluate(video_id, test):
    days = daily(test)
    res = judge(test, days, decay(exclude=video_id))
    test["daily"] = {str(k): v for k, v in days.items()}
    test["result"] = res
    test["state"] = "done"
    test["ended"] = time.time()
    from studio import packaging
    a, b = test["titles"]
    if res["clear"]:
        win, lose = (b, a) if res["winner"] else (a, b)
        test["styles"] = {"won": packaging.style(win), "lost": packaging.style(lose)}
    msg = (f"Title test on Short {video_id}: " + (
        f"\"{test['titles'][res['winner']]}\" won ({res['a']} vs {res['b']} {res['metric']} on A vs B days)"
        if res["clear"] else f"no clear winner ({res['a']} vs {res['b']} {res['metric']}), kept \"{a}\""))
    db.insert("INSERT INTO decisions(t, area, decision, evidence) VALUES(?,?,?,?)", time.time(), "title test", msg,
              json.dumps(res))
    return test


# ---------- the chore ----------

def maybe_run(now=None):
    """Starts, swaps and finishes title tests. Cheap when nothing is due. Returns what it did."""
    now = now or time.time()
    if not on() or not config.enabled() or not guard.locked_channel():
        return None
    if now - float(db.get("abtest_last", 0) or 0) < SWEEP_MINUTES * 60:
        return None
    db.put("abtest_last", now)
    from clipper import youtube
    today = _pacific(now)
    since = float(db.get("abtest_on_since", 0) or 0)
    if not since:                                         # switched on by hand in config.json
        since = now - 3600
        db.put("abtest_on_since", since)
    did = {"started": 0, "changed": 0, "finished": 0}
    for p in db.q("SELECT video_id, youtube_id, published_at FROM published WHERE privacy='public' AND channel_id=?",
                  guard.locked_channel()["youtube_channel_id"]):
        vid = p["video_id"]
        test = test_of(vid)
        try:
            if test is None:
                pub = _iso_ts(p["published_at"])
                if not pub or now - pub > START_WITHIN_H * 3600 or pub < since:
                    continue
                test = setup(vid, p["youtube_id"], p["published_at"])
                did["started"] += test.get("state") == "running"
            if test.get("state") == "done":               # the winner is kept; put it back if a change failed
                want = (test.get("result") or {}).get("winner", 0)
                if want != test.get("showing", 0) and not test.get("final_failed"):
                    try:
                        _apply(vid, test, want)
                        did["changed"] += 1
                    except (youtube.QuotaExceeded, guard.WrongChannel):
                        raise
                    except Exception as e:
                        test.setdefault("errors", []).append({"t": now, "e": guard.redact(str(e))[:200]})
                        test["final_failed"] = len(test["errors"]) >= 5
                    _save(vid, test)
                continue
            if test.get("state") != "running":
                continue
            k = (today - datetime.date.fromisoformat(test["start_day"])).days
            if k >= DAYS + 1 + LAG_DAYS:
                test = evaluate(vid, test)
                want = test["result"]["winner"]
                did["finished"] += 1
            else:
                want = side_for(test, today)
            _save(vid, test)                              # the result is kept even if the change below fails
            if want != test.get("showing", 0):
                _apply(vid, test, want)
                did["changed"] += 1
                _save(vid, test)
        except youtube.QuotaExceeded:
            break                                         # tomorrow; the schedule just slips a little
        except guard.WrongChannel as e:
            test = dict(test or {}, state="stopped", why=str(e)[:200])
            _save(vid, test)
            from studio import health
            health.notify(f"abtest-stop-{vid}", f"I stopped the title test on Short {vid}: {e}", "warn")
        except Exception as e:                            # one Short's problem never stops the rest
            if test:
                test.setdefault("errors", []).append({"t": now, "e": guard.redact(str(e))[:200]})
                if len(test["errors"]) >= 5:
                    test["state"] = "stopped"
                    test["why"] = "kept failing"
                _save(vid, test)
    return did


def switch(enable):
    """Turns the title test on or off (python -m studio titletest on|off). Only Shorts that go public afterwards
    are tested. Turning it off stops any test that is mid-way and puts that Short back on the writer's pick
    (title A); finished tests keep their winner."""
    config.set_values(title_test=bool(enable))
    if enable:
        db.put("abtest_on_since", time.time() - 6 * 3600)   # a Short that went public just before counts too
    else:
        for r in db.q("SELECT id, meta FROM videos WHERE meta LIKE '%\"abtest\"%'"):
            t = (json.loads(r["meta"] or "{}") or {}).get("abtest") or {}
            if t.get("state") == "running":
                t["state"] = "stopped"
                t["why"] = "title test switched off"
                if t.get("showing"):
                    try:
                        _apply(r["id"], t, 0)
                    except Exception as e:
                        t["why"] += f" (couldn't put title A back: {str(e)[:120]})"
                _save(r["id"], t)
    return on()


# ---------- what was learned ----------

def tests():
    out = []
    for r in db.q("SELECT id, meta FROM videos WHERE meta LIKE '%\"abtest\"%' ORDER BY id DESC"):
        t = (json.loads(r["meta"] or "{}") or {}).get("abtest") or {}
        if t.get("titles"):
            out.append(dict(t, video_id=r["id"]))
    return out


def style_record():
    """{style: {"won": n, "lost": n}} over clear test results."""
    rec = {}
    for t in tests():
        st = t.get("styles")
        if t.get("state") != "done" or not st:
            continue
        won, lost = set(st["won"]), set(st["lost"])
        for s in won - lost:
            rec.setdefault(s, {"won": 0, "lost": 0})["won"] += 1
        for s in lost - won:
            rec.setdefault(s, {"won": 0, "lost": 0})["lost"] += 1
    return rec


def ahead():
    """Title styles that keep winning head-to-head tests (packaging.pick puts them first)."""
    return [s for s, r in style_record().items() if r["won"] >= ADVICE_MIN and r["won"] >= 2 * r["lost"] + 1]


def advice():
    from studio import packaging
    rec = style_record()
    good = ahead()
    if not good:
        return ""
    return ("Title tests on this channel (the same Short with two titles, a day at a time): " + "; ".join(
        f"{packaging.NAMES.get(s, s)} won {rec[s]['won']} of {rec[s]['won'] + rec[s]['lost']}" for s in good)
        + ". Lean toward that in your titles (a pattern so far, not a rule).")


def text():
    ts = tests()
    if not on() and not ts:
        return "Title and cover tests are switched off (`python -m studio titletest on` starts them).\n"
    if not ts:
        return "No title tests yet: one starts on the next Short that goes public.\n"
    lines = []
    for t in ts[:10]:
        a, b = t["titles"]
        what = "titles" + (" and covers" if t.get("covers") else "")
        if t.get("state") == "done":
            r = t["result"]
            res = (f"kept B ({r['b']} vs {r['a']} {r['metric']})" if r["clear"] and r["winner"] else
                   f"kept A ({r['a']} vs {r['b']} {r['metric']})" if r["clear"] else
                   f"no clear winner ({r['a']} vs {r['b']} {r['metric']}), kept A")
        elif t.get("state") == "running":
            res = f"running, showing {'AB'[t.get('showing', 0)]}"
        else:
            res = t.get("state", "") + (f": {t['why']}" if t.get("why") else "")
        lines.append(f"- Short {t['video_id']} ({what}): A \"{a}\" vs B \"{b}\": {res}")
    a = advice()
    if a:
        lines += ["", "Told to the writer: " + a]
    return "\n".join(lines) + "\n"
