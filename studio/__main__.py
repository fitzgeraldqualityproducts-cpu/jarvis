"""python -m studio status | check | run | toolchain | test-short [folder]
  run         the worker in the foreground (Ctrl+C stops it safely)
  usage       the studio's Claude use per day (calls, tokens, seconds, web searches, by job)
  toolchain   checks every free tool is installed, with versions and licences
  test-short  makes one real 1080x1920 test Short with narration and times each step (never uploads)
  add-key     saves a read-only YouTube Data API key for research (reads it from the keyboard)
  research    researches the candidate niches, scores them, picks one and writes the Top 10 report
              (--no-youtube skips YouTube data; --run <id> resumes a run; --rechoose "<reason>" replaces the niche)
  report      rewrites the last run's report
  brand       channel names (handles checked), logo, banner, description, brand guide
  connect     signs in to the NEW business channel and locks the studio to it
  verify      checks the connection: right channel, upload and analytics permission (changes nothing)
  protect     adds a channel (@handle or UC id) that the studio must never publish to
  ideas       finds new Short topics for the 2 pillars with the fewest ideas, scores them, lists the best
              (--free: from Wikipedia + upcoming launches via the local brain; only the rating uses Claude)
              (--all every pillar; --list only lists; --pillar "<name>")
  rollcall    checks every video tool the studio is set to use, holds autopilot if one stays broken
  plan-sample the local brain plans a finished Short's visuals (no Claude), next to Claude's (--render builds it: ~1 call, the picture check)
  smoke       rebuilds the latest finished Short with the classic tools (no Claude) to prove rendering works
  next        shows the idea Jarvis would make next (--take marks it as picked)
  script      makes one real script for the next idea: hooks, fact-check, narration (never uploads)
              (--topic <id> picks the idea; --no-voice skips narration)
  video       makes a finished test Short: the waiting narrated script (or a new one), visuals, captions,
              render, metadata and the QA gate (--video <id>); never uploads
  pack        a Short's output pack: final script, shot list with timing, titles, thumbnail concept,
              description and notes (pack <video id>; also saved as pack.md next to the Short)
  recheck     re-runs the quality checks on a real Short that failed only at QA, using its rendered video
              (recheck <video id>; no re-render); a pass makes it ready for the normal posting schedule
  promote     makes a held test Short a real one, only on Connor's yes (promote <video id>; no re-render): it must pass
              every check, then goes out on the normal posting schedule
  hold        takes a finished Short that passed out of the posting line (hold <video id>), to be re-made or promoted
              later; its idea stays its own (--let-go: gives the idea back for a new Short)
  approve     lets a Short held for your review (originality 5/10, everything else strong) go out like any
              other (approve --video <id>); without it, a held Short never goes out by itself
  test        a held test Short in one go: waits while a real Short is mid-step (--wait <minutes>, default 30,
              then gives up without touching anything), pauses the studio, writes a fresh script in a new video
              of its own (--topic <id> picks the idea) and makes it with the new looks (video --new-looks, same
              options; --video <id> re-renders only a held test or failed video, and --video <id> --rescript
              writes that video's idea again with today's rules in a new held video), holds it as "TEST SHORT:
              sample only, never upload" and resumes the studio, even if it fails; if this window dies, the
              studio un-pauses itself within 15 minutes. It never adopts or changes a real Short.
  upload      uploads the newest finished Short as PRIVATE to the business channel, after you confirm
              (--video <id>); then checks YouTube processed it
  dashboard   opens the live dashboard (Jarvis's own page if Jarvis is running, else serves it itself)
  publish-mode  shows or sets how finished Shorts go out: manual (default), private, public
  drive       Google Drive backup: drive connect | drive (status) | drive backup | drive restore <video id>
              backup copies finished Shorts and reports, checks each copy, then clears Mac copies that are
              on YouTube and safe on Drive (after drive_keep_local_days; --now skips the wait)
  engines     the upgraded video tools (Chatterbox voice, whisperX timing, Manim animation, Remotion captions):
              engines (status) | engines install [tool|all] | engines check | engines use on|off [area...] [--if-ready]
  handover    moves the business to another computer: handover export (old one; switches it off there)
              | handover import [zip] [--replace] (new one; autopilot stays off) | handover undo
  sheet       a frame sheet of a Short (sheet <video id> [out.jpg]): one frame a second plus the real last frame
  story       the story check on a Short's newest script (story <video id>): every number traced to what the
              viewer heard, units, the model, and the checker's story notes; plus recent story lessons. Read only
  localtest   offline test of the PC's own AI model on past Shorts (drafts, word-count fits, stiff-line fixes,
              picture checks) next to what Claude did; saves nothing and changes no setting. --judge adds one
              Claude judging call per idea; --n, --drafts, --model, --vision, --parts drafts,length,polish,stills
  goldset     the gold standard: top science Shorts from other channels, measured here (pace, cuts, hook,
              captions, loudness, length), and studio Shorts scored against them as notes only:
              goldset (show) | goldset pick [--add [--fresh]] | goldset add <link|file> | goldset remove <id> | goldset score <video>
              (a reference is downloaded, measured and deleted at once; only its numbers are kept; no Claude calls)
  stops       how many Shorts passed or stopped at the script stage, and why (--since YYYY-MM-DD); read only
  vault       writes the studio's knowledge into the Obsidian vault as linked notes now (Shorts, lessons, pictures,
              topics, story checks; HussUniversity/Knowledge, hub "Studio brain"); only writes notes, no Claude call
  failreview  the week's failed, binned, rewritten and redrawn Shorts and their Claude calls (--days N, --save); read only
  refsample   the reference-picture check for "object_ref": one car (or refsample "<thing>" "<place>" ...) drawn in
              three places from words only, next to the same following one reference picture; on the PC, no
              Claude call, changes nothing (--new-looks: with the photo-real model the test Shorts use;
              --model lightning|realvis|turbo: in that picture model; --real "<machine>": its reference cut out
              of its real photo, plus a row that follows the photo's outlines)
  similar     the most alike earlier topics by meaning (to tune "duplicate_meaning_at")
  footage     stock footage (Pixabay/Pexels free key, NASA no key): footage connect (asks for a key) | footage (status)
  reviewcal   --videos 93,94 [--times 2]: asks the labelled final-cut review about finished Shorts and compares it with
              the review they got (1-2 Claude calls each; changes nothing)
  checkcal    every picture check run on the scene pictures of reviewed Shorts against what their final reviews
              flagged: catch rates and suggested settings (--videos 80-90); changes nothing, no Claude call
  picmemory   what the studio learned from rejected pictures (subjects, why, which go to a real photo first); no Claude call
  sample      makes a side-by-side sample with the upgraded tools from a finished Short (--video <id>):
              its voice and video next to the current ones; changes nothing and uploads nothing.
              --footage: a Short planned before stock footage existed gets footage searches (one Claude call)
  --new-writer (test, script): this run only, scripts by the short rulebook on Opus 5.6 (studio/writer.py)
  --new-planner (test, video): this run only, pictures planned and checked by the short rulebook on Opus 5.6
              (studio/director.py)
  --new-looks (video, sample): this run only, with the looks that wait for Connor's OK (storyboard shots, the
              wave/ruler/demonstration diagrams, bold captions, 768x1344 pictures); the saved settings are not changed
  --style 3d|real (with --new-looks: test, video, sample): this run only, the picture style; "3d" = clean 3D
              render, no real photo inserts. `sample --video <id> --new-looks --style 3d` re-renders a finished
              Short in that style with the same script, voice and timing and no Claude calls (sample/short_3d.mp4)
  --lively (video, sample, test): this run only, the lively camera: every picture keeps moving at a steady speed
              (config "camera": "lively" makes it the default once Connor OKs a sample)
  --brisk (video, sample, test): this run only, the brisk camera: the lively camera at twice the speed, and
              push-in pictures drift too (config "camera": "brisk" makes it the default once Connor OKs a sample)
  --picks (video, sample, test): this run only, the cleaner RealVisXL picture model and the tighter voice
  --better-pictures (video, sample, test): this run only, the picture quality fixes (2026-12-12): photo-real
              pictures sharpened at half strength, planets/moons/stars drawn from real photos on a star field,
              counting lines ("11 Moons each as wide as the US") drawn exactly, picture memory used (studio/picmemory.py). `sample --video <id> --new-looks
              --style real --better-pictures` re-renders a finished Short with no Claude calls (sample/short_real_better.mp4)
  --format guess|survive|rank (script, test): this run only, the new script is told in that fun format
              (studio/formats.py; config "fun_formats" stays as it is)
  --emotion (test, script, video, sample, voicesample): this run only, the voice emotion that waits for Connor's
              OK: calm, slightly quicker setup lines, a short dramatic pause and the most feeling on the peak line,
              a playful ending (config "voice_emotion" stays as it is)
  voicesample the voice emotion next to today's even read for a finished Short (voicesample --video <id>): two WAVs
              in its sample folder, Chatterbox only, no Claude call, no render, nothing saved or uploaded"""
