"""Only facts about the idea are added to it (2026-12-23, Connor: keep unrelated facts out of Shorts). Every pair below
is a real one from the PC's idea list."""
import json
import urllib.parse

import pytest

from test_studio_foundation import studio_home  # noqa: F401

LIGHTNING = ("Lightning Strikes Earth 100 Times a Second? Check the Number", "count the flashes in a school day",
             ["lightning per second", "how many lightning strikes", "global lightning rate"])
SPACE = ("Space Is a One-Hour Drive Straight Up", "100 km at 100 km/h", ["Karman line", "how far is space", "edge of space"])
HORIZON = ("Your Horizon Is Only 4.7 km Away: Draw the Right Triangle", "eye height and Earth's curve",
           ["distance to horizon", "how far is the horizon", "Earth curvature"])
SOUND = ("If Sound Could Cross Space, the Sun Would Take 14 Years to Reach You", "one divide",
         ["sound from the Sun", "speed of sound", "how far is the Sun"])


def _t(idea, tid=1):
    return {"id": tid, "title": idea[0], "angle": idea[1], "keywords": json.dumps(idea[2]), "scores": {}, "sources": []}


@pytest.mark.parametrize("idea,page,fits", [
    (LIGHTNING, "Black Lightning", None), (LIGHTNING, "Lightning strike", True), (LIGHTNING, "Lightning", True),
    (SPACE, "Volkswagen Up", None), (SPACE, "Outer space", None), (HORIZON, "New Horizons", None),
    (HORIZON, "Horizon", True), (SOUND, "Interstellar (film)", False), (SOUND, "Speed of sound", True),
    (SOUND, "Sound (physics)", True), (SOUND, "Sun (band)", False),
    (("Titan's Gravity Is 1/7 of Earth's", "one divide", ["Titan gravity", "Saturn moon"]), "2019 in science", None),
    (("The Moon Will Drift About 3 Meters Away", "a couch", ["moon distance"]), "OLED", None),
    (("Do the Dead Outnumber the Living?", "one divide", ["117 billion people"]), "Democratic Party (United States)", False),
])
def test_a_page_is_judged_by_its_name(idea, page, fits):
    from studio import topics
    assert topics._name_fits(page, _t(idea)) is fits


def test_a_pages_opening_can_show_it_is_about_the_idea():
    from studio import topics
    rain = _t(("A Raindrop Hits You at About 20 mph", "", ["terminal velocity", "how fast does rain fall"]))
    core = topics._core(rain)
    assert topics._lead_fits("Drag is a force. An object at terminal velocity stops speeding up.", rain, core)
    assert not topics._lead_fits("Bob Dylan is an American singer whose songs include A Hard Rain's a-Gonna Fall.", rain, core)


def test_a_film_with_the_subjects_own_name_is_not_the_subject():
    from studio import topics
    film = "Edge of Space is a 2024 Swiss-American short film written by Jean de Meuron."
    assert topics._is_work(film, _t(SPACE))
    assert not topics._is_work(film, _t(("How Real Is This Space Film?", "", ["edge of space"])))
    assert not topics._is_work("The Karman line is a conventional definition of the edge of space.", _t(SPACE))
    assert not topics._is_work("A soap bubble is an extremely thin sheet of soapy water.", _t(SPACE))


PAGES = {
    "Black Lightning": "Black Lightning is a superhero. Black Lightning first struck in issue 1 in April 1977, on Earth-1.",
    "Lightning": "Lightning is a natural discharge.\n\n\n== Rate ==\nLightning strikes somewhere on Earth about 44 times "
                 "every second. A single bolt lasts about 30 microseconds in most storms. This article lists 12 more "
                 "kinds of lightning and lightning strikes.",
}


def _api(asked):
    def answer(url):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
        if "arxiv.org" in url:
            return '<feed xmlns="http://www.w3.org/2005/Atom"></feed>'
        if q.get("list") == "search":
            asked.append(q["srsearch"])
            return json.dumps({"query": {"search": [{"title": "Black Lightning"}, {"title": "Lightning"}]}})
        return json.dumps({"query": {"pages": {"1": {"extract": PAGES[q["titles"]]}}}})
    return answer


