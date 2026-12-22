"""The visual director (Connor, 2026-12-22): a short planner and picture check on Opus 5.6, off until a held test is OK."""
import json

import pytest

from studio import art, claude, config, director, finalreview, video

LINES = [("How far away is Voyager 1?", "hook"), ("It left Earth in 1977.", "setup"),
         ("It's 173 times farther than the Sun!", "payoff"), ("Hello takes a whole day to arrive.", "loop")]


def _row():
    return {"hook": LINES[0][0], "video_id": 1, "structure": json.dumps(
        {"lines": [{"text": t, "beat": b, "visual": f"note {i}"} for i, (t, b) in enumerate(LINES)],
         "calcs": [{"expr": "1440/8.3", "result": 173, "unit": "times", "says": "far"}]})}


def _answer():
    return {"subject": "Voyager 1", "look": "a white dish", "opening": "Voyager 1 gliding past", "scenes": [
        {"type": "headline", "text": "How far?", "art": "Voyager 1 gliding", "real": "Voyager 1"},
        {"type": "headline", "text": "1977", "art": "a rocket climbing over a beach"},
        {"type": "number", "value": "173", "unit": "times", "label": "farther", "art": "a person on a beach under the Sun",
         "picture": {"thing": "blazing Sun over the sea", "doing": "", "where": "above a beach", "framing": "wide",
                     "light": "golden light", "scale": "a person"}},
        {"type": "headline", "text": "One day", "art": "a coffee mug on a breakfast table"}]}


def _plan(monkeypatch):
    got = []

    def ask_json(prompt, **k):
        got.append(dict(k, prompt=prompt))
        return _answer()
    monkeypatch.setattr(claude, "ask_json", ask_json)
    monkeypatch.setattr(video, "storyboard_on", lambda: True)
    return got, video.plan(_row())


def test_off_by_default(monkeypatch):
    got, _ = _plan(monkeypatch)
    assert "THE LINE COMES FIRST" in got[0]["prompt"] and "visual director" not in got[0]["prompt"]
    assert "model" not in got[0] and director.model() is None and director.using() == {}


def test_on_it_plans_with_the_short_rulebook_and_its_own_model(monkeypatch):
    long = _plan(monkeypatch)[0][0]["prompt"]
    monkeypatch.setattr(director, "FORCE", True)
    got, scenes = _plan(monkeypatch)
    p = got[0]["prompt"]
    assert got[0]["model"] == "claude-opus-5-6" and len(p) < len(long) / 1.5
    assert "visual director" in p and "THE LINE COMES FIRST" not in p
    assert "1. How far away is Voyager 1?  (note: note 0)" in p and "1440/8.3 = 173" in p
    assert [x for x in p.splitlines() if x.endswith("<- THE PAYOFF")] == ["3. It's 173 times farther than the Sun!  (note: note 2)  <- THE PAYOFF"]
    assert '"teaches"' in p and '"picture"' in p and "{templates}" not in p and "{lines}" not in p
    assert len(scenes) == 4 and art.rich_on()


def test_only_the_diagrams_switched_on_are_offered(monkeypatch):
    monkeypatch.setattr(director, "FORCE", True)
    monkeypatch.setattr(video, "forces_on", lambda: False)
    monkeypatch.setattr(video, "count_on", lambda: True)
    p = _plan(monkeypatch)[0][0]["prompt"]
    assert "\n- count {" in p and "\n- forces {" not in p
    assert set(director.DIAGRAMS) == set(video.TEMPLATES)


def test_a_planned_comparison_on_the_payoff_is_kept(monkeypatch):
    """The stand-in limit swapped the seesaw that weighed a room's air for "the air in an empty bedroom, wide shot"."""
    monkeypatch.setattr(director, "FORCE", True)
    _, scenes = _plan(monkeypatch)
    assert scenes[2]["art"] == "a person on a beach under the Sun"


def test_config_switches(monkeypatch):
    monkeypatch.setattr(config, "general", lambda: {"new_planner": True, "picture_model": ""})
    assert director.on() and director.model() is None


@pytest.mark.parametrize("want,out", [
    ({"paint": " an old dog. "}, {"paint": "an old dog"}), ({"real": "Voyager 1", "paint": "x"}, {"real": "Voyager 1"}),
    ({"diagram": "a cube"}, None), ({"paint": ""}, None), ("a dog", None), (None, None), ({"real": 3}, None)])
def test_instead_reads_only_what_can_be_followed(want, out):
    assert director.instead({"instead": want}) == out


def _check(monkeypatch, tmp_path):
    from PIL import Image
    pics = {}
    for k in (0, 2):
        pics[k] = tmp_path / f"{k}.png"
        Image.new("RGB", (90, 160), (k * 50, 90, 90)).save(pics[k])
    got = {}

    def ask_json(prompt, **k):
        got.update(k, prompt=prompt)
        return {"problems": [{"scene": 2, "issue": "a blue Sun", "severity": "major", "instead": {"paint": "a golden Sun"}},
                             {"scene": 1, "issue": "soft", "severity": "minor", "instead": {"paint": "no"}}]}
    monkeypatch.setattr(claude, "ask_json", ask_json)
    monkeypatch.setattr(finalreview, "stills_on", lambda: True)
    return got, finalreview.stills_check(1, pics, [t for t, _ in LINES], photos={2: {}}, peak=2)


