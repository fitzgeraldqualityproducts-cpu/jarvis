"""Jarvis-side help for the studio (2026-12-04): Shorts' folders on the big drive, free idea top-up, the
after-update render test and the engine roll call."""
import json
import time
from pathlib import Path

import pytest

from test_studio_foundation import studio_home  # noqa: F401


# ---------- 1. new Shorts' folders on the big drive ----------

def test_new_short_folders_go_to_the_big_drive(studio_home, monkeypatch):
    import studio
    big = studio_home / "D" / "videos"
    old = studio.home() / "videos" / "7"
    old.mkdir(parents=True)
    monkeypatch.setattr(studio, "videos_base", lambda: big)
    assert studio.data_dir("videos", "8") == big / "8"                    # a new Short: the big drive
    assert studio.data_dir("videos", "8", "sample") == big / "8" / "sample"
    assert studio.data_dir("videos", 7) == old                            # an existing one stays where it is
    assert studio.data_dir("brand") == studio.home() / "brand"            # everything else is unchanged
    from studio import dashboard
    assert dashboard._folder(8) == big / "8" and dashboard._folder(7) == old


def test_tests_and_the_mac_keep_videos_in_studio_data(studio_home):
    import studio
    assert studio.videos_base() is None                                    # JARVIS_STUDIO_DATA is set
    assert studio.data_dir("videos", "3") == studio.home() / "videos" / "3"


# ---------- 2. free idea top-up ----------

ARTICLE = ("Voyager 1 is a space probe launched by NASA on September 5, 1977. Voyager 1 is about 24 billion "
           "kilometres from Earth, the farthest human-made object. Its radio signal takes about 22 hours to reach Earth.")
NASA = "Voyager 1 travels at about 61,000 kilometres per hour through interstellar space, NASA says."


def fake_api(url):
    if "wikimedia.org" in url:
        return json.dumps({"items": [{"articles": [{"article": "Main_Page"}, {"article": "Voyager_1"},
                                                   {"article": "Some_Film"}]}]})
    if "thespacedevs" in url:
        return json.dumps({"results": []})
    if "list=search" in url:
        return json.dumps({"query": {"search": [{"title": "Voyager 1"}]}})
    if "prop=extracts" in url:
        return json.dumps({"query": {"pages": {"1": {"extract": ARTICLE, "extlinks": [
            {"*": "https://science.nasa.gov/mission/voyager/"}, {"*": "https://randomblog.net/x"}]}}}})
    raise AssertionError(url)


def fake_local(messages):
    text = messages[-1]["content"]
    if "Which of these articles" in text:
        return {"keep": [0]}
    return {"title": "Voyager 1 is 22 light-hours away", "angle": "its signal takes 22 hours",
            "hook": "A text from Voyager takes 22 hours?", "keywords": ["voyager", "signal"], "skip": False}


@pytest.fixture
def free(studio_home, monkeypatch):
    from studio import claude, db, freeideas, topics
    monkeypatch.setattr(topics, "API", fake_api)
    monkeypatch.setattr(topics, "PAGE", lambda url: NASA if "nasa.gov" in url else "")
    monkeypatch.setattr(topics, "FETCH", lambda url: 200)
    monkeypatch.setattr(freeideas, "LOCAL", fake_local)
    asked = []

    def fake_claude(prompt, timeout, web):
        asked.append((prompt[:20], web))
        assert prompt.startswith("Rate these") and not web            # only the rating goes to Claude
        return json.dumps({"0": {"relevance": 8, "interest": 7, "novelty": 7, "curiosity": 8, "value": 7, "story": 7,
                                 "feasibility": 8, "originality": 8, "copyright_risk": 1, "avoid": False, "note": "ok",
                                 "famous": "", "twist": "", "jargon": [], "newcomer": [], "steps": 1}})
    monkeypatch.setattr(claude, "RUNNER", fake_claude)
    db.put("niche_decision", {"niche": "science", "name": "Science explained", "plan": {}})
    db.insert("INSERT INTO pillars(name, description, active, created) VALUES(?,?,1,?)", "Real Space Data", "space", time.time())
    return asked


