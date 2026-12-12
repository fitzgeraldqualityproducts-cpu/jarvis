"""Connor, 2026-12-04, on the Dimorphos sample: "the story isnt very easy to follow and the visuals were off"."""
import json

from studio import narrative, script, video
from test_studio_foundation import studio_home  # noqa: F401

DIMORPHOS = ["A moon 56 pixels wide?",
             "NASA's DART spacecraft crashed into Dimorphos, a small moon of Didymos, on purpose in 2022, leaving a crater.",
             "ESA's Hera probe photographed them: 2.7 meters per pixel.", "Call each pixel one cross-stitch.",
             "How many stitches make a moon?", "Dimorphos is 151 meters wide. Divide by 2.7.",
             "About 56 stitches, crater included.", "Comment 56 if you'd stitch this moon."]
PLAIN = ["This moon is only 56 dots wide. Why?", "A space probe photographed a moon called Dimorphos.",
         "Each dot in the photo covers 2.7 meters.", "The moon is just 151 meters across.", "So how many dots is that?",
         "Divide 151 by 2.7.", "About 56 dots: a whole moon, smaller than an app icon.", "Comment how many you guessed."]


def L(texts):
    return [{"text": t} for t in texts]


def test_too_many_new_names_and_a_made_up_unit_stop_the_script():
    got = {i["kind"]: i for i in narrative.one_listen(L(DIMORPHOS))}
    assert got["names"]["hard"] and set(narrative.new_names(L(DIMORPHOS))) == {"dart", "dimorphos", "didymos", "esa", "hera"}
    assert got["stand_in"]["hard"] and got["stand_in"]["line"] == 4
    hard = narrative.evaluate({"lines": L(DIMORPHOS)})["hard"]
    assert any("names a viewer won't know" in h for h in hard) and any("renames the real unit" in h for h in hard)


def test_a_plain_telling_of_the_same_story_passes():
    assert narrative.one_listen(L(PLAIN)) == []
    assert narrative.one_listen(L(["The Moon is drifting from Earth.", "Mount Everest is 8.8 km tall.",
                                   "Say the car is 4.5 m long.", "Make each one a rung you climb."])) == []


def test_three_names_are_only_a_note():
    out = narrative.one_listen(L(["Meet Hera and Dimorphos.", "They fly with Juventas now."]))
    assert [i["hard"] for i in out] == [False]


def test_the_checker_rates_one_listen():
    assert "one_listen" in narrative.REVIEW_ASK and "one_listen" in narrative.REVIEW_SHAPE
    lines = L(PLAIN)
    bad, parts = narrative.judged({"one_listen": 4, "one_listen_fix": "Drop the second moon."}, lines)
    assert bad[0]["hard"] and "Drop the second moon." in bad[0]["text"] and parts["listen"] == 0.4
    assert [i["hard"] for i in narrative.judged({"one_listen": 7}, lines)[0]] == [True]
    assert [i["hard"] for i in narrative.judged({"one_listen": 8}, lines)[0]] == [False]
    assert narrative.judged({"one_listen": 9}, lines)[0] == [] and narrative.judged({}, lines) == ([], {})


MOONS = ["a small grey boulder-covered moon, bright on one side, hard light edge against black sky",
         "a small grey moon beside a larger grey asteroid in dark space",
         "a small boxy white spacecraft with two dark solar wings drifting near two grey asteroids",
         "a grey boulder-strewn moon surface lit from the side with long shadows",
         "a whole small grey oval moon lit on one side in dark space",
         "a small grey moon beside a much larger grey asteroid, dark space below",
         "a whole small grey moon with a bowl-shaped crater on its lit side",
         "a small grey rocky moon bright on one side against black starry sky"]
VARIED = ["a small grey moon, hard light edge", "a boxy spacecraft about to hit a rocky surface, dust flying",
          "a white probe with two solar wings", "close boulders seen straight down", "a football stadium seen from above",
          "a crater rim with fallen rocks", "a stone pyramid in a desert", "a tiny speck among stars"]


def scenes(arts):
    return [{"type": "headline", "text": "Hello there", "art": a} for a in arts]


def test_repeated_pictures_are_spotted():
    assert len(video.alike(scenes(MOONS))) >= 4 and video.alike(scenes(VARIED)) == []


