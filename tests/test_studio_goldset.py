"""The gold standard (Connor's pick 2, 2026-12-12): reference science Shorts measured locally, studio Shorts scored
against them as notes only."""
import json

import numpy as np
import pytest

from test_studio_foundation import studio_home  # noqa: F401


def _video(path, shots=((40, 2.0), (200, 2.0), (90, 2.0)), caption=True, fps=30):
    import cv2
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (540, 960))
    for shade, secs in shots:
        for f in range(int(secs * fps)):
            fr = np.zeros((960, 540, 3), "uint8")
            fr[:, :] = (shade, 255 - shade, (shade * 3) % 256)
            fr[:, : 20 + f % 40] = (shade // 2, 30, 200)          # a little movement inside a shot
            if caption:
                cv2.putText(fr, "HUGE NUMBER", (60, 640), cv2.FONT_HERSHEY_DUPLEX, 1.6, (0, 0, 0), 12)
                cv2.putText(fr, "HUGE NUMBER", (60, 640), cv2.FONT_HERSHEY_DUPLEX, 1.6, (255, 255, 255), 4)
            w.write(fr)
    w.release()
    return path


def _words(n=14, start=0.2, gap=0.4, stop_at=4):
    out, t = [], start
    for i in range(n):
        out.append({"w": f"word{i}" + ("?" if i == stop_at else ""), "s": round(t, 2), "e": round(t + 0.3, 2)})
        t += gap
    return out


def test_measure_finds_cuts_pace_hook_and_captions(tmp_path):
    from studio import goldset
    path = _video(tmp_path / "a.mp4")
    m = goldset.measure(path, words=_words())
    assert m["seconds"] == pytest.approx(6.0, abs=0.1)
    assert m["cuts_per_s"] == pytest.approx(2 / 6, abs=0.01)         # two hard cuts in three shots
    assert m["first_cut"] == pytest.approx(2.0, abs=0.05)
    assert m["pace"] == pytest.approx(14 / (0.2 + 13 * 0.4 + 0.3 - 0.2), abs=0.05)
    assert m["hook_words"] == 5 and m["hook_end"] == pytest.approx(0.2 + 4 * 0.4 + 0.3, abs=0.01)
    assert m["speech_start"] == pytest.approx(0.2)
    assert m["text_share"] > 0.8 and 0.55 < m["caption_y"] < 0.75     # the caption sits two thirds down
    plain = goldset.measure(_video(tmp_path / "b.mp4", caption=False), words=[])
    assert plain["text_share"] < 0.2 and plain["pace"] is None


def _ref(m):
    return {"source": "x", "title": "t", "channel": "c", "views": 1, "measured": 0, "m": m}


def test_benchmark_needs_five_and_scores_outliers_as_notes():
    from studio import goldset
    base = {"pace": 3.0, "cuts_per_s": 0.6, "seconds": 30.0}
    few = {str(i): _ref(dict(base)) for i in range(4)}
    assert goldset.benchmark(few) == {}
    assert goldset.compare({"pace": 1.0}, {})["score"] is None
    r = {str(i): _ref({"pace": 2.8 + 0.1 * i, "cuts_per_s": 0.5 + 0.05 * i, "seconds": 25 + i}) for i in range(6)}
    b = goldset.benchmark(r)
    assert set(b) == {"pace", "cuts_per_s", "seconds"} and b["pace"]["n"] == 6
    good = goldset.compare({"pace": 3.0, "cuts_per_s": 0.6, "seconds": 27}, b)
    assert good["score"] == 100 and not good["notes"]
    slow = goldset.compare({"pace": 2.0, "cuts_per_s": 0.6, "seconds": 27}, b)
    assert slow["score"] < 100 and len(slow["notes"]) == 1
    assert slow["notes"][0].startswith("talking pace 2.00 words/s, lower than the gold set")
    missing = goldset.compare({"pace": 3.0}, b)
    assert sorted(missing["missing"]) == ["cuts_per_s", "seconds"] and missing["score"] == 100


def test_add_measures_keeps_only_numbers_and_deletes_the_download(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import goldset
    seen = {}

    def fake_download(url, folder):
        seen["folder"] = folder
        return _video(folder / "ref.mp4"), {"id": "abc123", "title": "Why the sky is blue", "view_count": 5_000_000}
    monkeypatch.setattr(goldset, "DOWNLOAD", fake_download)
    monkeypatch.setattr(goldset, "TRANSCRIBE", lambda p: _words())
    rid, x = goldset.add("https://www.youtube.com/shorts/abc123")
    assert rid == "abc123" and x["views"] == 5_000_000 and x["m"]["cuts_per_s"] > 0
    assert not seen["folder"].exists()                                  # the copy is gone
    assert goldset.refs()["abc123"]["title"] == "Why the sky is blue"
    assert goldset.remove("abc123") and goldset.refs() == {}


def test_qa_line_is_advice_only_until_block(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import config, db, goldset
    goldset._save_refs({str(i): _ref({"pace": 2.8 + 0.1 * i, "seconds": 25 + i}) for i in range(6)})
    vid = db.insert("INSERT INTO videos(topic_id, state, path, meta, created, updated) VALUES(NULL, 'done', ?, '{}', 0, 0)",
                    str(_video(tmp_path / "s.mp4")))
    monkeypatch.setattr(goldset, "TRANSCRIBE", lambda p: _words(gap=0.9))          # a slow talker
    checks = []
    res = goldset.qa_line(checks, vid)
    assert checks[0]["name"] == "gold set" and checks[0]["passed"]
    assert "advice only" in checks[0]["detail"] and "talking pace" in checks[0]["detail"]
    assert json.loads(db.video(vid)["meta"])["goldset"]["score"] == res["score"] < 100
    monkeypatch.setattr(config, "general", lambda: {"goldset": "block", "goldset_min": 99})
    checks = []
    goldset.qa_line(checks, vid)
    assert not checks[0]["passed"]
    monkeypatch.setattr(config, "general", lambda: {"goldset": "off"})
    checks = []
    assert goldset.qa_line(checks, vid) is None and checks == []


def test_pick_skips_our_channel_and_keeps_one_per_channel(studio_home, monkeypatch):  # noqa: F811
    from studio import goldset, guard, ytpublic
    monkeypatch.setattr(guard, "locked_channel", lambda: {"youtube_channel_id": "OURS"})
    monkeypatch.setattr(ytpublic, "search_shorts", lambda q, **k: [
        {"video_id": "a", "channel_id": "C1"}, {"video_id": "b", "channel_id": "C1"},
        {"video_id": "c", "channel_id": "OURS"}, {"video_id": "d", "channel_id": "C2"},
        {"video_id": "e", "channel_id": "C3"}])
    monkeypatch.setattr(ytpublic, "videos", lambda ids: {
        "a": {"views": 9_000_000, "seconds": 40, "channel_id": "C1", "title": "A"},
        "b": {"views": 2_000_000, "seconds": 30, "channel_id": "C1", "title": "B"},
        "c": {"views": 50_000_000, "seconds": 30, "channel_id": "OURS", "title": "C"},
        "d": {"views": 3_000_000, "seconds": 120, "channel_id": "C2", "title": "too long"},
        "e": {"views": 4_000_000, "seconds": 20, "channel_id": "C3", "title": "E"}})
    got = goldset.pick(n=10)
    assert [x["title"] for x in got] == ["A", "E"]


def test_pick_skips_hacks_experiments_and_non_english_titles(studio_home, monkeypatch):  # noqa: F811
    from studio import goldset, guard, ytpublic
    monkeypatch.setattr(guard, "locked_channel", lambda: None)
    titles = {"a": "Why is the sky blue?", "b": "Crazy Hack Hai Bai", "c": "Balloon Experiments That Feel Like Magic",
              "d": "बारिश में कपड़े सुखाने का तरीका", "e": "What if you fell into Jupiter"}
    monkeypatch.setattr(ytpublic, "search_shorts", lambda q, **k: [
        {"video_id": v, "channel_id": "C" + v} for v in titles])
    monkeypatch.setattr(ytpublic, "videos", lambda ids: {
        v: {"views": 5_000_000, "seconds": 40, "channel_id": "C" + v, "title": t} for v, t in titles.items()})
    assert sorted(x["title"] for x in goldset.pick()) == ["What if you fell into Jupiter", "Why is the sky blue?"]


def test_fill_keeps_only_narrated_shorts(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import goldset
    goldset._save_refs({"old": _ref({"pace": 3.0})})
    monkeypatch.setattr(goldset, "DOWNLOAD", lambda url, folder: (_video(folder / "r.mp4"), {"id": url[-1]}))
    talk = {"1": _words(n=40), "2": _words(n=3), "3": _words(n=40), "4": _words(n=40)}
    monkeypatch.setattr(goldset, "TRANSCRIBE", lambda p: talk[cur[0]])
    cur = [None]
    real_add = goldset.add

    def add(url, *a):
        cur[0] = url[-1]
        return real_add(url, *a)
    monkeypatch.setattr(goldset, "add", add)
    cands = [{"url": f"https://www.youtube.com/shorts/x{k}", "title": f"T{k}", "channel": "c", "views": 1}
             for k in "1234"]
    said = []
    assert goldset.fill(cands, n=2, fresh=True, say=said.append) == 2
    assert sorted(goldset.refs()) == ["1", "3"]                         # 2 had no narration, 4 wasn't needed
    assert any(s.startswith("dropped 2") for s in said)


def _said(text, start=0.0, gap=0.35):
    out, t = [], start
    for w in text.split():
        out.append({"w": w, "s": round(t, 2), "e": round(t + 0.3, 2)})
        t += gap
    return out


SCRIPT = ("Could you survive a day on Venus? The ground is hot enough to melt lead. A single day there lasts "
          "longer than its whole year, 243 Earth days. So which would you pick, Venus or Mars? Tell me in the comments.")


def test_content_finds_hook_peak_and_ending():
    from studio import goldset
    c = goldset.content(_said(SCRIPT))
    assert c["hook"] == "Could you survive a day on Venus?" and c["hook_shape"] == "challenge"
    assert c["hook_by"] == pytest.approx(6 * 0.35 + 0.3, abs=0.01)
    assert "243" in c["peak"] and 0.3 < c["peak_at"] < 0.7
    assert c["ending_type"] == "comment ask" and c["sentences"] == 5
    assert goldset.content([]) == {}


def _gold(monkeypatch=None, n=4):
    from studio import goldset
    talk = {"pace": 2.8, "words": 60}
    hooks = ["Could you survive a day on Venus?", "What if the Moon disappeared tonight?",
             "This rock is older than the Sun.", "How deep can a human dive?"]
    goldset._save_refs({str(i): dict(_ref(talk), views=(i + 1) * 1_000_000, title=f"T{i}",
                                     c=goldset.content(_said(hooks[i] + " " + SCRIPT.split("? ", 1)[1])))
                        for i in range(n)})


def test_writer_gets_their_hooks_and_shape_as_inspiration(studio_home, monkeypatch):  # noqa: F811
    from studio import config, goldset
    assert goldset.prompt_text() == ""                                    # no gold set yet: nothing added
    _gold()
    text = goldset.prompt_text()
    assert "TOP SCIENCE SHORTS FROM OTHER CHANNELS" in text and "never their words" in text
    assert "How deep can a human dive?" in text and "Venus" not in text.split("\n")[-1]   # most viewed first, 3 shown
    assert text.count("\n- ") == 3 and "big moment comes about" in text
    monkeypatch.setattr(config, "general", lambda: {"gold_examples": 0})
    assert goldset.prompt_text() == ""


def test_a_hook_copied_from_the_gold_set_is_sent_back(studio_home):  # noqa: F811
    from studio import goldset, script
    _gold()
    assert goldset.copied_hook("What if the Moon disappeared tonight? Tides stop.") is not None
    assert goldset.copied_hook("What if Earth lost its Moon?") is None
    assert any("copies another channel's hook" in p for p in script.hook_checks("What if the Moon disappeared tonight?"))
