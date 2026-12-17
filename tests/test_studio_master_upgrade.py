"""ChatGPT master upgrade (Connor, 2026-12-17: "do all 6"). Condition: nothing may undo the day's source and checker
rules (PRs 213-217, strictness "loose"). Fix 6 is the lock: the real scripts of Shorts 95-101, read from the PC's
studio database, are replayed through the code's half of the fact-check on every update."""
import copy
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from test_studio_foundation import studio_home  # noqa: F401

from studio import certainty, config, rules, script, strictness

SHORTS = json.loads((Path(__file__).parent / "fixtures" / "shorts_95_101.json").read_text())


@pytest.fixture
def loose(monkeypatch):
    config.set_values(strictness="loose")
    monkeypatch.setattr(rules, "mode", lambda: "block")      # conftest switches the core rules off
    monkeypatch.setattr(script, "_wr", lambda: (30, 70))     # word counts are the length rule's business, not these


def _replay(vid, draft=None, ans=None):
    s = SHORTS[str(vid)]
    return script._judged(copy.deepcopy(draft or s["draft"]), copy.deepcopy(ans or s["ans"]), None)


FACT_OR_MATHS = ("is wrong", "is unsupported", "narrative:", "comparison check")


def _fact_stops(r):
    return [p for p in r["hard_problems"] if any(w in p for w in FACT_OR_MATHS)]


# ---------- 6: today's rules, locked ----------

def test_loose_rules_are_what_connor_chose_today():
    import importlib
    s = importlib.reload(strictness)
    assert s.DEFAULT == "loose"
    assert (s.LOOSE_CRITIC_MIN, s.LOOSE_ORIGINAL_MIN, s.LOOSE_REVIEW_MIN, s.NUMBER_TOLERANCE) == (6, 4, 5, 0.10)
    assert s.STORY_KINDS_STRICT == ("model_result", "units", "model")


@pytest.mark.parametrize("vid", [97, 99, 101])
def test_shorts_that_pass_today_still_pass(loose, vid):
    r = _replay(vid)
    assert r["ok"], r["hard_problems"]


@pytest.mark.parametrize("vid", [95, 96, 98, 100])
def test_no_fact_or_maths_stop_on_shorts_95_to_100(loose, vid):
    # 98 (doubling text) and 100 (popcorn) failed on false alarms; any stop left is a taste score (95, 100: the
    # critic's CTA score under 6, the loose bar)
    assert _fact_stops(_replay(vid)) == []


def test_98_answer_found_by_search_is_not_a_maths_error():
    from studio import narrative
    m = SHORTS["98"]["draft"]["model"]
    assert not [i for i in narrative.model_check(m, SHORTS["98"]["draft"]["lines"]) if i["kind"] == "model_result"]
    bad = dict(m, result={"value": 31, "unit": "rounds"})          # a wrong count still fails
    assert [i for i in narrative.model_check(bad, SHORTS["98"]["draft"]["lines"]) if i["kind"] == "model_result"]


def test_100_link_digits_are_not_numbers_the_note_gives(loose):
    claims = [c for c in SHORTS["100"]["ans"]["claims"] if c.get("line") == 3]
    assert claims and "http" in claims[0]["note"]
    texts = [ln["text"] for ln in SHORTS["100"]["draft"]["lines"]]
    script.fair_reading(claims, texts)
    assert claims[0]["verdict"] == "supported"


def test_a_real_maths_error_still_stops_101(loose):
    d = copy.deepcopy(SHORTS["101"]["draft"])
    d["model"]["result"]["value"] = d["model"]["result"]["value"] / 10      # 88.7 years instead of 887
    assert any("narrative:" in p for p in _replay(101, draft=d)["hard_problems"])


def test_a_number_far_off_its_source_still_stops_101(loose):
    ans = copy.deepcopy(SHORTS["101"]["ans"])
    ans["claims"].append({"line": 4, "verdict": "wrong", "fact": "F1", "note": "it is 1,200 years"})
    r = _replay(101, ans=ans)
    assert not r["ok"] and any("line 4 is wrong" in p for p in r["hard_problems"])


def test_a_made_up_number_still_stops_101(loose):
    d = copy.deepcopy(SHORTS["101"]["draft"])
    d["lines"][1]["text"] = "Each is a transistor, 3,400 times thinner than a hair."
    ans = copy.deepcopy(SHORTS["101"]["ans"])
    ans["claims"] = [c for c in ans["claims"] if c["line"] != 2] + [
        {"line": 2, "verdict": "unsupported", "note": "no source gives 3,400"}]
    assert any("line 2 is unsupported" in p for p in _replay(101, d, ans)["hard_problems"])


