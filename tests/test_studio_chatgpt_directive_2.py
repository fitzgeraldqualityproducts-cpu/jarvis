"""ChatGPT directive 2 (Connor, 2026-12-12): video 87 ("Draw It to Scale: A Moon 3 Earths Wide") as the
regression test. Its real script versions, scene labels and checker findings (read from the PC's studio.db) must
now be caught: the turned-down "another star" claim coming back reworded, the Moon "as wide as the United States",
the scene label "Around a distant star", a broken "THE IT" label in the finished video, the off-topic line about
planets circling stars, and story problems that were held for a thumbs up instead of stopping the script."""
import json
import time

import pytest

from test_studio_foundation import studio_home  # noqa: F401
from test_studio_script import FakeClaude, fakes  # noqa: F401

V1 = ["How many Moons wide is a moon three Earths across?",
      "Around another star, astronomers spotted three possible moons, worlds that orbit a planet.",
      "Eleven of our Moons would fit across the smallest one!",
      "That's if they're real, since dust clumps could explain the signals.",
      "Real moons or dust clumps? Comment MOONS or DUST."]
V3 = ["Three Earths wide: how many of our Moons is that?",
      "Moons circle planets, and some planets circle other stars, where three candidates appeared.",
      "If that's width, eleven Moons fit across it, each as wide as the United States!",
      "They're unconfirmed, sized indirectly, and seem puffy, barely heavier than Earth.",
      "Real or fake? Comment REAL or FAKE."]
BEATS = ["hook", "setup", "payoff", "rehook", "loop"]
V1_REJECTED = ("line 2 is unsupported: The three candidates circle STORM 58, a suspected super-Jupiter planet in the "
               "Orion Nebula. The sources do not say it orbits a star, and some call it a free-floating object.")
SCENES_87 = [{"type": "headline", "text": "Three Earths wide: how many of our Moons"},
             {"type": "headline", "text": "Three candidate moons", "label": "Around a distant star"},
             {"type": "number", "value": "11", "label": "fit across three Earths"},
             {"type": "headline", "text": "Unconfirmed and puffy", "label": "Source: ApJ Letters via phys.org"},
             {"type": "headline", "text": "REAL or FAKE?", "label": "Comment your answer"}]
HELD_87 = ["narrative: hard to follow in one listen (7/10): Say once, plainly, 'astronomers estimate these "
           "candidates at three to seven times Earth's width' before the count. (fix: one new idea per line)",
           "narrative: line 3 leans on something never established (The candidate's estimated size): 'If that's "
           "width' has no clear referent. (fix: make every line follow from what the viewer already knows)"]


def _lines(texts, facts=("F1",)):
    return [{"text": t, "facts": list(facts), "beat": b} for t, b in zip(texts, BEATS)]


# ---------- 2: numerical comparisons ----------

def test_the_united_states_width_comparison_is_caught():
    from studio import compare
    probs = compare.problems(V3)
    assert len(probs) == 1 and probs[0].startswith("line 3 is wrong: comparison check:")
    assert "0.77" in probs[0] and "United States" in probs[0]
    found = compare.check(V3)[0]
    assert found["line"] == 3 and abs(found["real"] - 3474 / 4500) < 0.01


def test_true_comparisons_pass():
    from studio import compare
    good = ["Three Earths wide: how many of our Moons is that?",       # sets up "it" = 3 Earth widths
            "About eleven Moons fit across it.",                     # 3 x 12,742 / 3,474 = 11.0
            "The Moon is about as wide as Australia.",
            "Jupiter is 11 times wider than Earth.",
            "Jupiter is 1,300 times bigger than Earth.",             # by volume: "bigger" may mean that
            "Earth is nearly four times as wide as the Moon.",
            "Jupiter has 318 times the mass of Earth."]
    assert compare.problems(good) == []
    assert compare.problems(V1) == []                                # "Eleven of our Moons ... the smallest one"


@pytest.mark.parametrize("line,want", [
    ("A moon three Earths across: twenty Moons would fit across it.", "about 11 Moons"),
    ("The Sun is 50 times wider than Earth.", "about 109 times"),
    ("Earth is ten times as wide as the Moon.", "about 3.7 times"),
    ("Mars is as wide as Earth.", "about 0.53 times"),
])
def test_wrong_comparisons_are_caught(line, want):
    from studio import compare
    probs = compare.problems([line])
    assert len(probs) == 1 and want in probs[0]


