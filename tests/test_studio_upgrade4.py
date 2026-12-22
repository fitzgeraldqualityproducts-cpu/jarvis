"""Upgrade 4 (Short 117, cloud weight, 2026-12-21): one plan for all on-screen text, phrase-end captions, the finished
video's duplicate/jumbled text check, the calculation ledger, labelled 3D drawings, same-view runs and endings."""
import math

from studio import calcledger, edit, narrative, rules, screenplan, screentext, video

CAPTION = {"y": 0.66, "left": 80, "width": 850, "size": 66, "lineHeight": 1.15}
LINE_117 = "That water weighs more than 7,000 of you!"
LINES_117 = ["Could one cloud outweigh thousands of you?", "Say you weigh 150 pounds.",
             "Each cubic meter of cloud holds half a gram of water.", "A cloud a kilometer wide fills a billion of them.",
             LINE_117, "Rising warm air holds it all up.", "Did you guess that? Comment yes or no."]


# ---------- 1: one plan for every piece of text ----------

def _plan_117(value="7,000 of you", label="MORE THAN"):
    starts = [0, 2.5, 5, 8.5, 11.5, 14.6, 17, 20.9]
    pages = [{"s": 11.5, "e": 12.8, "text": "That water weighs", "words": [0, 1, 2]},
             {"s": 12.8, "e": 14.6, "text": "more than 7,000 of you!", "words": [3, 4, 5, 6, 7]}]
    huds = [None] * 7
    huds[4] = {"label": label, "value": value, "answer": True}
    return screenplan.plan(pages, CAPTION, starts, huds, {}, None, "", LINES_117)


def test_answer_card_takes_over_the_caption_that_says_its_number():
    pages, huds, _, rep = _plan_117()
    assert pages[1]["text"] == "" and pages[1]["words"]          # hidden, its timing kept
    assert pages[0]["text"] == "That water weighs"
    assert huds[4]["value"] == "7,000 of you" and huds[4]["label"] == "MORE THAN"   # reads on: "MORE THAN 7,000 of you"
    assert not rep["left"]


def test_jumbled_card_from_short_117_is_never_drawn():
    _, huds, _, rep = _plan_117(value="7,000 of you more", label="MORE THAN, IN WATER WEIGHT")
    assert huds[4] is None
    assert any("wrong order" in f for f in rep["fixes"])


def test_a_label_that_dangles_is_dropped_but_its_number_stays():
    items = screenplan.timeline([], CAPTION, [0, 2, 4], [None, {"label": "WATER IN", "value": "Half a gram"}])
    items, fixes = screenplan.resolve(items, ["Each cubic meter holds half a gram of water."])
    assert fixes and fixes[0]["do"] == "relabel"
    assert screenplan.dangling("MORE THAN, IN") and not screenplan.dangling("MORE THAN 7,000 of you")


def test_a_diagram_that_runs_into_the_caption_moves_up_or_steps_aside():
    starts = [0, 2, 4]
    pages = [{"s": 2, "e": 4, "text": "a caption long enough to wrap onto a second line here", "words": [0]}]
    low = {1: {"kind": "count", "x": 80, "y": 900, "w": 850, "h": 330, "label": "laps", "value": "5"}}
    _, _, ovs, rep = screenplan.plan(pages, CAPTION, starts, [None, None], low, None, "", [])
    assert ovs[1]["y"] < 900 and not rep["left"]
    huge = {1: {"kind": "count", "x": 80, "y": 220, "w": 850, "h": 1000, "label": "laps", "value": "5"}}
    _, _, ovs, rep = screenplan.plan(pages, CAPTION, starts, [None, None], huge, None, "", [])
    assert 1 not in ovs


def test_one_supporting_graphic_at_a_time():
    starts = [0, 2, 4]
    huds = [None, {"label": "LAPS", "value": "5 laps"}]
    ovs = {1: {"kind": "count", "x": 80, "y": 570, "w": 850, "h": 500, "label": "laps", "value": "5"}}
    _, huds2, ovs2, rep = screenplan.plan([], CAPTION, starts, huds, ovs, None, "", ["It runs 5 laps."])
    assert huds2[1] is None and 1 in ovs2 and not rep["left"]


def test_problems_flags_an_unresolved_clash():
    items = screenplan.timeline([{"s": 0, "e": 2, "text": "than 7,000 of you!", "words": [0]}], CAPTION, [0, 2],
                                [{"label": "", "value": "7,000 of you more", "answer": True}])
    left = screenplan.problems(items, [LINE_117])
    assert any("same number" in p for p in left) and any("phrase" in p for p in left)


