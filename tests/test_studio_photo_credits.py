"""A Creative Commons photo is credited the way its licence asks (Short 130, 2026-12-22)."""

from test_studio_foundation import studio_home  # noqa: F401

PAGE = "https://commons.wikimedia.org/wiki/File:Great_Pyramid_of_Giza_and_Egyptian_sky.jpg"
SHORT = "Photo: L-BBE, CC BY 3.0, via Wikimedia Commons"


def test_a_cc_by_photo_gets_title_page_licence_link_and_changes():
    from studio import footage
    c = footage.full_credit(SHORT, PAGE, "CC BY 3.0 (Wikimedia Commons)")
    assert c == ('Photo: "Great Pyramid of Giza and Egyptian sky" by L-BBE, ' + PAGE + " , CC BY 3.0 "
                 "( https://creativecommons.org/licenses/by/3.0/ ), cropped and recoloured")


def test_commas_in_the_name_odd_titles_and_country_licences():
    from studio import footage
    c = footage.full_credit("Photo: Doe, Jane, CC BY 2.5 au, via Wikimedia Commons",
                            "https://commons.wikimedia.org/wiki/File%3AThe_%22Sun%22_%3E_2.JPG", "CC BY 2.5 au")
    assert 'by Doe, Jane, https' in c and "/by/2.5/au/" in c and "<" not in c and ">" not in c


def test_other_credits_stay_as_they_are():
    from studio import footage
    for credit, page, lic in (("Photo: NASA (Sun)", "https://images.nasa.gov/x", "NASA media"),
                              ("Photo: Ann, CC0, via Wikimedia Commons", PAGE, "CC0 (Wikimedia Commons)"),
                              ("Photo: Ann on Pixabay", "https://pixabay.com/1", "Pixabay Content License"),
                              (SHORT, None, "CC BY 3.0"), (None, None, None)):
        assert footage.full_credit(credit, page, lic) == (credit or "")


def test_every_commons_photo_in_a_drawn_picture_is_kept():
    from studio import space
    a = {"id": "a", "title": "Sun", "source": "nasa"}
    b = {"id": "b", "title": "Moon", "source": "commons", "credit": SHORT, "page": PAGE, "licence": "CC BY 3.0"}
    assert space._info([a, b, a], "Sun and Moon")["also"] == [b]
    assert "also" not in space._info([a, a], "Sun")


def test_the_description_credits_them_all(monkeypatch, tmp_path):
    import json
    from studio import db, script, topics, video
    vid = db.insert("INSERT INTO videos(state, title, meta, created) VALUES('ready', 't', ?, 0)",
                    json.dumps({"render": {"engines": {"images": "SDXL"}}}))
    st = {"titles": ["The Sun Loses Two Pyramids"], "lines": [{"text": "How much does the Sun lose?", "beat": "hook"},
                                                             {"text": "Two Great Pyramids."}]}
    monkeypatch.setattr(script, "latest", lambda *a: {"structure": json.dumps(st), "hook": st["lines"][0]["text"],
                                                      "checks": "{}"})
    monkeypatch.setattr(topics, "topic", lambda i: {"title": "t", "keywords": "[]"})
    monkeypatch.setattr(video, "data_dir", lambda *a: tmp_path)
    add = ("INSERT INTO assets(video_id, kind, path, origin, source_url, license, attribution) "
           "VALUES(?,?,'x','stock',?,?,?)")
    for n in range(6):
        for _twice in range(2):
            db.insert(add, vid, "photo:source" if n == 5 else "photo:scene", PAGE.replace("sky", f"sky{n}"),
                      "CC BY 3.0 (Wikimedia Commons)", SHORT)
    db.insert("INSERT INTO assets(video_id, kind, path, origin) VALUES(?,'art:scene','y','generated')", vid)
    d = video.metadata(vid)["description"]
    assert all(d.count(f"sky{n}.jpg") == 1 for n in range(6))
    assert d.index("Real photos:") < d.index("The other pictures are AI-generated")


