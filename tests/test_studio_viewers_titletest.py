"""Connor's picks 1 and 2 (2026-12-12): learn from real viewers (swipe-aways, 2 s, watch to the end) and test two
titles/covers per Short a day at a time, keeping the one that did better. No Claude calls anywhere here."""
import datetime
import json
import time
import urllib.parse

import pytest

from test_studio_analytics import FakeStats, _iso, _published, stats  # noqa: F401
from test_studio_foundation import studio_home  # noqa: F401

DAY = 86400


# ---------- 1. learning from real viewers ----------

def test_stayed_and_holds_are_read_honestly():
    from studio import analytics
    assert analytics.stayed(1000, 640) == 0.64
    assert analytics.stayed(1000, None) is None and analytics.stayed(0, 5) is None
    curve = [[0.01, 1.0], [0.1, 0.7], [0.5, 0.5], [0.96, 0.3]]
    assert analytics.hold_seconds(curve, 2.0, 20.0) == pytest.approx(0.7, abs=0.01)
    assert analytics.hold_seconds(curve, 2.0, None) is None
    assert analytics.end_hold(curve) == 0.3
    assert analytics.end_hold([[0.01, 1.0], [0.5, 0.4]]) is None          # curve stops early: not guessed


def test_engaged_views_come_from_their_own_call(stats):
    from studio import analytics, db
    vid, yid = _published(stats, 1, "Scale It Right", 1000, 60, 2)
    stats.videos[yid]["analytics"]["engagedViews"] = 700
    db.run("UPDATE videos SET duration=? WHERE id=?", 20.0, vid)
    analytics.fetch()
    a = analytics.latest(yid, "analytics")["metrics"]
    assert a["engagedViews"] == 700 and a["hold_2s"] is not None
    assert "end_hold" in analytics.latest(yid, "analytics")["unavailable"]   # the fake's curve stops at 50%
    f = analytics._features(dict(db.one("SELECT * FROM published WHERE youtube_id=?", yid)))
    assert f["stayed"] == 0.7
    assert any("engagedViews" in u for u in analytics.latest(yid, "analytics")["metrics"])
    assert any("metrics=views%2CengagedViews" in c for c in stats.calls)


def _measured(n, hook, pillar, stayed, end, kind="evergreen"):
    from studio import db
    tid = db.insert("INSERT INTO topics(title, fingerprint, pillar, kind, status) VALUES(?,?,?,?,?)",
                    f"T{n}", f"fp{n}", pillar, kind, "published")
    vid = db.insert("INSERT INTO videos(topic_id, idem_key, state, title) VALUES(?,?,?,?)", tid, f"k{n}", "published", f"S{n}")
    db.insert("INSERT INTO scripts(video_id, version, hook, body, status) VALUES(?,?,?,?,?)", vid, 1, hook, "b", "passed")
    return f"yt{n}", {"index": 50, "video_id": vid, "topic_id": tid, "stayed": stayed, "hold_2s": None, "end_hold": end}


def test_hook_style_that_keeps_viewers_reaches_the_writer(studio_home):
    from studio import viewers
    idx = dict(_measured(i, "Why does a teaspoon weigh 6 tons?", "Scale It Right", 0.80, 0.40) for i in range(3))
    assert viewers.learn(idx) and viewers.advice() == ""                   # one side only: no evidence yet
    idx.update(_measured(i, "A teaspoon of neutron star weighs 6 billion tons.", "What If", 0.60, 0.20)
               for i in range(3, 6))
    viewers.learn(idx)
    a = viewers.advice()
    assert "question" in a and "didn't swipe away" in a and "80% vs 60%" in a
    assert "watched to the end" in a
    assert "lean toward" in a and "doesn't prove" in a
    assert viewers.nudge({"pillar": "Scale It Right", "kind": "evergreen"}) > 0
    assert viewers.nudge({"pillar": "What If", "kind": "evergreen"}) < 0
    assert abs(viewers.nudge({"pillar": "Scale It Right"})) <= viewers.MAX_NUDGE
    assert "Typical Short here (6 measured)" in viewers.text()


def test_small_gaps_change_nothing(studio_home):
    from studio import viewers
    idx = dict(_measured(i, "Why?" if i < 3 else "It is 5.", "P", 0.70 if i < 3 else 0.68, None) for i in range(6))
    viewers.learn(idx)
    assert viewers.advice() == "" and viewers.nudge({"pillar": "P"}) == 0.0


def test_writer_lessons_include_viewer_advice(studio_home):
    from studio import lessons, viewers
    idx = dict(_measured(i, "Why?" if i < 3 else "It is 5.", "P", 0.9 if i < 3 else 0.5, None) for i in range(6))
    viewers.learn(idx)
    assert "What real viewers did" in lessons.advice("script")


# ---------- 2. title and cover tests ----------

