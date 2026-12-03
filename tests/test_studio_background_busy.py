"""PC, 2026-12-03: a scheduled upload sat in 'uploading' past its slot while the clipper edited, and an update
restart would have cut the clipper's edit. Uploads don't wait for the clipper; updates wait for both."""
import threading

from test_studio_foundation import studio_home  # noqa: F401


def test_an_upload_goes_out_while_the_clipper_is_busy(studio_home, monkeypatch):  # noqa: F811
    from studio import config, db, health, jobs
    config.set_values(enabled=True)
    seen = []
    for st in db.STATES[:10]:
        jobs.register(st, lambda v, ctx, st=st: seen.append(st) or db.STATES[db.STATES.index(st) + 1])
    a = jobs.create(idem_key="a")
    db.set_video(a, state="rendering")
    b = jobs.create(idem_key="b")
    db.set_video(b, state="uploading")
    monkeypatch.setattr(health, "clipper_busy", lambda: True)
    assert jobs.tick() == "processing" and seen == ["uploading"]       # the upload went, the render waited
    assert db.video(a)["state"] == "rendering"


def test_the_studio_says_when_either_lane_is_mid_stage(studio_home):  # noqa: F811
    from studio import jobs
    assert not jobs.working()
    jobs._writing.set()
    try:
        assert jobs.working() and not jobs.busy()           # busy() still means the main worker only
    finally:
        jobs._writing.clear()


def _jarvis_functions(*names):
    """Loads just these functions from jarvis.py (importing the whole app needs config.json and audio)."""
    import ast
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "jarvis.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    ns = {}
    exec(compile(ast.Module(body=body, type_ignores=[]), "jarvis.py", "exec"), ns)
    return ns, src


def test_updates_wait_for_the_clipper_and_the_studio(monkeypatch):
    from clipper import jobs as clip_jobs
    from studio import jobs as studio_jobs
    ns, src = _jarvis_functions("background_busy")
    bb = ns["background_busy"]
    monkeypatch.setattr(clip_jobs, "busy", lambda: False)
    monkeypatch.setattr(studio_jobs, "working", lambda: False)
    assert not bb()
    monkeypatch.setattr(clip_jobs, "busy", lambda: True)
    assert bb()
    monkeypatch.setattr(clip_jobs, "busy", lambda: False)
    monkeypatch.setattr(studio_jobs, "working", lambda: True)
    assert bb()
    # the updater's restart check and the restart wait both include it; is_busy() doesn't (the studio waits on it)
    assert "nightschool.busy() or background_busy()" in src
    assert "is_busy() or background_busy():" in src
    is_busy = src[src.index("def is_busy():"):src.index("def background_busy")]
    assert "background_busy" not in is_busy.split("\n\n")[0]
