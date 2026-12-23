"""Connor (2026-12-22): the checks should judge better and coach a stuck script. Shorts only; the cartoon maker's part is in
test_builder."""
import json
import time

import pytest

from studio import coach, config, db, finalreview, lessons, picfix, reviewcal, script

UNBACKED = "line 2 is unsupported: no source says a cloud weighs as much as a moon"
LINES = ["How heavy is a cloud?", "It weighs as much as a small moon.", "That's a hundred elephants."]


def _failed(vid, version, hard, hook="How heavy is a cloud?"):
    st = {"lines": [{"text": t, "beat": "setup"} for t in LINES]}
    return db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
                     "VALUES(?,?,?,?,?,?,?,?,?)", vid, version, json.dumps([hook]), hook, " ".join(LINES), json.dumps(st),
                     json.dumps({"hard_problems": hard, "problems": hard}), "failed", time.time())


def _video(**meta):
    vid = db.insert("INSERT INTO videos(state, title) VALUES ('validating', 'Cloud')")
    db.set_video(vid, meta=json.dumps(meta))
    return vid


@pytest.fixture
def coached(monkeypatch):
    monkeypatch.setattr(coach, "on", lambda: True)


def test_the_coach_names_the_main_problem_and_what_to_keep(coached):
    vid = _video()
    _failed(vid, 1, ["critic: hook 4/10"], hook="Clouds are heavy?")
    row = dict(db.one("SELECT * FROM scripts WHERE id=?", _failed(vid, 2, [UNBACKED])))
    text = coach.advice(vid, row)
    assert "a claim or number the facts don't back" in text
    keep = text.split("keep them")[1].split("OTHER VERSIONS")[0]
    assert "hundred elephants" in keep and "small moon" not in keep
    assert 'opened "Clouds are heavy?", stopped by: critic: hook 4/10' in text


@pytest.mark.parametrize("problem, what", [
    ("narrative: the formula r*T/100 works out to 0.0304 m, not 3", "sum behind the answer"),
    ("narrative: line 3 leans on something never established", "step the listener is missing"),
    ("originality 3/10 (use a puddle)", "every other explainer"),
    ("critic: hook 5/10 (every score must be 6+)", "opening doesn't stop"),
    ("62 words; it must be 52-57: cut", "broke a rule")])
def test_each_kind_of_problem_has_its_own_way_out(problem, what):
    assert what in coach.play([problem])[0]


def test_a_script_is_coached_once_and_only_when_switched_on(coached, monkeypatch):
    vid = _video()
    assert coach.ask(vid) and coach.due(vid)
    coach.used(vid)
    assert not coach.ask(vid) and not coach.due(vid) and not coach.ask(None)
    monkeypatch.setattr(coach, "on", lambda: False)
    assert not coach.ask(_video())


def test_a_stuck_script_goes_back_for_the_coached_rewrite_then_is_dropped(coached, monkeypatch):
    vid, topic = _video(), {"id": 1, "title": "Clouds"}
    draft = {"hooks": [LINES[0]], "lines": [{"text": t, "beat": "setup"} for t in LINES], "calcs": [], "titles": []}
    rev = {"ok": False, "problems": [UNBACKED], "hard_problems": [UNBACKED], "claims": [], "hook": LINES[0], "body": "b", "calcs": []}
    monkeypatch.setattr(script, "review", lambda *a, **k: dict(rev))
    monkeypatch.setattr(script, "_prune", lambda *a: None)
    monkeypatch.setattr(script, "_look_up_flagged", lambda *a: False)
    monkeypatch.setattr(script, "_fix_lines", lambda *a: None)
    monkeypatch.setattr(script, "_check_topic", lambda t: None)
    monkeypatch.setattr(script, "hold_near_miss", lambda *a: None)
    told = []
    monkeypatch.setattr(script, "write", lambda *a, **k: told.append(k.get("coaching", "")) or json.loads(json.dumps(draft)))
    script.draft_step(topic, vid, draft=draft)
    with pytest.raises(script.ScriptRejected):
        for _ in range(9):
            assert script.check_step(topic, vid)[0] == "revise"
            script.revise_step(topic, vid)
    assert [bool(t) for t in told] == [False, True] and "THIS SCRIPT IS STUCK" in told[1]
    assert coach.state(vid) == "used"


