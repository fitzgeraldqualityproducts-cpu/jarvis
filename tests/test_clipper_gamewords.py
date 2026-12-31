"""The clipper reads the words the game writes on the screen (kills, knocks, team wipes, deaths) to find the action."""
from pathlib import Path

import numpy as np
import pytest

from clipper import gamewords, moments


def test_the_games_banners_are_understood_even_when_misread():
    """Lines as the reader really gave them on Connor's stream of 2026-12-29."""
    assert gamewords.classify("ENEMV TEAM WIPEDI", "mid") == ("wipe", 9)
    assert gamewords.classify("ENEMVTEAMWIPED!", "mid") == ("wipe", 9) and gamewords.classify("TEANWIPED!", "mid") == ("wipe", 9)
    assert gamewords.classify("ANOCKED", "list") == ("knock", 5) and gamewords.classify("KNOCK TALLY SHOTGUN", "list") is None
    assert gamewords.classify("ELIMINATION", "list") == ("kill", 8)
    assert gamewords.classify("ELIMINATION X2", "list") == ("kill", 11)
    assert gamewords.classify("ELIMINATION!", "mid") == ("kill", 8)
    assert gamewords.classify("KNOCKED!", "mid") == ("knock", 5)
    assert gamewords.classify("ELIMINATED BY", "top") == ("death", 5)
    assert gamewords.classify("VOU PLACED", "top") == ("placed", 2)
    assert gamewords.classify("#1 VICTORY ROYALE", "top") == ("win", 10)
    assert gamewords.classify("SPECTATING", "top") == ("watching", 0)
    assert gamewords.classify("WAITING TO BE REBOOTED", "mid") == ("watching", 0)
    assert gamewords.classify("Boosted Sprite Chests", "mid") is None and gamewords.classify("REBOOT SQUAD", "mid") is None
    for text, area in (("ASSiST", "list"), ("SHIELD CRACKED", "list"), ("+1,000XP", "list"), ("HOMODEUXL", "top"),
                       ("NEW STORM PHASE", "top"), ("TREWHEY", "mid"), ("ELIMINATED BY", "mid"), ("", "top")):
        assert gamewords.classify(text, area) is None, text


def test_events_become_spots_that_start_before_the_banner():
    raw = [(866.0, "knock", 5), (868.0, "knock", 5), (876.0, "kill", 11), (878.0, "kill", 11), (879.0, "wipe", 9),
           (2000.0, "placed", 2), (3000.0, "kill", 8), (3010.0, "death", 5), (4000.0, "kill", 8)]
    events = gamewords.merge(raw)
    assert events[:3] == [[866.0, "knock", 5], [876.0, "kill", 11], [879.0, "wipe", 9]] and len(events) == 7
    away = gamewords.spans([3990.0, 3992.0, 3994.0, 3996.0, 3998.0, 4000.0, 4002.0, 4004.0], 2.0)
    assert away == [[3990.0, 4006.0]]
    found = gamewords.spots(events, away)
    assert [s["start"] for s in found] == [852.0, 2986.0]           # the match end alone and the one he only watches: no spot
    assert found[0]["end"] == 884.0 and found[0]["score"] == 25 and found[0]["last"] == 879.0
    alone = gamewords.spots([[500.0, "wipe", 9], [505.0, "placed", 2], [520.0, "placed", 2]])
    assert alone[0]["score"] == 3 and alone[0]["what"] == "enemy team wiped (by team mates)" and alone[0]["end"] == 505.0
    assert found[0]["what"] == "a knock, 2 eliminations, enemy team wiped"
    assert found[1]["what"] == "an elimination, he is eliminated"
    game = {"events": events, "watching": away}
    assert gamewords.bonus(game, 850.0, 885.0) == (9.0, "a knock, 2 eliminations, enemy team wiped")
    pts, note = gamewords.bonus(game, 3990.0, 4005.0)
    assert pts == pytest.approx(8 * 0.45 - 8.0, abs=0.06) and "watching" in note
    assert gamewords.bonus(game, 100.0, 130.0) == (0.0, "")