import json
import os
import sys
import time
from pathlib import Path

from studio import health, jobs, status


def _reveal(path):
    """Opens a file or folder in the computer's own app (Finder / Explorer / the default player)."""
    import subprocess
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", str(path)])
        elif sys.platform == "win32":
            os.startfile(str(path))
    except Exception:
        pass


def _engines(argv):
    from studio import engines
    sub = argv[1] if len(argv) > 1 else "status"
    if sub == "install":
        which = argv[2] if len(argv) > 2 and argv[2] != "all" else None
        for tool in ([which] if which else list(engines.SPECS)):
            try:
                engines.install(tool)
                ok, why = engines.check(tool)
                print(f"{tool}: {'ready' if ok else 'NOT ready'} ({why})")
            except Exception as e:
                print(f"{tool}: couldn't install ({e})")
    elif sub == "check":
        for tool in engines.SPECS:
            ok, why = engines.check(tool)
            print(f"{tool}: {'ok' if ok else 'not ready'} ({why})")
    elif sub == "use":
        on = len(argv) < 3 or argv[2] != "off"
        areas = [a for a in argv[3:] if a in engines.DEFAULTS] or None
        if on and "--if-ready" in argv:                  # only switch on the tools that pass their check here
            keep = []
            for area in areas or list(engines.DEFAULTS):
                tool = engines.TOOL_FOR.get(area)
                ok, why = engines.check(tool) if tool else (True, "no tool of its own")
                print(f"{area} ({tool or 'style'}): {'switching on' if ok else 'not ready, left as it is'} ({why})")
                if ok:
                    keep.append(area)
            areas = keep
            if not areas:
                print(json.dumps(engines.status(), indent=2))
                return 0
        print(json.dumps(engines.use(on, areas), indent=2))
    print(json.dumps(engines.status(), indent=2))
    return 0


def _picks(argv):
    """--picks: the 2026-12-04 quality picks that wait for Connor's OK (the cleaner RealVisXL picture model and the
    tighter voice) on for this run only (config untouched)."""
    if "--picks" not in argv:
        return False
    from studio import art, narration
    art.model_name = lambda: "realvis"
    narration.tighten = lambda: (narration.TIGHT_PAUSE, narration.TIGHT_TEMPO)
    print("Quality picks on for this run only: RealVisXL Lightning pictures (downloads ~7 GB to D: the first time) "
          "and the tighter voice (shorter pauses, 8% faster).")
    return True


def _lively(argv):
    """--lively / --brisk (test, video, sample): the lively or brisk camera for this run only (studio/motion.py;
    config untouched)."""
    lively, brisk = "--lively" in argv, "--brisk" in argv
    if not (lively or brisk):
        return False
    from studio import motion
    motion.camera_mode = lambda: "lively"
    if brisk:
        motion.brisk = lambda: True
        print("Brisk camera on for this run only: every picture keeps moving at twice the lively speed, "
              "push-in pictures drift too.")
    else:
        print("Lively camera on for this run only: every picture keeps moving, at a steady speed sized to its scene.")
    return True


def _better(argv):
    """--better-pictures (test, video, sample): the picture quality fixes that wait for Connor's OK, this run only
    (config untouched): half-strength sharpening of photo-real pictures, planets drawn from real photos, counts."""
    if "--better-pictures" not in argv:
        return False
    from studio import art, space
    real_model = lambda: art.photo_real_on() and art.model_name() in ("realvis", "lightning")   # noqa: E731
    art.sharpen_mix = lambda: art.HALF_MIX if real_model() else 1.0
    art.skip_sharpen = lambda: False
    space.bodies_on = lambda: True
    space.count_on = lambda: True
    from studio import picmemory
    picmemory.on = lambda: True
    print("Better pictures on for this run only: photo-real pictures sharpened at half strength, planets, moons and "
          "stars drawn from real photos, counting lines drawn exactly, lessons from earlier rejected pictures used.")
    return True


def _new_looks(argv):
    """--new-looks: switches the looks that wait for Connor's OK on for this run only (config untouched).
    --picks (see _picks) works on its own or together with it. --lively and --better-pictures too."""
    _picks(argv)
    _lively(argv)
    _better(argv)
    if "--new-looks" not in argv:
        return False
    from studio import art, footage, video
    art.shots_on = lambda: True
    video.type_style = lambda: "bold"
    footage.photos_on = lambda: True
    art.gen_size = lambda: (art.HD_W, art.HD_H)       # Video 35 audit: more real detail per picture (768x1344)
    # Grok's eighth directive (2026-12-10): one visual language with the real photos, so the paintings are
    # photo-real, by RealVisXL (downloads ~7 GB to D: the first time), with one colour grade (art.grade_on)
    art.photo_real_on = lambda: True
    art.model_name = lambda: "realvis"
    # 2026-12-11: a returning object (the bed, the car) is drawn once and every later shot follows that picture
    # (IP-Adapter, downloads ~1.9 GB to D: the first time)
    art.object_ref_on = lambda: True
    art.cutout_on = lambda: True          # a real machine's reference is cut out of its real photo (Segment Anything)
    art.guide_on = lambda: True           # a broken machine is repainted along its real photo's outlines (ControlNet)
    from studio import motionpack           # Iteration 2 upgrade: shots + animated diagrams + brisk camera together
    motionpack.FORCE = True
    video.count_on = lambda: True           # ChatGPT directive 3, pick 5: the count diagram
    video.meaning_on = lambda: True         # system upgrade 2026-12-20: pictures planned by what each one teaches
    video.forces_on = lambda: True          # Short 114, pick 2: the push-vs-pull arrows
    video.drawings_on = lambda: True        # Shorts 115/116: the shape and crowd drawings
    from studio import openphoto
    from studio import craft3d, journey
    journey.FORCE = True                      # 2026-12-23: the moving distance diagram
    craft3d.FORCE = True                      # 2026-12-23: a named spacecraft is NASA's own 3D model, filmed moving
    openphoto.FORCE = True                    # 2026-12-22: a second real photo in the opening
    from studio import panels
    panels.FORCE = True                       # 2026-12-22: "two pyramids" shown twice
    art.rich_on = lambda: True              # 2026-12-21: richer picture descriptions, framing per shot
    _style(argv)
    print("New looks on for this run only: storyboard shots, wave/ruler/demonstration diagrams, bold captions, real "
          "photos of named things, photo-real pictures (RealVisXL) at 768x1344, one colour grade, returning objects "
          "kept identical from one reference picture (cut out of the real photo for real machines), broken machines "
          "redrawn along their real photo's outlines, the motion pack (a new picture every 1.5-2 s, animated "
          "diagrams, the brisk camera), the count diagram, pictures planned by what each one teaches and richer "
          "picture descriptions.")
    return True