# ---------- 1: how sure science is ----------

def test_estimates_and_theories_get_their_word():
    assert certainty.hedge_line("Nonstop, that's 887 years.", "estimate") == "Nonstop, that's about 887 years."
    assert certainty.hedge_line("The Moon drifts roughly 3.8 cm a year.", "estimate") == \
        "The Moon drifts roughly 3.8 cm a year."                         # already hedged
    assert certainty.hedge_line("Europa hides an ocean.", "theory") == "Scientists think Europa hides an ocean."
    assert certainty.hedge_line("The core is made of iron.", "theory") == "Scientists think the core is made of iron."
    assert certainty.hedge_line("Light takes 8 minutes.", "established") == "Light takes 8 minutes."


def test_the_hook_the_cta_and_wrong_lines_are_left_alone():
    d = {"lines": [{"text": "28 billion switches?"}, {"text": "There are 100 billion stars."},
                   {"text": "Life may exist on 3 moons."}, {"text": "Ice covers 70 km."}, {"text": "Comment 5."}]}
    got = certainty.apply(d, [{"line": 1, "status": "estimate"}, {"line": 2, "status": "estimate"},
                              {"line": 3, "status": "theory"}, {"line": 4, "status": "estimate", "verdict": "wrong"},
                              {"line": 5, "status": "estimate"}])
    assert [g["line"] for g in got] == [2]
    assert d["lines"][1]["text"] == "There are about 100 billion stars." and d["lines"][0]["text"] == "28 billion switches?"


def test_an_estimate_said_flat_is_fixed_never_stopped(loose):
    ans = copy.deepcopy(SHORTS["101"]["ans"])
    for c in ans["claims"]:
        if c["line"] == 4:
            c["status"] = "estimate"
    r = _replay(101, ans=ans)
    assert r["ok"] and r["hedged"][0]["line"] == 4 and "about 887" in r["body"]


def test_the_checker_is_asked_for_the_status_in_both_calls():
    src = Path(script.__file__).read_text()
    assert src.count("{CERTAINTY_ASK}") == 2 and '"status": "established"' in src


# ---------- 2: one more try at a weak peak picture ----------

def _video(db, meta):
    return db.insert("INSERT INTO videos(title, state, meta) VALUES(?,?,?)", "t", "validating", json.dumps(meta))


def test_weak_peak_gets_one_more_round_then_stops(studio_home, monkeypatch):  # noqa: F811
    from studio import db, picfix
    monkeypatch.setattr(picfix, "peak_scene", lambda vid, n: 3)
    vid = _video(db, {"scenes": [{}] * 5, "redo_round": 1})          # its normal round already ran
    fr = {"frame_lines": [None, 0, 1, 2, 3, 4], "score": 5, "peak_visual": 3, "peak_why": "a castle for 887 years",
          "problems": []}
    assert not picfix.request(vid, dict(fr, peak_visual=6))           # a good peak: no extra round
    assert picfix.request(vid, fr)
    meta = json.loads(db.video(vid)["meta"])
    assert meta["redo"] == {"3": "PEAK: a castle for 887 years"} and meta["peak_round"] and meta["redo_round"] == 2
    picfix.clear(vid)
    assert not picfix.request(vid, fr)                                # only once
    config.set_values(peak_repair=False)
    vid2 = _video(db, {"scenes": [{}] * 5, "redo_round": 1})
    assert not picfix.request(vid2, fr)


def test_peak_redo_draws_what_is_said():
    from studio import picfix
    sc = {"art": "a castle", "shots": [{"shows": "a person tapping a desk for centuries"}]}
    w = picfix.peak_words(sc, "Nonstop, that's 887 years!")
    assert "tapping a desk" in w and "887 years" in w and "castle" not in w


# ---------- 3: no logos ----------

def test_pictures_are_unbranded():
    from studio import art
    p = art.unbranded("Apple's M4 chip on an iPhone beside a LEGO tower, photorealistic photograph, no text")
    assert "Apple" not in p and "iPhone" not in p and "LEGO" not in p
    assert "smartphone" in p and "toy brick" in p and p.endswith("no text, " + art.NO_LOGOS)
    job = art._job([{"prompt": art.prompt({"art": "an Apple laptop on a desk"}, ""), "seed": 1, "out": "x.png"}])
    assert art.NO_LOGOS in job["images"][0]["prompt"] and "Apple" not in job["images"][0]["prompt"]
    config.set_values(no_logos=False)
    assert art.unbranded("an Apple laptop") == "an Apple laptop"