def _plan(monkeypatch, answers):
    from studio import claude
    asked = []

    def ask(prompt, **kw):
        asked.append(prompt)
        a = answers[min(len(asked), len(answers)) - 1]
        if isinstance(a, Exception):
            raise a
        return {"subject": "a small moon", "look": "a grey rubble moon beside a larger asteroid", "scenes": scenes(a)}

    monkeypatch.setattr(claude, "ask_json", ask)
    monkeypatch.setattr(video, "storyboard_on", lambda: True)
    monkeypatch.setattr(video, "local_plan_on", lambda: False)
    row = {"structure": json.dumps({"lines": L(PLAIN)}), "hook": PLAIN[0]}
    return video.plan(row), asked


def test_a_plan_of_one_picture_over_and_over_is_asked_for_once_more(monkeypatch):
    out, asked = _plan(monkeypatch, [MOONS, VARIED])
    assert len(asked) == 2 and "dust flying" in out[1]["art"]
    assert len(_plan(monkeypatch, [MOONS, MOONS])[1]) == 2          # never a third time
    assert len(_plan(monkeypatch, [VARIED])[1]) == 1                # a good plan costs nothing extra


def test_the_first_plan_stays_when_the_second_fails(monkeypatch):
    from studio.jobs import QuotaWait
    out, asked = _plan(monkeypatch, [MOONS, QuotaWait("out of calls", 0)])
    assert len(asked) == 2 and "asteroid" in out[1]["art"]


def test_the_fixed_look_is_only_the_subject_and_only_where_it_is_the_subject():
    words, look = video._hero({"subject": "Dimorphos, a small moon",
                               "look": "a grey rubble-pile moon covered in boulders, beside a larger grey asteroid"})
    assert look == "a grey rubble-pile moon covered in boulders" and "small" not in words
    assert video._shows({"art": MOONS[0]}, words)
    assert not video._shows({"art": "a small boxy spacecraft drifting near a grey moon"}, words)


def test_gravity_named_in_words_counts_as_said():
    model = {"quantities": [{"name": "g", "means": "standard acceleration of gravity", "value": 9.807, "unit": "m/s^2",
                             "from": "standard"}]}
    lines = [{"text": "Why is rain so slow?", "beat": "hook"},
             {"text": "No air: gravity's pull gives 140 meters per second.", "beat": "math", "uses": ["g"]}]
    assert not [i for i in narrative.storyboard_check(lines, model) if i["kind"] == "too_late"]
    lines[1] = dict(lines[1], text="No air: it would hit at 140 meters per second.")
    # rule clean-up (2026-12-12): a constant never said is hidden maths now, not a stop
    assert not [i for i in narrative.storyboard_check(lines, model) if i["kind"] == "too_late"]


def test_the_code_built_ending_is_higher_or_lower_not_which_shocked_you():
    from studio import rules
    c = rules.build_cta([{"text": "Earth spins 1,670 km an hour?", "beat": "hook"},
                         {"text": "That's 40,000 km every day.", "beat": "payoff"}, {"text": "x", "beat": "loop"}])
    assert "shocked" not in c and rules.cta_type(c) == "overunder" and rules.cta_problems(c) == []   # 12th directive
    assert "\"354 hours\" is five words" in open(script.__file__, encoding="utf-8").read()


AMAZON = ["Ocean drain: how long?", "Run the Amazon backwards: it pulls water out.",
          "It moves roughly 200,000 cubic meters a second: over ten Mississippis.",
          "Ocean: 1.335 billion cubic kilometers, or 1.335 quintillion cubic meters.", "Now divide.",
          "Ocean over flow: 6.7 trillion seconds. Each year is 31.5 million.", "About 210,000 years, give or take.",
          "Part 2: Amazons per year?"]


def test_more_than_three_spoken_numbers_stop_the_script():
    """Connor, 2026-12-06, on the Amazon sample: "not easy to follow" (5 numbers said out loud)."""
    lines = [{"text": t, "beat": "loop" if i == len(AMAZON) - 1 else "setup"} for i, t in enumerate(AMAZON)]
    assert narrative.spoken_numbers(lines) == ["200000", "1.335", "6.7", "31.5", "210000"]
    assert any("5 numbers said out loud" in h for h in narrative.evaluate({"lines": lines})["hard"])
    ok = [{"text": t} for t in ("How heavy is a cloud?", "In 2015 we measured one: 500 tonnes.", "That's 100 elephants.",
                                "Comment 500 if you guessed less.")]
    assert len(narrative.spoken_numbers(ok)) == 2             # the year and the CTA line don't count


