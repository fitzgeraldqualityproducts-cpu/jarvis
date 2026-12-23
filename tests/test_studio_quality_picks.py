"""Connor's quality picks 1-5 (2026-12-04): "can we draw it?", the RealVisXL picture model (off until a sample), the
broken-object check, the first-3-seconds test and the tighter voice."""
import json

import numpy as np

from test_studio_foundation import studio_home  # noqa: F401


def _png(path, shade):
    from PIL import Image
    Image.fromarray(np.full((896, 512, 3), shade, "uint8"), "RGB").save(path)
    return path


# ---------- 1. can we draw it? ----------

def test_hard_subjects_are_asked_for_as_a_distant_silhouette(studio_home):  # noqa: F811
    from studio import art, config
    assert art.hard_subject("a long needle-nosed white jet over the desert") == "jet"
    assert art.hard_subject("the full Moon over a calm sea") == "moon"           # round: drawn whole, never an egg
    assert art.hard_subject("a calm sea at dusk") == ""
    p = art.prompt({"art": "a white jet climbing"}, "Jets fly high")
    assert art.HARD_TAIL in p
    assert art.HARD_TAIL not in art.prompt({"art": "the Moon over the sea"}, "The Moon")
    assert art.ROUND_TAIL in art.prompt({"art": "the Moon over the sea"}, "The Moon")
    config.set_values(drawability=False)
    assert art.HARD_TAIL not in art.prompt({"art": "a white jet climbing"}, "Jets fly high")


def test_ideas_the_pictures_cant_draw_are_dropped(studio_home):  # noqa: F811
    from studio import config, topics
    c = {"_checked": [{"verdict": "reachable", "url": "https://a.gov/x"}, {"verdict": "reachable", "url": "https://b.edu/y"}]}
    r = {"relevance": 9, "copyright_risk": 0, "feasibility": 8, "originality": 8, "drawable": 2, "draw_subject": "jets"}
    _, f = topics.score_one(r, 9)
    assert any("can't show its main subject" in w and "jets" in w for w in topics.gate(c, r, 9, f))
    assert not any("main subject" in w for w in topics.gate(c, dict(r, drawable=7), 9, f))
    assert not any("main subject" in w for w in topics.gate(c, {k: v for k, v in r.items() if k != "drawable"}, 9, f))
    config.set_values(drawability=False)
    assert not any("main subject" in w for w in topics.gate(c, r, 9, f))


# ---------- 2. picture model ----------

def test_picture_model_stays_turbo_until_switched(studio_home):  # noqa: F811
    from studio import art, config
    assert art.model_name() == "turbo" and "SDXL-Turbo" in art.licence()
    job = art._job([{"prompt": "x"}])
    assert job["model"] == "turbo" and job["steps"] == 4
    k_turbo = art._key("x", 1)
    config.set_values(art_model="realvis")
    job = art._job([])
    assert job["model"] == "realvis" and job["steps"] == 5 and "RealVisXL" in art.licence()
    assert art._key("x", 1) != k_turbo                  # pictures from the two models never mix in the cache
    config.set_values(art_model="something-else")
    assert art.model_name() == "turbo"


# ---------- 3. broken objects ----------

def test_broken_compares_clean_and_deformed_only_for_hard_things(studio_home, monkeypatch):  # noqa: F811
    from studio import art
    seen = []

    def clip(images, texts):
        seen.append(list(texts))
        return [[0.20, 0.25] for _ in images]           # "deformed" wins by 0.05
    monkeypatch.setattr(art, "CLIP_SCORE", clip)
    got = art.broken(["a.png", "b.png"], ["jet", ""])
    assert got[0][0] is True and got[0][1] == 0.05 and got[1] == (False, 0.0)
    assert len(seen[0]) == 4 and "deformed" in seen[0][1] and "jet" in seen[0][0]
    assert art.broken(["a.png"], [""]) == [(False, 0.0)]


