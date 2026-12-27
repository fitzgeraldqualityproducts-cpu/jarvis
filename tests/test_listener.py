"""The stranger who hears a cartoon story once (builder/listener.py)."""

import pytest

from builder import ask, db, listener, write
from test_builder import FINE, GOOD, _answers, _project, fresh      # noqa: F401  (fresh: every test gets its own database)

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