class FakeTube(FakeStats):
    """Adds snippet reads, title changes, cover changes and day-by-day analytics for one Short."""

    def __init__(self):
        super().__init__()
        self.title = "Why does a teaspoon weigh 6 tons?"
        self.puts, self.thumbs = [], []
        self.days = {}              # "YYYY-MM-DD" -> {"views", "engaged", "search"}

    def __call__(self, method, url, headers, data):
        if method == "PUT":
            body = json.loads(data)
            self.puts.append(body)
            self.title = body["snippet"]["title"]
            return 200, {}, json.dumps(body).encode()
        if method == "POST" and "thumbnails/set" in url:
            self.thumbs.append(len(data))
            return 200, {}, b"{}"
        p = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))
        if url.startswith("https://youtubeanalytics") and p.get("dimensions") == "day":
            rows = [[d, v["views"], v["engaged"]] for d, v in sorted(self.days.items())]
            return 200, {}, json.dumps({"columnHeaders": [{"name": "day"}, {"name": "views"}, {"name": "engagedViews"}],
                                        "rows": rows}).encode()
        if url.startswith("https://youtubeanalytics") and p.get("dimensions") == "day,insightTrafficSourceType":
            rows = []
            for d, v in sorted(self.days.items()):
                rows += [[d, "SHORTS", v["views"] - v["search"]], [d, "YT_SEARCH", v["search"]]]
            return 200, {}, json.dumps({"columnHeaders": [{"name": "day"}, {"name": "insightTrafficSourceType"},
                                                          {"name": "views"}], "rows": rows}).encode()
        if "/v3/videos" in url and p.get("part") == "snippet":
            return 200, {}, json.dumps({"items": [{"id": p["id"], "snippet": {
                "channelId": "UC_BIZ", "title": self.title, "description": self.title + "\n\nmore", "categoryId": "27",
                "tags": ["space"]}}]}).encode()
        return super().__call__(method, url, headers, data)


@pytest.fixture
def tube(monkeypatch, studio_home):
    from clipper import youtube
    from studio import config, guard, publish, ytauth
    fake = FakeTube()
    monkeypatch.setattr(publish, "HTTP", fake)
    monkeypatch.setattr(publish, "_destination", lambda: "UC_BIZ")
    youtube._write_secret(ytauth._path(), {"access_token": "AT", "refresh_token": "RT", "expires_at": time.time() + 3000})
    guard.lock_channel("UC_BIZ", "HussUniversity")
    config.set_values(enabled=True)
    return fake


def _short(tube, published, cover=None):
    from studio import db
    vid = db.insert("INSERT INTO videos(idem_key, state, title, meta) VALUES(?,?,?,?)", "k1", "published", "S1", json.dumps({
        "upload": {"title": tube.title, "title_options": [tube.title, "Why does a teaspoon weigh 6 tons?",
                                                          "A teaspoon of star that outweighs Everest"]},
        **({"cover": {"path": cover, "text": "6 TONS?", "youtube": {"ok": True}}} if cover else {})}))
    db.insert("INSERT INTO published(video_id, youtube_id, channel_id, title, privacy, published_at, verified) "
              "VALUES(?,?,?,?,?,?,?)", vid, "ytA", "UC_BIZ", tube.title, "public", _iso(published), time.time())
    return vid


D0 = datetime.date(2026, 12, 1)


def _day0(monkeypatch):
    from studio import abtest
    monkeypatch.setattr(abtest, "_pacific", lambda t: D0)          # day 0 doesn't depend on the clock


def test_second_title_prefers_a_different_kind():
    from studio import abtest
    assert abtest.second_title("Why is the Sun so hot?", ["Why is the Sun so hot?", "Why does Mars rust?",
                                                          "The Sun burns 4 million tons a second"]).startswith("The Sun")
    assert abtest.second_title("Only one", ["Only one"]) is None


def test_off_by_default_does_nothing(tube):
    from studio import abtest
    _short(tube, time.time() - 3600)
    assert abtest.on() is False and abtest.maybe_run() is None and tube.puts == []


def test_a_full_title_test_keeps_the_winner(tube, monkeypatch):
    _day0(monkeypatch)
    from studio import abtest, db
    abtest.switch(True)
    t0 = time.time() - 3600
    vid = _short(tube, t0)
    assert abtest.maybe_run(t0 + 1800)["started"] == 1
    test = abtest.test_of(vid)
    assert test["titles"] == [tube.title, "A teaspoon of star that outweighs Everest"]   # different kind first
    assert tube.puts == []                                                    # day 0 is always the writer's pick
    start = datetime.date.fromisoformat(test["start_day"])
    seen = []
    for k in range(1, 5):
        monkeypatch.setattr(abtest, "_pacific", lambda t, k=k: start + datetime.timedelta(days=k))
        db.put("abtest_last", 0)
        abtest.maybe_run(t0 + k * DAY)
        seen.append(abtest.test_of(vid)["showing"])
    assert "".join("AB"[s] for s in seen) == test["order"]                    # ABBA or BAAB
    b_days = [k for k in range(1, 5) if test["order"][k - 1] == "B"]
    for k in range(1, 5):                                                    # B gets twice the search clicks
        d = (start + datetime.timedelta(days=k)).isoformat()
        tube.days[d] = {"views": 200, "engaged": 140, "search": 40 if k in b_days else 20}
    monkeypatch.setattr(abtest, "_pacific", lambda t: start + datetime.timedelta(days=7))
    db.put("abtest_last", 0)
    assert abtest.maybe_run(t0 + 7 * DAY)["finished"] == 1
    done = abtest.test_of(vid)
    assert done["state"] == "done" and done["result"]["metric"] == "clicks" and done["result"]["winner"] == 1
    assert tube.title == "A teaspoon of star that outweighs Everest" and done["showing"] == 1
    assert tube.puts[-1]["snippet"]["description"].startswith("A teaspoon of star")   # first line follows the title
    assert tube.puts[-1]["snippet"]["tags"] == ["space"]
    assert db.one("SELECT title FROM published WHERE video_id=?", vid)["title"] == tube.title
    assert "kept B" in abtest.text()