def test_the_description_is_written_again_for_the_cut_that_is_kept(monkeypatch):
    """Short 113 (2026-12-19): the first cut was put back, with NASA photos in it, but its description still said every
    picture was AI-made, like the cut that was thrown away."""
    from studio import db, picfix, pipeline, qa, video
    vid = db.insert("INSERT INTO videos(state, title, meta, created) VALUES('validating', 't', "
                    "'{\"final_review\": {\"score\": 6}}', 0)")
    order = []
    monkeypatch.setattr(video, "metadata", lambda v: order.append("description"))
    monkeypatch.setattr(qa, "check", lambda v: order.append("check") or {"ok": True, "failed": [], "checks": []})
    monkeypatch.setattr(picfix, "request", lambda *a: False)
    monkeypatch.setattr(picfix, "restore_best", lambda v: order.append("put back") or True)
    monkeypatch.setattr(pipeline, "_out_of_calls", lambda v: None)
    ctx = type("Ctx", (), {"beat": lambda self, s="": None})()
    assert pipeline.validating(dict(db.video(vid)), ctx) == "ready"
    assert order == ["description", "check", "put back", "description", "check"]


def test_nasa_artwork_is_never_called_a_photo(monkeypatch, tmp_path):
    """Short 113 (2026-12-22): two of its three NASA pictures are artist's concepts, one of them a "digital concept"."""
    import json
    from studio import db, footage, script, topics, video
    assert footage.NASA_RENDER.search("This artist's digital concept depicts the completely assembled Station")
    assert footage.NASA_RENDER.search("An artist's concept of the Station")
    assert not footage.NASA_RENDER.search("The Station seen from Endeavour, photographed by the crew")
    vid = db.insert("INSERT INTO videos(state, title, meta, created) VALUES('ready', 't', ?, 0)",
                    json.dumps({"render": {"engines": {"images": "SDXL"}}}))
    st = {"titles": ["How Far Is Voyager 1?"], "lines": [{"text": "How far is Voyager 1?", "beat": "hook"},
                                                       {"text": "Very far."}]}
    monkeypatch.setattr(script, "latest", lambda *a: {"structure": json.dumps(st), "hook": st["lines"][0]["text"],
                                                      "checks": "{}"})
    monkeypatch.setattr(topics, "topic", lambda i: {"title": "t", "keywords": "[]"})
    monkeypatch.setattr(video, "data_dir", lambda *a: tmp_path)
    add = "INSERT INTO assets(video_id, kind, path, origin, license, attribution) VALUES(?,'photo:scene','x','stock','NASA',?)"
    db.insert(add, vid, "Illustration: NASA (Voyager 1 Entering Interstellar Space)")
    d = video.metadata(vid)["description"]
    assert "NASA artwork or drawn from NASA photos (NASA (Voyager 1 Entering Interstellar Space))" in d
    assert "Real photos" not in d and "real NASA photos" not in d and d.count("does not endorse") == 1
    db.insert(add, vid, "Photo: NASA (Earth)")
    d = video.metadata(vid)["description"]
    assert "real NASA photos (Photo: NASA (Earth))" in d and d.count("does not endorse") == 1


def test_the_description_is_written_again_before_the_upload_under_the_same_title(studio_home, monkeypatch):
    """Short 131 (2026-12-22): held for a thumbs up with the description of the cut that was thrown away."""
    import json
    from studio import db, pipeline, publish, script, video
    up = {"title": "The Title They Approved", "description": "Real photos: Photo: Gone on Pixabay."}
    vid = db.insert("INSERT INTO videos(idem_key, state, title, meta) VALUES('k', 'ready', ?, ?)", up["title"],
                    json.dumps({"render": {"engines": {}}, "upload": up, "review_ok": {"t": 1}}))
    db.insert("INSERT INTO assets(video_id, kind, attribution, source_url, license) VALUES(?,?,?,?,?)", vid, "photo:scene",
              "Photo: NASA (Escarpment on Vesta)", "https://images.nasa.gov/details/PIA15790", "NASA media")
    st = {"titles": ["Another Title"], "lines": [{"text": "How long is the drive?", "beat": "hook"}, {"text": "Years."}]}
    monkeypatch.setattr(script, "latest", lambda *a: {"structure": json.dumps(st), "hook": st["lines"][0]["text"],
                                                      "checks": "{}"})
    monkeypatch.setattr(publish, "mode", lambda: "private")
    assert pipeline.ready(dict(db.video(vid)), None) == "uploading"
    meta = json.loads(db.video(vid)["meta"])
    assert "Vesta" in meta["upload"]["description"] and "Gone" not in meta["upload"]["description"]
    assert meta["upload"]["title"] == db.video(vid)["title"] == "The Title They Approved"
    assert meta["publish_plan"]["privacy"] == "private" and meta["review_ok"]
    video.metadata(vid)                                      # every other time the title is picked again
    assert json.loads(db.video(vid)["meta"])["upload"]["title"] != "The Title They Approved"