def test_a_drawn_logo_is_a_picture_problem():
    from studio import finalreview, picfix
    assert "logo" in Path(finalreview.__file__).read_text()
    got = picfix.flagged({"frame_lines": [None, 0], "problems": [
        {"frame": 2, "issue": "the laptop shows an Apple-like logo", "severity": "minor"}]}, 1)
    assert 0 in got


# ---------- 4: caption covering the main thing ----------

def test_caption_covering_is_flagged_and_lifted(tmp_path):
    from studio import picfix
    fr = {"frame_lines": [None, 0, 1], "problems": [
        {"frame": 2, "issue": "The caption box covers the chip.", "severity": "minor"},
        {"frame": 3, "issue": "The chip looks melted and the caption box covers it.", "severity": "major"}]}
    got = picfix.flagged(fr, 2)
    assert got[0].startswith(picfix.COVERED_TAG) and picfix.covered_only(got[0])
    assert got[1].startswith(picfix.COVERED_TAG) and not picfix.covered_only(got[1])
    a = np.zeros((896, 512, 3), dtype="uint8")
    a[560:740:8, 100:400] = 255                                       # busy stripes in the caption band
    Image.fromarray(a).save(tmp_path / "low.png")
    c0 = picfix.busy_center(tmp_path / "low.png")
    out = picfix.lift(tmp_path / "low.png")
    assert out and Image.open(out).size == (512, 896)
    assert picfix.busy_center(out) < c0
    b = np.zeros((896, 512, 3), dtype="uint8")
    b[150:300:8, 100:400] = 255
    Image.fromarray(b).save(tmp_path / "high.png")
    assert picfix.lift(tmp_path / "high.png") is None                # already clear of the caption


def test_a_covered_real_photo_keeps_its_framing(tmp_path):
    from studio import picfix
    a = np.zeros((896, 512, 3), dtype="uint8")
    a[560:740:8, 100:400] = 255
    Image.fromarray(a).save(tmp_path / "p.png")
    raws, photos, used = {0: tmp_path / "p.png"}, {0: {"credit": "NASA"}}, {}
    picfix.apply_redo(1, [{}], ["line"], raws, photos, used, "real",
                      {"redo": {"0": picfix.COVERED_TAG + "The caption covers the probe."}, "redo_round": 1})
    assert raws[0] == tmp_path / "p.png" and photos[0]["credit"] == "NASA"
    raws2, photos2 = {0: tmp_path / "p.png"}, {}
    picfix.apply_redo(1, [{}], ["line"], raws2, photos2, used, "real",
                      {"redo": {"0": picfix.COVERED_TAG + "The caption covers the probe."}, "redo_round": 1})
    assert raws2[0] != tmp_path / "p.png"


# ---------- 5: claims and sources in each Short's notes ----------

def test_the_notes_list_every_claim_with_its_source(studio_home):  # noqa: F811
    from studio import db, pack
    vid = _video(db, {})
    db.insert("INSERT INTO sources(video_id, claim, url, title, verdict, passage, confidence) VALUES(?,?,?,?,?,?,?)",
              vid, "line 2", "https://www.nasa.gov/x", "NASA", "supported", "the M4 has 28 billion transistors", 0.95)
    checks = {"claims": [{"line": 2, "verdict": "supported", "status": "established"},
                         {"line": 3, "verdict": "standard", "status": "estimate", "note": "simple division"}],
              "hedged": [{"line": 3, "after": "about 887"}]}
    lines = [{"text": "Hook?"}, {"text": "Each is a transistor."}, {"text": "That's about 887 years."}]
    led = pack.claim_ledger(vid, checks, lines)
    assert led[0]["source"] == "https://www.nasa.gov/x" and "28 billion" in led[0]["quote"]
    assert led[1]["status"] == "estimate" and led[1]["added_word"] == "yes"
    md = pack.markdown({"video": vid, "title": "t", "script": {"words": 5, "estimated_seconds": 2, "lines": []},
                        "shots": [], "titles": {"recommended": "t", "alternates": []},
                        "thumbnail": {"question": "", "big_number": None, "look": ""}, "description": "",
                        "notes": [], "claims": led})
    assert "## Claims and sources" in md and "Source: https://www.nasa.gov/x" in md and "estimate" in md