def _new_writer(argv):
    """--new-writer (test, script): the short rulebook and its own Claude model for this run only (studio/writer.py),
    until Connor approves a sample. Config is not changed."""
    if "--new-writer" not in argv:
        return False
    from studio import writer
    writer.FORCE = True
    print(f"New writer on for this run only: the short rulebook, written by {writer.model() or 'the usual model'}.")
    return True


def _new_planner(argv):
    """--new-planner (test, video): pictures planned and checked by the short rulebook on its own Claude model for this
    run only (studio/director.py), until Connor approves a sample. Config is not changed."""
    if "--new-planner" not in argv:
        return False
    from studio import director
    director.FORCE = True
    print("New picture planner on for this run only: the short rulebook and picture check, by "
          f"{director.model() or 'the usual model'}.")
    return True


STYLES = ("3d", "real")


def _style(argv):
    """--style 3d|real (test, video, sample; with --new-looks): the picture style for this run only, to compare art
    styles (Connor, 2026-12-11). "real" is the photo-real look --new-looks already uses. "3d" is a clean stylised 3D
    render (art.STYLE["3d"]) with no real NASA/Wikimedia photo inserts (a real photo between 3D renders would
    clash) and so no cut-outs or outline guides from them. Grok's thirteenth directive (2026-12-11): SDXL-Turbo
    turned the 3D lightning into spikes, so 3D is painted by RealVisXL too (true-to-life shapes), and only enlarged,
    not sharpened. Config is not changed."""
    if "--style" not in argv:
        return None
    want = argv[argv.index("--style") + 1].lower() if argv.index("--style") + 1 < len(argv) else ""
    if want not in STYLES:
        raise SystemExit(f"--style must be one of {', '.join(STYLES)}")
    if want == "3d":
        from studio import art, footage
        art.photo_real_on = lambda: False
        art.model_name = lambda: "realvis"
        art.skip_sharpen = lambda: True
        art.style_for = lambda look: art.STYLE["3d"] if look == "hud" else art.STYLE.get(look, art.STYLE["diagram"])
        footage.photos_on = lambda: False
        art.cutout_on = lambda: False
        art.guide_on = lambda: False
        print("Style for this run: clean 3D render (RealVisXL), no real photo inserts.")
    else:
        print("Style for this run: photo-real (RealVisXL), with real photos of named things.")
    return want


def _sample(argv):
    """The upgraded voice and video for a finished Short, next to the current ones (nothing saved)."""
    import shutil
    import subprocess
    from studio import data_dir, db, engines, narration, qa, script, video
    health.startup()
    _new_looks(argv)
    if "--video" in argv:
        vid = int(argv[argv.index("--video") + 1])
    else:
        r = db.one("SELECT v.id FROM videos v JOIN voiceovers o ON o.video_id=v.id JOIN scripts s ON s.video_id=v.id "
                   "AND s.status='passed' WHERE v.path IS NOT NULL ORDER BY v.id DESC LIMIT 1")
        if not r:
            print("No finished Short yet to make a sample from.")
            return 1
        vid = r["id"]
    row = script.latest(vid, "passed")
    folder = data_dir("videos", str(vid))
    out = data_dir("videos", str(vid), "sample")
    print(f"Sample for Short {vid}: {db.video(vid)['title'] or ''}")
    cur = db.one("SELECT path, engine FROM voiceovers WHERE video_id=? ORDER BY id DESC LIMIT 1", vid)
    if cur and cur["engine"] == "chatterbox" and cur["path"] and Path(cur["path"]).exists() and "--new-voice" not in argv:
        print("1/2 Narration: this Short already has the Chatterbox voice, so it's reused")
        v = {"path": cur["path"]}
    else:
        print("1/2 Narration with Chatterbox (the channel's voice, more expressive)...")
        v = narration.narrate(row["body"], out / "voice_upgraded.wav", vid, engine="chatterbox", record=False)
        print(f"    {v['engine']}: {v['seconds']} s" + (f"  ({v['fallback']})" if v.get("fallback") else ""))
    print("2/2 Video with every upgrade: AI pictures, background music, the cinematic look, whisperX timing "
          "and Remotion...")
    from studio import timings
    style = argv[argv.index("--style") + 1].lower() if "--style" in argv else None
    if style:                                   # a style re-render: same plan, voice and timing; no Claude calls
        video.NO_CLAUDE = True
    tag = "_better" if "--better-pictures" in argv else ""
    with timings.video(vid):
        rep = video.render(vid, progress=lambda s: print("    " + s), engines_override=engines.UPGRADED,
                           out_name=(f"sample/short_{style}{tag}.mp4" if style else f"sample/short_upgraded{tag}.mp4"),
                           record=False, voice_path=v["path"], footage_terms="--footage" in argv and not style)
    for k, why in rep["engines"].items():
        print(f"    {k}: {why}")
    old = db.one("SELECT path FROM voiceovers WHERE video_id=? ORDER BY id DESC LIMIT 1", vid)
    if old and old["path"] and Path(old["path"]).exists():           # an older Short may not have kept it
        shutil.copy(old["path"], out / "voice_current.wav")
    if db.video(vid)["path"] and Path(db.video(vid)["path"]).exists():
        shutil.copy(db.video(vid)["path"], out / "short_current.mp4")
    first, last = qa.edge_frames(rep["path"])
    import numpy as np
    diff = float(np.mean(np.abs(first.astype(np.int16) - last.astype(np.int16)))) if first is not None else None
    print(f"\nDone: {rep['duration']} s, speech starts at {rep['speech_start']} s, loop difference "
          f"{diff if diff is None else round(diff, 1)}, {rep['caption_words_shown']} of {rep['words']} words captioned.")
    print(f"Compare them in {out}: short_current.mp4 vs " + (f"short_{style}{tag}.mp4" if style else f"short_upgraded{tag}.mp4"))
    _reveal(str(out))
    return 0


def _plan_sample(argv):
    """The local brain plans the visuals of a finished Short (no Claude); --render builds that version next to it."""
    from studio import data_dir, db, engines, script, smoketest, video
    health.startup()
    vid = int(argv[argv.index("--video") + 1]) if "--video" in argv else smoketest.candidate()
    if vid is None:
        print("No finished Short yet to make a sample from.")
        return 1
    row = script.latest(vid, "passed")
    print(f"Local-brain visual plan for Short {vid}: {db.video(vid)['title'] or ''}")
    try:
        scenes = video.plan(row, local=True)
    except RuntimeError as e:
        print(f"Not good enough: {e}. (The live studio would have asked Claude instead.)")
        return 1
    old = json.loads(db.video(vid)["meta"] or "{}").get("scenes") or []
    out = data_dir("videos", str(vid), "sample")
    (out / "plan_local.json").write_text(json.dumps({"local": scenes, "claude": old}, indent=2))
    for i, sc in enumerate(scenes):
        was = old[i] if i < len(old) and isinstance(old[i], dict) else {}
        print(f"  {i + 1}. local: {sc.get('type')} | {str(sc.get('art') or '')[:70]}")
        print(f"     Claude: {was.get('type')} | {str(was.get('art') or '')[:70]}")
    if "--render" in argv:
        print("Building the sample with the studio's current tools ...")
        rep = video.render(vid, progress=lambda m: print("    " + m), engines_override=engines.settings(),
                           out_name="sample/short_local_plan.mp4", record=False, scenes=scenes)
        print(f"Done: {rep['path']}  (compare with the published short.mp4)")
    print(f"Both plans: {out / 'plan_local.json'}")
    return 0