def test_the_code_overrules_a_source_that_says_otherwise(studio_home):  # noqa: F811
    from studio import script
    d = {"hooks": [V3[0]], "lines": _lines(V3), "calcs": [{"expr": "3*12742/3474", "result": 11.0, "unit": "",
                                                         "says": "Moons"}]}
    ans = {"claims": [{"line": 2, "verdict": "supported", "fact": "F1"},
                      {"line": 3, "verdict": "supported", "fact": "F5",
                       "quote": "about as wide as the contiguous United States"}],
           "hooks": {"0": {"curiosity": 9, "clarity": 9, "specificity": 9, "honesty": 9, "speed": 9}},
           "loop": 8, "rehook": 8, "answered": 8, "question": "how many Moons", "originality": 8}
    r = script._judged(d, ans, None)
    line3 = [c for c in r["claims"] if c["line"] == 3][0]
    assert line3["verdict"] == "wrong" and line3["overruled"] == "supported"
    assert any(h.startswith("line 3 is wrong: comparison check") for h in r["hard_problems"])
    assert not r["ok"]


def test_comparison_check_can_be_switched_off(studio_home):  # noqa: F811
    from studio import config, script
    assert script.comparison_check_on()
    config.set_values(comparison_check=False)
    assert not script.comparison_check_on()


# ---------- 1: a turned-down claim stays turned down ----------

def _video():
    from studio import db
    return db.insert("INSERT INTO videos(idem_key, state, title, created, updated) VALUES(?,?,?,?,?)",
                     f"d2-{time.time()}", "scripting", "Short", time.time(), time.time())


def _failed(vid, version, texts, hard):
    from studio import db
    db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
              "VALUES(?,?,?,?,?,?,?,?,?)", vid, version, json.dumps([texts[0]]), texts[0], " ".join(texts),
              json.dumps({"lines": _lines(texts)}), json.dumps({"ok": False, "hard_problems": hard,
                                                                 "problems": hard}), "failed", time.time())


def test_the_rejected_star_claim_is_remembered(studio_home):  # noqa: F811
    from studio import script
    vid = _video()
    _failed(vid, 1, V1, [V1_REJECTED, "critic: hook 6/10, pacing 6/10: choppy"])
    rej = script.rejected_claims(vid)
    assert rej == [{"text": V1[1], "why": V1_REJECTED.split(":", 1)[1].strip()[:240]}]
    ask = script.rejected_ask(vid)
    assert "Around another star" in ask and "same verdict" in ask and "implies" in ask
    fb = script.rejected_feedback(vid)
    assert fb and fb[0].startswith("never bring back this turned-down claim") and "Around another star" in fb[0]
    assert script.rejected_claims(None) == [] and script.rejected_ask(_video()) == ""


def test_the_next_fact_check_and_rewrite_are_told(fakes, monkeypatch):  # noqa: F811
    from studio import claude, jobs, script, topics
    fc, tid = fakes
    vid = jobs.create(tid)
    _failed(vid, 1, V1, [V1_REJECTED, "critic: hook 6/10: choppy", "the fact-check found no checkable claims"])
    seen = []
    real = claude.RUNNER
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), real(p, timeout, web))[1])
    d = {"hooks": [V3[0]], "lines": _lines(V3), "calcs": [{"expr": "3*12742/3474", "result": 11.0, "unit": "",
                                                         "says": "Moons"}]}
    try:
        script.review(d, topics.topic(tid), vid)
    except script.ScriptRejected:
        pass
    checks = [p for p in seen if p.startswith("You are a strict fact-checker")]
    assert checks and "EARLIER DRAFTS of this Short had these claims turned down" in checks[0]
    assert "Around another star" in checks[0]
    asked = []
    monkeypatch.setattr(script, "write", lambda topic, feedback=None, *a, **k: asked.append(feedback) or d)
    monkeypatch.setattr(script, "draft_step", lambda *a, **k: asked.append(a[2]) if len(a) > 2 else "ok")
    _failed(vid, 2, V3, ["no worked calculation, but this channel always shows the math"])
    script.revise_step(topics.topic(tid), vid)
    assert asked and any("Around another star" in p for p in asked[0])


# ---------- 5: one story, no side lines ----------

