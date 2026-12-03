"""The fact-check runs without web search when the page text Jarvis already read (free) covers every number
in the script; otherwise it searches the web as before."""
import json

from test_studio_foundation import studio_home  # noqa: F401

MOON = "The Moon is 384,400 km from Earth on average. Its surface gravity is 1.62 m/s2."
TOPIC = {"id": 1, "title": "t", "sources": [
    {"claim": "The Moon is 384,400 km away.", "url": "https://nasa.example/moon", "verdict": "reachable"},
    {"claim": "Mars is far.", "url": "https://other.example/mars", "verdict": "reachable"}]}
ANSWER = json.dumps({"claims": [{"line": 1, "verdict": "supported", "fact": "F1"}], "hooks": {"0": {
    "curiosity": 8, "clarity": 8, "specificity": 8, "honesty": 9, "speed": 8}}, "originality": 7,
    "inauthentic_risk": "low", "problems": []})


def _run(monkeypatch, lines, calcs=(), config=None):
    from studio import claude, config as cfg, db, script, topics
    monkeypatch.setattr(topics, "PAGE", lambda url: MOON if "moon" in url else "")
    if config is not None:
        real = cfg.general
        monkeypatch.setattr(cfg, "general", lambda: dict(real(), **config))
    seen = {}

    def runner(prompt, timeout, web):
        seen["p"], seen["web"] = prompt, web
        return ANSWER
    monkeypatch.setattr(claude, "RUNNER", runner)
    script.review({"hooks": ["How far is the Moon?"], "lines": lines, "calcs": list(calcs)}, TOPIC)
    return seen, db.get("offline_check_counts")


def test_numbers_all_in_the_page_text_means_no_web(monkeypatch):
    seen, counts = _run(monkeypatch, [{"text": "The Moon is 384,400 km away.", "facts": ["F1"]},
                                      {"text": "Light needs 1.28 seconds to cross it.", "facts": ["F1"]},
                                      {"text": "Picture three steps.", "facts": []}],
                        calcs=[{"expr": "384400/299792.458", "result": 1.28}])
    assert seen["web"] is False and "Judge ONLY from that text" in seen["p"]
    assert counts == {"offline": 1}


def test_a_number_missing_from_the_page_keeps_web_search(monkeypatch):
    seen, counts = _run(monkeypatch, [{"text": "The Moon drifts 3.8 cm a year.", "facts": ["F1"]}])
    assert seen["web"] is True and "open the page or search the web" in seen["p"]
    assert counts["web"] == 1 and "3.8" in counts["last_why"]


def test_an_unread_page_or_a_needs_line_keeps_web_search(monkeypatch):
    seen, _ = _run(monkeypatch, [{"text": "Mars is far away.", "facts": ["F2"]}])
    assert seen["web"] is True
    seen, _ = _run(monkeypatch, [{"text": "The Moon is 384,400 km away.", "facts": ["F1", "needs"]}])
    assert seen["web"] is True


def test_setting_off_always_searches(monkeypatch):
    seen, _ = _run(monkeypatch, [{"text": "The Moon is 384,400 km away.", "facts": ["F1"]}],
                   config={"offline_check": False})
    assert seen["web"] is True
