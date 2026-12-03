"""Seeing where Claude use goes: per-job token totals in the studio, two weeks of Jarvis-wide background
counts, and the plain-words `python -m studio usage` report."""
import datetime
import json
import subprocess

from test_studio_foundation import studio_home  # noqa: F401


def _done(stdout):
    return subprocess.CompletedProcess([], 0, stdout, "")


def test_each_job_keeps_its_own_token_totals(monkeypatch):
    import brain
    from studio import claude, db
    sizes = iter([(100, 2000), (300, 500), (50, 40)])

    def fake(cmd, timeout, cwd=None):
        out, cached = next(sizes)
        return _done(json.dumps({"result": "{}", "is_error": False, "usage": {
            "input_tokens": 10, "cache_read_input_tokens": cached, "output_tokens": out}}))
    monkeypatch.setattr(brain, "find_claude", lambda: "claude")
    monkeypatch.setattr(brain, "_run_claude", fake)
    claude.ask_json("check", purpose="fact-check: Moon")
    claude.ask_json("check again", purpose="fact-check: Mars")
    claude.ask_json("rate", purpose="rate topic ideas")
    u = db.get(f"claude_usage_{claude._today()}")
    assert u["by"] == {"fact-check": 2, "rate topic ideas": 1}              # the old count is unchanged
    fc = u["jobs"]["fact-check"]
    assert fc["calls"] == 2 and fc["output"] == 400 and fc["cached"] == 2500 and fc["input"] == 20
    report = claude.week_report(7)
    assert "fact-check: 2 calls, 0k written" in report
    assert report.index("fact-check") < report.index("rate topic ideas")


def test_report_counts_thrown_away_shorts():
    from studio import claude, db
    db.put(f"claude_usage_{claude._today()}", {"calls": 9, "input": 5000, "cached": 0, "output": 3000,
                                                "by": {"script": 9}})
    for state in ("rejected", "failed", "published"):
        db.insert("INSERT INTO videos(idem_key, state, created, updated) VALUES(?,?,?,?)",
                  f"k-{state}", state, __import__("time").time(), __import__("time").time())
    report = claude.week_report(7)
    assert "Real Shorts started: 3. Kept: 1. Thrown away by checks: 2. Still being made: 0" in report
    assert "about 9 Claude calls per kept Short" in report
    assert "script: 9 calls" in report                       # older days without sizes still list counts


def test_pass_rate_leaves_out_tests_and_counts_calls_per_short(monkeypatch):
    import brain
    from studio import claude, db, timings
    now = __import__("time").time()
    ids = {}
    for key, state, err in (("kept", "published", None), ("bin", "rejected", "critic hook 4"),
                            ("test", "rejected", "TEST SHORT: sample only, never upload"), ("wip", "scripting", None)):
        ids[key] = db.insert("INSERT INTO videos(idem_key, state, error, created, updated) VALUES(?,?,?,?,?)",
                             key, state, err, now, now)
    monkeypatch.setattr(brain, "find_claude", lambda: "claude")
    monkeypatch.setattr(brain, "_run_claude", lambda cmd, timeout, cwd=None: _done(json.dumps(
        {"result": "{}", "is_error": False, "usage": {"input_tokens": 5, "output_tokens": 7}})))
    for vid, n in ((ids["kept"], 4), (ids["bin"], 2)):
        with timings.video(vid):
            for _ in range(n):
                claude.ask_json("x", purpose="script: t")
    claude.ask_json("x", purpose="rate topic ideas")         # not inside a Short: counted in the total only
    pr = claude.pass_rate(7)
    assert (pr["started"], pr["kept"], pr["binned"], pr["in_progress"], pr["tests"]) == (3, 1, 1, 1, 1)
    assert pr["calls"] == 7 and pr["per_kept"] == 7 and pr["kept_avg"] == 4 and pr["binned_avg"] == 2
    assert db.get(f"claude_video:{ids['kept']}")["output"] == 28
    report = claude.week_report(7)
    assert "(50% of finished ones passed). Test Shorts: 1." in report
    assert "a kept Short used 4 calls on average, a thrown-away one used 2 before it stopped" in report


def test_budget_keeps_two_weeks(monkeypatch):
    import budget
    path = budget._file()
    days = {}
    for n in range(1, 20):
        d = (datetime.date.today() - datetime.timedelta(days=n)).isoformat()
        days[d] = {"used": n, "by": {"studio": n}}
    yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    path.write_text(json.dumps({"day": yesterday, "used": 7, "by": {"studio": 5, "clipper": 2},
                                "history": {d: v for d, v in days.items() if d != yesterday}}))
    budget.spend("routines")                                  # a new day: yesterday moves into the history
    st = json.loads(path.read_text())
    assert st["day"] == budget._today() and st["used"] == 1
    assert st["history"][yesterday] == {"used": 7, "by": {"studio": 5, "clipper": 2}}
    assert len(st["history"]) == budget.KEEP_DAYS
    w = budget.week(7)
    # today 1 + yesterday 7 + days 2..6 (2+3+4+5+6)
    assert w["total"] == 1 + 7 + 20 and len(w["days"]) == 7
    assert w["by"] == {"routines": 1, "studio": 5 + 20, "clipper": 2}


def test_budget_without_history_still_works():
    import budget
    budget.spend("studio")
    assert budget.week()["total"] == 1 and budget.today()["used"] == 1


def test_usage_report_command(capsys):
    from studio import __main__ as cli, claude, db
    db.put(f"claude_usage_{claude._today()}", {"calls": 4, "input": 1000, "output": 500, "by": {"script": 4}})
    assert cli.main(["usage", "--report"]) == 0
    assert "Studio Claude use, last 7 days: 4 calls" in capsys.readouterr().out