def test_no_clear_winner_keeps_the_writers_pick(tube):
    from studio import abtest
    test = {"order": "ABBA"}
    days = {k: {"views": 100, "engaged": 70, "clicks": 30} for k in range(1, 5)}
    r = abtest.judge(test, days)
    assert r["winner"] == 0 and not r["clear"]
    few = {k: {"views": 3, "engaged": 2, "clicks": 0 if k in (1, 4) else 3} for k in range(1, 5)}
    assert abtest.judge(test, few)["winner"] == 0                              # too few views to decide anything
    assert abtest.judge(test, few)["metric"] == "views"


def test_aging_is_corrected_with_the_channels_own_drop():
    from studio import abtest
    days = {1: {"views": 400, "engaged": 0, "clicks": None}, 2: {"views": 200, "engaged": 0, "clicks": None},
            3: {"views": 100, "engaged": 0, "clicks": None}, 4: {"views": 50, "engaged": 0, "clicks": None}}
    curve = {1: 400 / 750, 2: 200 / 750, 3: 100 / 750, 4: 50 / 750}
    r = abtest.judge({"order": "BAAB"}, days, curve)       # views fell exactly as usual: no winner
    assert not r["clear"] and r["corrected"]


def test_wrong_channel_stops_the_test(tube, monkeypatch):
    _day0(monkeypatch)
    from studio import abtest, guard, publish
    abtest.switch(True)
    t0 = time.time() - 3600
    vid = _short(tube, t0)
    abtest.maybe_run(t0 + 1800)
    test = abtest.test_of(vid)
    start = datetime.date.fromisoformat(test["start_day"])

    def bad():
        raise guard.WrongChannel("signed in to the wrong channel")
    monkeypatch.setattr(publish, "_destination", bad)
    for k in (1, 2):
        monkeypatch.setattr(abtest, "_pacific", lambda t, k=k: start + datetime.timedelta(days=k))
        from studio import db
        db.put("abtest_last", 0)
        abtest.maybe_run(t0 + k * DAY)
    assert abtest.test_of(vid)["state"] == "stopped" and tube.puts == []


def test_cover_b_goes_with_title_b(tube, monkeypatch, tmp_path):
    _day0(monkeypatch)
    from studio import abtest, cover
    a = tmp_path / "cover.jpg"
    a.write_bytes(b"A" * 10)
    b = tmp_path / "cover-b.jpg"
    b.write_bytes(b"B" * 20)
    monkeypatch.setattr(cover, "make_variant", lambda vid, title: b)
    abtest.switch(True)
    t0 = time.time() - 3600
    vid = _short(tube, t0, cover=str(a))
    abtest.maybe_run(t0 + 1800)
    test = abtest.test_of(vid)
    assert test["covers"] == [str(a), str(b)]
    k = test["order"].index("B") + 1
    monkeypatch.setattr(abtest, "_pacific", lambda t: datetime.date.fromisoformat(test["start_day"]) + datetime.timedelta(days=k))
    from studio import db
    db.put("abtest_last", 0)
    abtest.maybe_run(t0 + k * DAY)
    assert tube.thumbs == [20]


def test_old_shorts_are_never_tested(tube):
    from studio import abtest
    abtest.switch(True)
    _short(tube, time.time() - 3 * DAY)
    assert abtest.maybe_run()["started"] == 0


def test_title_style_that_keeps_winning_goes_first(studio_home):
    from studio import abtest, db, packaging
    for i in range(3):
        db.insert("INSERT INTO videos(idem_key, state, title, meta) VALUES(?,?,?,?)", f"k{i}", "published", "S", json.dumps(
            {"abtest": {"state": "done", "titles": ["Why is it hot?", "It burns 4 tons"], "result": {
                "clear": True, "winner": 1, "a": 1, "b": 2, "metric": "views"},
                "styles": {"won": ["number"], "lost": ["question"]}}}))
    assert "number" in abtest.ahead()
    assert "titles with a number" in abtest.advice()
    assert packaging.pick(["Why is it hot?", "It burns 4 tons"])[0] == "It burns 4 tons"
