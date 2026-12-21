"""What the picture model actually reads (2026-12-21): prompts fit CLIP's 75 tokens in order of importance, people
are allowed on the "don't draw" list only when the picture isn't about them, the planner's richer picture form,
framing per shot, and the writer's "visual" notes naming real things or the diagrams the studio draws."""
from studio import art, config, video


def _cfg(monkeypatch, **kw):
    base = {"photo_real": True, "art_model": "realvis"}
    base.update(kw)
    monkeypatch.setattr(config, "general", lambda: base)


ISS = {"art": "the International Space Station crossing the dark side of Earth",
       "look": "a long silver truss with eight wide golden solar-panel wings and white modules in the middle",
       "world": "low Earth orbit, black starry sky, no ground", "type": "headline"}


def test_long_prompt_keeps_protections_and_fits(monkeypatch):
    _cfg(monkeypatch)
    raw = art.prompt(dict(ISS, art="the whole round Earth seen from high orbit at dawn"), "x", look="hud")
    assert art.clip_tokens(raw) > art.PROMPT_BUDGET          # the old prompt was longer than the model reads
    p = art._job([{"prompt": raw, "seed": 1}])["images"][0]["prompt"]
    assert art.clip_tokens(p) <= art.PROMPT_BUDGET + 12
    assert p.startswith("the whole round Earth seen from high orbit at dawn")
    assert art.ROUND_TAIL in p                              # the protection is kept, before the style
    assert p.index(art.ROUND_TAIL) < p.index("photorealistic photograph")
    assert art.NO_LOGOS not in p and art.NO_PEOPLE not in p  # RealVis's "don't draw" list already has them


def test_turbo_keeps_no_text_words_when_they_fit(monkeypatch):
    _cfg(monkeypatch, art_model="turbo")
    p, people = art.fit_prompt("a raindrop falling past a window, photorealistic photograph, sharp focus, no text, "
                               + art.NO_LOGOS, "turbo")
    assert "no text" in p and art.NO_LOGOS in p and not people


def test_repeated_piece_dropped_and_numbers_kept(monkeypatch):
    _cfg(monkeypatch)
    p, _ = art.fit_prompt("a crowd of 7,000 people in a stadium, a white cumulus cloud, white cumulus cloud, "
                          "photorealistic photograph", "realvis")
    assert "7,000" in p and p.count("cumulus") == 1


def test_people_allowed_only_for_pictures_about_people(monkeypatch):
    _cfg(monkeypatch)
    job = art._job([{"prompt": art.prompt({"art": "a packed crowd in a stadium", "look": ""}, "x", look="hud"),
                     "seed": 1},
                    {"prompt": art.prompt({"art": "a cloud over farmland", "look": ""}, "x", look="hud"), "seed": 2}])
    assert job["images"][0].get("allow_people") is True
    assert not job["images"][1].get("allow_people")
    import pathlib
    src = (pathlib.Path(art.__file__).parent / "workers" / "sdxl_worker.py").read_text()
    assert "without_people(negative) if im.get(\"allow_people\")" in src


def test_budget_switch_off(monkeypatch):
    _cfg(monkeypatch, prompt_budget=False)
    raw = art.prompt(ISS, "x", look="hud")
    assert art._job([{"prompt": raw, "seed": 1}])["images"][0]["prompt"] == art.unbranded(raw)


def test_rich_picture_form_and_framing(monkeypatch):
    _cfg(monkeypatch, rich_pictures=True)
    sc = {"art": "a cloud over farmland", "type": "compare",
          "picture": {"thing": "a towering white cumulus cloud", "doing": "drifting slowly", "where": "over green "
                      "farmland", "framing": "wide", "light": "bright midday sun", "scale": "a red barn"}}
    p = art.prompt(sc, "x", look="hud")
    assert p.startswith("a towering white cumulus cloud, drifting slowly, over green farmland, bright midday sun, "
                        "beside a red barn")
    assert art.ROUND_TAIL not in p                     # "midday sun" is the light, not a round thing to draw
    assert art.FRAMING_WORDS["wide"] in p and "wide angle" not in p
    assert art.COMPOSE["card"] in p                    # the bars sit in the middle: the cloud goes up top
    _cfg(monkeypatch, rich_pictures=False)
    assert art.prompt(sc, "x", look="hud").startswith("a cloud over farmland")


def test_shot_category_sets_framing(monkeypatch):
    _cfg(monkeypatch, rich_pictures=True)
    assert art.framing_of({}, {"category": "close detail"}) == "close"
    assert art.framed_style(art.STYLE["real"], {}, {"category": "close detail"}).count("medium shot") == 1


def test_space_station_is_hard_not_round(monkeypatch):
    _cfg(monkeypatch)
    assert art.hard_subject("the International Space Station crossing the dark side of Earth") == "space station"


def test_writer_visual_names_drawings(monkeypatch):
    monkeypatch.setattr(video, "drawings_on", lambda: True)
    monkeypatch.setattr(video, "count_on", lambda: False)
    got = video.drawable_list()
    assert "a crowd of N people or things" in got and "a counted repeat" not in got
    from studio import script
    import inspect
    assert "diagram, chart, number, map" not in inspect.getsource(script.write)


def test_planner_asks_for_picture_form(monkeypatch):
    _cfg(monkeypatch, rich_pictures=True)
    assert '"picture": {"thing"' in video.RICH_SHAPE and "framing" in video.RICH_NOTE
