"""Connor's fifth directive (Grok, "strong peaks + dynamic delivery + title/thumbnail standards", 2026-12-10, after
the Rhode Island sample): 55-65 words kept, fixes 1-5."""
import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


HOOK = "Could Rhode Island hold all 8 billion of us twice?"


# ---------- 1: the screen shows only numbers the voice says ----------

def test_numbers_are_heard_as_digits_words_and_multiples():
    from studio import rules
    vals = [v for v, _ in rules.heard("Pack all 8.18 billion of us in, more than twice, 31 percent, two of you")]
    for want in (8.18, 8.18e9, 2.0, 31.0, 0.31):
        assert any(abs(v - want) < 1e-6 * max(1, want) for v in vals), want


def test_unsaid_working_comes_off_the_screen():
    from studio import rules
    eq = {"type": "equation", "left": "8.18 billion × 0.125 m²", "right": "≈395 sq mi", "label": "everyone",
          "art": "a crowd"}
    sc, notes = rules.heard_only("you included, shoulder to shoulder.", eq, HOOK)
    assert sc["type"] == "headline" and "left" not in sc and "right" not in sc and sc["art"] == "a crowd"
    assert notes and "working" in notes[0]


def test_a_said_answer_stays_but_its_unsaid_working_goes():
    from studio import rules
    eq = {"type": "equation", "left": "950 ÷ 2", "right": "475 lb"}
    sc, _ = rules.heard_only("Each one takes 475 pounds.", eq)
    assert sc["type"] == "number" and sc["value"] == "475" and sc["unit"] == "lb"
    said = {"type": "equation", "left": "950 ÷ 2", "right": "475 lb"}
    assert rules.heard_only("950 pounds split in 2 is 475 pounds.", said)[0] == said


def test_an_unsaid_number_card_becomes_the_picture_alone():
    from studio import rules
    sc, notes = rules.heard_only("That crowd covers under half the state.", {"type": "number", "value": "395",
                                                                             "unit": "sq mi"})
    assert sc["type"] == "headline" and "value" not in sc and notes
    kept = {"type": "number", "value": "8", "unit": "billion"}
    assert rules.heard_only("Eight billion people", kept)[0] == kept


def test_bar_values_nobody_says_are_hidden_but_the_bars_stay():
    from studio import edit, rules
    sc = {"type": "compare", "unit": "sq mi", "items": [{"label": "Rhode Island land", "value": "1034"},
                                                         {"label": "Everyone once", "value": "395"}]}
    new, notes = rules.heard_only("It has 1,034 square miles of land.", sc)
    assert not new["items"][0].get("hide") and new["items"][1]["hide"] and notes
    ov = edit.overlay(new)
    assert ov["items"][0]["text"].startswith("1,034") and ov["items"][1]["text"] == ""
    assert all("hide" not in i for i in ov["items"])


def test_labels_lose_unsaid_numbers_and_multiples_show_as_said():
    from studio import rules
    sc, notes = rules.heard_only("Packed tight, Rhode Island holds humanity more than twice.",
                                 {"type": "number", "value": "2+", "unit": "×", "label": "≈2.6× tight, ≈2.2× roomier"})
    assert sc["value"] == "More than twice" and sc["unit"] == "" and sc["label"] == ""
    assert len(notes) == 2


def test_the_hud_never_shows_a_hidden_bar_value():
    from studio import video
    sc = {"type": "compare", "unit": "sq mi", "items": [{"label": "a", "value": "1034"},
                                                         {"label": "b", "value": "2000", "hide": True}]}
    h = video.huds([sc])[0]
    assert h["value"].startswith("1,034")


# ---------- 2: crowds are drawn packed ----------

def test_a_crowd_picture_is_packed_and_never_empty_of_people():
    from studio import art
    p = art.prompt({"art": "Rhode Island packed tight with people", "look": "a small green state"}, "x", "hud")
    assert art.CROWD_TAIL in p and art.NO_PEOPLE not in p and art.HARD_TAIL not in p
    jet = art.prompt({"art": "a long white jet over the sea", "look": ""}, "x", "hud")
    assert art.CROWD_TAIL not in jet and art.NO_PEOPLE in jet


# ---------- 3: at most one "!" ----------

def test_only_the_payoff_keeps_an_exclamation_mark():
    from studio import rules
    d = {"hooks": ["Could Rhode Island hold us all?!"],
         "lines": [{"text": "Could Rhode Island hold us all?", "beat": "hook"},
                   {"text": "A second copy of everyone fits too!", "beat": "setup"},
                   {"text": "Rhode Island holds humanity more than twice!!", "beat": "payoff"},
                   {"text": "Comment YES or NO!", "beat": "loop"}]}
    new, note = rules.calm(d)
    texts = [ln["text"] for ln in new["lines"]]
    assert texts[1].endswith("too.") and texts[2].endswith("twice!") and texts[3].endswith("NO.")
    assert new["hooks"][0].endswith("all?") and "cut to 1" in note
    assert sum(t.count("!") for t in texts) == 1
    calm = {"hooks": ["Why?"], "lines": [{"text": "Fine.", "beat": "hook"}, {"text": "Big!", "beat": "payoff"},
                                          {"text": "Comment.", "beat": "loop"}]}
    assert rules.calm(calm) == (calm, "")


# ---------- 4: the peak line is said with energy ----------

def test_the_peak_line_gets_the_payoff_delivery(monkeypatch):
    import json
    from studio import narration, script
    lines = [{"text": "Could Rhode Island hold us?", "beat": "hook"},
             {"text": "Everyone fits in under half.", "beat": "setup"},
             {"text": "So a second copy fits too.", "beat": "math"},
             {"text": "It holds us twice.", "beat": "payoff"},
             {"text": "Comment YES or NO.", "beat": "loop"}]
    row = {"hook": lines[0]["text"], "structure": json.dumps({"lines": lines}),
           "checks": json.dumps({"critic": {"viral": {"wow_line": 3}}})}
    monkeypatch.setattr(script, "latest", lambda vid, status: row)
    segs = narration.segments(" ".join(ln["text"] for ln in lines), video_id=1)
    assert segs[2]["pause_before"] == narration.DELIVERY["payoff"]["pause_before"]
    assert segs[2]["exaggeration"] > segs[1]["exaggeration"]


# ---------- 5: the end card keeps the peak picture ----------

def test_the_end_card_is_see_through_with_the_peak_picture():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "studio" / "remotion" / "src" / "Short.tsx").read_text(encoding="utf-8")
    assert "rgba(4,7,16,0.72), rgba(4,7,16,0.9)" not in src
    assert "staticFile(card.bg)" in src