def test_the_check_asks_for_a_replacement(monkeypatch, tmp_path):
    got, res = _check(monkeypatch, tmp_path)
    assert "model" not in got and res["instead"] == {} and res["bad"] == {2: "a blue Sun"}
    monkeypatch.setattr(director, "FORCE", True)
    got, res = _check(monkeypatch, tmp_path)
    assert got["model"] == "claude-opus-5-6" and "sheet of 2 background pictures" in got["prompt"]
    assert "Scene 2 (a real photo, THE PAYOFF: the big reveal): the narrator says \"It's 173" in got["prompt"]
    assert res["bad"] == {2: "a blue Sun"} and res["instead"] == {2: {"paint": "a golden Sun"}}


def _swap(monkeypatch, tmp_path, want):
    monkeypatch.setattr(finalreview, "stills_check", lambda *a, **k: {"bad": {1: "warped"}, "problems": [], "instead": want}
                        if k.get("name") != "stills_recheck" else {"bad": {}, "problems": [], "instead": {}})
    monkeypatch.setattr(video, "NO_CLAUDE", False)
    seen = {}

    def repaint(vid, scenes, lines, which, look="", **k):
        seen.update(k, which=list(which), art=scenes[1]["art"])
        return {i: tmp_path / "new.png" for i in which}, ""
    monkeypatch.setattr(art, "repaint", repaint)
    scenes = [{"art": "a"}, {"art": "old", "picture": {"thing": "old"}, "real": "Sun", "footage": "sun",
                             "shots": [{"art": "old"}, {"art": "old 2"}]}]
    raws, photos, used, meta = {0: tmp_path / "0.png", 1: tmp_path / "1.png"}, {1: {"id": "x"}}, {}, {}
    video._stills_check(1, scenes, ["one", "two"], raws, photos, tmp_path, used, meta)
    return seen, scenes, raws, photos, meta


def test_a_rejected_picture_is_painted_as_the_check_describes(monkeypatch, tmp_path):
    seen, scenes, raws, photos, meta = _swap(monkeypatch, tmp_path, {1: {"paint": "an old dog on a porch"}})
    assert seen["which"] == [1] and set(seen["as_is"]) == {1} and seen["art"] == "an old dog on a porch"
    assert "picture" not in scenes[1] and "real" not in scenes[1] and "footage" not in scenes[1]
    assert scenes[1]["shots"] == [{"art": "an old dog on a porch"}] and raws[1].name == "new.png" and 1 not in photos
    assert meta["stills_check"]["with"] == {"2": "repainted"}


def test_a_real_photo_it_asks_for_goes_in_or_the_usual_swaps_happen(monkeypatch, tmp_path):
    from studio import footage
    monkeypatch.setattr(footage, "photos_on", lambda: True)
    monkeypatch.setattr(footage, "photo", lambda name, folder, **k: (tmp_path / "v.jpg", {"id": "nasa_1", "others": [1]}))
    monkeypatch.setattr(art, "framed_photo", lambda *a, **k: None)
    seen, scenes, raws, photos, meta = _swap(monkeypatch, tmp_path, {1: {"real": "Voyager 1"}})
    assert not seen and scenes[1]["real"] == "Voyager 1" and photos[1]["id"] == "nasa_1" and "others" not in photos[1]
    assert meta["stills_check"]["with"] == {"2": video.ASKED_PHOTO}
    monkeypatch.setattr(footage, "photo", lambda *a, **k: (None, "none found"))
    seen, scenes, *_ = _swap(monkeypatch, tmp_path, {1: {"real": "Voyager 1"}})
    assert seen["which"] == [1] and "as_is" not in seen and scenes[1]["art"] == "old"


def test_repaint_uses_the_description_word_for_word(monkeypatch, tmp_path):
    from studio import engines
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: tmp_path)
    monkeypatch.setattr(art, "object_refs", lambda *a, **k: {})
    jobs = []
    monkeypatch.setattr(engines, "run", lambda *a, **k: jobs.append(a[2]))
    art.repaint(1, [{"art": "an old dog on a porch"}], ["x"], [0])
    art.repaint(1, [{"art": "an old dog on a porch"}], ["x"], [0], as_is={0})
    first, second = (json.dumps(j) for j in jobs)
    assert "vast empty background" in first and "vast empty background" not in second and "an old dog on a porch" in second


def test_the_flag_is_for_one_run():
    from studio import __main__ as m
    assert m._new_planner(["test"]) is False and not director.on()
    assert m._new_planner(["test", "--new-planner"]) is True and director.on()