def _described(monkeypatch, tmp_path, meta, assets):
    import json
    from studio import db, script, topics, video
    vid = db.insert("INSERT INTO videos(state, title, meta, created) VALUES('ready', 't', ?, 0)", json.dumps(meta))
    st = {"titles": ["How Far Is Voyager 1?"], "lines": [{"text": "How far is Voyager 1?", "beat": "hook"},
                                                       {"text": "Very far."}]}
    monkeypatch.setattr(script, "latest", lambda *a: {"structure": json.dumps(st), "hook": st["lines"][0]["text"],
                                                      "checks": "{}"})
    monkeypatch.setattr(topics, "topic", lambda i: {"title": "t", "keywords": "[]"})
    monkeypatch.setattr(video, "data_dir", lambda *a: tmp_path)
    for kind, path, credit in assets:
        db.insert("INSERT INTO assets(video_id, kind, path, origin, license, attribution) VALUES(?,?,?,'stock','x',?)",
                  vid, kind, path, credit)
    return video.metadata(vid)


SHORT_133 = [("photo:scene", "D:\\Jarvis\\133\\bg_01.png", "3D model: NASA (Voyager, https://github.com/nasa/NASA-3D-Resources)"),
             ("photo:scene", "D:\\Jarvis\\133\\bg_03.png", "Photo: Obelixlatino on Pixabay"),
             ("photo:scene", "D:\\Jarvis\\133\\bg_04.png", "Illustration: NASA (Sun, made from: Spotless Sun)")]


def _meta(**render):
    return {"scenes": [{"type": t} for t in ("number", "number", "number", "journey", "steps")],
            "render": {"engines": {"images": "SDXL-Turbo: 5 of 5 scenes", "journey": "distance diagram filmed: 1 scene in 24 s"},
                       **render}}


def test_a_picture_under_the_distance_diagram_is_not_credited(monkeypatch, tmp_path):
    """Short 133 (2026-12-23), rendered before the films were written down, and one made after."""
    from studio import journey
    for meta in (_meta(), _meta(films={"0": "model3d_01.mp4", "3": "journey_04.mp4"})):
        up = _described(monkeypatch, tmp_path, meta, SHORT_133)
        d = up["description"]
        assert "Spotless Sun" not in d and "AI-generated illustrations" not in d
        assert up["containsSyntheticMedia"]                       # the label stays on
        assert "Obelixlatino" in d and "3D model: NASA (Voyager" in d and journey.CREDIT in d
        assert d.count("does not endorse") == 1


def test_a_picture_that_is_seen_keeps_its_credit(monkeypatch, tmp_path):
    seen = _meta(core_rules={"end_card": {"bg": "bg_04.png"}})           # shown again behind the end card
    assert "Spotless Sun" in _described(monkeypatch, tmp_path, seen, SHORT_133)["description"]
    failed = _meta()
    failed["render"]["engines"]["journey"] = "distance diagram: none (scene 4: too short)"
    assert "Spotless Sun" in _described(monkeypatch, tmp_path, failed, SHORT_133)["description"]
    painted = _described(monkeypatch, tmp_path, _meta(), SHORT_133 + [("art:scene", "/x/bg_05.png", "a prompt")])
    assert "The other pictures are AI-generated" in painted["description"] and painted["containsSyntheticMedia"]
    under = _described(monkeypatch, tmp_path, _meta(films={"3": "footage_04.mp4"}), [("art:scene", "/x/bg_04.png", "a prompt")])
    assert "AI-generated illustrations" not in under["description"]
