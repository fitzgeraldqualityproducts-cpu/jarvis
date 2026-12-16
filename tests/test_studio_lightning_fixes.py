"""The lightning test Short (video 91, 2026-12-16, 6/10): its own wrong runtime, the "my pick" aside, a card stacked
on the caption, a storm drawn as an ink blot on beige, a smeared AI night map, the same Earth for the last 8 s,
one source, and `studio test --video N --rescript`."""
import time

from test_studio_foundation import studio_home  # noqa: F401
from test_studio_test_command import _fresh_script

HOOK = "How many lightning flashes happen before you scroll away?"


# ---------- a) the Short never states its own length; b) no "my pick" aside ----------

def test_a_line_that_states_the_shorts_own_length_is_a_rule_problem():
    from studio import rules
    for bad in ("This Short runs 25 seconds, so", "In the 25 seconds of this short, about 1,100 flashes",
                "By the end of this video, 25 seconds from now"):
        assert rules.self_length([{"text": bad}]), bad
    for ok in ("In 25 seconds, about 1,100 flashes", "Count to 25 seconds and the sky flashes 1,100 times",
               "This storm lasts 25 minutes"):
        assert not rules.self_length([{"text": ok}]), ok


def test_my_pick_is_robotic():
    from studio import rules
    assert "my pick" in rules.robotic("Say it's 25 seconds, my pick, so about 1,100 flashes!")
    assert not rules.robotic("Say it's 25 seconds, about a song's chorus.")


def test_the_writer_is_told_both():
    import inspect
    from studio import script
    src = inspect.getsource(script)
    assert "Never say how long this Short is" in src
    assert "never the stiff aside \"my pick\"" in src


# ---------- c) a scene's card waits for the last line's caption, and sits clear of it ----------

def test_a_card_waits_while_the_last_lines_caption_is_still_up():
    from studio import video
    pages = [{"s": 6.0, "e": 8.4, "text": "This Short runs"}, {"s": 8.4, "e": 10.0, "text": "my pick"}]
    assert video.text_wait(pages, 8.0, 11.0) == 0.4
    assert video.text_wait(pages, 8.4, 11.0) == 0
    assert video.text_wait([{"s": 0, "e": 9.9, "text": "x"}], 8.0, 10.0) == 1.0     # never more than half the scene
    assert video.text_wait([{"s": 7, "e": 9, "text": ""}], 8.0, 10.0) == 0          # the hook's empty page


def test_the_card_leaves_a_clear_band_above_the_caption():
    from studio import edit, video
    card_bottom = edit.OVERLAY["y"] + edit.OVERLAY["h"]
    two_lines = 2 * video.BOLD_CAPTION["size"] * video.BOLD_CAPTION["lineHeight"]
    caption_top = video.BOLD_CAPTION["y"] * video.H - two_lines / 2
    assert caption_top - card_bottom >= 100
    assert edit.OVERLAY["y"] >= video.BOX["y0"]


# ---------- d) no reference picture or cut-out of a storm ----------

def test_weather_never_gets_a_reference_picture_or_cut_out():
    from studio import art
    scenes = [{"art": "a storm", "things": ["a towering thunderstorm with lightning"]},
              {"art": "the storm again", "things": ["a towering thunderstorm with lightning"]},
              {"art": "a car", "things": ["a red muscle car"]}, {"art": "the car", "things": ["a red muscle car"]}]
    assert art.returning(scenes) == ["a red muscle car"]
    for thing in ("storm cloud", "a bolt of lightning", "the northern lights", "a wildfire"):
        assert art.shapeless(thing), thing
    for thing in ("a steel bolt", "a gas giant planet", "a light bulb", "the Europa Clipper probe"):
        assert not art.shapeless(thing), thing


# ---------- e) f) real night pictures from orbit, and a different last picture ----------

