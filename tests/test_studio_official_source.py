"""The "sources" check (Connor, 2026-12-17: "fix the one source problem"). Real Short 96 and every lightning test
failed only on "1 supporting sources": one NASA page backed every line. One official page that confidently backs
every checked line now passes; one ordinary page, a shaky match, or any wrong claim still fails."""


def _src(video_id, url, tier, confidence, verdict="supported", line="line 2"):
    from studio import db
    db.insert("INSERT INTO sources(video_id, claim, url, verdict, tier, confidence) VALUES (?,?,?,?,?,?)",
              video_id, line, url, verdict, tier, confidence)


def test_two_different_pages_pass():
    from studio import qa
    _src(1, "https://a.example.com/x", 1, 0.9)
    _src(1, "https://b.example.com/y", 1, 0.9, line="line 3")
    ok, msg = qa.sources_ok(1)
    assert ok and msg.startswith("2 supporting sources")


def test_one_official_page_backing_every_line_passes():
    from studio import qa
    url = "https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html"
    _src(2, url, 3, 0.97)
    _src(2, url, 3, 0.95, line="line 3")
    ok, msg = qa.sources_ok(2)
    assert ok and "one official source" in msg


def test_one_ordinary_page_still_fails():
    from studio import qa
    url = "https://www.ebsco.com/research-starters/rhode-island"
    _src(3, url, 1, 0.97)
    _src(3, url, 1, 0.96, line="line 5")
    assert qa.sources_ok(3) == (False, "1 supporting sources, 0 problems")


def test_one_official_page_with_a_shaky_match_fails():
    from studio import qa
    url = "https://science.nasa.gov/sun/facts/"
    _src(4, url, 3, 0.99)
    _src(4, url, 3, 0.6, line="line 4")
    assert not qa.sources_ok(4)[0]


def test_a_wrong_claim_always_fails():
    from studio import qa
    _src(5, "https://a.nasa.gov/x", 3, 0.99)
    _src(5, "https://b.nasa.gov/y", 3, 0.99, line="line 3")
    _src(5, "https://c.example.com/z", 1, 0.9, verdict="wrong", line="line 4")
    ok, msg = qa.sources_ok(5)
    assert not ok and msg == "2 supporting sources, 1 problems"


def test_no_sources_fails():
    from studio import qa
    assert qa.sources_ok(6) == (False, "0 supporting sources, 0 problems")