def _drawn(pages, huds, ovs):
    """What the video check reads: each caption, and each graphic with its label."""
    out = [p["text"] for p in pages if p["text"]]
    out += [f"{h.get('label', '')} {h.get('value', '')}" for h in huds if h]
    return out + [t for o in ovs.values() for t in (o.get("label", ""), o.get("value", ""))]


def test_a_counter_or_diagram_never_repeats_the_caption_beside_it():
    # Short 94: the label goes, the number hold stays
    pages = [{"s": 0, "e": 3, "text": "a second to 25,", "words": [0]}]
    huds = [{"label": "IN 25 SECONDS, PLANET-WIDE", "value": "1,100 flashes"}]
    pages, huds, ovs, rep = screenplan.plan(pages, CAPTION, [0, 3], huds, {}, None, "", [])
    assert huds[0]["value"] == "1,100 flashes" and not huds[0]["label"] and pages[0]["text"] and not rep["left"]
    # Short 94's opening: the question in big letters says 25 itself, so no counter over it
    _, huds, _, _ = screenplan.plan([], CAPTION, [0, 3], [{"label": "COUNT ALONG OUT LOUD", "value": "25 seconds"}], {},
                                    None, "Count to 25... how many times does lightning flash?", [])
    assert huds[0] is None
    # Short 85: a diagram's label; the diagram itself stays
    ov = {1: {"kind": "measure", "x": 80, "y": 560, "w": 850, "h": 380, "label": "sound: 761 miles an hour",
              "value": "93,000,000 miles"}}
    pages = [{"s": 2, "e": 5, "text": "Sound travels at 761 miles an hour", "words": [0]}]
    pages, _, ovs, rep = screenplan.plan(pages, CAPTION, [0, 2, 5], [None, None], ov, None, "", [])
    assert ovs[1]["value"] == "93,000,000 miles" and not ovs[1]["label"] and pages[0]["text"] and not rep["left"]


def test_a_wordy_number_shows_once():
    pages = [{"s": 0, "e": 3, "text": "about 44 flashes every second", "words": [0]}]
    p2, huds, _, rep = screenplan.plan(pages, CAPTION, [0, 3], [{"label": "", "value": "44 flashes per second"}], {},
                                       None, "", [])
    assert huds[0] is None and p2[0]["text"] and not rep["left"]
    ov = {0: {"kind": "count", "x": 80, "y": 560, "w": 850, "h": 380, "label": "", "value": "44 flashes per second"}}
    p2, _, ovs, rep = screenplan.plan(pages, CAPTION, [0, 3], [None], ov, None, "", [])
    assert 0 in ovs and p2[0]["text"] == "" and p2[0]["words"] and not rep["left"]


def test_what_the_plan_lets_through_the_video_check_accepts():
    for label, value in (("COUNT ALONG", "25 seconds"), ("", "25 times a day"), ("ONE LAP", "25"), ("IN 25 DAYS", "7 laps")):
        pages = [{"s": 0, "e": 3, "text": "it takes 25 days or 7 laps", "words": [0]}]
        pages, huds, ovs, rep = screenplan.plan(pages, CAPTION, [0, 3], [{"label": label, "value": value}], {}, None, "", [])
        shown = _drawn(pages, huds, ovs)
        assert not any(screenplan.twice(a, b) for i, a in enumerate(shown) for b in shown[i + 1:]), shown
        assert not rep["left"]


def test_a_blink_of_overlap_keeps_the_label():
    pages = [{"s": 0, "e": 2.1, "text": "a second to 25,", "words": [0]}]
    _, huds, _, _ = screenplan.plan(pages, CAPTION, [0, 2, 5], [None, {"label": "IN 25 SECONDS TOTAL", "value": "9"}], {},
                                    None, "", [])
    assert huds[1]["label"]


# ---------- 2: captions break where the phrase ends ----------

def _groups(sentence):
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    f = video._black(video.BOLD_CAPTION["size"])
    ws = [{"w": w} for w in sentence.split()]
    return [" ".join(ws[i]["w"] for i in g) for g in video._even_groups(d, f, ws, list(range(len(ws))))]


def test_captions_never_split_more_than_or_a_number_from_its_word():
    assert _groups(LINE_117) == ["That water weighs", "more than 7,000 of you!"]
    for g in _groups("Each cubic meter of cloud holds half a gram of water."):
        assert not screenplan.dangling(g)
    assert screenplan.break_cost("more", "than") == 6 and screenplan.break_cost("water.", "It") == 0