def test_one_off_topic_line_is_a_note_and_two_stop():
    from studio import narrative
    lines = _lines(V3)
    story = {"off_topic": [{"line": 2, "why": "planets circling other stars is a side fact"},
                           {"line": 1, "why": "the hook"}, {"line": 3, "why": "the payoff"},
                           {"line": 5, "why": "the call to action"}]}
    out, parts = narrative.judged(story, lines)
    off = [o for o in out if o["kind"] == "off_topic"]
    assert len(off) == 1 and not off[0]["hard"] and off[0]["line"] == 2     # Short 99 (2026-12-17): a note alone
    assert off[0]["text"].startswith("line 2 is off the one question")
    assert parts["focus"] == 0.5
    assert '"off_topic"' in narrative.REVIEW_SHAPE and "does NOT help answer the one question" in narrative.REVIEW_ASK
    assert narrative.ROOT["off_topic"]
    story["off_topic"].append({"line": 4, "why": "puffiness is a second topic"})
    off = [o for o in narrative.judged(story, lines)[0] if o["kind"] == "off_topic"]
    assert [o["line"] for o in off] == [2, 4] and all(o["hard"] for o in off)


def test_an_off_topic_line_is_simply_cut_when_the_rest_works(monkeypatch):
    from studio import narrative, script
    monkeypatch.setattr(script, "_wr", lambda: (10, 80))
    monkeypatch.setattr(narrative, "evaluate", lambda d, *a, **k: {"hard": []})
    lines = _lines(V3) + [{"text": "Each one is a world of gas.", "beat": "setup", "facts": ["F1"]}]
    lines = [lines[0], lines[1], lines[5], lines[2], lines[3], lines[4]]
    d = {"hooks": [V3[0]], "lines": lines, "calcs": []}
    out = script._prune(d, {"hard_problems": ["narrative: line 2 is off the one question (side fact)"],
                            "hook": V3[0]})
    assert out and [n for n, _ in out[1]] == [2] and V3[1] not in [ln["text"] for ln in out[0]["lines"]]


# ---------- 6: wrong facts and broken stories are never held ----------

def test_video_87s_story_problems_are_no_longer_held():
    from studio import script
    assert script.near_misses(HELD_87, {"hook": 7, "pacing": 7, "cta": 8}) is None
    assert script.near_misses([V1_REJECTED], {}) is None
    assert script.near_misses(["narrative: line 2 is off the one question (x)"], {}) is None


# ---------- 3: the words on screen ----------

def test_a_label_repeating_the_turned_down_claim_is_taken_off():
    from studio import preflight
    out, fixed, notes = preflight.screen_words(SCENES_87, V3, rejected=[V1[1]])
    assert "label" not in out[1] and out[1]["text"] == "Three candidate moons"
    assert len(fixed) == 1 and "Around a distant star" in fixed[0] and "turned down" in fixed[0]
    assert out[3]["label"].startswith("Source:")                     # attributions stay
    assert out[4]["label"] == "Comment your answer"                  # calls to action stay
    assert out[2]["label"] == "fit across three Earths"


def test_plain_framing_words_are_only_a_note():
    from studio import preflight
    out, fixed, notes = preflight.screen_words(SCENES_87, V3)       # nothing was turned down
    assert out[1]["label"] == "Around a distant star" and not fixed
    assert notes and "distant" in notes[0]
    out, fixed, _ = preflight.screen_words([{"type": "headline", "text": "Orbiting another star"}], [V3[1]],
                                           rejected=[V1[1]])
    assert fixed and out[0]["text"] and not preflight.echoes(out[0]["text"], V1[1], preflight._said([V3[1]]))


def test_the_gate_runs_the_screen_words_check():
    from studio import preflight
    st = {"lines": _lines(V3)}
    scenes, rep = preflight.run(st, V3[0], SCENES_87, offered=False, rejected=[V1[1]])
    assert "label" not in scenes[1] and any("Around a distant star" in f for f in rep["fixed"])
    scenes, rep = preflight.run(st, V3[0], SCENES_87, offered=False)
    assert scenes[1]["label"] == "Around a distant star" and rep["ok"]


def test_the_planner_is_told_labels_add_no_claims():
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "studio" / "video.py").read_text(encoding="utf-8")
    assert "a label never adds a fact" in src and "rejected=[r[\"text\"] for r in _script0.rejected_claims" in src


# ---------- 4: reading the finished video ----------

def _row(t, text, box=(200, 500, 700, 570), score=0.97):
    return {"t": t, "text": text, "box": box, "score": score}


def test_the_broken_label_in_the_finished_video_is_caught():
    from studio import screentext
    exp = V3 + ["fit across three Earths", "Three candidate moons"]
    seen = [_row(0.0, "THREE EARTHS WIDE"), _row(0.5, "THREE EARTHS WIDE"),
            _row(2.0, "THE IT"), _row(2.5, "THE IT"),                          # the re-render's broken label
            _row(2.0, "11 MOONS", (200, 800, 600, 870)), _row(2.5, "11 MOONS", (200, 800, 600, 870)),
            _row(3.0, "Q7#X"),                                                 # one sample only: a fade
            _row(4.0, "UNITED STATES", (200, 300, 700, 360)), _row(4.5, "UNITED STATES", (200, 300, 700, 360))]
    res = screentext.check(None, exp, seen=seen, reader=lambda img: [])
    assert len(res["block"]) == 1 and "THE IT" in res["block"][0]           # "11" is "eleven" said aloud


