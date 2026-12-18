"""The vault's Home note (Connor's pick A, 2026-12-18) and the weekly report's wording fixes (pick B)."""


def test_home_lists_reports_and_talks_newest_first_and_keeps_connors_text(tmp_path):
    from studio import obsidian
    v = tmp_path / "Vault"
    (v / "HussUniversity" / "Weekly reports").mkdir(parents=True)
    (v / "Jarvis" / "Conversations").mkdir(parents=True)
    for d in ("2026-12-03", "2026-12-10"):
        (v / "HussUniversity" / "Weekly reports" / f"{d}.md").write_text("x")
    (v / "Jarvis" / "Conversations" / "2026-12-17.md").write_text("x")
    path = obsidian.home(v)
    text = path.read_text()
    assert text.startswith("# Home")
    assert text.index("2026-12-10|") < text.index("2026-12-03|")
    assert "[[Jarvis/Conversations/2026-12-17|Thu Dec 17, 2026]]" in text
    path.write_text("# Home\n\nMy own line\n\n" + text.split("\n\n", 2)[2] + "\nAfter the list\n")
    (v / "HussUniversity" / "Weekly reports" / "2026-12-17.md").write_text("x")
    text = obsidian.home(v).read_text()
    assert "My own line" in text and "After the list" in text and "2026-12-17|" in text
    assert text.count(obsidian.START) == 1


def test_home_is_added_below_an_existing_note_without_markers(tmp_path):
    from studio import obsidian
    (tmp_path / "Home.md").write_text("# My start page\n")
    text = obsidian.home(tmp_path).read_text()
    assert text.startswith("# My start page\n") and "None yet." in text


def test_rewatched_shares_show_as_100_percent():
    from studio.analytics import share
    assert share(None) == "not available yet"
    assert share(0.34) == "34%"
    assert share(1.61) == "100% (rewatched)"


def test_mistake_names_are_plain_words(monkeypatch):
    from studio import lessons
    monkeypatch.setattr(lessons, "counts", lambda now=None: {"missing_value": 3, "brand_new_code": 1})
    text = lessons.summary()
    assert "missing_value" not in text and "brand new code 1" in text
