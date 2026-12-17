"""The motion pack (Iteration 2 upgrade, Connor 2026-12-17): "eliminate the static slideshow effect".

Short 103 held each of its 4 pictures for up to 5 seconds while only the captions changed. Everything needed to stop
that was already built but switched off for real Shorts, one switch at a time:
- storyboard shots (art.shots_on): a new picture about every 1.5-2 s, one per sentence, same moment from a new angle
- the lively edit (engines "edit": "lively"): the animated diagrams (bars, equation, thermometer, the climb gauge...)
- the brisk camera (motion "brisk"): every picture keeps moving

config studio "motion_pack": true turns the three on together for real Shorts (OFF until Connor approves a sample).
`studio test --new-looks` uses it for that run only. A switch set on its own ("shots", "camera", engines "edit")
still works as before."""

FORCE = False          # --new-looks sets this for one run (config untouched)


def on():
    if FORCE:
        return True
    try:
        from studio import config
        return config.general().get("motion_pack", False) is True
    except Exception:
        return False