def _script(argv):
    import subprocess
    from studio import data_dir, db, narration, script, topics
    health.startup()
    _new_writer(argv)
    if "--topic" in argv:
        t = topics.topic(int(argv[argv.index("--topic") + 1]))
    else:
        nxt = topics.pick_next(later=topics.tested_only()) if "--fresh" in argv else topics.pick_next()
        t = topics.topic(nxt["id"]) if nxt else None
    if not t:
        print("No ideas ready. Double-click Find Video Ideas first.")
        return 1
    # --fresh (used by `studio test --topic`): a new video, so an idea tried before starts clean, not from its
    # old video's failed versions
    key = f"test-{t['id']}-{int(time.time())}" if "--fresh" in argv else None
    vid = jobs.create(t["id"], idem_key=key, title=t["title"])
    db.set_video(vid, topic_id=t["id"], title=t["title"], state="scripting", stage_done="researching")
    topics.set_status(t["id"], "in_production", video_id=vid, script_status="writing")
    print(f"Idea #{t['id']}: {t['title']}  (video {vid})")
    from studio import timings
    try:
        with timings.video(vid), timings.step("writing and fact-check", "stage"):
            script.make(t, vid)
    except script.ScriptRejected as e:
        db.set_video(vid, state="rejected", error=str(e), error_kind="permanent", finished=time.time())
        topics.set_status(t["id"], "rejected", reject_reason="script failed the fact-check")
        print(f"\nRejected: {e}\nThat's the safety net working: nothing unchecked goes further.")
        return 1
    except jobs.QuotaWait as e:          # out of Claude for now (the day's cap or the plan's 5-hour limit)
        db.set_video(vid, state="failed", error=f"stopped, out of Claude for now: {e}", error_kind="quota",
                     finished=time.time())
        topics.set_status(t["id"], "idea", script_status=None)   # the idea goes back in the queue, not stuck
        print(f"\nStopped: out of Claude for now ({e}). Nothing was lost: idea #{t['id']} is back in the queue "
              "and can be tried again once the limit resets.")
        return 1
    folder = data_dir("videos", str(vid))
    page = folder / "script.md"
    page.write_text(script.report(vid), encoding="utf-8")
    db.set_video(vid, state="generating_audio", stage_done="fact_checking")
    print("\n" + page.read_text())
    if "--no-voice" not in argv:
        print("Recording the narration...")
        with timings.video(vid), timings.step("narration", "stage"):
            rec = narration.narrate(script.latest(vid)["body"], folder / "voice.wav", vid)
        db.set_video(vid, state="rendering", stage_done="generating_audio", duration=rec["seconds"])
        print(f"Narration: {rec['seconds']} s, {rec['checks']['wpm']} words a minute, {rec['loudness']} LUFS. Checks passed.")
        _reveal(str(folder / "voice.wav"))
    _reveal(str(page))
    print(f"\nSaved in {folder}. Nothing was uploaded.")
    return 0


PICTURE_LINES = ("space", "photos", "opening_second", "answer_panels", "detail", "sharpen", "fit", "harden", "failing_replaced", "key_check",
                 "review_redo", "repeats", "stills", "blank_scenes", "models3d", "journey")


def _reviewcal(argv):
    """The labelled final-cut review replayed on the Shorts named with --videos (studio/reviewcal.py). Without --videos it
    makes no call."""
    from studio import reviewcal
    if "--videos" not in argv[:-1]:
        print("Say which Shorts: python -m studio reviewcal --videos 93,94,129 [--times 2]")
        return 2
    health.startup()
    ids = [int(x) for x in argv[argv.index("--videos") + 1].split(",") if x.strip().isdigit()]
    rows = reviewcal.replay(ids, times=2 if "--times" in argv[:-1] and argv[argv.index("--times") + 1] == "2" else 1)
    if not rows:
        return 1
    print("\n" + "\n".join(reviewcal.summary(rows)))
    print(f"Saved: {reviewcal.save(rows)}\nNothing was changed.")
    return 0


def _checkcal(argv):
    """Connor's pick 5 (2026-12-14): every picture check run on the scene pictures of reviewed Shorts, against what
    their final reviews flagged. Prints catch rates and suggested settings; changes nothing; no Claude call.
    --videos 80-90 (or 83,87,90) limits it to those Shorts."""
    from studio import data_dir, picfix
    health.startup()
    ids = None
    if "--videos" in argv:
        spec = argv[argv.index("--videos") + 1]
        ids = set()
        for part in spec.split(","):
            a, _, b = part.partition("-")
            ids |= set(range(int(a), int(b or a) + 1))
    items = picfix.examples(ids)
    if not items:
        print("No reviewed Shorts with saved scene pictures to check.")
        return 1
    print(f"Checking {len(items)} scene pictures from {len({i[0] for i in items})} reviewed Shorts "
          f"({sum(1 for i in items if i[5])} flagged by their final review)...")
    rows = picfix.measure(items)
    rep = picfix.calibrate(rows)
    text = picfix.report_text(rep)
    out = data_dir("reports") / f"checkcal-{time.strftime('%Y%m%d-%H%M')}.md"
    out.write_text("# Picture checks against past mistakes\n\n" + text + "\n\n```json\n" +
                   json.dumps({"report": rep, "pictures": rows}, indent=1) + "\n```\n", encoding="utf-8")
    print(text)
    print(f"\nSaved: {out}\nNothing was changed. The suggested settings go into config.json only with Connor's OK.")
    return 0


def _video(argv):
    import subprocess
    from studio import db, qa, video
    _new_looks(argv)
    _new_planner(argv)
    if "--video" in argv:
        vid = int(argv[argv.index("--video") + 1])
    else:
        r = db.one("SELECT id FROM videos WHERE state='rendering' ORDER BY id DESC LIMIT 1")
        if not r:
            print("No narrated script is waiting, so writing one first.\n")
            if _script([]) != 0:
                return 1
            r = db.one("SELECT id FROM videos WHERE state='rendering' ORDER BY id DESC LIMIT 1")
        vid = r["id"]
    print(f"\nMaking video {vid}: {db.video(vid)['title']}")
    t0 = time.time()
    from studio import timings
    with timings.video(vid), timings.step("rendering", "stage"):   # timed too (python -m studio timings <id>)
        rep = video.render(vid, progress=lambda s: print("  " + s))
    print(f"  Rendered {rep['duration']} s in {time.time() - t0:.0f} s ({rep['timing']['method']}, "
          f"{rep['timing']['matched']:.0%} of words matched)")
    for k in PICTURE_LINES:                       # what the picture checks did (a test run used to hide these)
        if (rep.get("engines") or {}).get(k):
            print(f"    {k}: {str(rep['engines'][k])[:240]}")
    up = video.metadata(vid)
    res = qa.check(vid)
    from studio import picfix
    picfix.clear(vid)
    while picfix.request(vid, json.loads(db.video(vid)["meta"] or "{}").get("final_review")):
        # Connor's pick 1 (2026-12-14): flagged pictures are redone, then rendered and checked again
        meta = json.loads(db.video(vid)["meta"] or "{}")
        print(f"  The final review flagged the pictures of scene(s) {[int(k) + 1 for k in meta.get('redo') or {}]}: "
              f"redoing them and checking again (round {meta.get('redo_round')})")
        with timings.video(vid), timings.step("rendering", "stage"):
            rep = video.render(vid, progress=lambda s: print("  " + s))
        picfix.clear(vid)
        up = video.metadata(vid)
        res = qa.check(vid)
    if picfix.restore_best(vid):                  # pick 2 (2026-12-19): a redo that scored lower isn't kept
        print("  " + str(json.loads(db.video(vid)["meta"] or "{}").get("kept_best") or "kept the better cut"))
        up = video.metadata(vid)                  # its own pictures' credits, not the thrown-away cut's
        res = qa.check(vid)
    print(f"\nTitle: {up['title']}\n\nQuality checks:")
    for c in res["checks"]:
        print(f"  {'PASS' if c['passed'] else 'FAIL'}  {c['name']}  {c['detail']}")
    guess = (json.loads(db.video(vid)["meta"] or "{}").get("final_review") or {}).get("retention_guess") or {}
    if guess:
        print("\nWhere viewers might leave (the editor's guess from the frames, not real viewer data):")
        for part, why in guess.items():
            print(f"  {part}: {why}")
    db.set_video(vid, state="ready" if res["ok"] else "validating", stage_done="validating" if res["ok"] else "rendering")
    print("\nReady to publish (Phase 8 will do that)." if res["ok"] else "\nNot ready: it failed the checks above.")
    _reveal(rep["path"])
    print(f"Video: {rep['path']}\nNothing was uploaded.")
    return 0 if res["ok"] else 1


