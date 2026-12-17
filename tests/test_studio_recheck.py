"""`python -m studio recheck <id>` (Connor, 2026-12-17): real Short 96 failed QA only on its sources. Re-running the
quality checks on the rendered video hands a pass back to the normal "ready" stage; anything else is refused."""
from studio import db, jobs, pipeline


def _failed_short(tmp_path, error="Permanent: failed QA: sources (1 supporting sources, 0 problems)",
                  stage_done="rendering", state="failed", file=True):
    vid = db.insert("INSERT INTO videos(state, title) VALUES ('failed', 'Short 96')")
    path = tmp_path / f"short-{vid}.mp4"
    if file:
        path.write_bytes(b"x")
    db.set_video(vid, state=state, stage_done=stage_done, error=error, error_kind="permanent",
                 path=str(path), finished=1.0, attempts=1)
    return vid


def _qa(monkeypatch, ok, seen):
    from studio import picfix, qa, video

    def check(vid):
        seen.append(vid)
        failed = [] if ok else [{"name": "sources", "detail": "0 supporting sources, 1 problems"}]
        return {"ok": ok, "checks": [], "failed": failed}
    monkeypatch.setattr(qa, "check", check)
    monkeypatch.setattr(video, "metadata", lambda vid: {})
    monkeypatch.setattr(video, "render", lambda *a, **k: (_ for _ in ()).throw(AssertionError("re-rendered")))
    monkeypatch.setattr(picfix, "request", lambda vid, fr: False)


def test_a_qa_only_failure_that_now_passes_becomes_ready(tmp_path, monkeypatch):
    seen = []
    _qa(monkeypatch, True, seen)
    vid = _failed_short(tmp_path)
    state, msg = pipeline.recheck(vid)
    assert state == "ready" and "passed" in msg and seen == [vid]
    v = db.video(vid)
    assert v["state"] == "ready" and v["stage_done"] == "validating"
    assert v["error"] is None and v["owner"] is None and v["finished"] is None
    assert jobs.claim(states=["ready"])["id"] == vid          # the worker's normal publish path takes it


def test_still_failing_goes_back_to_failed_with_the_new_reason(tmp_path, monkeypatch):
    seen = []
    _qa(monkeypatch, False, seen)
    vid = _failed_short(tmp_path)
    state, msg = pipeline.recheck(vid)
    assert state == "failed" and "still doesn't pass" in msg and "1 problems" in msg
    assert db.video(vid)["state"] == "failed"


def test_only_qa_failures_with_a_video_on_disk_are_rechecked(tmp_path, monkeypatch):
    seen = []
    _qa(monkeypatch, True, seen)
    cases = [
        _failed_short(tmp_path, error="Permanent: the narration is 70 s", stage_done="generating_audio"),
        _failed_short(tmp_path, state="rejected", error="TEST SHORT: sample only, never upload"),
        _failed_short(tmp_path, state="published"),
        _failed_short(tmp_path, file=False),
    ]
    for vid in cases:
        before = dict(db.video(vid))
        state, msg = pipeline.recheck(vid)
        assert state is None and "can't be re-checked" in msg
        assert dict(db.video(vid))["state"] == before["state"]
    assert pipeline.recheck(9999)[0] is None
    assert seen == []