def test_ideas_must_be_simple_and_fun(studio_home):  # noqa: F811
    from studio import db, topics
    r = {"relevance": 8, "interest": 8, "curiosity": 8, "value": 8, "novelty": 8, "feasibility": 8, "story": 8,
         "originality": 8, "copyright_risk": 0, "fun": 3, "steps": 1}
    c = {"_checked": [{"url": "https://a.gov/x", "tier": 3, "http_status": 200},
                      {"url": "https://b.gov/y", "tier": 3, "http_status": 200}]}
    f = topics.score_one(r, 10.0)[1]
    assert any("not simple or fun" in w for w in topics.gate(c, r, 10.0, f))
    r2 = dict(r, fun=8, steps=2)
    assert any("chain of 2" in w for w in topics.gate(c, r2, 10.0, topics.score_one(r2, 10.0)[1]))
    assert topics.gate(c, dict(r2, steps=1), 10.0, topics.score_one(dict(r2, steps=1), 10.0)[1]) == []
    now = 1.8e9
    for title, steps in (("Two-step idea", 2), ("One-step idea", 1), ("Unrated idea", None)):
        db.insert("INSERT INTO topics(title, fingerprint, status, score, scores, discovered, updated) VALUES(?,?,?,?,?,?,?)",
                  title, title, "idea", 70, json.dumps({} if steps is None else {"steps": steps}), now, now)
    assert {t["title"] for t in topics.pool(now)} >= {"One-step idea", "Unrated idea"}
    assert "Two-step idea" not in {t["title"] for t in topics.pool(now)}


def test_a_unit_change_is_not_a_calculation_step(monkeypatch):
    from studio import claude, topics
    seen = []
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), "{}")[1])
    topics.rate([{"title": "x", "angle": "y", "facts": []}])
    assert "A unit change" in seen[-1] and "is NOT a step" in seen[-1]


def test_a_really_fun_idea_may_be_a_familiar_question():
    from studio import topics
    c = {"_checked": [{"url": "https://a.gov/x", "tier": 3, "http_status": 200},
                      {"url": "https://b.gov/y", "tier": 3, "http_status": 200}]}
    base = {"relevance": 8, "interest": 8, "curiosity": 8, "value": 8, "novelty": 8, "feasibility": 8, "story": 8,
            "copyright_risk": 0, "steps": 1}

    def why(**r):
        r = dict(base, **r)
        return topics.gate(c, r, 10.0, topics.score_one(r, 10.0)[1])
    assert why(originality=5, fun=8) == []
    assert why(originality=5, fun=7) == []                  # 5 is the bar for every idea now (2026-12-08)
    assert any("too ordinary" in w for w in why(originality=4, fun=10))
    assert topics.original_bar(None) == topics.ORIGINAL_AT == 5 and topics.original_bar(10) == 5


def test_a_sourced_answer_needs_no_inputs_said_aloud():
    """Connor, 2026-12-07: "yes" to saying the sourced answer, with the working on screen."""
    model = {"quantities": [{"name": "load", "means": "crushing load of one brick", "value": 4240, "unit": "N",
                             "from": "F2"},
                            {"name": "m", "means": "one brick's mass", "value": 1.152, "unit": "g", "from": "F3"},
                            {"name": "ceiling", "means": "a ceiling's height", "value": 2.5, "unit": "m",
                             "from": "example"}]}
    lines = [{"text": "How tall can a LEGO tower get?", "beat": "hook"},
             {"text": "Engineers crushed one brick: a tower 3.5 km high would do it.", "beat": "payoff",
              "uses": ["load", "m"]}]
    issues = narrative.storyboard_check(lines, model) + narrative.model_check(model, lines)
    assert not [i for i in issues if i["kind"] in ("too_late", "assumption") and "brick" in i["text"]]
    assert [i for i in narrative.model_check(model, lines) if i["kind"] == "assumption" and "ceiling" in i["text"]]
    assert narrative.sourced_input({"from": "F2, F3"}) and not narrative.sourced_input({"from": "example"})
    assert "sourced finding" in narrative.REVIEW_ASK


def test_comparisons_may_use_well_known_references():
    assert any("Burj Khalifa" in w for w in script.WELL_KNOWN)
    assert any("122" in w for w in script.WELL_KNOWN)                  # "longer than anyone has ever lived"
    src = open(script.__file__, encoding="utf-8").read()
    assert src.count("{WELL_KNOWN_TXT}") == 3 and "SAY THE SOURCED ANSWER" in src


