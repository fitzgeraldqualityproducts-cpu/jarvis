"""Connor's own marks, shot by shot, held against the last check's (Connor's pick C, 2027-01-01).

Everything the cartoon maker is tuned by is one judge's count: "16 of 42 shots right". Looked at twice, the same pictures swing by about eight shots, and on cartoon 77 some shots it
failed looked fine. Whether its count is what Connor sees was never asked. So on the cartoon page every shot of a finished cartoon can be marked good or bad, and this module says how
the two agree: which shots the check failed and he liked (it is too strict there) and which it passed and he didn't (too mild), with what it had written about them.

strip()     the pictures of one shot as it is in the finished video: its start, middle and end, side by side
mark()      one shot good or bad (None takes the mark back); kept in the video's notes as "marks"
compare()   the two counts over the shots he marked, and the shots they differ on
state()     that for the page
overall()   every marked cartoon together: `python -m builder.marks`

Nothing here changes a verdict, a cartoon or the pass rule. No Claude calls."""
from builder import db, video_dir

AT = (.15, .5, .9)              # where in a shot its three pictures are taken
HIGH = 480                      # pixels: one picture of the strip


def _meta(v):
    return (db.loads(v["meta"], {}) if isinstance(v["meta"], str) else v["meta"]) or {}


def shots(meta):
    return [s for s in meta.get("shots") or [] if isinstance(s, dict) and "from" in s and "seconds" in s]


def strip(vid, n):
    """The file with shot n's three pictures, made once from the finished video, or None."""
    v = db.video(int(vid))
    rows = shots(_meta(v)) if v else []
    video = video_dir(vid) / "video.mp4"
    if not (1 <= int(n) <= len(rows)) or not video.is_file():
        return None
    out = video_dir(vid) / "marks" / f"{int(n):03d}.jpg"
    if out.is_file() and out.stat().st_mtime >= video.stat().st_mtime:
        return out
    import cv2
    from builder import check
    s = rows[int(n) - 1]
    cap = cv2.VideoCapture(str(video))
    try:
        got = [f for f in check._stills(cap, [s["from"] + s["seconds"] * u for u in AT]) if f is not None]
    finally:
        cap.release()
    if not got:
        return None
    small = [cv2.resize(f, (max(1, round(f.shape[1] * HIGH / f.shape[0])), HIGH), interpolation=cv2.INTER_AREA) for f in got]
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), cv2.hconcat(small), [cv2.IMWRITE_JPEG_QUALITY, 82])
    return out


def mark(vid, n, good):
    """Keeps one mark and says where the two counts stand."""
    v = db.video(int(vid))
    meta = _meta(v) if v else {}
    if not v or not (1 <= int(n) <= len(shots(meta))):
        raise ValueError("That shot isn't in this video.")
    mine = {k: bool(g) for k, g in (meta.get("marks") or {}).items()}
    if good is None:
        mine.pop(str(int(n)), None)
    else:
        mine[str(int(n))] = bool(good)
    db.merge_meta(int(vid), marks=mine)
    return told(compare(dict(meta, marks=mine)))


def checked(meta):
    """{shot: did the last check pass it}, or {} for a video it never looked at shot by shot."""
    report = meta.get("report") or {}
    if not report.get("looked", True) or "problems" not in report:
        return {}
    failed = {int(p["shot"]): str(p.get("wrong") or "") for p in report["problems"] if isinstance(p, dict) and not p.get("ok", True)}
    return {n: n not in failed for n in range(1, len(shots(meta)) + 1)}


def compare(meta):
    """{"shots", "marked", "yours", "jarvis", "agree", "strict": [shots the check failed and Connor liked], "mild": [passed, and he didn't], "why": {shot: what the check wrote}}."""
    mine, his = {int(k): bool(g) for k, g in (meta.get("marks") or {}).items()}, checked(meta)
    both = sorted(n for n in mine if n in his)
    wrote = {int(p["shot"]): str(p.get("wrong") or "") for p in (meta.get("report") or {}).get("problems") or [] if isinstance(p, dict) and p.get("wrong")}
    strict, mild = [n for n in both if mine[n] and not his[n]], [n for n in both if his[n] and not mine[n]]
    return {"shots": len(shots(meta)), "marked": len(mine), "yours": sum(mine.values()), "compared": len(both), "jarvis": sum(his[n] for n in both), "agree": len(both) - len(strict) - len(mild),
            "strict": strict, "mild": mild, "why": {n: wrote[n] for n in strict if n in wrote}}


def told(c):
    if not c["marked"]:
        return ""
    out = f"You: {c['yours']} of {c['marked']} good."
    if c["compared"]:
        out += f" Jarvis's check on the same shots: {c['jarvis']} of {c['compared']}. You agree on {c['agree']}."
        if c["strict"]:
            out += f" He failed {len(c['strict'])} you liked."
        if c["mild"]:
            out += f" He passed {len(c['mild'])} you didn't."
    return out + (f" {c['shots'] - c['marked']} still to mark." if c["marked"] < c["shots"] else "")


def state(meta):
    """What the page needs for one video: how many shots, the marks so far, and the sentence."""
    n = len(shots(meta))
    return {"shots": n, "marks": {k: bool(g) for k, g in (meta.get("marks") or {}).items()}, "told": told(compare(meta))} if n else None


def overall():
    """[(video id, title, compare())] for every cartoon with marks, the newest first."""
    out = []
    for v in db.q("SELECT id, title, meta FROM videos WHERE meta LIKE '%\"marks\"%' ORDER BY id DESC"):
        meta = _meta(v)
        if meta.get("marks"):
            out.append((v["id"], v["title"], compare(meta)))
    return out


def report(rows=None):
    rows = overall() if rows is None else rows
    if not rows:
        return "No cartoon has been marked yet: open one on the cartoon page and press \"Mark the shots\"."
    out, n, agree, strict, mild = [], 0, 0, 0, 0
    for vid, title, c in rows:
        out.append(f"Cartoon {vid} \"{title}\": {told(c)}")
        out += [f"  shot {s}: he liked it; the check wrote: {c['why'].get(s) or 'nothing'}" for s in c["strict"]]
        if c["mild"]:
            out.append("  passed by the check, not by him: shots " + ", ".join(map(str, c["mild"])))
        n, agree, strict, mild = n + c["compared"], agree + c["agree"], strict + len(c["strict"]), mild + len(c["mild"])
    if n:
        out.append(f"All together: {agree} of {n} shots the same ({agree / n:.0%}); the check was stricter than Connor in {strict} and milder in {mild}.")
    return "\n".join(out)


def main(args=None):
    print(report())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