def test_free_ideas_come_from_wikipedia_and_a_primary_source(free):
    from studio import freeideas, topics
    ideas = freeideas.propose(topics.pillars()[0], 3)
    assert len(ideas) == 1
    c = ideas[0]
    assert c["kind"] == "trending" and "most-read" in c["why"]
    urls = [f["url"] for f in c["facts"]]
    assert urls[0].startswith("https://en.wikipedia.org/wiki/Voyager") and "science.nasa.gov" in urls[-1]
    assert all(topics._nums(f["claim"]) for f in c["facts"])            # every fact states a number
    assert free == []                                                    # no Claude at all so far


def test_free_discovery_uses_one_rating_call(free):
    from studio import db, topics
    res = topics.discover(progress=lambda s: None, free=True)
    assert len(res["added"]) == 1 and len(free) == 1
    t = db.one("SELECT * FROM topics WHERE id=?", res["added"][0]["id"])
    assert t["origin"] == "free+wiki+local" and t["status"] == "idea"
    run = db.one("SELECT * FROM discovery_runs")
    assert run["claude_calls"] == 1


def test_free_ideas_need_the_local_brain(studio_home, monkeypatch):
    from studio import freeideas, topics
    monkeypatch.setattr(freeideas, "LOCAL", None)                       # tests: JARVIS_NO_LOCAL_BRAIN
    assert freeideas.ready() is False
    assert freeideas.propose({"name": "x", "description": ""}) == []


def test_background_top_up_tries_free_first(free, monkeypatch):
    from studio import config, topics
    config.set_values(enabled=True)
    seen = []
    monkeypatch.setattr(topics, "discover", lambda **k: seen.append(k.get("free", False)) or {"added": [{"id": 1}]})
    topics.maybe_discover()
    assert seen == [True]                                                # free found ideas: no Claude search


def test_background_top_up_falls_back_when_free_finds_nothing(free, monkeypatch):
    from studio import config, topics
    config.set_values(enabled=True)
    seen = []
    monkeypatch.setattr(topics, "discover", lambda **k: seen.append(k.get("free", False)) or {"added": []})
    topics.maybe_discover()
    assert seen == [True, False]


# ---------- 4. after-update render test ----------

def test_render_test_skips_without_a_finished_short(studio_home):
    from studio import config, smoketest
    assert smoketest.run()["ok"] is None                                 # studio off
    config.set_values(enabled=True)
    res = smoketest.run()
    assert res["ok"] is None and "no finished Short" in res["detail"]


def test_render_test_puts_the_shorts_files_back(studio_home, monkeypatch):
    from studio import config, data_dir, smoketest, video
    config.set_values(enabled=True)
    folder = data_dir("videos", "5")
    (folder / "scene_01.png").write_bytes(b"original")
    (folder / "short.mp4").write_bytes(b"published")
    monkeypatch.setattr(smoketest, "candidate", lambda: 5)

    def fake_render(vid, progress, engines_override, out_name, record):
        assert record is False and engines_override["images"] == "classic"
        (folder / "scene_01.png").write_bytes(b"classic drawing")
        (folder / "voice_trim.wav").write_bytes(b"x")
        out = folder / out_name
        assert out.parent.is_dir()                                       # the test folder is made before the render
        out.write_bytes(b"0" * 60_000)
        return {"path": str(out), "duration": 24.0}
    monkeypatch.setattr(video, "render", fake_render)
    res = smoketest.run()
    assert res["ok"] is True
    assert (folder / "scene_01.png").read_bytes() == b"original"
    assert (folder / "short.mp4").read_bytes() == b"published"
    assert not (folder / "voice_trim.wav").exists() and not (folder / "selftest").exists()


