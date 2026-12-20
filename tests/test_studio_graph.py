"""The studio's knowledge as linked Obsidian notes (Connor, 2026-12-20), and Connor's own notes read back."""
import json
import time

from tests.test_studio_foundation import studio_home  # noqa: F401


def _seed():
    from studio import db, lessons, picmemory, storymemory, taste
    tid = db.insert("INSERT INTO topics(title, fingerprint, pillar, kind, status) VALUES(?,?,?,?,?)",
                    "How many sunrises on the ISS?", "iss", "space", "number", "used")
    vid = db.insert("INSERT INTO videos(topic_id, idem_key, state, title, meta, created, duration) VALUES(?,?,?,?,?,?,?)",
                    tid, "k1", "failed", "16 Sunrises a Day", json.dumps({"final_review": {
                        "score": 5, "problems": [{"severity": "major", "issue": "Saturn looks squashed"}],
                        "improve": {"pictures": "a real photo of the ISS"}}}), time.time(), 23.0)
    db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
              "VALUES(?,?,?,?,?,?,?,?,?)", vid, 1, "[]", "How many sunrises?", "How many sunrises?\nSixteen.", "{}",
              "{}", "passed", time.time())
    lessons.record("script", ["one question: the payoff never says how many"], {"id": tid, "pillar": "space"}, vid)
    storymemory.record([{"hard": True, "kind": "unexplained_number", "sentence": "Sixteen a day.",
                         "missing": "the orbit time", "fix": "say 90 minutes first"}], {"id": tid}, vid, 1)
    picmemory.note(vid, {"real": "Saturn"}, "Saturn spins", "squashed, looks like an egg")
    db.put(taste.KEY, {str(vid): {"v": 1, "t": time.time()}})
    return vid


def test_build_writes_linked_notes_and_keeps_connors_notes(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import graph, obsidian
    v = tmp_path / "Vault"
    v.mkdir()
    monkeypatch.setattr(obsidian, "vault", lambda: v)
    vid = _seed()
    res = graph.build()
    base = v / "HussUniversity" / "Knowledge"
    short = (base / "Shorts" / f"Short {vid}.md").read_text()
    assert "[[Topic - Space]]" in short and "[[Lesson - Payoffs that didn't answer the hook]]" in short
    assert "[[Picture - Saturn]]" in short and "[[Story - Unexplained number]]" in short
    assert "Final review: 5/10" in short and "thumbs up" in short and "> Sixteen." in short
    assert f"[[Short {vid}]]" in (base / "Lessons" / "Lesson - Payoffs that didn't answer the hook.md").read_text()
    assert "say 90 minutes first" in (base / "Story" / "Story - Unexplained number.md").read_text()
    hub = (base / "Studio brain.md").read_text()
    assert "[[Picture - Saturn]]" in hub and "[[Home]]" in hub
    assert "[[Studio brain]]" in (v / "Home.md").read_text()
    assert res["written"] == res["notes"] >= 6
    # Connor writes under "My notes"; a rebuild keeps it, rewrites nothing unchanged, and the studio reads it back
    pic = base / "Pictures" / "Picture - Saturn.md"
    pic.write_text(pic.read_text() + "\nAlways use the Cassini photo of Saturn.\n")
    assert graph.build()["written"] == 0
    assert "Cassini photo" in pic.read_text()
    assert "Cassini photo" in graph.connor_notes("video", "Saturn spins so fast it bulges")
    assert graph.connor_notes("video", "The Moon is cold") == ""
    hubp = base / "Studio brain.md"
    hubp.write_text(hubp.read_text() + "\nNever open with a date.\n")
    got = graph.connor_notes("script", {"pillar": "space"})
    assert "Never open with a date" in got and "Cassini" not in got and len(got) < 800


def test_no_vault_or_switched_off_does_nothing(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import config, graph, obsidian
    monkeypatch.setattr(obsidian, "vault", lambda: None)
    assert graph.build() is None and graph.connor_notes("script", {}) == ""
    v = tmp_path / "V"
    v.mkdir()
    monkeypatch.setattr(obsidian, "vault", lambda: v)
    config.set_values(obsidian_graph=False)
    assert graph.maybe_run() is None and not (v / "HussUniversity").exists()


def test_note_names_are_safe_on_windows():
    from studio import graph
    assert graph.safe('a/b:c*?"<>|[x]#^') == "a b c x"
    assert graph.safe("") == "Untitled"
