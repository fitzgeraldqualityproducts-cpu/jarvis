"""The stranger who hears a cartoon story once (builder/listener.py)."""

import pytest

from builder import ask, db, listener, write
from test_builder import FINE, GOOD, _answers, _project, _said, fresh      # noqa: F401  (fresh: every test gets its own database)

STORY = "The smoke wakes the whole building, so you yell that it's a barbecue. Now the whole building's hungry, and the water cooler explodes."


def _step(words, follows=True, at_once=1, because="x", trouble=4):
    return {"words": words, "because": because, "follows": follows, "wrong_at_once": at_once, "trouble": trouble}


def _heard(**more):
    return dict({"problem": "smoke", "others": [], "steps": [_step("The smoke wakes the whole building"), _step("you yell that it's a barbecue", at_once=0)], "lost": [], "retold": "r", "sense": 9}, **more)


def _hear(monkeypatch, ans, story=STORY):
    monkeypatch.setattr(ask, "data", lambda *a, **k: ans)
    return listener.hear("T", story)


def test_a_story_that_makes_sense_passes_and_every_kind_of_nonsense_goes_back(monkeypatch):
    assert listener.wrong(_hear(monkeypatch, _heard())) == []
    assert "Take these other problems out" in listener.wrong(_hear(monkeypatch, _heard(others=["a baby is coming", "the dog is due"])))[0]
    assert listener.wrong(_hear(monkeypatch, _heard(others=["the pizzas need paying for"]))) == []
    assert "same moment" in listener.wrong(_hear(monkeypatch, _heard(steps=[_step("The smoke wakes"), _step("the whole building's hungry", at_once=3)])))[0]
    lost = [{"words": "the water cooler explodes", "why": "nothing said why"}, {"words": "it's a barbecue", "why": "who asked?"}]
    assert "can't follow it" in listener.wrong(_hear(monkeypatch, _heard(lost=lost)))[0]
    assert listener.wrong(_hear(monkeypatch, _heard(lost=lost[:1]))) == [], "one small stumble is no reason"
    eight = _hear(monkeypatch, _heard(sense=8))
    assert "can't retell it" in listener.wrong(eight)[0] and listener.wrong(eight, last=True) == [], "8 is only enough on the last try"
    assert "can't retell it" in listener.wrong(_hear(monkeypatch, _heard(sense=5)))[0]


def test_only_real_quotes_count_and_a_useless_answer_costs_no_story(monkeypatch):
    made_up = [{"words": "the dragon", "why": "?"}] * 5
    heard = _hear(monkeypatch, _heard(lost=made_up, others=["None"], steps=[_step("The smoke"), _step("a dragon lands", follows=False)]))
    assert heard["lost"] == [] and heard["others"] == [] and len(heard["steps"]) == 1 and listener.wrong(heard) == []
    for nonsense in (None, [], "x", {}, {"sense": "x", "steps": []}, {"sense": 5}):
        assert _hear(monkeypatch, nonsense) is None
    assert listener.wrong(None) == [] and listener.small(None) == [] and not listener.at(None, "x")


def test_a_story_the_editor_likes_is_rewritten_when_a_stranger_gets_lost(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [GOOD, FINE, GOOD, FINE], heard=[_heard(others=["the slipper is haunted", "the lamp is alive"]), _heard(steps=[])])
    write.write(vid)
    assert len(asked) == 4 and "the slipper is haunted" in asked[2] and all(write.ONE in a for a in asked)
    assert db.video(vid)["meta"]["judge"]["heard"]["sense"] == 9


def test_a_first_sentence_that_confuses_is_not_used(monkeypatch):
    draft = {"title": "T", "story": STORY, "openings": ["He's yours, sobs the builder."]}
    monkeypatch.setattr(ask, "data", lambda *a, **k: _heard(lost=[{"words": "He's yours", "why": "who is?"}, {"words": "the water cooler explodes", "why": "why?"}]))
    got = write.first_listen(draft, dict(FINE, opening=1, gaps=[]))
    assert got["opening"] == 0 and got["fixes"] == [] and "water cooler" in got["gaps"][0]


@pytest.mark.parametrize("lost,back", [("throws burning pizza", True), ("nobody is home", False)])
def test_a_line_changed_for_the_drawings_goes_back_when_it_confuses(monkeypatch, lost, back):
    _, vid = _project()
    story = "Your brother smells a ghost, so he throws burning pizza at it. Then nobody is home."
    draft = {"title": "T", "story": story, "scenes": []}
    moments = [{"words": "so he throws burning pizza at it.", "do": "throw"}, {"words": "nobody is home", "does": "stand"}]
    db.merge_meta(vid, story=draft, drawable={"story": story, "moments": moments, "changed": [["so he lights the curtains.", "so he throws burning pizza at it."]]})
    monkeypatch.setattr(ask, "room", lambda n=1: (True, ""))
    calls = []
    monkeypatch.setattr(ask, "data", lambda *a, **k: calls.append(a) or _heard(steps=[], lost=[{"words": lost, "why": "?"}]))
    new, left = listener.heard_again(vid, draft, moments)
    assert ("lights the curtains" in new["story"]) == back and len(left) == (1 if back else 2)
    meta = db.video(vid)["meta"]
    assert meta["drawable"]["story"] == new["story"] == meta["story"]["story"] and meta["drawable"]["heard"]
    listener.heard_again(vid, new, left)
    assert len(calls) == 1, "paid for once"