def _frame(lines, w=852, h=480):
    import cv2
    f = np.full((h, w, 3), 40, np.uint8)
    for text, x, y in lines:
        cv2.putText(f, text, (int(x * w), int(y * h)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    return f


def test_only_the_banner_areas_are_read_and_a_line_keeps_its_area():
    seen = {}

    def reader(pic):
        seen["shape"] = pic.shape
        rows = seen["rows"]
        return [("ELIMINATED BY", (10, rows["top"][0] + 5, 200, rows["top"][0] + 25), 0.95),
                ("ENEMY TEAM WIPED!", (10, rows["mid"][0] + 5, 200, rows["mid"][0] + 25), 0.95),
                ("KNOCKED", (10, rows["list"][0] + 5, 90, rows["list"][0] + 25), 0.95),
                ("SE", (10, 5, 30, 20), 0.9), ("150", (60, 5, 90, 20), 0.9),
                ("ELIMINATION", (10, rows["list"][0] + 30, 90, rows["list"][0] + 50), 0.4)]        # too unsure: ignored
    pic, rows = gamewords.canvas(_frame([], 1920, 1080))
    seen["rows"] = {name: (a, b) for name, a, b in rows}
    assert pic.shape[0] < 480 * 0.95 and pic.shape[1] < 852 * 0.5          # about a third of the picture
    assert sorted(gamewords.read(_frame([], 1920, 1080), reader=reader)) == [("death", 5), ("game", 0), ("knock", 5), ("wipe", 9)]
    assert gamewords.read(_frame([]), reader=lambda pic: [("SE", (10, 5, 30, 20), 0.9), ("150", (60, 5, 90, 20), 0.9)]) == [("game", 0)]
    assert gamewords.read(_frame([]), reader=lambda pic: [("PLAY", (10, 5, 30, 20), 0.9), ("SHOP", (60, 5, 90, 20), 0.9)]) == []


def test_a_video_is_scanned_into_events(tmp_path):
    import cv2
    path = tmp_path / "s.mp4"
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (852, 480))
    for k in range(1800):                                  # 3 min: the game (grey) for 60 s with a "banner" (bright) from
        w.write(np.full((480, 852, 3), 200 if 300 <= k < 340 else 90 if k < 600 else 10, np.uint8))    # 30 s to 34 s, then a lobby
    w.release()

    def reader(pic):
        if pic.mean() > 100:
            return [("ELIMINATION", (10, 300, 200, 320), 0.9)]
        return [("SE", (10, 5, 30, 20), 0.9), ("150", (60, 5, 90, 20), 0.9)] if pic.mean() > 50 else []
    game = gamewords.scan(path, reader=reader)
    assert len(game["events"]) == 1 and 29.0 <= game["events"][0][0] <= 31.0
    assert game["spots"][0]["start"] == pytest.approx(game["events"][0][0] - 14.0)
    assert 30 + 15 + 6 <= game["frames"] <= 30 + 15 + 12       # every 2 s in the game, every 10 s once it has been gone 30 s


def test_the_real_reader_reads_a_banner():
    from studio import screentext
    if not screentext.available():
        pytest.skip("rapidocr isn't installed here")
    got = gamewords.read(_frame([("ENEMY TEAM WIPED!", 0.36, 0.70), ("ELIMINATION", 0.62, 0.31), ("ELIMINATION", 0.05, 0.9)]))
    assert sorted(got) == [("game", 0), ("kill", 8), ("wipe", 9)]


def _tr():
    from clipper import transcribe
    words = []
    lines = [(0, "welcome back everybody today we are playing some squads."), (30, "let me check the map real quick."),
             (58, "oh he is right there."), (70, "let's go that was the whole team."), (120, "what should we eat later."),
             (150, "I really do not know.")]
    for at, text in lines:
        for k, wd in enumerate(text.split()):
            words.append({"w": wd, "s": at + k * 0.4, "e": at + k * 0.4 + 0.35, "p": 0.9})
    tr = transcribe.build(words, duration=160.0)
    assert len(tr["sentences"]) == 6
    return tr


CH = {"clip_min": 12, "clip_max": 60, "clip_hard_max": 90, "name": "main", "min_score": 55}


def test_the_finder_is_shown_the_events_and_a_passed_over_spot_becomes_a_moment(monkeypatch):
    tr = _tr()
    events = [[62.0, "knock", 5], [68.0, "kill", 8], [69.0, "wipe", 9]]
    game = {"events": events, "watching": [[118.0, 160.0]], "spots": gamewords.spots(events)}
    lines = moments.transcript_lines(tr, signals={"game": game}).splitlines()
    assert "GAME: knock" in lines[2] and "GAME: kill+wipe" in lines[3] and "GAME" not in lines[0]
    assert "OUT" in lines[4] and "OUT" not in lines[3]
    monkeypatch.setattr(moments.llm, "available", lambda: False)
    cands, method = moments.find(tr, CH, {"platform": "twitch"}, max_clips=4, signals={"game": game})
    mine = [c for c in cands if c.get("from_game")]
    assert len(mine) == 1
    c = mine[0]
    assert c["start"] == pytest.approx(48.0, abs=0.5)          # 14 s before the first banner, before he says a word
    assert 72.0 <= c["end"] <= 78.5 and c["category"] == "gameplay" and c["title"] == "A knock, an elimination, enemy team wiped"
    assert c["game"]["points"] == 9.0 and c["parts"]["game"] == 9.0 and c["score"] >= 65
    again = moments.from_game(game, [c], tr, CH)
    assert again == []                                          # already covered: not made twice


def test_laughs_are_heard_and_shown_to_the_finder(tmp_path, monkeypatch):
    """Connor, 2026-12-30: "the clipper should find funny moments too". Speech recognition writes no laughter down."""
    from clipper import laughs, media
    assert laughs.runs([0, 0, 0.2, 0.1, 0, 0, 0.05, 0, 0, 0, 0, 0.01, 0.3]) == [[2.0, 8.0, 0.35], [12.0, 14.0, 0.3]]
    rate = 16000
    x = np.zeros(rate * 30, np.float32)
    x[rate * 10:rate * 13] = 0.5                              # the "laugh": the fake model scores loud windows
    media.write_wav(tmp_path / "a.wav", x, rate)
    got = laughs.find(tmp_path / "a.wav", score=lambda s, r: 0.4 if float(np.abs(s).mean()) > 0.2 else 0.0)
    assert len(got) == 1 and 8.0 <= got[0][0] <= 10.0 and 13.0 <= got[0][1] <= 15.0
    assert laughs.find(tmp_path / "missing.wav", score=lambda s, r: 1.0) == []
    tr = _tr()
    heard = [[72.0, 75.0, 0.6], [74.5, 77.0, 0.3], [140.0, 142.0, 0.2]]         # the last one: nobody near it speaks
    lines = moments.transcript_lines(tr, signals={"laughs": heard}).splitlines()
    assert "LAUGH" in lines[3] and not any("LAUGH" in ln for k, ln in enumerate(lines) if k != 3)
    monkeypatch.setattr(moments.llm, "available", lambda: False)
    cands, _ = moments.find(tr, CH, {}, max_clips=6, signals={"laughs": heard})
    hit = [c for c in cands if c["start"] <= 72.0 <= c["end"] + 3.0]
    assert hit and all(c["laughs"] == 2 for c in hit) and "LAUGH" in moments.PROMPT
    plain = dict(hit[0])
    plain.pop("laughs")
    assert moments.score(dict(hit[0]), CH, {}) == pytest.approx(moments.score(plain, CH, {}) + 4.0)


def test_every_word_of_a_caption_counts_as_shown_even_with_the_same_start_time():
    """Second real test, 2026-12-30: three finished clips failed "every spoken word captioned" on words that were on
    screen; in the one-word style, words sharing a start time really were skipped."""
    from clipper import captions
    words = [{"w": "why", "s": 0.0, "e": 0.3}, {"w": "can't", "s": 0.3, "e": 0.5}, {"w": "I", "s": 0.3, "e": 0.5},
             {"w": "hit", "s": 0.3, "e": 0.8}, {"w": "him.", "s": 0.9, "e": 1.2}]
    frame = np.zeros((1920, 1080, 3), np.uint8)
    for name in ("bold", next(k for k, v in captions.STYLES.items() if v.get("words_per_line") == 1)):
        cap = captions.Captioner(words, captions.resolve(name, {}, {}))
        for k in range(45):
            cap.draw(frame, k / 30)
        assert len(cap.shown_words) == 5, name
    assert words[2]["s"] == 0.3                                  # the caller's words are left as they were


def test_a_strong_fight_is_kept_when_the_talk_over_it_is_messy(monkeypatch):
    tr = _tr()
    events = [[62.0, "knock", 5], [68.0, "kill", 8], [69.0, "wipe", 9]]
    game = {"events": events, "watching": [], "spots": gamewords.spots(events)}
    fight = moments.from_game(game, [], tr, CH)[0]
    fight["game"] = {"points": 9.0, "what": "x"}
    talk = moments.finalize({"start_id": 4, "end_id": 5, "scores": {}, "title": "food"}, tr, dict(CH, clip_min=5))
    monkeypatch.setattr(moments.llm, "ask_json", lambda prompt, timeout=0: [
        {"clip": 0, "accurate": False, "standalone": False, "verdict": "reject", "note": "callouts nobody can follow"},
        {"clip": 1, "accurate": False, "standalone": False, "verdict": "reject", "note": "needs context"}])
    report = {}
    kept = moments.verify([fight, talk], tr, CH, {}, report)
    assert len(kept) == 1 and kept[0]["from_game"] and kept[0]["context_ok"] and "kept for what the game shows" in kept[0]["check"]
    assert len(report["rejected"]) == 1 and report["rejected"][0]["title"] == "food"
    # after his own death the clip stops sooner: the match-end and lobby screens follow
    died = [[62.0, "knock", 5], [70.0, "death", 5]]
    c = moments.from_game({"events": died, "watching": [], "spots": gamewords.spots(died)}, [], tr, CH)[0]
    assert c["end"] <= 75.3


def test_the_last_word_of_a_clip_is_still_shown_when_words_share_a_start_time():
    from clipper import captions
    words = [{"w": "that", "s": 0.0, "e": 0.3}, {"w": "is", "s": 1.0, "e": 1.2}, {"w": "a", "s": 1.0, "e": 1.2}, {"w": "kill.", "s": 1.0, "e": 1.3}]
    frame = np.zeros((1920, 1080, 3), np.uint8)
    for name in ("bold", next(k for k, v in captions.STYLES.items() if v.get("words_per_line") == 1)):
        cap = captions.Captioner(words, captions.resolve(name, {}, {}))
        for k in range(int(1.3 * 30)):                       # the clip ends when the last word does
            cap.draw(frame, k / 30)
        assert len(cap.shown_words) == 4, name
    assert "AbortController" in (Path(__file__).resolve().parent.parent / "clipper.html").read_text(encoding="utf-8")