# ---------- the labelled final-cut review ----------

def _fr(*probs):
    return {"score": 5, "frame_lines": [None, 0, 1], "problems": [dict({"frame": 3, "severity": "major"}, **p) for p in probs]}


def test_a_labelled_problem_is_redrawn_and_held_by_its_kind_not_its_words():
    wings = "The airliner is stretched and doubled, with two sets of wings"
    held = lambda fr: script._broken_picture({"state": "ready", "meta": json.dumps({"final_review": fr})})      # noqa: E731
    assert not picfix.flagged(_fr({"issue": wings}), 3) and not held(_fr({"issue": wings}))          # today: missed
    fr = _fr({"issue": wings, "kind": "broken"})
    assert 1 in picfix.flagged(fr, 3) and picfix.BROKEN.search(picfix.flagged(fr, 3)[1]) and wings in held(fr)
    text = _fr({"issue": "The key number in the picture is small and hard to read", "kind": "text"})
    assert not picfix.flagged(text, 3) and not held(text)                       # a new picture can't fix our own label
    assert picfix.flagged(_fr({"issue": "A castle for a chip", "kind": "wrong"}), 3)
    assert not held(_fr({"issue": "A castle, slightly distorted", "kind": "wrong"}))


@pytest.fixture
def looked(monkeypatch, tmp_path):
    """A finished Short whose review answer is set by the test; returns (video id, prompts seen, answer)."""
    from clipper import media
    from studio import claude
    path = tmp_path / "short.mp4"
    path.write_bytes(b"x")
    vid = _video(final_review=dict(_fr({"issue": "warped jet"}), major=1), scenes=[{}, {}, {}])
    db.set_video(vid, path=str(path))
    seen, answer = [], {"score": 4, "problems": [{"frame": 1, "kind": "broken", "issue": "two sets of wings", "severity": "major"}]}
    monkeypatch.setattr(media, "probe", lambda p: {"duration": 20})
    monkeypatch.setattr(finalreview, "sheet", lambda path, times, out: out)
    monkeypatch.setattr(finalreview, "mode", lambda: "block")
    monkeypatch.setattr(claude, "ask_json", lambda prompt, **k: seen.append(prompt) or answer)
    return vid, seen, answer


def test_the_labelled_review_is_off_until_switched_on(looked):
    vid, seen, _ = looked
    fr = finalreview.review(vid)
    assert "kind" not in fr["problems"][0] and '"kind"' not in seen[0] and 'JSON only: {"score": 0-10' in seen[0]


def test_the_labelled_review_lists_faults_before_it_scores(looked):
    vid, seen, _ = looked
    config.set_values(labelled_review=True)
    fr = finalreview.review(vid)
    assert fr["problems"][0]["kind"] == "broken" and fr["score"] == 4 and fr["major"] == 1
    shape = seen[0][seen[0].index("JSON only:"):]
    assert shape.index('"problems"') < shape.index('"score"') and finalreview.SCALE in seen[0]
    json.loads(shape[len("JSON only: "):].replace("0-10", "0").replace('"minor|major"', '"major"'))


def test_the_replay_compares_and_changes_nothing(looked):
    vid, seen, _ = looked
    before, said = dict(db.video(vid)), []
    rows = reviewcal.replay([vid, 999], times=2, say=said.append)
    assert len(seen) == 4 and dict(db.video(vid)) == before and db.q("SELECT * FROM lessons") == []
    assert "was 5/10 with 1 major" in said[0] and "labelled: 4/10" in said[1] and "holds it" in said[1]
    assert any("Short 999" in x for x in said)
    assert "moved by 0.0" in reviewcal.summary(rows)[2] and reviewcal.save(rows).exists()


def _two(first, second):
    lines = {"frame_lines": [None, 0, 1, 2], "mode": "block"}
    return finalreview.agreed(dict(first, **lines), dict(second, **lines))