# ---------- 3: the finished video's text, read back ----------

def _rows(t, lines):
    return [{"t": t, "text": x, "box": b, "score": 0.99} for x, b in lines]


SEEN_117 = {13.0: _rows(13.0, [("MORE THAN, IN WATER WEIGHT", (82, 268, 877, 320)), ("7,000 of you", (69, 317, 759, 464)),
                               ("more", (85, 455, 366, 530)), ("than 7,000 of you!", (116, 1216, 888, 1327))]),
            20.0: _rows(20.0, [("7,000 of you", (161, 531, 921, 721)), ("more", (386, 685, 694, 770)),
                               ("Did you guess that?", (173, 815, 908, 913)), ("Comment yes or no.", (169, 893, 912, 992))])}


def test_video_check_catches_short_117_duplicate_and_jumbled_text():
    found = screentext.blocks_problems(SEEN_117, screentext.sentences(*LINES_117))
    assert any("wrong order" in k for k in found)
    assert any("same number twice" in k for k in found)


def test_video_check_lets_a_number_hold_beside_its_caption():
    ok = {3.0: _rows(3.0, [("150 lb", (90, 280, 400, 380)), ("Say you weigh 150 pounds.", (120, 1216, 880, 1330))]),
          5.0: _rows(5.0, [("WATER IN 1 CUBIC METER", (90, 270, 700, 320)), ("Half a gram", (90, 330, 640, 430)),
                           ("Each cubic meter of cloud holds", (110, 1216, 890, 1330))])}
    assert screentext.blocks_problems(ok, screentext.sentences(*LINES_117)) == {}


def test_check_blocks_the_jumbled_card_when_it_holds_two_samples():
    rows = [dict(r, t=t) for t in (12.5, 13.0) for r in SEEN_117[13.0]]
    res = screentext.check("unused.mp4", LINES_117 + ["7,000 of you more", "MORE THAN, IN WATER WEIGHT"], seen=rows,
                           reader=lambda p: [], spoken=screentext.sentences(*LINES_117))
    assert any("wrong order" in b for b in res["block"])


# ---------- 4: the calculation ledger (cloud regression) ----------

CLOUD = {"question": "how heavy is the water in one cloud", "premise": "water droplets in a puffy cloud",
         "assumptions": [{"what": "the cloud is a cube 1 km on each side", "why": "a round size"},
                         {"what": "a person weighs 150 lb", "why": "a typical adult"}],
         "quantities": [{"name": "w", "means": "water content of a cumulus cloud", "value": 0.5, "unit": "g/m^3",
                         "from": "F1"},
                        {"name": "V", "means": "cloud volume", "value": 1e9, "unit": "m^3", "from": "calc"},
                        {"name": "p", "means": "one person's weight", "value": 150, "unit": "lb", "from": "example"}],
         "formula": {"expr": "w*V/p"}, "result": {"value": 7349, "unit": ""}, "answer": "more than 7,000 people"}


def test_cloud_numbers_recalculate_independently():
    kg = dict(CLOUD, formula={"expr": "w*V"}, result={"value": 500000, "unit": "kg"})
    lb = dict(CLOUD, formula={"expr": "w*V"}, result={"value": 1.1e6, "unit": "lb"})
    assert math.isclose(calcledger.rerun(kg)[0], 500000, rel_tol=1e-6)
    assert math.isclose(calcledger.rerun(lb)[0], 1.1023e6, rel_tol=1e-3)
    people, ok, _ = calcledger.rerun(CLOUD)
    assert ok and 7300 <= people <= 7400
    led = calcledger.ledger(CLOUD, LINES_117, [{"url": "https://www.usgs.gov/water-science-school/science/how-much-does-a-cloud-weigh"}])
    res = led[-1]
    assert res["status"] == "verified" and res["inputs"] == ["w", "V", "p"] and len(res["assumptions"]) == 2
    assert led[0]["source"].startswith("https://www.usgs.gov") and res["line"] == 5    # "more than 7,000" rounds 7,349


def test_wrong_result_or_units_is_a_mismatch():
    bad = dict(CLOUD, result={"value": 70000, "unit": ""})
    assert calcledger.ledger(bad, LINES_117)[-1]["status"] == "mismatch"
    wrong_dims = dict(CLOUD, result={"value": 7349, "unit": "m"})
    assert calcledger.ledger(wrong_dims, LINES_117)[-1]["status"] == "mismatch"