def test_render_test_reports_a_broken_render(studio_home, monkeypatch):
    from studio import config, smoketest, video
    config.set_values(enabled=True)
    monkeypatch.setattr(smoketest, "candidate", lambda: 5)
    monkeypatch.setattr(video, "render", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    res = smoketest.run()
    assert res["ok"] is False and "boom" in res["detail"]


def test_updater_undoes_an_update_only_when_rendering_used_to_work(monkeypatch):
    import selftest
    import updater
    monkeypatch.setattr(updater, "_cfg", lambda: {})
    monkeypatch.setattr(selftest, "render_test", lambda: {"ok": False, "detail": "boom", "seconds": 3})
    monkeypatch.setattr("importlib.reload", lambda m: m)
    assert updater._render_test({}) is None                              # never passed here: can't blame the update
    problem = updater._render_test({"render_ok": 1})
    assert problem.startswith("self-check: render (") and updater._broken_names(problem) == "my Short builder"
    monkeypatch.setattr(selftest, "render_test", lambda: {"ok": True, "detail": "fine", "seconds": 3})
    st = {}
    assert updater._render_test(st) is None and st["render_ok"]
    monkeypatch.setattr(selftest, "render_test", lambda: {"ok": None, "detail": "studio off", "seconds": 0})
    assert updater._render_test({"render_ok": 1}) is None


# ---------- 5. engine roll call ----------

def test_rollcall_holds_autopilot_after_two_failures_and_lets_go(studio_home, monkeypatch):
    from studio import autopilot, config, db, rollcall
    config.set_values(enabled=True, engines={"images": "sdxl", "voice": "chatterbox"})
    state = {"sdxl": (False, "sdxl failed: CUDA driver missing")}
    monkeypatch.setattr(rollcall, "CHECK", lambda t: state.get(t, (True, "ok")))
    assert set(rollcall.in_use()) == {"sdxl", "chatterbox"}
    assert rollcall.act(rollcall.run()) == ""                            # once could be a hiccup
    assert rollcall.act(rollcall.run()) == "held"
    assert autopilot.halted()["reason"].startswith(rollcall.HOLD)
    assert db.one("SELECT msg FROM notices WHERE key='engines'")["msg"].startswith("The AI picture maker")
    state.clear()
    assert rollcall.act(rollcall.run()) == "released" and not autopilot.halted()


def test_rollcall_ignores_a_busy_computer_and_other_holds(studio_home, monkeypatch):
    from studio import autopilot, config, rollcall
    config.set_values(enabled=True, engines={"images": "sdxl"})
    monkeypatch.setattr(rollcall, "CHECK", lambda t: (False, "sdxl needs about 3.0 GB of free memory and only 1.0 GB is free"))
    res = rollcall.run()
    assert res["busy"] == ["sdxl"] and not res["broken"]
    autopilot.halt("the last 3 Shorts failed their checks")
    monkeypatch.setattr(rollcall, "CHECK", lambda t: (True, "ok"))
    assert rollcall.act(rollcall.run()) == "" and autopilot.halted()     # not our hold: Connor decides


def test_rollcall_runs_at_start_then_every_few_hours(studio_home, monkeypatch):
    from studio import config, rollcall
    config.set_values(enabled=True, engines={"images": "sdxl"})
    n = []
    monkeypatch.setattr(rollcall, "CHECK", lambda t: n.append(t) or (True, "ok"))
    monkeypatch.setitem(rollcall._started, "done", False)
    now = time.time()
    rollcall.maybe_run(now)
    rollcall.maybe_run(now + 60)
    assert n == ["sdxl"]
    rollcall.maybe_run(now + rollcall.EVERY_HOURS * 3600 + 1)
    assert n == ["sdxl", "sdxl"]


# ---------- second list 2: the studio steps aside while Connor games or streams ----------

def test_heavy_work_waits_while_gaming_but_writing_goes_on(studio_home, monkeypatch):
    from studio import health
    monkeypatch.setattr(health, "GAME_CHECK", lambda: "obs64 is open")
    ok, why = health.ok_to_work(heavy=True)
    assert not ok and "obs64 is open" in why
    assert health.ok_to_work(heavy=False)[0] is True                     # scripts, fact-checks, uploads go on
    monkeypatch.setattr(health, "GAME_CHECK", lambda: "")
    assert health.ok_to_work(heavy=True)[0] is True


def test_gaming_check_is_windows_only(studio_home, monkeypatch):
    from studio import health
    monkeypatch.setattr(health.sys, "platform", "darwin")
    assert health.gaming() == ""


def test_gaming_spots_obs_and_can_be_turned_off(studio_home, monkeypatch):
    from studio import config, health
    monkeypatch.setattr(health.sys, "platform", "win32")
    monkeypatch.setattr(health, "_running_apps", lambda: {"explorer.exe", "obs64.exe"})
    monkeypatch.setattr(health, "_fullscreen_app", lambda: "")
    health._game_cache.clear()
    assert health.gaming() == "obs64 is open"
    health._game_cache.clear()
    monkeypatch.setattr(health, "_running_apps", lambda: {"explorer.exe"})
    monkeypatch.setattr(health, "_fullscreen_app", lambda: "Fortnite")
    assert health.gaming() == "Fortnite is running full screen"
    health._game_cache.clear()
    config.set_values(step_aside=False)
    assert health.gaming() == ""


def test_a_heavy_step_waits_for_the_game_then_goes_ahead(studio_home, monkeypatch):
    from studio import engines, health
    answers = ["Fortnite is running full screen", "Fortnite is running full screen", ""]
    monkeypatch.setattr(health, "GAME_CHECK", lambda: answers.pop(0) if answers else "")
    monkeypatch.setattr(engines.time, "sleep", lambda s: None)
    engines._wait_for_games("AI pictures")
    assert answers == []
    with engines.heavy("test"):                                          # nothing to wait for: straight in
        pass


# ---------- second list 5: the local brain drafts the visual plan ----------

LINES = ["A text from Voyager takes 22 hours?", "Voyager 1 is 24 billion kilometres away.", "Light covers that in 22 hours."]


def _scenes(n=3, value="24"):
    return {"subject": "Voyager 1", "look": "a dish probe", "story": "x",
            "scenes": [{"type": "number", "value": value, "unit": "billion km", "label": "distance",
                        "art": "a small probe far from a blue dot"} for _ in range(n)]}


def test_plan_checks_catch_a_weak_local_plan():
    from studio import video
    assert video.plan_ok(_scenes(), LINES) == (True, "")
    assert "2 scenes for 3 lines" in video.plan_ok(_scenes(2), LINES)[1]
    assert "never says" in video.plan_ok(_scenes(value="99"), LINES)[1]  # a number the narration doesn't say
    bad = _scenes()
    bad["scenes"][1]["art"] = ""
    assert "no picture idea" in video.plan_ok(bad, LINES)[1]
    assert video.plan_ok(None, LINES)[0] is False


def test_local_plan_is_off_until_switched_on(studio_home):
    from studio import config, video
    assert video.local_plan_on() is False
    config.set_values(local_plan=True)
    assert video.local_plan_on() is True


def _row():
    import json as _j
    return {"structure": _j.dumps({"lines": [{"text": t} for t in LINES]}), "hook": LINES[0]}


def test_plan_uses_the_local_draft_when_it_passes(studio_home, monkeypatch):
    from studio import claude, config, video
    config.set_values(local_plan=True)
    monkeypatch.setattr(video, "LOCAL_PLAN", lambda prompt: _scenes())
    monkeypatch.setattr(claude, "RUNNER", lambda *a: (_ for _ in ()).throw(AssertionError("Claude was asked")))
    out = video.plan(_row())
    assert len(out) == 3 and out[1]["type"] == "number"


def test_plan_asks_claude_when_the_local_draft_fails(studio_home, monkeypatch):
    from studio import claude, config, video
    config.set_values(local_plan=True)
    monkeypatch.setattr(video, "LOCAL_PLAN", lambda prompt: _scenes(2))
    asked = []
    monkeypatch.setattr(claude, "RUNNER", lambda prompt, timeout, web: asked.append(1) or json.dumps(_scenes()))
    video.plan(_row())
    assert asked == [1]
    with pytest.raises(RuntimeError, match="didn't pass"):
        video.plan(_row(), local=True)                                   # a sample never falls back to Claude


# ---------- game changer 2: ideas from what people type into YouTube search ----------

SUGGEST = {"how long would it take to": ["how long would it take to walk to the moon", "how long would it take to fly to mars",
                                         "how long would it take to read the bible"],
           "what if": ["what if minecraft was real", "what if i told you"]}


def test_real_searches_keep_answerable_questions(studio_home, monkeypatch):
    from studio import searches
    monkeypatch.setattr(searches, "GET", lambda q: SUGGEST.get(q, []))
    found = searches.for_pillar({"name": "Real Space Data", "description": "space"})
    assert found[:2] == ["how long would it take to walk to the moon", "how long would it take to fly to mars"]
    assert "what if minecraft was real" not in found                     # games, songs, films are skipped
    assert "walk to the moon" in searches.hint({"name": "Real Space Data", "description": ""})


def test_real_searches_are_cached_and_can_be_turned_off(studio_home, monkeypatch):
    from studio import config, searches
    n = []
    monkeypatch.setattr(searches, "GET", lambda q: n.append(q) or ["how far is the moon from earth"])
    searches.suggestions("how far")
    searches.suggestions("how far")
    assert n == ["how far"]
    config.set_values(yt_searches=False)
    assert searches.suggestions("new one") == [] and searches.hint({"name": "x"}) == ""


def test_real_search_parsing():
    from studio import searches, topics
    old = topics.API
    try:
        topics.API = lambda url: '["how far",["how far is the moon",["how far is mars", 0]]]'
        assert searches._fetch("how far") == ["how far is the moon", "how far is mars"]
    finally:
        topics.API = old


def test_free_ideas_start_from_a_real_search(free, monkeypatch):
    from studio import freeideas, searches, topics
    monkeypatch.setattr(searches, "GET", lambda q: ["how long does a signal from voyager take"] if q == "how many" else [])
    prompts = []

    def local(messages):
        prompts.append(messages[-1]["content"])
        return fake_local(messages)
    monkeypatch.setattr(freeideas, "LOCAL", local)
    ideas = freeideas.propose(topics.pillars()[0], 1)
    assert ideas[0]["kind"] == "question" and "how long does a signal from voyager take" in ideas[0]["why"]
    assert any("must answer this real YouTube search" in p for p in prompts)


def test_no_background_top_up_to_twelve_while_the_autopilot_is_stopped(free, monkeypatch):
    """Bug scan 2026-12-14: discovery kept spending Claude calls while the autopilot was halted."""
    from studio import autopilot, config, topics
    config.set_values(enabled=True)
    seen = []
    monkeypatch.setattr(topics, "discover", lambda **k: seen.append(k.get("free", False)) or {"added": [{"id": 1}]})
    monkeypatch.setattr(topics, "pool", lambda now=None: [{"id": i} for i in range(5)])
    autopilot.halt("the last 3 Shorts failed their checks")
    assert topics.maybe_discover() is None and seen == []                # 5 ideas are plenty for test Shorts
    monkeypatch.setattr(topics, "pool", lambda now=None: [{"id": 1}])
    topics.maybe_discover()
    assert seen == [True]                                                # nearly out: a few for tests
    autopilot.resume()
    monkeypatch.setattr(topics, "pool", lambda now=None: [{"id": i} for i in range(5)])
    from studio import db
    db.put("topics_last_discovery", 0)
    topics.maybe_discover()
    assert seen == [True, True]                                          # running line: tops up to 12 as before


def test_only_real_plan_limits_wait_an_hour():
    from studio import claude
    for err in ("You've hit your 5-hour limit · resets 10:40pm (America/Chicago)", "You've hit your weekly limit",
                "Claude AI usage limit reached|1765000000", "API Error: 529 Overloaded", "rate_limit_error"):
        assert claude._plan_busy(err), err
    for err in ("Failed to generate a response", "could not separate the lines", "Error: invalid accurate value"):
        assert not claude._plan_busy(err), err