def _upload(argv):
    from studio import db, guard, publish
    health.startup()
    if "--video" in argv:
        vid = int(argv[argv.index("--video") + 1])
    else:
        r = db.one("SELECT id FROM videos WHERE state IN ('ready','uploading','processing') ORDER BY id DESC LIMIT 1")
        if not r:
            print("No finished Short is waiting. Double-click Make a Test Video first.")
            return 1
        vid = r["id"]
    v = db.video(vid)
    ch = guard.locked_channel()
    if not ch:
        print("The business channel isn't connected. Double-click Connect YouTube Business first.")
        return 1
    up = json.loads(v["meta"] or "{}").get("upload") or {}
    print(f"Video {vid}: {up.get('title') or v['title']}\nChannel: {ch['title']} ({ch['youtube_channel_id']})")
    if input("Upload it as PRIVATE (only you can see it)? (y/n) ").strip().lower() != "y":
        print("Nothing uploaded.")
        return 0
    db.set_video(vid, state="uploading")
    yid = publish.upload(vid, "private", progress=lambda f: print(f"  uploaded {f:.0%}"))
    print(f"Uploaded: https://youtu.be/{yid}\nWaiting for YouTube to process it...")
    db.set_video(vid, state="processing")
    for _ in range(40):
        r = publish.verify(vid)
        if r["state"] not in ("processing", "missing"):
            break
        time.sleep(15)
    print(f"YouTube says: {r['state']} (privacy {r.get('privacy')}, processing {r.get('processing')})")
    if r["state"] == "private":
        db.set_video(vid, state="published", stage_done="processing", finished=time.time())
        print(f"\nCheck it in YouTube Studio: https://studio.youtube.com/video/{yid}/edit")
    elif r["state"] == "failed":
        db.set_video(vid, state="failed", error=f"YouTube: {r.get('problem')}", finished=time.time())
    return 0


TEST_HOLD = "TEST SHORT: sample only, never upload"
TEST_WAIT_MINUTES = 30     # how long `studio test` waits for a real Short's running stage before giving up
TEST_REUSE = ("rejected", "failed")   # the only rows `studio test --video N` may re-render (never a live Short)


def in_flight(now=None):
    """Real Shorts the studio worker is working on right now: a stage that is claimed and still beating, or an
    upload under way. `studio test` waits for these and never touches them (PC, 2026-12-03: a test could have
    adopted autopilot's own Short)."""
    from studio import config, db
    now = now or time.time()
    stall = 60 * config.general()["stall_minutes"]
    me = str(os.getpid())
    clips = [{"id": f"clip job {j['id']}", "state": j["state"], "title": "clipper"}
             for j in health.clipper_jobs_running(now)]      # the graphics card is busy with the clipper too
    return clips + [dict(r) for r in db.q(
        "SELECT id, state, title FROM videos WHERE (state='uploading' OR (state IN (%s) AND owner IS NOT NULL "
        "AND owner!=? AND heartbeat>=?)) ORDER BY id" % ",".join("?" * len(db.WORK_STATES)),
        *db.WORK_STATES, me, now - stall)]


def _wait_for_real_shorts(minutes, sleep=time.sleep):
    """Waits (checking each minute) until no real Short is mid-stage. True when clear, False on giving up."""
    end = time.time() + 60 * minutes
    told = None
    while True:
        busy = in_flight()
        if not busy:
            return True
        names = ", ".join(f"{b['id'] if isinstance(b['id'], str) else 'video %s' % b['id']} ({b['state']})"
                          for b in busy)
        if names != told:
            print(f"Real work is under way: {names}. Waiting for it to finish its step before testing...")
            told = names
        if time.time() >= end:
            print(f"Still busy after {minutes} min, so no test was run. Nothing was touched; try again later.")
            return False
        sleep(60)


def rescript_topic(v):
    """The idea id (str) of a held test or failed video, for `studio test --video N --rescript`, or None."""
    try:
        tid = (dict(v) if v else {}).get("topic_id")
    except (TypeError, ValueError):
        return None
    return str(int(tid)) if tid else None


def _test(argv):
    import threading
    from studio import db, jobs
    health.startup()
    rest = [a for a in argv[1:] if a not in ("--new-looks", "--new-writer", "--new-planner")]
    _new_writer(argv)
    _new_planner(argv)
    wait = TEST_WAIT_MINUTES
    if "--wait" in rest:
        i = rest.index("--wait")
        wait, rest = float(rest[i + 1]), rest[:i] + rest[i + 2:]
    reuse = None
    if "--video" in rest:                         # re-render an old test or failed video, never a live Short
        i = rest.index("--video")
        reuse, rest = int(rest[i + 1]), rest[:i] + rest[i + 2:]
        v = db.video(reuse)
        if not v or v["state"] not in TEST_REUSE:
            print(f"Video {reuse} is {v['state'] if v else 'missing'}. A test only re-renders a held test or a "
                  "failed/rejected video, so it can never change a real Short. Nothing was touched.")
            return 1
    topic = None
    if "--rescript" in rest:                      # a new script for the same idea, with today's writing rules
        rest = [a for a in rest if a != "--rescript"]
        if reuse is None:
            print("--rescript needs --video <id> (the held test to write again). Nothing was touched.")
            return 1
        topic = rescript_topic(db.video(reuse))
        if topic is None:
            print(f"Video {reuse} has no idea attached, so it can't be written again. Nothing was touched.")
            return 1
        print(f"Writing video {reuse}'s idea (#{topic}) again with today's rules, as a new held test video "
              f"(video {reuse} itself stays as it is).")
        reuse = None
    if not _wait_for_real_shorts(wait):
        return 1
    was = jobs.paused()
    last = (db.one("SELECT MAX(id) n FROM videos") or {"n": 0})["n"] or 0
    db.put("test_pause", {"t": time.time(), "beat": time.time(), "was_paused": was, "pid": os.getpid()})
    jobs.pause()
    done = threading.Event()

    def beat():                                   # tells the studio this test is still alive
        while not done.wait(60):
            t = db.get("test_pause")
            if isinstance(t, dict):
                db.put("test_pause", dict(t, beat=time.time()))
    threading.Thread(target=beat, daemon=True).start()
    print("Studio paused for a test Short." + (" (It was already paused and stays paused after.)" if was else ""))
    rc = 1
    try:
        if reuse is None:
            # always a brand-new video of its own: never the newest 'rendering' row, which may be a real Short
            if "--topic" in rest:
                i = rest.index("--topic")
                topic, rest = rest[i + 1], rest[:i] + rest[i + 2:]
            rc = _script(["script", "--fresh"] + (["--topic", topic] if topic else []))
            if rc != 0:
                return rc
            r = db.one("SELECT MAX(id) n FROM videos") or {"n": None}
            if not r["n"] or r["n"] <= last or db.video(r["n"])["state"] != "rendering":
                print("The test script didn't reach the video step, so nothing was rendered.")
                return 1
            reuse = r["n"]
        rc = _video(["video", "--new-looks", "--video", str(reuse), *rest])
    finally:
        done.set()
        vids = {r["id"] for r in db.q("SELECT id FROM videos WHERE id>?", last)}
        if reuse is not None:
            vids.add(reuse)
        for vid in sorted(vids):
            if db.video(vid):
                db.set_video(vid, state="rejected", error=TEST_HOLD, error_kind="permanent", owner=None,
                             finished=time.time())
                print(f"Video {vid} held: {TEST_HOLD}.")
        try:
            from studio import topics
            topics.release_tested()                # its idea can still become a real Short
        except Exception as e:
            print(f"(the test's idea stays marked as used: {str(e)[:100]})")
        db.put("test_pause", None)
        if not was:
            jobs.resume()
            print("Studio resumed.")
    return rc