def test_a_width_alone_is_not_a_volume():
    issues = calcledger.check({"model": CLOUD, "lines": [{"text": t} for t in LINES_117]})
    shape = [i for i in issues if i["kind"] == "shape"]
    assert shape and shape[0]["hard"] and shape[0]["line"] == 4
    assert any(i["kind"] == "typical" and not i["hard"] for i in issues)
    fixed = list(LINES_117)
    fixed[2] = "A typical puffy cloud holds about half a gram of water per cubic meter."
    fixed[3] = "Picture a cube of cloud a kilometer on each side: that's a billion cubic meters."
    assert calcledger.check({"model": CLOUD, "lines": [{"text": t} for t in fixed]}) == []


def test_shape_gap_is_fixed_for_free_and_noted_in_loose_mode():
    from studio import strictness
    assert "shape" not in strictness.STORY_KINDS_STRICT              # Connor's loose rules stay as they are
    res = narrative.evaluate({"lines": [{"text": t} for t in LINES_117], "model": CLOUD})
    assert any("one size" in a for a in res["advice"]) or any(i["kind"] == "shape" for i in res["issues"])
    draft = {"lines": [{"text": t} for t in LINES_117], "model": CLOUD}
    fixed = calcledger.repair(draft)
    assert fixed and draft["lines"][3]["text"] == "A cloud a kilometer on each side fills a billion of them."
    assert not calcledger.shape_check(CLOUD, draft["lines"])


# ---------- 5: drawings ----------

def test_cube_shows_its_volume_only_when_said():
    assert edit.cube_volume("1 km") == (1e9, "1 billion m³")
    said, _ = rules.heard_only("Picture a cube of cloud a kilometer on each side: a billion cubic meters.",
                               {"type": "shape", "shape": "cube", "side": "1 km", "label": "cloud", "value": ""})
    assert said.get("volume") == "1 billion m³" and edit.overlay(said)["volume"] == "1 billion m³"
    quiet, _ = rules.heard_only("Picture a cube of cloud a kilometer on each side.",
                                {"type": "shape", "shape": "cube", "side": "1 km", "label": "cloud", "value": ""})
    assert quiet["type"] == "shape" and "volume" not in quiet


def test_inside_and_held_up_drawings():
    sc, _ = rules.heard_only("A typical puffy cloud holds about half a gram of water per cubic meter.",
                             {"type": "inside", "side": "1 m", "label": "water droplets", "value": "half a gram"})
    ov = edit.overlay(sc)
    assert ov["kind"] == "inside" and ov["value"] == "half a gram" and ov["h"] == edit.BIG_BOX["h"]
    f = edit.overlay({"type": "forces", "pull": "gravity", "push": "rising air", "held": True,
                      "fall": "big drops fall as rain"})
    assert f["held"] and f["fall"] == "big drops fall as rain"
    assert "inside" in rules.DIAGRAMS and "inside" in video.DEMO_TYPES


# ---------- 6: the picture chain ----------

def test_three_same_view_pictures_in_a_row_get_new_views():
    clouds = [{"type": "picture", "art": "a towering white cumulus cloud over green fields"} for _ in range(4)]
    assert video.same_view_runs(clouds) == [2, 3]
    out = video.vary_views(clouds)
    assert out[0]["art"] == clouds[0]["art"] and out[2]["art"] != out[3]["art"]
    mixed = clouds[:2] + [{"type": "inside", "side": "1 m", "label": "droplets"}] + clouds[2:]
    assert video.same_view_runs(mixed) == []


# ---------- 7: endings ----------

def test_generic_endings_fail_and_an_answer_ending_passes():
    assert rules.cta_problems("Comment yes or no.")
    assert rules.cta_problems("Did you guess that?")
    land = "So that fluffy cloud carries over 7,000 people's worth of water."
    assert rules.cta_type(land) == "loop" and rules.cta_problems(land) == []
    assert rules.cta_problems("Would you have guessed a cloud outweighs 7,000 people?") == []
    assert rules.cta_problems("Would you have guessed that many? Comment yes or no.")


# ---------- Short 118 (Voyager 1) bugs ----------

def test_a_number_in_a_name_is_not_a_quantity():
    assert screenplan.numbers("Voyager 1 messages take") == set()
    assert screenplan.numbers("ONE-WAY MESSAGE TIME 1 d") == {"1"}
    assert screenplan.numbers("Apollo 11 landed 1 day later") == {"1"}
    assert screenplan.numbers("Day 1 begins") == {"1"}
    seen = {9.5: _rows(9.5, [("ONE-WAY MESSAGE TIME 1 d", (82, 268, 877, 320)),
                              ("Voyager 1 messages take", (116, 1216, 888, 1327))])}
    assert screentext.blocks_problems(seen, ["Voyager 1 messages take a day."]) == {}