def test_what_satellites_see_at_night_gets_a_real_photo():
    from studio import video
    assert video.sky_photo("glowing world map of city lights", "Satellites count about 44 flashes a second,",
                           HOOK) == "lightning from space"
    assert video.sky_photo("Earth seen from space", "and on average the map lights up about 44 times.",
                           HOOK) == "lightning from space"
    assert video.sky_photo("Earth from orbit at night, city lights", "Cities never sleep.",
                           "How bright are cities?") == "Earth at night"
    assert video.sky_photo("Earth seen from space", "Earth is big.", HOOK) == ""
    sc = video.board_fields({"art": "Earth seen from space"}, {"real": "Earth"},
                            "Say one Mississippi, and the map lights up about 44 times.", topic=HOOK)
    assert sc["real"] == "lightning from space" and "lightning" in sc["art"]
    sc = video.board_fields({"art": "a lone tree on a hill"}, {}, "The tree is tall.", topic=HOOK)
    assert "real" not in sc


def test_a_night_photo_is_never_redrawn_as_a_daytime_earth():
    from studio import space
    sc = {"art": "lightning flashes seen from orbit, the Earth from space", "real": "lightning from space"}
    assert space.scene_bodies(sc, "the map lights up") == []


def test_sky_photos_look_under_their_own_title_words(monkeypatch, tmp_path):
    from studio import footage
    asked = []

    def nasa(name, folder, used=(), query=None, accept=None, most=4, body=False, loose=False):
        asked.append((name, query, body))
        return (tmp_path / "bm.jpg", {"id": "nasa_bm"}) if name == "Black Marble" else (None, "none")
    monkeypatch.setattr(footage, "_nasa_photo", nasa)
    monkeypatch.setattr(footage, "commons_on", lambda: False)
    path, info = footage.photo("Earth at night", tmp_path)
    assert info["id"] == "nasa_bm" and asked[0] == ("Black Marble", "Black Marble Earth at night", True)


def test_the_comment_line_after_the_peak_gets_its_own_framing():
    from studio import video
    assert video.right_before_end(4, 6)
    assert not video.right_before_end(2, 6) and not video.right_before_end(None, 6)


# ---------- g) more than one source in the description ----------

def test_the_writer_leans_on_two_sources():
    import inspect
    from studio import script
    assert "lean on at least two of them" in inspect.getsource(script)


# ---------- `studio test --video N --rescript` ----------

def test_rescript_writes_the_held_videos_idea_again_in_a_new_video(studio_home, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, db
    old = db.insert("INSERT INTO videos(idem_key, topic_id, state, title, error, created, updated) "
                    "VALUES(?,?,?,?,?,?,?)", "old-91", 363, "rejected", "lightning", cli.TEST_HOLD,
                    time.time(), time.time())
    calls, seen = [], {}
    monkeypatch.setattr(cli, "_script", _fresh_script(calls))
    monkeypatch.setattr(cli, "_video", lambda argv: seen.setdefault("argv", argv) and 0)
    assert cli._test(["test", "--video", str(old), "--rescript", "--better-pictures"]) == 0
    assert calls[0][1] == ["script", "--fresh", "--topic", "363"]
    new = db.one("SELECT MAX(id) n FROM videos")["n"]
    assert new != old and seen["argv"] == ["video", "--new-looks", "--video", str(new), "--better-pictures"]
    assert db.video(new)["state"] == "rejected" and db.video(new)["error"] == cli.TEST_HOLD
    assert db.video(old)["state"] == "rejected"


def test_rescript_needs_a_held_video(studio_home, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, db
    live = db.insert("INSERT INTO videos(idem_key, topic_id, state, title, created, updated) VALUES(?,?,?,?,?,?)",
                     "live", 5, "published", "real", time.time(), time.time())
    monkeypatch.setattr(cli, "_script", lambda argv: (_ for _ in ()).throw(AssertionError("no script")))
    assert cli._test(["test", "--video", str(live), "--rescript"]) == 1
    assert cli._test(["test", "--rescript"]) == 1