def test_a_well_known_reference_in_the_working_needs_no_number_said():
    """LEGO-tower test (2026-12-07): "as tall as 10 Eiffel Towers" was stopped because 330 m was never said."""
    from studio import narrative
    eiffel = {"name": "h_eiffel", "means": "Eiffel Tower height", "value": 330, "unit": "m", "from": "standard"}
    assert narrative.well_known_input(eiffel)
    assert narrative.well_known_input(dict(eiffel, value=1083, unit="ft"))
    assert not narrative.well_known_input(dict(eiffel, value=250))                 # not the real height
    assert not narrative.well_known_input({"name": "brick", "means": "brick height", "value": 330, "unit": "m"})
    model = {"question": "q", "premise": "p", "answer": "a",
             "quantities": [eiffel, {"name": "stack", "means": "stack height", "value": 3500, "unit": "m",
                                     "from": "F1"}]}
    lines = [{"text": "One brick holds 950 pounds.", "uses": []},
             {"text": "So the stack could reach as tall as ten Eiffel Towers.", "uses": ["h_eiffel"]}]
    assert not [p for p in narrative.model_check(model, lines) if p["hard"] and "Eiffel" in p["text"]]


def test_gravity_used_only_to_turn_a_sourced_force_into_a_weight_needs_no_number_said():
    """LEGO-tower test 2 (2026-12-07): 4,240 N / 9.81 = 432 kg stopped the script because 9.81 was never said."""
    from studio import narrative
    g = {"name": "g", "means": "gravity", "value": 9.81, "unit": "m/s^2", "from": "standard"}
    force = {"name": "F", "means": "brick crush load", "value": 4240, "unit": "N", "from": "F2"}
    mass = {"name": "m", "means": "brick weight", "value": 1.152, "unit": "g", "from": "F1"}
    assert narrative.weight_conversion(g, [g, force, mass])
    assert not narrative.weight_conversion(g, [g, mass])                   # a fall or a jump: gravity is a step
    model = {"question": "q", "premise": "p", "answer": "a", "quantities": [g, force, mass],
             "formula": {"expr": "F/g/(m/1000)"}}
    lines = [{"text": "One brick can hold 432 kilograms before it cracks.", "uses": ["F", "g"]},
             {"text": "That's a stack 3.5 kilometers tall.", "uses": ["m"]}]
    assert not [p for p in narrative.model_check(model, lines) if p["hard"] and "gravity" in p["text"]]
    assert not [p for p in narrative.storyboard_check(lines, model) if p["hard"] and "gravity" in p["text"]]


def test_a_formula_in_two_steps_is_judged_by_its_last_step():
    """Saturn test (2026-12-09): "f_below = rho_s / rho_w; f_above = 1 - f_below" was compared with f_below's
    0.687 instead of the answer, 31 percent above water, and stopped a correct script three times."""
    from studio import narrative
    model = {"question": "Would Saturn float?", "premise": "a solid ball of Saturn's density in water",
             "answer": "yes, about a third above water",
             "quantities": [{"name": "rho_s", "means": "Saturn's mean density", "value": 687, "unit": "kg/m³", "from": "F1"},
                            {"name": "rho_w", "means": "density of water", "value": 1000, "unit": "kg/m³", "from": "F2"},
                            {"name": "f_below", "means": "share under water", "value": 0.687, "unit": "fraction",
                             "from": "calc"},
                            {"name": "f_above", "means": "share above water", "value": 0.313, "unit": "fraction",
                             "from": "calc"}],
             "formula": {"expr": "f_below = rho_s / rho_w; f_above = 1 - f_below"},
             "result": {"value": 31, "unit": "percent of its volume above the water line"}}
    lines = [{"text": "Would Saturn float in your bathtub?", "beat": "hook"},
             {"text": "Saturn is 687 kilograms per cubic meter. Water is 1,000.", "beat": "setup"},
             {"text": "It floats, with 31 percent above the water.", "beat": "payoff"}]
    out = narrative.model_check(model, lines)
    assert not [o for o in out if o["kind"] == "model_result"], out
    assert narrative.last_step("a = b * 2;\n c = a + 1") == "c = a + 1"
    wrong = dict(model, quantities=model["quantities"][:3] + [dict(model["quantities"][3], value=0.5)])
    assert any(o["kind"] == "model_result" for o in narrative.model_check(wrong, lines))