def test_a_diagram_number_pops_when_the_voice_says_it():
    words = [{"w": w, "s": 9.3 + 0.3 * i} for i, w in enumerate(
        "Sunlight takes about eight and a third minutes to reach you, so Voyager is 173 times farther".split())]
    ov = {"kind": "equation", "terms": ["1 day", "÷", "8⅓ min"], "right": "173"}
    at = screenplan.value_time(ov, words, 9.3, 15.0)
    assert at is not None and 3.5 < at < 4.5
    assert screenplan.value_time({"kind": "count", "value": "5"}, words, 9.3, 15.0) is None


def test_a_counter_waits_until_the_voice_says_its_number():
    said = "Tap your desk once a second to 25 and Earth has flashed eleven hundred times".split()
    words = [{"w": w, "s": 10 + 0.4 * i} for i, w in enumerate(said)]
    hud = {"value": "1,100 flashes", "num": 1100, "from": 1100}
    starts = [0, 10, 17]
    out = screenplan.wait_for_voice([dict(hud), dict(hud)], words, starts)
    at = out[1]["textAt"]
    assert "textAt" not in out[0] and at == round(0.4 * said.index("eleven") - screenplan.SAID_LEAD, 3)
    cues = {c["kind"]: c["t"] for c in edit.cues(starts, ["hook", "payoff"], out, words)}
    assert cues["pop"] == cues["payoff"] == round(10 + at + 0.05, 3)                # its sound lands with it
    # said right away, not said at all, or only carried over: as before. Said at the very end: still readable
    for h, st in (({"value": "25 taps"}, [0, 12.6, 17]), ({"value": "9 volts"}, starts), (dict(hud, carried=True), starts)):
        assert "textAt" not in screenplan.wait_for_voice([None, h], words, st)[1]
    assert screenplan.wait_for_voice([None, hud], words, [0, 10, 15.5])[1]["textAt"] == round(5.5 - screenplan.MIN_SHOWN, 3)
    items = screenplan.timeline([], CAPTION, starts, out)
    assert [i["s"] for i in items if i["scene"] == 1] == [10 + at]                  # the plan knows when it comes in


def test_real_photo_is_judged_by_its_name_not_the_long_description(monkeypatch, tmp_path):
    from studio import art
    monkeypatch.setattr(art, "fit_on", lambda: True)
    seen = []

    def clip(ims, texts):
        seen.append(list(texts))
        return [[0.24 if t.startswith("a photo of") else 0.12 for t in texts] for _ in ims]
    monkeypatch.setattr(art, "CLIP_SCORE", clip)
    sc = {"real": "Voyager 1", "art": "the Voyager 1 probe in deep space",
          "picture": {"thing": "Voyager 1 probe", "doing": "drifting", "where": "far beyond Neptune, deep black space",
                      "light": "faint sunlight"}}
    got = video._photos_that_fit([sc], {0: (tmp_path / "p.png", {})})
    assert 0 in got and seen[0][0] == "a photo of Voyager 1" and "Neptune" not in " ".join(seen[0])


def test_a_blue_ultraviolet_sun_is_not_natural_but_a_blue_neptune_is(tmp_path):
    from PIL import Image
    from studio import space
    blue, warm = tmp_path / "uv.png", tmp_path / "sun.png"
    Image.new("RGB", (64, 64), (40, 80, 220)).save(blue)
    Image.new("RGB", (64, 64), (250, 190, 60)).save(warm)
    assert not space.natural(blue, "sun") and space.natural(warm, "sun") and space.natural(blue, "neptune")


def test_the_opening_picture_is_not_lent_while_others_are_left(monkeypatch, tmp_path):
    from studio import art
    picked = []
    monkeypatch.setattr(art, "stand_in_index", lambda scenes, pool, k: (picked.append(sorted(pool)), min(pool))[1])
    monkeypatch.setattr(art, "reframe", lambda src, out, k: out)
    raws = {0: "launch.png", 1: "a.png", 2: "b.png", 3: "bad.png"}
    how = {}
    video._stand_ins([{}] * 4, raws, {}, [3], how, tmp_path)
    assert picked == [[1, 2]] and how[3].startswith("a nearby")