def test_overlaps_edges_and_picture_lettering():
    from studio import screentext
    seen = [_row(t, "eleven Moons", (100, 500, 600, 570)) for t in (1.0, 1.5)] + \
           [_row(t, "fit across it", (150, 520, 650, 590)) for t in (1.0, 1.5)] + \
           [_row(t, "each as wide as", (0, 900, 500, 960)) for t in (3.0, 3.5)] + \
           [_row(t, "UNITED STATES", (300, 200, 800, 260)) for t in (5.0, 5.5)] + \
           [_row(t, "tiny", (300, 1300, 380, 1315)) for t in (6.0, 6.5)]
    pics = ["D:/x/photos/apollo.jpg"]
    reader = lambda img: [("UNITED STATES", (0, 0, 10, 10), 0.99)] if "apollo" in str(img) else []
    res = screentext.check(None, V3 + ["tiny"], pictures=pics, seen=seen, reader=reader)
    assert any(b.startswith("text overlaps at 1 s") for b in res["block"])
    assert any("runs off the edge" in b and "each as wide as" in b for b in res["block"])
    assert not any("UNITED STATES" in b for b in res["block"])                # the photo's own lettering
    assert any("too small" in a for a in res["advice"])


def test_qa_passes_with_a_note_when_the_reader_is_missing(monkeypatch):
    from studio import qa, screentext
    monkeypatch.setattr(screentext, "available", lambda: False)
    checks = []
    qa.screen_read(checks, 1, {"title": "x"}, {}, "x.mp4")
    assert checks == [{"name": "words on screen read back", "passed": True,
                       "detail": "not checked (text reader not installed yet)"}]


def test_qa_blocks_on_broken_text(studio_home, monkeypatch):  # noqa: F811
    from studio import qa, screentext
    monkeypatch.setattr(screentext, "available", lambda: True)
    monkeypatch.setattr(screentext, "check", lambda *a, **k: {"block": ['"THE IT" on screen at 2 s isn\'t in the '
                                                                         'script'], "advice": [], "lines": 9,
                                                               "samples": 8})
    checks = []
    qa.screen_read(checks, 1, {"title": "x"}, {}, "x.mp4")
    assert checks[0]["name"] == "words on screen read back" and not checks[0]["passed"]
    from studio import config
    config.set_values(screen_read="advise")
    checks = []
    qa.screen_read(checks, 1, {"title": "x"}, {}, "x.mp4")
    assert checks[0]["passed"] and "(advice only)" in checks[0]["detail"]


def test_expected_texts_cover_labels_end_card_and_narration():
    from studio import screentext
    meta = {"scenes": SCENES_87, "render": {"core_rules": {"end_card": {"text": "Real or fake?", "sub": "11 Moons"}},
                                            "path": "D:\\Jarvis\\x.mp4"}}
    exp = screentext.expected_texts(meta, {"hook": V3[0], "body": " ".join(V3)}, "A Moon 3 Earths Wide",
                                    "@HussUniversityfr")
    assert "Around a distant star" in exp and "11 Moons" in exp and "@HussUniversityfr" in exp
    assert not any(e.startswith("D:\\") for e in exp)
    assert screentext.matches(screentext.norm("11MOONS"), [screentext.norm("11 Moons")])
    assert screentext._digits("eleven moons") == "11 moons"


@pytest.mark.skipif(not __import__("studio.screentext", fromlist=["x"]).available(), reason="rapidocr not installed")
def test_real_text_reader_on_a_rendered_frame(tmp_path):
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from studio import screentext
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 72)
    except OSError:
        pytest.skip("no font")
    path = tmp_path / "t.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (1080, 1920))
    for i in range(60):
        im = Image.new("RGB", (1080, 1920), (20, 30, 60))
        d = ImageDraw.Draw(im)
        d.text((300, 500), "THE IT", font=font, fill="white")
        d.text((300, 800), "11 MOONS", font=font, fill="white")
        out.write(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR))
    out.release()
    res = screentext.check(str(path), V3)
    assert len(res["block"]) == 1 and "THE IT" in res["block"][0]