def _save(idea, scores="{}", facts=()):
    from studio import db, topics
    tid = db.insert("INSERT INTO topics(title, angle, keywords, fingerprint, pillar, kind, status, scores) "
                    "VALUES(?,?,?,?,?,?,?,?)", idea[0], idea[1], json.dumps(idea[2]), "fp", "Physics", "evergreen",
                    "idea", scores)
    for claim, url, title, note in facts:
        db.insert("INSERT INTO sources(topic_id, claim, url, title, verdict, note, domain, tier, http_status) "
                  "VALUES(?,?,?,?,?,?,?,?,?)", tid, claim, url, title, "reachable", note, topics.domain(url), 2, 200)
    return topics.topic(tid)


def test_the_ideas_search_words_are_looked_up_and_only_its_page_is_used(studio_home, monkeypatch):  # noqa: F811
    from studio import topics
    asked = []
    monkeypatch.setattr(topics, "API", _api(asked))
    t = _save(LIGHTNING)
    assert topics.enrich(t) == 1
    assert asked and set(asked) <= set(LIGHTNING[2])                         # never the headline
    row = topics.topic(t["id"])["sources"][0]
    assert row["claim"] == "Lightning strikes somewhere on Earth about 44 times every second."     # no "== Rate =="
    assert row["title"] == "Wikipedia: Lightning"


def _old(topics):
    return [("Lightning can be 5 km long", "https://www.nasa.gov/l", "NASA", None),
            ("Black Lightning first appeared in April 1977.", "https://en.wikipedia.org/wiki/Black_Lightning",
             "Wikipedia: Black Lightning", topics.ENRICH_NOTE)]


def test_unrelated_facts_already_added_are_hidden_and_looked_up_again(studio_home, monkeypatch):  # noqa: F811
    from studio import script, topics
    asked = []
    monkeypatch.setattr(topics, "API", _api(asked))
    t = _save(LIGHTNING, '{"enriched": 1}', _old(topics))
    assert topics.enrich(t) == 1
    for facts in (script._facts(t), script._facts(topics.topic(t["id"]))):
        assert [f["title"] for f in facts] == ["NASA", "Wikipedia: Lightning"]
    n = len(asked)
    assert topics.enrich(topics.topic(t["id"])) == 0 and len(asked) == n   # once


def test_a_script_being_worked_on_keeps_its_fact_numbers(studio_home, monkeypatch):  # noqa: F811
    from studio import db, script, topics
    monkeypatch.setattr(topics, "API", _api([]))
    t = _save(LIGHTNING, '{"enriched": 1}', _old(topics))
    vid = db.insert("INSERT INTO videos(topic_id, idem_key, state) VALUES(?,?,?)", t["id"], "k", "scripting")
    db.insert("INSERT INTO scripts(video_id, version, body) VALUES(?,1,'x')", vid)
    assert topics.enrich(t) == 0 and len(script._facts(topics.topic(t["id"]))) == 2


def test_contact_lines_and_film_trivia_are_never_facts():
    from studio import topics
    text = ("Williams, dave.williams@nasa.gov NSSDCA, Mail Code 690.1 NASA Goddard Space Flight Center, Earth. "
            "In 2014 a short film about Earth starring Olivia Colman came out. "
            "Earth moves around the Sun at 29.78 km/s on average.")
    assert topics.fact_sentences(text, {"earth"}, set(), 3, min_hits=1) == [
        "Earth moves around the Sun at 29.78 km/s on average."]


def test_an_unrelated_page_never_counts_as_a_missing_newcomer_fact(studio_home, monkeypatch):  # noqa: F811
    from studio import topics
    game = "Spacewar! is a video game from 1962. " + "Two players each steer a ship around a star. " * 20 + ("Its computer used a transistor as a switch in every circuit.")
    monkeypatch.setattr(topics, "API", lambda url: json.dumps(
        {"query": {"search": [{"title": "Spacewar!"}]}} if "list=search" in url else
        {"query": {"pages": {"1": {"extract": game}}}}))
    chip = ("28 Billion Switches in One Chip", "", ["how a transistor works", "M4 chip"])
    t = _save(chip, json.dumps({"newcomer": ["a transistor is a switch"], "enriched": 0}))
    bg = topics.background(t)
    assert bg == {"found": {}, "missing": []} and not topics.topic(t["id"])["sources"]