def test_a_broken_picture_holds_a_short_only_if_a_second_look_agrees():
    bad = lambda frame, **k: dict({"frame": frame, "kind": "broken", "issue": "upside-down bolt", "severity": "major"}, **k)  # noqa: E731
    text = {"frame": 4, "kind": "text", "issue": "label cut off", "severity": "major"}
    held = lambda fr: script._broken_picture({"state": "ready", "meta": json.dumps({"final_review": fr})})      # noqa: E731
    no = _two({"score": 5, "problems": [bad(3), text]}, {"score": 7, "problems": [bad(4)]})
    assert not held(no) and no["score"] == 6 and no["major"] == 1 and no["problems"][0]["unsure"]      # the label stays major
    yes = _two({"score": 5, "problems": [bad(1)]}, {"score": 5, "problems": [bad(2, severity="minor")]})      # frames 1, 2: one picture
    assert held(yes) and yes["major"] == 1 and not yes["ok"]
    assert _two({"score": 5, "problems": [bad(3)]}, {"score": None, "problems": []})["ok"]


def test_a_review_without_a_badly_broken_picture_is_asked_once(looked):
    vid, seen, answer = looked
    config.set_values(labelled_review=True)
    answer["problems"] = [{"frame": 1, "kind": "text", "issue": "label cut off", "severity": "major"}]
    assert "looks" not in finalreview.review(vid) and len(seen) == 1


def test_the_replay_command_needs_named_shorts(monkeypatch):
    from studio import __main__ as m
    monkeypatch.setattr(reviewcal, "replay", lambda *a, **k: pytest.fail("no Short was named"))
    assert m._reviewcal(["reviewcal"]) == 2


# ---------- the reviewer's "next time" notes reach the new writer and planner ----------

def _note(area, text):
    lessons.record("video", [f"improve next time ({area}, video 9, 5/10): {text}"])


def test_a_few_short_notes_that_fit_the_rules_reach_the_new_writer():
    assert lessons.next_time("script") == ""
    good = ["Open on the thing the viewer already knows", "Say why it matters before the big amount",
            "Give the surprise its own short line", "Name the subject in the first sentence"]
    for n in good:
        _note("script", n)
    for n in ("End with a question so people comment", "Do the sum on screen", "State it in Celsius and Fahrenheit", "Keep it to 80 words",
              "x " * 120, "Give the surprise its own very short line"):
        _note("script", n)
    text = lessons.next_time("script")
    assert text.count("\n- ") == 3 and good[1] in text and good[3] in text and good[0] not in text
    assert not any(w in text for w in ("comment", "Celsius", "80 words", "on screen"))
    config.set_values(next_time_notes=False)
    assert lessons.next_time("script") == ""


def test_picture_notes_go_to_the_planner_only():
    _note("pictures", "Fill the payoff shot with the thing the answer is about")
    _note("pictures", "Show a hand holding a sign with the number")
    assert "Fill the payoff shot" in lessons.next_time("video") and "hand" not in lessons.next_time("video")
    assert lessons.next_time("script") == ""


def test_the_new_writers_first_draft_carries_the_notes(monkeypatch):
    from studio import claude, writer
    monkeypatch.setattr(writer, "FORCE", True)
    monkeypatch.setattr(script, "_facts", lambda t: [{"claim": "Clouds hold water.", "url": "https://nasa.gov/x"}])
    _note("script", "Name the subject in the first sentence")
    seen = []

    def stop(prompt, **k):
        seen.append(prompt)
        raise RuntimeError("enough")
    monkeypatch.setattr(claude, "ask_json", stop)
    topic = {"id": 1, "title": "Clouds", "hook": "h", "angle": "a", "pillar": "p", "kind": "question"}
    for extra in ({}, {"feedback": ["critic: hook 4/10"], "previous": {"hooks": ["h"], "lines": [{"text": "x"}]}, "coaching": "COACHED"}):
        with pytest.raises(RuntimeError):
            script.write(topic, **extra)
    assert "Name the subject in the first sentence" in seen[0] and "COACHED" not in seen[0]
    assert "COACHED" in seen[1] and "Name the subject" not in seen[1]