def test_a_broken_jet_is_retaken_and_a_broken_take_never_wins(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import art, engines
    made = []

    def runner(tool, worker, payload, timeout):
        for im in payload["images"]:
            made.append(im["seed"])
            _png(im["out"], 200)
        return {"ok": True}
    monkeypatch.setattr(engines, "RUNNER", runner)
    raws = {0: _png(tmp_path / "moon.png", 10), 1: _png(tmp_path / "jet.png", 10)}

    def clip(images, texts):
        out = []
        for p in map(str, images):
            if "deformed" in " ".join(texts):                       # the broken check
                row = [0.20, 0.26] if p.endswith("jet.png") else [0.25, 0.20]   # only the first jet is broken
                out.append(row * (len(texts) // 2))
            else:
                out.append([0.30] * len(texts))                     # every picture fits its line
        return out
    monkeypatch.setattr(art, "CLIP_SCORE", clip)
    scenes = [{"art": "the Moon"}, {"art": "a white jet climbing"}]
    got, rep = art.fit(5, scenes, ["The Moon", "Jets"], dict(raws))
    assert rep["broken"] == {2: 0.06}
    assert got[0] == raws[0] and "art_02_" in got[1].name and rep["retaken"] == [2]
    assert sorted(made) == [1501, 2501, 3501]                       # three takes for a broken scene, none for the Moon
    assert "still_broken" not in rep or rep["still_broken"] == []

    # every take broken too: the original stays (no blank), reported as still broken
    made.clear()
    monkeypatch.setattr(art, "CLIP_SCORE", lambda im, tx: [([0.2, 0.3] * (len(tx) // 2)) if "deformed" in " ".join(tx)
                                                           else [0.3] * len(tx) for _ in im])
    raws = {0: _png(tmp_path / "jet2.png", 10)}
    got, rep = art.fit(6, [{"art": "a jet"}], ["Jets"], dict(raws))
    assert got[0] == raws[0] and rep["still_broken"] == [1] and rep["retaken"] == []


# ---------- 4. first 3 seconds ----------

class FakeLocal:
    def __init__(self, guesses, matches):
        self.guesses, self.matches, self.calls = list(guesses), list(matches), []

    def ready(self, kind):
        return True, ""

    def chat_json(self, messages, **kw):
        self.calls.append(messages[-1]["content"])
        if "first 3 seconds" in messages[0]["content"]:
            return {"guess": self.guesses.pop(0), "question": "?"}
        return {"match": self.matches.pop(0)}


def _hooks():
    return ["Planes fly at 35,000 feet. Why?", "Why do jets cruise at 35,000 feet?", "Guess how high jets fly?"]


def test_a_confusing_opening_swaps_to_a_clearer_checked_hook(studio_home, monkeypatch):  # noqa: F811
    from studio import opening
    fake = FakeLocal(["weather", "why jets cruise so high"], [1, 5])
    monkeypatch.setattr(opening, "_local", lambda: fake)
    draft = {"hooks": _hooks()}
    rev = {"hook": _hooks()[0], "hook_index": 0, "hook_ratings": {1: {"curiosity": 8}, 2: {"curiosity": 7}}}
    new, rep = opening.check({"title": "Why jets cruise at 35,000 ft"}, draft, rev, lambda h: [],
                             lambda r: float(r.get("curiosity", 0)), lambda h: True)
    assert new == 1 and rep["swapped_to"] == _hooks()[1] and rep["match"] == 1
    assert "first 3 seconds" not in fake.calls[0] or "35,000" in fake.calls[0]
    assert "Why jets cruise" not in fake.calls[0]                  # the guess never sees the real topic


def test_a_clear_opening_stays_and_no_good_alternative_leaves_a_note(studio_home, monkeypatch):  # noqa: F811
    from studio import opening
    draft = {"hooks": _hooks()}
    rev = {"hook": _hooks()[0], "hook_index": 0, "hook_ratings": {1: {"curiosity": 8}, 2: {"curiosity": 3}}}
    args = ({"title": "Jets"}, draft, rev, lambda h: [], lambda r: float(r.get("curiosity", 0)), lambda h: True)
    monkeypatch.setattr(opening, "_local", lambda: FakeLocal(["jets"], [5]))
    new, rep = opening.check(*args)
    assert new is None and rep["match"] == 5 and "note" not in rep
    monkeypatch.setattr(opening, "_local", lambda: FakeLocal(["weather", "cooking"], [1, 2]))
    new, rep = opening.check(*args)
    assert new is None and rep["note"].startswith("editor: opening:") and len(rep["tried"]) == 1   # hook 3 rated too low
    monkeypatch.setattr(opening, "_local", lambda: None)
    assert opening.check(*args) == (None, None)


def test_the_opening_test_feeds_the_script_check(studio_home, monkeypatch):  # noqa: F811
    from studio import opening, script
    monkeypatch.setattr(opening, "check", lambda *a: (1, {"swapped_to": "B", "match": 1}))
    draft = {"hooks": ["A?", "B?"], "lines": [{"text": "A?"}, {"text": "Then this."}]}
    rev, checks = {"hook": "A?", "hook_index": 0, "hook_ratings": {}}, {}
    script._opening_test({"title": "t"}, draft, rev, checks)
    assert rev["hook"] == "B?" and rev["hook_index"] == 1 and checks["opening"]["swapped_to"] == "B"
    assert rev["body"].startswith("B?")
    monkeypatch.setattr(opening, "check", lambda *a: (None, {"match": 1, "note": "editor: opening: x"}))
    rev = {"hook": "A?", "hook_index": 0, "problems": []}
    script._opening_test({"title": "t"}, draft, rev, checks)
    assert rev["hook"] == "A?" and rev["problems"] == ["editor: opening: x"]


# ---------- 5. tighter voice ----------

def test_tighter_voice_is_off_until_switched_on(studio_home):  # noqa: F811
    from studio import config, narration
    assert narration.tighten() == (0.45, 1.0)
    config.set_values(voice_tighten=True)
    assert narration.tighten() == (narration.TIGHT_PAUSE, narration.TIGHT_TEMPO)
    config.set_values(voice_tempo=1.5)
    assert narration.tighten()[1] == 1.15


def test_shorter_pauses_make_a_shorter_track():
    from studio import narration
    rate = 48000
    tone = (0.3 * np.sin(np.linspace(0, 2000, rate // 2))).astype(np.float32)
    gap = np.zeros(int(rate * 0.6), np.float32)
    x = np.concatenate([tone, gap, tone, gap, tone])
    loose = narration.tidy(x, rate, max_pause=0.45)
    tight = narration.tidy(x, rate, max_pause=narration.TIGHT_PAUSE)
    assert len(loose) - len(tight) > rate * 0.25


def test_the_tempo_reaches_ffmpeg(monkeypatch):
    from clipper import media
    from studio import narration
    got = []
    monkeypatch.setattr(media, "run", lambda args: got.append(args))
    narration._loudnorm("a.wav", "b.wav", 1.08)
    narration._loudnorm("a.wav", "b.wav")
    assert got[0][got[0].index("-af") + 1].startswith("atempo=1.080,loudnorm")
    assert got[1][got[1].index("-af") + 1].startswith("loudnorm")


# ---------- 9. Connor's thumbs ----------

def _short(n, pillar, hook, cta_line, seconds):
    from studio import db
    t = db.insert("INSERT INTO topics(title, fingerprint, status, discovered, pillar, kind) VALUES(?,?,?,?,?,?)",
                  f"idea {n}", f"fp{n}", "used", 1, pillar, "evergreen")
    v = db.insert("INSERT INTO videos(idem_key, topic_id, state, title, duration, created, updated) "
                  "VALUES(?,?,?,?,?,?,?)", f"k{n}", t, "ready", f"Short {n}", seconds, 1, 1)
    db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
              "VALUES(?,?,?,?,?,?,?,?,?)", v, 1, "[]", hook, hook,
              json.dumps({"lines": [{"text": hook}, {"text": cta_line}]}), "{}", "passed", 1)
    return v


def test_thumbs_are_kept_toggled_and_turned_into_advice(studio_home):  # noqa: F811
    from studio import taste
    space = [_short(i, "Space", "Why is the Moon drifting away?", "Comment 4 if this surprised you.", 24)
             for i in range(3)]
    body = [_short(10 + i, "Body", "Your heart beats 100,000 times a day.", "Over or under 3 billion?", 31)
            for i in range(3)]
    for v in space:
        assert taste.vote(v, "up") == 1
    for v in body:
        taste.vote(v, "down")
    assert taste.of(space[0]) == 1 and taste.vote(space[0], "up") == 0 and taste.of(space[0]) == 0  # same thumb clears
    taste.vote(space[0], "up")
    s = taste.summary()
    assert s["up"] == 3 and s["down"] == 3 and s["groups"]["pillar"] == {"Space": [3, 0], "Body": [0, 3]}
    ideas, script = taste.advice("ideas"), taste.advice("script")
    assert "liked 3 of 3 Shorts on the theme \"Space\"" in ideas and "disliked 3 of 3" in ideas
    assert "a challenge question" in script and "an over-or-under question" in script and "over 28 s" in script
    assert "pillar" not in script and "Space" not in script


def test_one_or_two_votes_say_nothing(studio_home):  # noqa: F811
    from studio import taste
    v = _short(1, "Space", "Why?", "Comment 1.", 20)
    taste.vote(v, "down")
    assert taste.advice("ideas") == "" and taste.advice("script") == ""


def test_the_dashboard_shows_and_takes_thumbs(studio_home):  # noqa: F811
    from studio import dashboard, taste
    v = _short(1, "Space", "Why?", "Comment 1.", 20)
    assert dashboard.act(json.dumps({"action": "vote", "id": v, "vote": "down"}))["ok"]
    assert taste.of(v) == -1
    st = dashboard.state()
    assert st["votes"] == {"up": 0, "down": 1}
    assert [c["vote"] for c in st["cards"] if c["id"] == v] in ([-1], [])
    assert not dashboard.act('{"action": "vote", "id": 999, "vote": "up"}')["ok"]
    assert dashboard.handle(f"/studio/vote/{v}/up")[0] == 404          # opening a link never changes anything