def _approve(argv):
    from studio import script
    if "--video" not in argv:
        held = [i for i, _ in script.held_videos()]
        print("Held for your review: " + (", ".join(f"video {i}" for i in held) if held else "none")
              + ("\nApprove one with: studio approve --video <id>" if held else ""))
        return 0
    vid = int(argv[argv.index("--video") + 1])
    if not script.approve(vid):
        print(f"Video {vid} isn't held for review.")
        return 0
    print(f"Video {vid} approved: it goes out like any other finished Short.")
    return 0


def _publish_mode(argv):
    from studio import config, publish
    if len(argv) < 2:
        print(f"Publish mode: {publish.mode()}  (manual | private | public)")
        return 0
    m = argv[1]
    if m not in publish.MODES:
        print("Use manual, private or public.")
        return 1
    if m == "public":
        s = publish.settings()
        print(f"Public means Jarvis publishes finished Shorts by itself, about {s['posts_per_week']} a week at "
              f"{s['publish_hour']}:00 Central, each only after passing every check.")
        if input('Type PUBLIC to allow that: ').strip() != "PUBLIC":
            print("Unchanged.")
            return 0
    config.set_values(publish_mode=m)
    from studio import guard
    guard.audit("publish.mode", True, {"mode": m})
    print(f"Publish mode is now {m}.")
    return 0


def _drive(argv):
    from studio import db, drive
    health.startup()
    sub = argv[1] if len(argv) > 1 else "status"
    try:
        if sub == "connect" and drive.connected() and "--again" not in argv:
            acct = db.get("drive_account", "")
            print(f"Google Drive is already connected{' (' + acct + ')' if acct else ''}. "
                  "Running a backup now instead (add --again to sign in with a different account).")
            sub = "backup"
        if sub == "connect":
            print("Pick the Google account whose Drive should keep the backups, then press Allow.\n"
                  "Jarvis only gets permission for files it creates itself; it can't see anything else in your Drive.")
            me = drive.connect()
            print(f"\nConnected to Google Drive{' (' + me['email'] + ')' if me.get('email') else ''}.")
            if me.get("limit"):
                print(f"Drive space used: {me['usage'] / (1 << 30):.1f} of {me['limit'] / (1 << 30):.0f} GB.")
            sub = "backup"
        if sub == "backup":
            print("Backing up finished Shorts to Google Drive...")
            res = drive.back_up(limit=1000, say=print)
            if res["problem"] == "full":
                print("Stopped: your Google Drive is nearly full. Nothing on this computer was removed.")
            freed = drive.free_local(urgent="--now" in argv, say=print)
            print(f"\nCopied {res['copied']} file(s), {res['bytes'] / (1 << 20):.1f} MB. "
                  f"Cleared {freed / (1 << 20):.1f} MB from this computer.")
        elif sub == "restore":
            n = drive.restore(int(argv[2]))
            print(f"Restored {n} file(s).")
        elif sub != "status":
            print(__doc__)
            return 2
        print(drive.say())
    except drive.DriveOff as e:
        print(f"\nGoogle Drive isn't switched on for Jarvis's Google project yet. Open {e.link}, press Enable, "
              "then double-click Connect Google Drive again.")
        return 1
    except Exception as e:
        from studio import guard
        print("\nThat didn't work: " + guard.redact(str(e)))
        return 1
    return 0


def _backup(argv):
    from studio import backup
    sub = argv[1] if len(argv) > 1 else "status"
    if sub == "now":
        rep = backup.make("manual")
        if rep["ok"]:
            backup.rotate()
        print(("Backup made and verified: " if rep["ok"] else "Backup FAILED its checks: ") + rep["folder"])
        print(f"  {len(rep['files'])} files: {', '.join(rep['files'])}")
        for p in rep["problems"]:
            print("  problem:", p)
        if not rep["separate_disk"]:
            print("  note: this backup is on the same disk as the data (set studio.backups_dir to use another).")
        return 0 if rep["ok"] else 1
    if sub == "status":
        print(json.dumps(backup.status(), indent=2))
        return 0
    folder = argv[2] if len(argv) > 2 else (backup.latest() and str(backup.latest()))
    if not folder:
        print("There are no backups yet. Run: python -m studio backup now")
        return 1
    if sub == "verify":
        rep = backup.verify(folder)
        print(("OK: " if rep["ok"] else "NOT OK: ") + f"{folder} ({rep['files']} files)")
        for p in rep["problems"]:
            print("  problem:", p)
        return 0 if rep["ok"] else 1
    if sub == "plan":
        for r in backup.plan(folder):
            extra = (f"rows now {r['now_rows']:,} -> backup {r['backup_rows']:,}" if "backup_rows" in r
                     else ("same as now" if r.get("same") else "differs from now") + ", only if named")
            print(f"  {r['action']:7} {r['name']}: {extra}")
            for t, (now, then) in (r.get("changed_tables") or {}).items():
                print(f"            {t}: {now:,} now -> {then:,} in the backup")
        print("Nothing was changed. To restore the databases: python -m studio backup restore <folder> --yes")
        return 0
    if sub == "restore":
        if "--yes" not in argv:
            print("Add --yes to really restore (see 'backup plan' first). Nothing was changed.")
            return 1
        also = [a.split("=", 1)[1] for a in argv if a.startswith("--also=")]
        rep = backup.restore(folder, also=also)
        print(f"Restored {', '.join(rep['restored'])}. What was there before is saved in {rep['safety_copy']}.")
        return 0
    print("python -m studio backup [status | now | verify [folder] | plan [folder] | restore <folder> --yes]")
    return 1


def _dashboard(argv):
    """Opens Jarvis's /studio page when Jarvis is running; otherwise serves the dashboard here."""
    import subprocess
    import urllib.request
    import webbrowser
    from studio import dashboard
    url = "http://localhost:8765/studio"
    try:
        json.loads(urllib.request.urlopen(url + "/state", timeout=3).read())
        print(f"Opening {url}")
        if sys.platform == "darwin":
            subprocess.run(["open", url])
        else:
            webbrowser.open(url)
        return 0
    except Exception:
        pass
    health.startup()
    dashboard.serve(open_browser="--no-open" not in argv)
    return 0


def _format(argv):
    """--format NAME: this run's new script is told in that fun format (a sample for Connor). Returns argv without it."""
    if "--format" not in argv:
        return argv
    from studio import formats
    i = argv.index("--format")
    name = argv[i + 1] if i + 1 < len(argv) else ""
    if name not in formats.FORMATS:
        raise SystemExit(f"--format must be one of: {', '.join(formats.FORMATS)}")
    formats.force = name
    print(f"Fun format for this run only: {formats.FORMATS[name]['name']}.")
    return argv[:i] + argv[i + 2:]


def _emotion(argv):
    """--emotion: voice emotion (narration.EMOTION) on for this run only (config untouched). Returns argv without it."""
    if "--emotion" not in argv:
        return argv
    from studio import narration
    narration.emotion_on = lambda: True
    print("Voice emotion on for this run only: calm, slightly quicker setup lines, a short pause and the most "
          "feeling on the peak line, a playful ending.")
    return [a for a in argv if a != "--emotion"]