def test_no_call_when_no_line_changed(monkeypatch):
    _, vid = _project()
    draft = {"title": "T", "story": STORY, "scenes": []}
    monkeypatch.setattr(ask, "data", lambda *a, **k: pytest.fail("no call"))
    assert listener.heard_again(vid, draft, []) == (draft, [])
    db.merge_meta(vid, drawable={"story": STORY, "moments": [], "changed": [["He runs out yelling,", "He runs out yelling,"]]})
    assert listener.heard_again(vid, draft, []) == (draft, [])


def _gap():
    return dict(_heard(), steps=[], lost=[{"words": w, "why": "never mentioned before"} for w in ("one mosquito", "a slipper")])


def _no_pictures(monkeypatch):
    monkeypatch.setattr(write, "shots", lambda p, title, *a, **k: {"title": title, "scenes": []})
    monkeypatch.setattr(write.learn, "passed", lambda *a: None)


def test_a_few_words_close_a_gap_instead_of_another_story(monkeypatch):
    """Cartoon 58: 7.5 of 10, and thrown away because nothing hinted that the parcels were wedding presents."""
    _, vid = _project()
    _no_pictures(monkeypatch)
    asked = _answers(monkeypatch, [GOOD, FINE])
    heard, told = iter([_gap(), dict(_heard(), steps=[])]), []
    monkeypatch.setattr(listener, "hear", lambda title, story, model=None: told.append(story) or next(heard))
    monkeypatch.setattr(listener, "mended", lambda title, story, *a: story.replace(".", ", which is why.", 1))
    write.write(vid)
    meta = db.video(vid)["meta"]
    assert len(asked) == 2 and told[0] == _said(GOOD) and "which is why" in told[1] and meta["story"]["story"] == told[1] and meta["mended"] == 1 and meta["rewrites"] == 1


def test_a_gap_that_stays_open_goes_back_to_the_writer(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [GOOD, FINE, GOOD, FINE])
    _no_pictures(monkeypatch)
    heard = iter([_gap(), _gap(), dict(_heard(), steps=[])])
    monkeypatch.setattr(listener, "hear", lambda *a, **k: next(heard))
    monkeypatch.setattr(listener, "mended", lambda title, story, *a: story.replace(".", ", which is why.", 1))
    write.write(vid)
    assert len(asked) == 4 and "can't follow it here" in asked[2] and "which is why" not in db.video(vid)["meta"]["story"]["story"]


def test_only_small_gaps_are_mended_and_only_with_whole_sentences(monkeypatch):
    lost = [{"words": w, "why": "?"} for w in ("a", "b", "c", "d")]
    assert listener.small_enough(_heard(lost=lost[:2])) and listener.small_enough(_heard(lost=lost[:1], sense=7), last=True)
    assert not listener.small_enough(_heard(lost=lost)) and not listener.small_enough(_heard()) and not listener.small_enough(None)
    assert not listener.small_enough(_heard(lost=lost[:2], others=["x", "y"])) and not listener.small_enough(_heard(sense=5)), "another problem, or nothing to point at"
    asked = []
    answer = {"edits": [{"old": "a line that isn't there", "new": "x"}, {"old": "Now the whole building's hungry, and the water cooler explodes.", "new": "Now they're hungry, and the cooler bursts."}, "junk"]}
    monkeypatch.setattr(ask, "data", lambda text, *a, **k: asked.append(text) or answer)
    got = listener.mended("T", STORY, _heard(lost=lost[:1]))
    assert got == "The smoke wakes the whole building, so you yell that it's a barbecue. Now they're hungry, and the cooler bursts." and '- "a": ?' in asked[0]
    for nothing in (None, {}, {"edits": []}, {"edits": [{"old": STORY, "new": STORY}]}, {"edits": "x"}):
        answer = nothing
        monkeypatch.setattr(ask, "data", lambda *a, **k: answer)
        assert listener.mended("T", STORY, _heard(lost=lost[:1])) is None


def test_one_spot_quoted_twice_is_one_place():
    """Cartoon 65: a story with 7.6 of 10 was thrown away, because its one surprise counted as two."""
    step = _step("She sighs and reads you the note: not connected", follows=False)
    twice = _heard(steps=[_step("you turn it up"), step], lost=[{"words": "not connected. It's a fucking ornament!", "why": "I had to guess"}], sense=8)
    assert [len(x) for x in listener.places(twice)] == [1, 0]
    assert listener.wrong(twice, last=True) == [] and listener.wrong(twice)
    two = dict(twice, lost=[{"words": "the brother freezes", "why": "why?"}])
    assert listener.wrong(two, last=True)


@pytest.mark.parametrize("a,b,same", [("the note: not connected", "not connected, it's an ornament", True), ("not connected", "She reads the note: not connected!", True), ("the dog runs", "the cat sleeps", False), ("you open the door", "the neighbor wanders in", False)])
def test_when_two_quotes_are_one_place(a, b, same):
    assert listener._same_place(a, b) is same and listener._same_place(b, a) is same
