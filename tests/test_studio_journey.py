"""The moving distance diagram (Connor's pick 2026-12-22; off until a held test is OK'd)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from studio import journey, rules, video
from test_studio_foundation import studio_home  # noqa: F401
from test_studio_script import BODY, fakes  # noqa: F401
from test_studio_better_shorts import _upgraded_runner
from test_studio_toolchain import fake_voice  # noqa: F401

SC = {"type": "journey", "art": "Neptune", "items": [{"label": "Voyager 1", "value": "a whole day"}, {"label": "Neptune", "value": "4 hours"}]}


def _words(text, s=0.0, step=.35):
    return [{"w": w, "s": s + i * step, "e": s + i * step + .3} for i, w in enumerate(text.split())]


def test_places_are_known_by_name_and_drawn_nearest_first():
    for label, name in (("the Moon", "Moon"), ("Earth to Neptune", "Neptune"), ("planet Mars", "Mars"), ("Voyager", "Voyager 1"),
                        ("Voyager 2", "Voyager 2"), ("the nearest star", "Nearest star"), ("Proxima Centauri", "Nearest star")):
        assert journey.place(label)[1] == name, label
    assert not journey.place("Paris") and not journey.place("moon base") and not journey.place(None)
    assert [p[1] for p, _ in journey.items(SC)] == ["Neptune", "Voyager 1"] and video._valid(SC)
    for bad in ([], [{"label": "Paris", "value": "4 hours"}], [{"label": "Moon", "value": ""}], ["Moon"]):
        assert not video._valid({"type": "journey", "items": bad})
    dist = [p[3] for p in journey.PLACES]
    assert dist == sorted(dist)
    for p in journey.PLACES:
        assert p[4] in ("sun", "star") or (journey.PAGE / f"{p[4]}.png").exists()


def test_only_what_the_voice_says_is_on_it():
    line = "Neptune takes 4 hours, and Voyager 1 takes a whole day."
    sc, notes = rules.heard_only(line, SC)
    assert len(sc["items"]) == 2 and not notes
    sc, notes = rules.heard_only("Neptune takes four hours to reach.", SC)
    assert [i["label"] for i in sc["items"]] == ["Neptune"] and "a whole day" in notes[0]
    sc, _ = rules.heard_only("It is very far away.", SC)
    assert sc["type"] == "headline" and "items" not in sc


def test_a_place_is_reached_when_the_voice_says_its_number():
    text = "Neptune takes 4 hours, and Voyager 1 takes a whole day by radio."
    got, words = journey.items(SC), _words(text, 10.0)
    at = journey.times(got, words, 10.0, 15.0)
    assert at[0] == pytest.approx(.9) and at[1] - at[0] >= journey.GAP and at[1] <= 5 - journey.SETTLE
    assert journey.times(got, [], 0, 1.5) is None                                # no time to show two
    assert 0 < journey.times(got[:1], [], 0, 1.5)[0] < 1
    late = journey.times(got[:1], _words("a b c d e f g h i 4 hours"), 0, 4.2)
    assert late == [pytest.approx(3.15)]                                          # with "4"


def test_it_goes_on_from_the_last_one_and_falls_back_to_the_number(monkeypatch, tmp_path):
    from studio import engines
    pages = []

    def run(tool, worker, payload, timeout):
        f = Path(payload["folder"])
        pages.append(json.loads((f / "journey.js").read_text()[len("window.JOURNEY="):-1]))
        assert (f / "fig.woff2").exists() and (f / "earth.png").exists() and "__SECONDS__" not in (f / "index.html").read_text()
        if len(pages) == 3:
            raise engines.EngineError("it broke")
    monkeypatch.setattr(engines, "RUNNER", run)
    moon = {"type": "journey", "items": [{"label": "Moon", "value": "1 second"}], "footage": "moon"}
    scenes = [dict(moon), dict(moon), dict(SC), dict(moon), dict(moon)]
    starts, words, used = [0, 2, 5, 9, 12], _words("x"), {}
    assert journey.on() is False
    off = [dict(s) for s in scenes]
    assert journey.film(off, words, starts, tmp_path, {}) == {} and {s["type"] for s in off} == {"number"} and not pages
    monkeypatch.setattr(journey, "FORCE", True)
    out = journey.film(scenes, words, starts, tmp_path, used, .35)
    assert set(out) == {1, 2} and "footage" not in scenes[1]
    assert pages[0]["from"] == 0 and pages[1]["from"] == 1.28 and [i["name"] for i in pages[1]["items"]] == ["Moon", "Sun", "Neptune", "Voyager 1"]
    assert pages[1]["seconds"] == 4.35 and scenes[3] == {"type": "number", "value": "1 second", "unit": "", "label": "to the Moon", "footage": "moon"}
    assert [s["type"] for s in scenes] == ["number", "journey", "journey", "number", "number"] and "it broke" in used["journey"]
    assert video._valid(scenes[3]) and video.huds([scenes[3]])[0]["value"].startswith("1")


def test_the_planner_hears_of_it_only_when_it_is_on(monkeypatch):
    assert "planet or probe" not in video.drawable_list()
    monkeypatch.setattr(journey, "FORCE", True)
    assert "planet or probe" in video.drawable_list()
    from studio import director
    assert "journey" in director.DIAGRAMS and "journey" in video.DEMO_TYPES and "journey" in rules.DIAGRAMS


def test_the_number_in_a_probes_name_is_not_a_number_on_screen():
    from studio import qa
    assert [v for _, _, v in qa.screen_numbers([SC])] == [4.0]


def test_a_whole_short_with_a_filmed_spacecraft_and_a_distance_diagram(fakes, fake_voice, monkeypatch, tmp_path):  # noqa: F811
    """The real render, with only the outside tools swapped: which clip plays in which scene, counters, end and credits."""
    from clipper import media
    from studio import art, config, craft3d, db, engines, footage
    from builder import blender
    from PIL import Image
    from test_studio_video import SCENES, _make
    seen, got = [], {}
    base = _upgraded_runner(seen, got)

    def runner(tool, worker, payload, timeout):
        if tool == "hyperframes":
            media.run(["-y", "-f", "lavfi", "-i", "color=c=0x101840:s=1080x1920:r=30:d=6", "-pix_fmt", "yuv420p", payload["out"]])
            return payload
        return base(tool, worker, payload, timeout)

    still = tmp_path / "machine.jpg"
    Image.effect_noise((108, 192), 60).convert("RGB").resize((1080, 1920)).save(still, quality=60)

    def draw(job):
        for s in job["shots"]:
            Path(s["folder"]).mkdir(parents=True, exist_ok=True)
            for i in range(1 if "only" in s else s["n"]):
                shutil.copy(still, Path(s["folder"]) / f"{i + 1:05d}.jpg")
        return {"clips": [{"out": s["folder"], "ok": True} for s in job["shots"]]}
    monkeypatch.setattr(engines, "RUNNER", runner)
    monkeypatch.setattr(blender, "RUNNER", draw)
    monkeypatch.setattr(blender, "installed", lambda: True)
    monkeypatch.setattr(craft3d, "GET", lambda url: b"0" * craft3d.MODELS[0][2])
    monkeypatch.setattr(craft3d, "FORCE", True)
    monkeypatch.setattr(journey, "FORCE", True)
    monkeypatch.setattr(footage, "photos_on", lambda: True)
    monkeypatch.setattr(art, "fit_on", lambda: False)
    config.set_values(outputs_dir=str(tmp_path / "big"))
    engines.use(True, ["images", "look", "compose", "sharpen", "motion", "edit"])
    said = next(k for k, t in enumerate(BODY) if k and "2,970" in t)
    scenes = [dict(s, art="a launch pad at dawn") for s in SCENES]
    scenes[said] = {"type": "journey", "art": "the Moon", "items": [{"label": "Moon", "value": "2,970"}]}
    probe = next(k for k in range(1, 6) if k != said)
    scenes[probe] = {"type": "headline", "text": "x", "art": "Voyager 1 in black space", "real": "Voyager 1"}
    vid, states = _make(fakes, fake_voice, monkeypatch, scenes=scenes)
    v = db.video(vid)
    assert "render" in json.loads(v["meta"]), v["error"]
    used, sc = json.loads(v["meta"])["render"]["engines"], got["scenes"]
    assert sc[said]["motion"] == f"journey_{said + 1:02d}.mp4" and not sc[said].get("hud") and not sc[said].get("overlay"), used
    assert sc[probe]["motion"] == f"model3d_{probe + 1:02d}.mp4", used
    assert used["models3d"].startswith("NASA 3D models filmed") and used["journey"].startswith("distance diagram filmed: 1")
    d = video.metadata(vid)["description"]
    assert "NASA's own 3D model (3D model: NASA (Voyager" in d and d.count("does not endorse") == 1 and "Real photos" not in d


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node")
def test_the_page_is_valid_javascript(tmp_path):
    html = (journey.PAGE / "index.html").read_text(encoding="utf-8")
    (tmp_path / "a.js").write_text(html[html.rindex("<script>") + 8:html.rindex("</script>")], encoding="utf-8")
    assert subprocess.run(["node", "--check", str(tmp_path / "a.js")], capture_output=True).returncode == 0
    lock = json.loads((journey.PAGE / "package-lock.json").read_text(encoding="utf-8"))
    want = json.loads((journey.PAGE / "package.json").read_text(encoding="utf-8"))["dependencies"]
    assert want == lock["packages"][""]["dependencies"]


def test_short_136_the_words_of_a_day_and_the_places_on_the_way(monkeypatch, tmp_path):
    """2026-12-23, the first held test: the diagram arrived seconds early (then stood still), showed only Earth and
    Voyager, and its "to Voyager 1" was read back as the script's words in the wrong order."""
    from studio import screentext
    line = "Texts travel by radio at light speed, but that spacecraft's a day away."
    sc = {"type": "journey", "items": [{"label": "Voyager 1", "value": "a day"}]}
    assert journey.times(journey.items(sc), _words(line, 2.0), 2.0, 7.5) == [pytest.approx(10 * .35)]
    data = json.loads((journey.page(journey.items(sc), [3.5], 5, tmp_path / "p") / "journey.js").read_text()[15:-1])
    assert [i["name"] for i in data["items"]] == ["Moon", "Neptune", "Voyager 1"] and 0 < data["from"] < 1.28
    assert [i.get("seen", False) for i in data["items"]] == [True] * 2 + [False] and (tmp_path / "p" / "moon.png").exists()
    near = {"type": "journey", "items": [{"label": "Moon", "value": "1 second"}]}
    data = json.loads((journey.page(journey.items(near), [1], 3, tmp_path / "p") / "journey.js").read_text()[15:-1])
    assert [i["name"] for i in data["items"]] == ["Moon"] and data["from"] == 0
    rows = {4.0: [{"text": "to Voyager 1", "box": (380, 370, 700, 430)}]}
    said = ["How long would Voyager 1 take to text you back?"]
    assert screentext.blocks_problems(rows, said) and not screentext.blocks_problems(rows, said + journey.texts([sc]))
    assert "Neptune" in screentext.expected_texts({"scenes": [sc]}) and journey.texts([{"type": "number"}]) == []