def _voicesample(argv):
    """voicesample --video <id>: the Short's passed script read twice by Chatterbox, evenly by beat (today) and with
    voice emotion, into its sample folder. No Claude call, no render, nothing saved in the database."""
    from studio import data_dir, db, narration, script
    health.startup()
    if "--video" not in argv:
        r = db.one("SELECT v.id FROM videos v JOIN scripts s ON s.video_id=v.id AND s.status='passed' "
                   "ORDER BY v.id DESC LIMIT 1")
        if not r:
            print("No Short with a passed script yet to make a voice sample from.")
            return 1
        vid = r["id"]
    else:
        vid = int(argv[argv.index("--video") + 1])
    row = script.latest(vid, "passed")
    if not row:
        print(f"Video {vid} has no passed script.")
        return 1
    out = data_dir("videos", str(vid), "sample")
    was = narration.emotion_on
    got = {}
    try:
        for name, on in (("voice_today", False), ("voice_emotion", True)):
            narration.emotion_on = (lambda v: (lambda: v))(on)
            print("2/2 With voice emotion..." if on else "1/2 Today's delivery...")
            rec = narration.narrate(row["body"], out / f"{name}.wav", vid, engine="chatterbox", record=False)
            got[name] = rec
            info = rec.get("engine_info") or {}
            print(f"    {rec['engine']}: {rec['seconds']} s" + (f"  ({rec['fallback']})" if rec.get("fallback") else "")
                  + (f", peak pause {rec['peak_pause']} s" if rec.get("peak_pause") else "")
                  + (f", {info['emotion']}" if info.get("emotion") else ""))
            if rec["engine"] != "chatterbox":
                print("Chatterbox isn't working here, so there's no emotion to compare. Nothing else was made.")
                return 1
    finally:
        narration.emotion_on = was
    print(f"\nCompare them in {out}: voice_today.wav vs voice_emotion.wav "
          f"({got['voice_today']['seconds']} s vs {got['voice_emotion']['seconds']} s).")
    _reveal(str(out))
    return 0


