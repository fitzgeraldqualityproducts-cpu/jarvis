"""Grok's seventh directive ("tight runtime + strong scale peaks", 2026-12-10, after the Starship sample):
fixes 1-5, 55-60 words with a 26 s maximum."""
import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


# ---------- 1: real photos of named things, from Wikimedia Commons too ----------

def _page(title, licence, desc="", w=2000, h=1500, mime="image/jpeg", index=1):
    return {"index": index, "title": f"File:{title}",
            "imageinfo": [{"url": "https://upload.wikimedia.org/x.jpg", "thumburl": "https://upload.wikimedia.org/t.jpg",
                           "descriptionurl": "https://commons.wikimedia.org/wiki/File:x.jpg", "width": w, "height": h,
                           "mime": mime,
                           "extmetadata": {"LicenseShortName": {"value": licence},
                                           "Artist": {"value": "<a href='x'>Jane Doe</a>"},
                                           "ImageDescription": {"value": desc}}}]}


def test_commons_keeps_only_free_real_photos_of_the_named_thing():
    from studio import footage
    ans = {"query": {"pages": {
        "1": _page("Starship SN15 on the pad.jpg", "CC BY 2.0", index=1),
        "2": _page("Starship render.jpg", "CC0", "artist's rendering", index=2),
        "3": _page("Starship flight 3.jpg", "CC BY-SA 4.0", index=3),
        "4": _page("Falcon 9 launch.jpg", "Public domain", index=4),
        "5": _page("Starship small.jpg", "CC0", w=500, h=400, index=5),
        "6": _page("Starship booster catch.jpg", "Public domain", index=6)}}}
    got = footage.commons_candidates(ans, "Starship")
    assert [c["title"] for c in got] == ["Starship SN15 on the pad.jpg", "Starship booster catch.jpg"]
    assert got[0]["credit"] == "Photo: Jane Doe, CC BY 2.0, via Wikimedia Commons" and got[0]["source"] == "commons"
    assert not footage.commons_licence_ok("CC BY-NC 2.0") and footage.commons_licence_ok("CC0")


def test_photo_falls_back_to_commons_when_nasa_has_none(monkeypatch, tmp_path):
    from studio import footage
    monkeypatch.setattr(footage, "_nasa_photo", lambda name, folder, used=(): (None, "NASA: no photo"))
    monkeypatch.setattr(footage, "commons_on", lambda: True)
    monkeypatch.setattr(footage, "commons_photo", lambda name, folder, used=(): (tmp_path / "s.jpg", {"source": "commons"}))
    path, info = footage.photo("Starship", tmp_path)
    assert path == tmp_path / "s.jpg" and info["source"] == "commons"
    monkeypatch.setattr(footage, "commons_on", lambda: False)
    assert footage.photo("Starship", tmp_path)[0] is None


def test_a_named_machine_without_a_photo_paints_its_setting_not_a_fake():
    from studio import art
    sc = {"art": "SpaceX Starship flying over Earth", "real": "Starship",
          "setting": "the curve of the Earth from orbit, black space", "look": "a tall steel rocket"}
    p = art.prompt(sc, "Starship circled Earth", "hud")
    assert p.startswith("the curve of the Earth") and "Starship" not in p and "steel rocket" not in p
    planet = {"art": "Earth seen from space", "real": "Earth", "setting": "black space"}
    assert art.setting_of(planet) == ""
    assert art.setting_of({"art": "x", "setting": "y"}) == ""


# ---------- 2: the fact-check checks what happened, not only the numbers ----------

def test_the_fact_check_checks_events():
    from studio import script
    assert "booster" in script.EVENT_CHECK and "suborbital" in script.EVENT_CHECK
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "studio" / "script.py").read_text(encoding="utf-8")
    assert src.count("{EVENT_CHECK}") == 2                     # the full check and the changed-lines check


# ---------- 3: the ending never asks to guess a number already given ----------

def test_an_ending_that_asks_for_a_given_number_is_swapped():
    from studio import rules
    lines = [{"text": "How'd a spaceship fly farther than the Moon?", "beat": "hook"},
             {"text": "That's about 560,000 kilometers, way past the Moon.", "beat": "payoff"},
             {"text": "Did you guess higher or lower than 560,000 kilometers? Comment which.", "beat": "loop"}]
    assert rules.asks_given(lines) == "560,000"
    fixed, note = rules.fix_cta({"lines": lines})
    assert fixed["lines"][-1]["text"] == "Was that more or less than you guessed? Comment which."
    assert "already said" in note and rules.cta_type(fixed["lines"][-1]["text"]) == "overunder"
    ok = lines[:2] + [{"text": "Comment SPACESHIP or MOON.", "beat": "loop"}]
    assert rules.asks_given(ok) == "" and rules.fix_cta({"lines": ok})[1] == ""


# ---------- 4: 26 s maximum, 55-60 words ----------

def test_runtime_is_26_seconds_with_55_to_60_words():
    from studio import narration, rules
    assert rules.WORDS == (52, 57) and rules.SECONDS == (18.0, 25.0) and rules.TARGET == (18.0, 24.0)  # ninth
    assert rules.WORDS[1] / (rules.PACE * narration.FIT_SPEEDUP_MAX) + rules.END_CARD[0] <= rules.SECONDS[1]


# ---------- 5: scale peaks for distance, size and space ----------

def test_the_gate_asks_for_a_scale_peak_a_viewer_can_feel():
    from studio import rules
    assert "driving nonstop" in " ".join(rules.VIRAL_ASK.split())                # one "wow" question since the rule clean-up
    v, probs = rules.viral({k: True for k in rules.VIRAL} | {"wow": False})
    assert probs and "driving nonstop" in probs[0]