def test_it_stops_only_where_there_is_time_to_look(tmp_path):
    """The second make of Short 136: the Moon and the Sun were each on screen for half a second."""
    got = journey.items({"type": "journey", "items": [{"label": "Voyager 1", "value": "a day"}]})

    def passed(at):
        data = json.loads((journey.page(got, [at], at + 1.5, tmp_path / "p") / "journey.js").read_text()[15:-1])
        return [i["name"] for i in data["items"] if i.get("seen")]
    assert passed(1.2) == [] and passed(2.0) == ["Neptune"] and passed(3.0) == ["Moon", "Neptune"]
    assert passed(4.2) == ["Moon", "Sun", "Neptune"]


def test_times_as_far_as_the_sun_is_a_distance_not_two_bars(monkeypatch, tmp_path):
    """Short 133 (2026-12-23) showed "173 times as far as the Sun" as two bars."""
    from studio import rules
    line = "Voyager 1 is now 173 times as far away as the Sun."
    bars = {"type": "compare", "unit": "times", "art": "x", "items": [{"label": "Sun", "value": "1"}, {"label": "Voyager 1", "value": "173"}]}
    monkeypatch.setattr(journey, "FORCE", False)
    assert journey.from_bars(bars, line) is bars or journey.on()
    monkeypatch.setattr(journey, "FORCE", True)
    sc = journey.from_bars(bars, line)
    assert sc == {"type": "journey", "art": "x", "than": "Sun", "items": [{"label": "Voyager 1", "value": "173 times"}]}
    for other in (line.replace("173", "50"), "Voyager 1 is 173 times as heavy as the Sun.", "It is far away."):
        assert journey.from_bars(bars, other) is bars               # wrong for the real distances, or no distance at all
    kept, _ = rules.heard_only(line, {k: v for k, v in sc.items() if k != "than"})
    assert kept["than"] == "Sun" and "as far as the Sun" in journey.texts([kept])
    assert journey.as_number(kept)["label"] == "as far as the Sun"
    page = journey.page(journey.items(kept), [2.0], 4, tmp_path / "p", None, kept)
    data = json.loads((page / "journey.js").read_text()[15:-1])
    rows = data["items"]
    assert rows[0]["base"] and "base" not in rows[1]                         # stays in view, beside Earth, to compare with
    assert data["from"] == 499 and data["hold"] == journey.BASE_HOLD         # out at the Sun first, then on to Voyager
    assert [(r["name"], r.get("sub")) for r in rows] == [("Sun", None), ("Voyager 1", "as far as the Sun")]
    assert journey.compared("three times farther than Neptune")[1] == "Neptune" and journey.compared("five times a day") is None