def main(argv):
    argv = _emotion(_format(list(argv)))
    cmd = argv[0] if argv else "status"
    if cmd == "status":
        print(json.dumps(status.overview(), indent=2, default=str))
    elif cmd == "usage":
        from studio import claude
        days = int(argv[1]) if len(argv) > 1 and argv[1].isdigit() else 7
        if "--report" in argv:                  # plain words: where the Claude use went, biggest first
            print(claude.week_report(days))
        else:
            print(json.dumps(claude.usage(days), indent=2))
    elif cmd == "plan-sample":
        return _plan_sample(argv)
    elif cmd == "rollcall":
        from studio import rollcall
        health.startup()
        print("Checking the video tools the studio is set to use:")
        res = rollcall.run(say=print)
        if not rollcall.in_use():
            print("  (none: the studio uses the classic tools)")
        did = rollcall.act(res)
        print({"held": "Held autopilot until they work.", "released": "Everything works again: autopilot released."}
              .get(did, "Broken: " + ", ".join(res["broken"]) if res["broken"] else "All good.")
              + (f" Local brain: {res['local_brain']}." if res["local_brain"] else ""))
        return 1 if res["broken"] else 0
    elif cmd == "smoke":
        from studio import smoketest
        res = smoketest.run(progress=lambda m: print("  " + m))
        print({True: "OK: ", False: "PROBLEM: ", None: "Skipped: "}[res["ok"]] + res["detail"] + f" ({res['seconds']} s)")
        return 0 if res["ok"] is not False else 1
    elif cmd == "check":
        print(json.dumps(health.startup(), indent=2, default=str))
    elif cmd == "toolchain":
        from studio import toolchain
        print(json.dumps(toolchain.check(), indent=2, default=str))
    elif cmd == "test-short":
        from studio import ROOT, toolchain
        folder = argv[1] if len(argv) > 1 else str(ROOT / "studio_data" / "test-short")
        print(json.dumps(toolchain.benchmark(folder), indent=2, default=str))
    elif cmd == "add-key":
        import getpass
        from studio import ytpublic
        key = getpass.getpass("Paste the API key (it won't show) and press Return: ")
        ytpublic.save_key(key)
        print("Saved. Only your user can read it.")
    elif cmd in ("research", "report"):
        from studio import db, niche
        run = argv[argv.index("--run") + 1] if "--run" in argv else None
        if cmd == "report":
            print(niche.report(run or db.get("last_niche_run")))
            return 0
        health.startup()
        print("Researching niches. This takes a while (it uses YouTube's free API and your Claude plan).")
        run = niche.research(run, progress=print, skip_youtube="--no-youtube" in argv)
        reason = argv[argv.index("--rechoose") + 1] if "--rechoose" in argv else ""
        d = niche.choose(run, force=bool(reason), reason=reason)
        print(f"\nNiche: {d.get('name') or d.get('niche')}")
        print(f"Report: {niche.run_dir(run) / 'report.html'}")
    elif cmd == "ideas":
        from studio import topics
        health.startup()
        if "--list" not in argv:
            names = None
            if "--all" in argv:
                names = [p["name"] for p in topics.pillars()]
            elif "--pillar" in argv:
                names = [argv[argv.index("--pillar") + 1]]
            topics.expire()
            res = topics.discover(names, free="--free" in argv)
            print(f"\nKept {len(res['added'])} new ideas, rejected {len(res['rejected'])}, dropped {res['duplicates']} repeats.")
            if res.get("revived"):
                print(f"Brought back {len(res['revived'])} earlier ideas that now have enough sources.")
            for r in res["rejected"]:
                print(f"  rejected: {r['title']} ({'; '.join(r['why'])})")
        print("\n" + topics.summary_text())
    elif cmd == "next":
        from studio import topics
        t = topics.pick_next(mark="--take" in argv)
        if not t:
            print("No ideas ready. Run: .venv/bin/python -m studio ideas")
        else:
            full = topics.topic(t["id"])
            print(f"#{t['id']} {t['title']}  (score {t['score']}, {t['pillar']}, {t['kind']})\nAngle: {t['angle']}\nHook: {t['hook']}")
            for s_ in full["sources"]:
                print(f"  [{s_['verdict']}, tier {s_['tier']}] {s_['claim']} <{s_['url']}>")
    elif cmd == "script":
        return _script(argv)
    elif cmd == "video":
        return _video(argv)
    elif cmd == "test":
        return _test(argv)
    elif cmd == "upload":
        return _upload(argv)
    elif cmd == "recheck":
        if len(argv) < 2 or not argv[1].isdigit():
            print("Usage: python -m studio recheck <video id>  (re-runs the quality checks on a rendered Short "
                  "that failed only at QA)")
            return 2
        from studio import pipeline
        health.startup()
        state, msg = pipeline.recheck(int(argv[1]))
        print(msg)
        return 0 if state in ("ready", "rendering") else 1
    elif cmd == "hold":
        from studio import pipeline
        if len(argv) < 2 or not argv[1].isdigit():
            print("Which finished Short? For example: hold 129")
            return 1
        health.startup()
        ok, msg = (pipeline.let_go if "--let-go" in argv else pipeline.hold)(int(argv[1]))
        print(msg)
        return 0 if ok else 1
    elif cmd == "promote":
        from studio import pipeline
        if len(argv) < 2 or not argv[1].isdigit():
            print("Which held test Short? For example: promote 94")
            return 1
        health.startup()
        state, msg = pipeline.promote(int(argv[1]))
        print(msg)
        return 0 if state == "ready" else 1
    elif cmd == "approve":
        return _approve(argv)
    elif cmd == "experiment":
        from studio import experiments
        sub = argv[1] if len(argv) > 1 else "status"
        if sub == "start" and len(argv) > 2:
            try:
                experiments.start(argv[2])
            except experiments.ExperimentError as e:
                print(f"Not started: {e}")
                return 1
        elif sub == "stop":
            experiments.stop()
        elif sub != "status":
            print("python -m studio experiment [status | start <" + "|".join(experiments.CATALOG) + "> | stop]")
            return 1
        print(experiments.status_text())
    elif cmd == "titletest":
        from studio import abtest
        sub = argv[1] if len(argv) > 1 else "status"
        if sub in ("on", "off"):
            abtest.switch(sub == "on")
            print("Title and cover tests are " + ("ON: the next Short that goes public gets two titles and two "
                                                  "covers, a day at a time." if sub == "on" else "OFF."))
        elif sub != "status":
            print("python -m studio titletest [status | on | off]")
            return 1
        print(abtest.text())
    elif cmd == "viewers":
        from studio import viewers
        print(viewers.text())
    elif cmd == "retention":
        from studio import retention
        print(retention.text() + "\n" + retention.score_text())
    elif cmd == "similar":
        from studio import trends
        health.startup()
        pairs = trends.closest_pairs(int(argv[1]) if len(argv) > 1 and argv[1].isdigit() else 15)
        if not pairs:
            print("No meaning model on this computer (or fewer than 2 topics), so only the word check is used.")
        print(f"Repeat at {trends.threshold():.2f} or above:")
        for sim, a, b in pairs:
            print(f"  {sim:.3f}  {a}  |  {b}")
    elif cmd == "pack":
        from studio import pack
        if len(argv) < 2 or not argv[1].isdigit():
            print("usage: python -m studio pack <video id>")
        else:
            from studio import script as scripts    # not "_script": that name is the `script` command above, and a second
            if not scripts.latest(int(argv[1]), "passed"):   # meaning anywhere in main() made `python -m studio script` crash
                print(f"Short {argv[1]} has no passed script, so there's no pack (see: python -m studio story "
                      f"{argv[1]})")
            else:
                p = pack.save(int(argv[1]))
                print(pack.markdown(p))
    elif cmd == "sheet":
        # one frame a second plus the true last frame, never an empty black tile (13th directive)
        if len(argv) < 2 or not argv[1].isdigit():
            print("usage: python -m studio sheet <video id> [out.jpg]")
        else:
            from clipper import media
            from studio import db, finalreview
            v = db.video(int(argv[1]))
            if not v or not v["path"] or not Path(v["path"]).is_file():
                print(f"Short {argv[1]} has no rendered video.")
            else:
                out = argv[2] if len(argv) > 2 else str(Path(v["path"]).with_name(f"sheet-{argv[1]}.jpg"))
                times = finalreview.second_times(media.probe(v["path"])["duration"])
                print(finalreview.sheet(v["path"], times, out))
    elif cmd == "story":
        from studio import storymemory, story_cli
        if len(argv) > 1 and argv[1].isdigit():
            print(story_cli.text(int(argv[1])))
        print(storymemory.summary())
    elif cmd == "refsample":
        _new_looks(argv)
        from studio import art
        if "--model" in argv:                 # e.g. --model lightning: the sample in that picture model only
            want = argv[argv.index("--model") + 1].lower()
            if want not in art.MODELS:
                print(f"Unknown picture model {want!r}; one of: {', '.join(art.MODELS)}")
                return 1
            art.model_name = lambda: want
            argv = [a for a in argv if a not in ("--model", want)]
        real = None
        if "--real" in argv:                  # e.g. --real "Europa Clipper": cut out of its real photo
            real = argv[argv.index("--real") + 1]
            argv = [a for a in argv if a not in ("--real", real)]
        rest = [a for a in argv[1:] if not a.startswith("--")]
        out = art.ref_sample(*(rest[:1] or [real or art.SAMPLE_THING]), places=rest[1:] or None,
                             look="hud" if "--new-looks" in argv else "diagram", real=real)
        print(f"Reference-picture sample: {out}")
        _reveal(out)
    elif cmd == "localtest":
        from studio import localtest
        health.startup()
        return localtest.main(argv[1:])
    elif cmd == "goldset":
        from studio import goldset
        health.startup()
        return goldset.main(argv[1:])
    elif cmd == "stops":
        from studio import stops
        since = argv[argv.index("--since") + 1] if "--since" in argv and argv.index("--since") + 1 < len(argv) else None
        print(stops.text(since))
    elif cmd == "failreview":
        from studio import failreview
        days = int(argv[argv.index("--days") + 1]) if "--days" in argv and argv.index("--days") + 1 < len(argv) else 7
        print(f"Saved {failreview.save(days=days)}" if "--save" in argv else failreview.build(days=days))
    elif cmd == "timings":
        from studio import timings
        print(timings.text(int(argv[1]) if len(argv) > 1 and argv[1].isdigit() else None))
    elif cmd == "registry":
        from studio import registry
        registry.register_all()
        print(registry.text())
    elif cmd == "backup":
        return _backup(argv)
    elif cmd == "dashboard":
        return _dashboard(argv)
    elif cmd == "publish-mode":
        return _publish_mode(argv)
    elif cmd == "autopilot":
        from studio import autopilot, config as scfg
        health.startup()
        sub = argv[1] if len(argv) > 1 else ""
        if sub == "off":
            scfg.set_values(autopilot=False)
            print("The autopilot is off: Jarvis won't start new Shorts by himself.")
        elif sub == "on":
            scfg.set_values(autopilot=True)
            autopilot.resume()
            print("The autopilot is on: one Short at a time, a small buffer ahead, only Shorts that pass every check.")
        print(json.dumps(autopilot.status(), indent=2, default=str))
    elif cmd == "vault":
        from studio import graph
        res = graph.build()
        print(f"Wrote {res['written']} changed note(s) of {res['notes']} in {res['vault']}" if res
              else "No Obsidian vault found (config \"obsidian_vault\").")
    elif cmd == "picmemory":
        from studio import picmemory
        print(picmemory.summary())
    elif cmd == "lessons":
        from studio import lessons
        health.startup()
        print(lessons.summary())
        for area in ("ideas", "script", "video"):
            a = lessons.advice(area)
            if a:
                print(f"\n[{area}]\n{a}")
    elif cmd == "stats":
        from studio import analytics
        health.startup()
        if "--offline" not in argv:
            try:
                n = analytics.fetch()
                analytics.channel()
                from studio import eligibility
                eligibility.check()
                print(f"(read the latest numbers for {n} Short(s) from YouTube)")
            except Exception as e:
                print(f"(couldn't reach YouTube just now, showing saved numbers: {e})")
        analytics.learn()
        print(analytics.report())
    elif cmd == "brand":
        from studio import setup_channel
        return setup_channel.brand_flow()
    elif cmd == "connect":
        from studio import setup_channel
        return setup_channel.connect_flow()
    elif cmd == "verify":
        from studio import guard, ytauth
        try:
            rep = ytauth.verify()
        except Exception as e:
            print("Not connected: " + guard.redact(str(e)))
            return 1
        print(json.dumps(rep, indent=2, default=str))
        return 0 if rep.get("ok") else 1
    elif cmd == "protect":
        from studio import ytauth
        print(ytauth.protect_existing(argv[1]))
    elif cmd == "drive":
        return _drive(argv)
    elif cmd == "handover":
        from studio import handover
        health.startup()
        return handover.main(argv)
    elif cmd == "engines":
        return _engines(argv)
    elif cmd == "reviewcal":
        return _reviewcal(argv)
    elif cmd == "checkcal":
        return _checkcal(argv)
    elif cmd == "sample":
        return _sample(argv)
    elif cmd == "voicesample":
        return _voicesample(argv)
    elif cmd == "footage":
        from studio import footage
        health.startup()
        if len(argv) > 1 and argv[1] == "connect":
            try:
                footage.connect()
            except ValueError as e:
                print(e)
                return 1
        else:
            libs = [footage.NAMES[s] for s in footage.sources()]
            print("Stock footage libraries: " + (", ".join(libs) if libs else "none") +
                  ("" if footage.key("pixabay") or footage.key("pexels") else
                   " (add a free Pixabay key with: python -m studio footage connect)"))
    elif cmd == "run":
        jobs.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("stopping safely...")
            jobs.shutdown()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
