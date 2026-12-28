"""Final-cut review: Claude looks at the finished Short before it can be uploaded, like an editor would.

Jarvis takes the very first frame and one frame from the middle of every script line, lays them out on one
contact sheet (numbered, with their times), and Claude (Connor's plan; the Read tool only, to open that one
picture) checks them against what the narrator says at each point:
  captions readable, spelled right, not cut off or covering the thing being explained
  the picture fits the line (no wrong planet, wrong animal, wrong number on screen)
  no broken AI artwork (garbled text or symbols inside a picture, melted hands or faces, obvious glitches)
  nothing misleading, nothing that looks like someone else's logo or brand
  the first frame makes sense on its own (it's what people see before they decide to stay)
Each problem is "minor" or "major". Config "final_review": "block" (default since 2026-11-25, Connor's choice: a
major problem fails QA, so the Short isn't uploaded and Connor is told), "advise" (problems are saved with the
Short, shown in QA and turned into lessons, but never stop it) or "off". It runs only after every other QA check passed, once per render."""
import json
import os

from studio import config, db

MODES = ("advise", "block", "off")
MAX_FRAMES = 10
SECTIONS = ("hook", "setup", "explanation", "rehook", "payoff", "loop")   # the retention guess, part by part
TILE_W, TILE_H = 324, 576          # 0.3 of 1080 x 1920: captions still readable


def _config_mode():
    m = str(config.general().get("final_review", "block")).lower()
    return m if m in MODES else "block"


mode = _config_mode          # tests swap this (it's "off" in tests unless a test turns it on)


# Connor, 2026-12-22 ("are jarvis's checks accurate"): the review found faults well, but its score hardly told Shorts apart (11
# of 13 in a week got 5 or 6). It was asked for a score first, with nothing saying what a 5 or an 8 is, and the redraw and the hold
# guessed the kind of problem from its wording. The labelled review lists and labels the faults first, then scores them on SCALE.
# OFF until a replay of finished Shorts (`python -m studio reviewcal`) shows it judges better: config "labelled_review".
KINDS = {"broken": "warped, melted, doubled, missing or extra parts, something impossible, or garbled writing inside the picture itself",
         "wrong": "the picture shows the wrong thing, or doesn't show what is being said",
         "weak": "a clean picture that is blurry, too dark, empty or dull",
         "repeat": "the same picture as another frame",
         "text": "the words, numbers, labels, captions or diagrams we put on top",
         "story": "the script or the answer itself"}
SCALE = """9-10: as good as the best science Shorts you know; nothing to fix.
8: clean from start to end: a strong opening, right pictures, an unmistakable answer. Only matters of taste left.
7: good. Small faults, none of them major.
6: one major fault, but the opening, the story and the answer still work.
5: two or more major faults, yet a viewer still gets the point and nothing misleads them.
3-4: most pictures are broken or wrong, or the answer is missing, unreadable or misleading.
1-2: a viewer couldn't follow it."""


NEXT_LABELLED = ("For NEXT TIME, write each note as a rule for any Short, under 20 words, without this Short's subject or numbers (\"show the "
                 "thing the answer is about, large, on the payoff line\").\n")


def labelled_on():
    try:
        return config.general().get("labelled_review", False) is True
    except Exception:
        return False


CARD_FADE = 0.3              # the end card fades in over 0.25 s: a frame from inside it shows two layers of text at once
                             # (Short 124: "the caption covers a faded diagram", though the diagram was clear)


def moments(rep, duration):
    """[(seconds, line index or None)]: the first frame, then 80% into each line (at most MAX_FRAMES)."""
    starts = [float(x) for x in rep.get("line_starts") or []]
    card = float((((rep.get("core_rules") or {}).get("end_card")) or {}).get("start") or 0)
    out = [(0.0, None)]
    for k in range(len(starts) - 1):
        a, b = starts[k], starts[k + 1]
        if b - a > 0.3:
            t = a + 0.8 * (b - a)                          # after the counter has landed (it counts over 70%)
            if card and card - 0.1 < t < card + CARD_FADE:  # half-faded into the end card: look just before it
                t = max(a, card - 0.1)
            out.append((round(t, 2), k))
    if len(out) == 1:                                  # no line times: evenly through the video
        out += [(round(duration * f, 2), None) for f in (0.2, 0.4, 0.6, 0.8)]
    if len(out) > MAX_FRAMES:
        keep = [out[0]] + [out[1 + round(i * (len(out) - 2) / (MAX_FRAMES - 2))] for i in range(MAX_FRAMES - 1)]
        out = list(dict.fromkeys(keep))
    return out


def _frame_at(cap, f, n=0):
    """The frame at f (an RGB PIL image), or the nearest readable one up to a second before it (the last frame
    of a file is often unreadable by seeking: the old sheets showed it as a black tile, read as "the last second
    is black", videos 82-84). None when nothing reads."""
    import cv2
    from PIL import Image
    f = min(f, n - 1) if n > 0 else f
    for back in range(0, 31):
        if f - back < 0:
            break
        cap.set(cv2.CAP_PROP_POS_FRAMES, f - back)
        ok, fr = cap.read()
        if ok and fr is not None:
            return Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
    return None


def second_times(duration, every=1.0):
    """One frame a second (0, 1, 2 ...), plus the very last frame, for a frame sheet."""
    d = max(0.0, float(duration or 0))
    out = [round(k * every, 2) for k in range(int(d // every) + 1) if k * every < d - 0.05]
    return out + [round(max(0.0, d - 1 / 30), 2)]


def sheet(path, times, out):
    """A contact sheet of the frames at these times, numbered with their times. Returns out."""
    import cv2
    from PIL import Image, ImageDraw, ImageFont
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    tiles, prev = [], None
    for t in times:
        img = _frame_at(cap, int(round(t * fps)), n)
        if img is None:
            img = prev                      # never a black tile: a time past the end shows the real last frame
        if img is None:
            img = Image.new("RGB", (1080, 1920), (40, 40, 40))
        prev = img
        tiles.append(img.resize((TILE_W, TILE_H)))
    cap.release()
    cols = min(5, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    head = 34
    board = Image.new("RGB", (cols * (TILE_W + 8) + 8, rows * (TILE_H + head + 8) + 8), (40, 40, 40))
    d = ImageDraw.Draw(board)
    try:
        font = ImageFont.load_default(size=22)
    except TypeError:
        font = ImageFont.load_default()
    for i, (img, t) in enumerate(zip(tiles, times)):
        x, y = 8 + (i % cols) * (TILE_W + 8), 8 + (i // cols) * (TILE_H + head + 8)
        d.text((x + 4, y + 4), f"{i + 1}  ({t:.1f} s)", fill=(255, 255, 255), font=font)
        board.paste(img, (x, y + head))
    board.save(out)
    return out


CACHE_KEEP = 3          # reviewed cuts remembered per Short (by their file's size + fingerprint)


def cut_sig(path):
    """A fingerprint of a rendered file ("<bytes>:<sha1>"), or "" when it can't be read."""
    try:
        import hashlib
        h = hashlib.sha1()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return f"{os.path.getsize(path)}:{h.hexdigest()}"
    except (OSError, TypeError):
        return ""


def review(video_id):
    """{"ok", "score", "first_frame", "problems": [{frame, issue, severity}], "major", "mode"} or None (off)."""
    m = mode()
    if m == "off":
        return None
    v = db.video(video_id)
    meta = json.loads(v["meta"] or "{}")
    sig = cut_sig(v.get("path"))
    hit = (meta.get("review_cache") or {}).get(sig) if sig else None
    if isinstance(hit, dict) and hit.get("mode") == m:
        # the same cut was already reviewed (a better earlier cut put back, pick 2 2026-12-19): no second call
        db.set_video(video_id, meta=json.dumps(dict(meta, final_review=hit)))
        return hit
    labelled = labelled_on()
    res = judged(video_id, m) if labelled else look(video_id, m)
    meta = json.loads(db.video(video_id)["meta"] or "{}")
    cache = dict(list((meta.get("review_cache") or {}).items())[-(CACHE_KEEP - 1):])
    if sig:
        cache[sig] = res
    db.set_video(video_id, meta=json.dumps(dict(meta, final_review=res, review_cache=cache)))
    if res["major"]:
        from studio import lessons, topics
        lessons.record("video", [f"final review: {p['issue']}" for p in res["problems"] if p["severity"] == "major"][:5],
                       topics.topic(v["topic_id"]) if v.get("topic_id") else None, video_id)
    return res


def judged(video_id, m="block", name="final_review.png"):
    """The labelled review, with a second look when the first calls a picture badly broken: that is what holds a Short, and two
    answers about the same Short can differ (94 passed once and was "broken" twice over the next time). Usually 1 call, at most 2."""
    first = look(video_id, m, True, name)
    return agreed(first, look(video_id, m, True, name)) if _breaks(first) else first


def _breaks(fr):
    return [p for p in fr["problems"] if p.get("kind") == "broken" and p["severity"] == "major" and p.get("frame")]


def agreed(first, second):
    """The first review, where a badly broken picture stays major only if the second look calls the same picture broken too (another
    frame of it counts, and so does "minor"). Otherwise it becomes a minor note. The score is the average of the two."""
    where = dict(enumerate(first.get("frame_lines") or [], 1))
    pic = lambda f: ("line", where[f] or 0) if f in where else ("frame", f)       # noqa: E731  (frame 1 belongs to line 0)
    broken = {pic(p["frame"]) for p in second["problems"] if p.get("kind") == "broken" and p.get("frame")}
    doubt = [p for p in _breaks(first) if pic(p["frame"]) not in broken]
    probs = [dict(p, severity="minor", unsure=True) if p in doubt else p for p in first["problems"]]
    scores = [f["score"] for f in (first, second) if f.get("score") is not None]
    res = dict(first, problems=probs, major=sum(p["severity"] == "major" for p in probs), looks=2,
               score=round(sum(scores) / len(scores), 1) if scores else None)
    res["ok"] = not (first["mode"] == "block" and res["major"])
    return res


def look(video_id, m="block", labelled=False, name="final_review.png"):
    """One review of the finished file, as review() keeps it. Saves nothing but the contact sheet. labelled: see KINDS."""
    from clipper import media
    from studio import claude, script
    v = db.video(video_id)
    meta = json.loads(v["meta"] or "{}")
    rep = meta.get("render") or {}
    row = script.latest(video_id, "passed")
    struct = json.loads(row["structure"] or "{}").get("lines") or [] if row else []
    lines = script.spoken_lines(row) if row else []          # line 1 = the hook actually spoken
    beats = [str(ln.get("beat") or "") for ln in struct]
    dur = media.probe(v["path"])["duration"]
    when = moments(rep, dur)
    out = os.path.join(os.path.dirname(v["path"]), name)
    sheet(v["path"], [t for t, _ in when], out)
    said = "\n".join(f"Frame {i + 1} ({t:.1f} s): " + (f'[{beats[k] or "line"}] the narrator is saying "{lines[k]}"'
                                                   if k is not None and k < len(lines)
                                                   else "the first frame, before anything is said" if i == 0 else "")
                     for i, (t, k) in enumerate(when))
    up = meta.get("upload") or {}
    from studio import rules
    phone_ask = phone_shape = ""
    if rules.on():                                 # Connor's mandatory phone check rides in this same call
        phone_ask = ("PHONE CHECK: imagine scrolling past this on a phone. \"phone\": \"stops_scroll\" true/false "
                     "(would frames 1-2, the first 3 seconds, stop a scrolling viewer?), \"why\" (one short reason), "
                     "\"awkward\" (any narration line that still sounds stiff or AI-written, quoted; [] if none), "
                     "\"cta_clear\" true/false (does the last line close the Short clearly? A plain statement that "
                     "lands the answer counts; it needs no call to action).\n")
        phone_shape = ', "phone": {"stops_scroll": true, "why": "...", "awkward": [], "cta_clear": true}'
        # Grok's sixth directive (2026-12-10): "is the peak supported by a powerful, clean visual?" A note only
        k_peak = next((i for i, b in enumerate(beats) if b == "payoff"), None)
        try:
            from studio import video as _video
            k_peak = _video.peak_line(row, {"lines": struct}) if row else k_peak
        except Exception:
            pass
        if k_peak is not None and k_peak < len(lines):
            phone_ask += (f"PEAK PICTURE: the peak line is \"{lines[k_peak][:120]}\". \"peak_visual\": 0-10, how "
                          "powerfully and cleanly its picture SHOWS the absurdity (not just illustrates the number), "
                          "and \"peak_why\" (one short reason).\n")
            phone_shape += ', "peak_visual": 0, "peak_why": "..."'
    story = ('"realistic": true, "story": {"answers_question": true, "slideshow": false, "diagrams_visible": true,\n'
             '"payoff_clear": true, "ending_natural": true}, "sections": {"hook": "likely holds: ...", "...": "..."}')
    improve = '"improve": {"script": "...", "pictures": "..."}, "opening_picture": "..."' + phone_shape
    if labelled:
        kinds = "\n".join(f'- "{k}": {what}' for k, what in KINDS.items())
        shape = (f'Work in this order. FIRST list the problems, most serious first, each with the one "kind" that fits best:\n{kinds}\n'
                 f'THEN answer the rest, and give "score" LAST, from the problems you just listed, on this scale (use all of it):\n{SCALE}\n\n'
                 'JSON only: {"problems": [{"frame": 3, "kind": "broken", "issue": "what is wrong, briefly", "severity": "minor|major"}], '
                 f'{story}, {improve}, "first_frame": 0-10, "visual_hook": 0-10, "score": 0-10}}')
    else:
        shape = (f'JSON only: {{"score": 0-10, "first_frame": 0-10, "visual_hook": 0-10,\n{story}, "problems": [{{"frame": 3, '
                 f'"issue": "what is wrong, briefly",\n"severity": "minor|major"}}], {improve}}}')
    ans = claude.ask_json(
        f"""You are the final editor of a science YouTube Short, checking it before upload. The picture is a contact
sheet of {len(when)} frames from the finished 1080x1920 video, numbered in order with their times.
Title: {up.get('title', '')}

What is being said at each frame:
{said}

Captions show the narrator's line a short phrase (1-2 lines) at a time, so a caption that starts or ends
mid-sentence is normal; judge whether it is readable and matches what is being said.
Check every frame for:
- captions: readable, spelled right, not cut off at the screen edge, not covering the thing being explained
- the picture fits what is being said (wrong object, wrong number on screen, unrelated scene)
- broken AI artwork: garbled text or symbols inside the picture, melted hands or faces, obvious glitches,
  doubled or stacked parts (two lampshades on one lamp), floating or disconnected objects (a bulb hanging in the
  air with no lamp), lighting or shadows that don't match, a company logo or brand mark drawn on something
- realism (Grok's ninth directive): every object must look like the real thing. A machine that looks like an animal
  (a spacecraft with bird wings), a hybrid of two things, the same thing shown twice (two Moons in one frame), the
  wrong kind of thing (a soccer pitch for an American football field), nature doing what it can't do (lightning
  crawling along a table, unless the line describes a "what if") or a picture in a clashing style is "major"
- anything misleading, or that looks like someone else's logo or brand
- frame 1 must make sense on its own and make a viewer want to stay
"realistic": true only when every object in every frame looks like the real thing (Grok's ninth directive's gate
question "do all objects look realistic?").
STORY CHECK (Connor's Iteration 2 upgrade, 2026-12-17), each true/false: "answers_question" (does the video say the
actual answer to the question its hook asks? a difference like "71.5 degrees colder" or a rate does NOT answer "how
cold"), "slideshow" (true if several frames in a row show the same picture with only the captions changing),
"diagrams_visible" (every diagram or number card is fully on screen and readable, none cut off, faded or covered),
"payoff_clear" (the final answer is one of the largest, clearest things on screen), "ending_natural" (the last line
sounds like a person, not a pushy engagement request).
"visual_hook" scores only what frame 1 SHOWS (the picture and on-screen text, ignoring the narration): would it
stop a thumb? Then, for each part of the video ({", ".join(SECTIONS)}), give one short guess at whether viewers
would stay through it and why, from what you see; these are guesses, not measurements.
{NEXT_LABELLED if labelled else ""}NEXT TIME: "improve": {{"script": one concrete change to the WRITING that would lift a future Short like this
one, "pictures": one concrete change to the PICTURES}}, each one short sentence a writer or picture planner can act on
("open on the object itself, not a wide landscape"), never "make it better"; "" when there is nothing to change.
"opening_picture": when "visual_hook" is 5 or lower, the first picture that WOULD stop a thumb for this Short's opening
line, in 8-20 words: one real thing a camera could photograph, showing the surprise itself (its size, danger or
strangeness), with no text in it. "" when "visual_hook" is 6 or higher.
{phone_ask}Say only what you can actually see. "major" means a viewer would notice and it hurts trust or understanding;
small style preferences are "minor". If everything is fine, give no problems.

{shape}""", timeout=300, purpose=f"final-cut review: video {video_id}", images=[out])
    probs = []
    for p in (ans.get("problems") if isinstance(ans, dict) else None) or []:
        if isinstance(p, dict) and str(p.get("issue") or "").strip():
            probs.append({"frame": int(p["frame"]) if str(p.get("frame", "")).isdigit() else None,
                          "issue": str(p["issue"])[:200],
                          "severity": "major" if str(p.get("severity")).lower() == "major" else "minor",
                          **({"kind": p["kind"]} if labelled and p.get("kind") in KINDS else {})})
    probs += story_problems(ans)
    ph = ans.get("phone") if isinstance(ans, dict) and isinstance(ans.get("phone"), dict) else None
    res = {"score": _num(ans, "score"), "first_frame": _num(ans, "first_frame"),
           **({"phone": {"stops_scroll": ph.get("stops_scroll") if isinstance(ph.get("stops_scroll"), bool) else None,
                         "why": str(ph.get("why") or "")[:160],
                         "awkward": [str(a)[:120] for a in ph.get("awkward") or [] if str(a).strip()][:4],
                         "cta_clear": ph.get("cta_clear") if isinstance(ph.get("cta_clear"), bool) else None}}
              if ph else {}),
           **({"peak_visual": _num(ans, "peak_visual"), "peak_why": str(ans.get("peak_why") or "")[:160]}
              if isinstance(ans, dict) and ans.get("peak_visual") is not None else {}),
           **({"realistic": ans["realistic"]} if isinstance(ans, dict) and isinstance(ans.get("realistic"), bool)
              else {}),
           **({"story": {k: v for k, v in ans["story"].items() if isinstance(v, bool)}}
              if isinstance(ans, dict) and isinstance(ans.get("story"), dict) else {}),
           "visual_hook": _num(ans, "visual_hook"), "retention_guess": _sections(ans), "problems": probs[:12],
           **({"improve": _improve(ans)} if _improve(ans) else {}),
           **({"opening_picture": " ".join(str(ans["opening_picture"]).split())[:150]}
              if isinstance(ans, dict) and str(ans.get("opening_picture") or "").strip() else {}),
           "frame_lines": [k for _t, k in when],          # frame n shows line frame_lines[n-1] (None: first frame)
           "major": sum(p["severity"] == "major" for p in probs), "mode": m, "frames": len(when)}
    res["ok"] = not (m == "block" and res["major"])
    return res


# ---------- the stills check: the pictures are judged BEFORE the Short is put together ----------
# Pipeline order review (2026-11-27): tests 35 and 36 passed the script and then scored 5/10 on pictures (a glitched
# NASA photo) that were only seen after the full render. Here the scene pictures are looked at on one sheet as
# soon as they exist; a picture with a major problem is swapped for a plain background before anything is drawn
# on it, so the after-render review finds less. On by default since 2026-12-03 (Connor picked it in the
# whole-system plan): a bad picture caught here costs 1 call, one caught after the render can bin the whole Short.
# Config "stills_check": false turns it off.

def stills_on():
    try:
        return config.general().get("stills_check", True) is not False
    except Exception:
        return True


def image_sheet(paths, out):
    """A numbered contact sheet of these pictures (any size), in order. Returns out."""
    from PIL import Image, ImageDraw, ImageFont
    tiles = []
    for p in paths:
        try:
            with Image.open(p) as im:
                tiles.append(im.convert("RGB").resize((TILE_W, TILE_H)))
        except Exception:
            tiles.append(Image.new("RGB", (TILE_W, TILE_H)))
    cols = min(5, max(1, len(tiles)))
    rows = (len(tiles) + cols - 1) // cols
    head = 34
    board = Image.new("RGB", (cols * (TILE_W + 8) + 8, max(1, rows) * (TILE_H + head + 8) + 8), (40, 40, 40))
    d = ImageDraw.Draw(board)
    try:
        font = ImageFont.load_default(size=22)
    except TypeError:
        font = ImageFont.load_default()
    for i, img in enumerate(tiles):
        x, y = 8 + (i % cols) * (TILE_W + 8), 8 + (i // cols) * (TILE_H + head + 8)
        d.text((x + 4, y + 4), f"scene {i + 1}", fill=(255, 255, 255), font=font)
        board.paste(img, (x, y + head))
    board.save(out)
    return out


def stills_check(video_id, pictures, lines, photos=(), peak=None, name="stills_check"):
    """{"bad": {scene index: issue}, "problems": [...], "sheet": path, "instead": {scene index: the replacement asked
    for, see director.instead}} for the scene pictures {index: path}.
    One Claude call (the Read tool only, to open the sheet). None when switched off or there are no pictures.
    peak: the payoff scene's index; its picture is judged on whether it shows the reveal (Connor's pick 5,
    2026-12-18: the second redraw round of Shorts 103 and 105 was only for a weak payoff picture)."""
    if not stills_on() or not pictures:
        return None
    from studio import claude
    order = sorted(pictures)
    folder = os.path.dirname(str(pictures[order[0]]))
    out = os.path.join(folder, f"{name}.png")
    image_sheet([pictures[k] for k in order], out)
    said = "\n".join(f"Scene {n} ({'a real photo' if k in photos else 'an AI picture'}"
                      f"{', THE PAYOFF: the big reveal' if k == peak else ''}): the narrator says "
                      f"\"{lines[k] if k < len(lines) else ''}\"" for n, k in enumerate(order, 1))
    if peak in order:
        said += (f"\nScene {order.index(peak) + 1} is the payoff, the moment the Short reveals its answer. Call its "
                 "picture \"major\" if a viewer couldn't tell from it alone what is being revealed (a generic or "
                 "unrelated scene, the thing too small to see, or the comparison not shown).")
    from studio import director
    directed = director.on()                       # the short check on its own model (off until Connor OKs a sample)
    prompt = director.check_prompt([lines[k] if k < len(lines) else "" for k in order],
                                   photos={n for n, k in enumerate(order) if k in photos},
                                   peak=order.index(peak) if peak in order else None) if directed else ""
    ans = claude.ask_json(
        prompt or f"""You check the background pictures of a science YouTube Short BEFORE it is put together. The picture is a
sheet of {len(order)} scene backgrounds, numbered in order. Captions, numbers and diagrams are drawn on top later, so
judge only the picture itself.

{said}

For each scene, look for: a picture that doesn't show what the line is about (wrong object, unrelated scene),
broken AI artwork (garbled text or symbols, melted, warped or distorted shapes, doubled or stacked parts such as
two lampshades on one lamp, floating or disconnected objects such as a bulb hanging in the air with no lamp,
lighting or shadows that don't match, a cheap or overly abstract look; a machine, vehicle, chip, animal, hand or face that is
melted, warped, stretched, doubled or fused is always "major", even when small), an object that doesn't look real (a
spacecraft with bird wings or any hybrid of two things, the same thing shown twice such as two Moons, the wrong kind
of thing such as a soccer pitch for an American football field: always "major"), nature doing what it can't do
(lightning crawling along a table, a flame burning under water; not a "what if" the line itself describes: always
"major", even when the picture also fits the line), a damaged photo (black blocks,
stripes of missing data, a scan seam), a person whose face is blurred or smeared, anything creepy or gory (food or
icing dripping like blood, distorted faces: always "major"), or a logo or brand. "major" means a viewer would notice
and it hurts trust or understanding; small style preferences are "minor". If everything is fine, give no problems.

JSON only: {{"problems": [{{"scene": 2, "issue": "what is wrong, briefly", "severity": "minor|major"}}]}}""",
        timeout=300, purpose=f"stills check: video {video_id}", images=[out], **(director.using() if directed else {}))
    probs, bad, want = [], {}, {}
    for p in (ans.get("problems") if isinstance(ans, dict) else None) or []:
        if not isinstance(p, dict) or not str(p.get("issue") or "").strip() or not str(p.get("scene", "")).isdigit():
            continue
        n = int(p["scene"])
        if not 1 <= n <= len(order):
            continue
        sev = "major" if str(p.get("severity")).lower() == "major" else "minor"
        probs.append({"scene": n, "issue": str(p["issue"])[:200], "severity": sev})
        if sev == "major":
            bad[order[n - 1]] = str(p["issue"])[:200]
            if directed and director.instead(p):
                want[order[n - 1]] = director.instead(p)
    return {"bad": bad, "problems": probs[:12], "sheet": out, "instead": want}


# The story check's answers that mean a problem, how bad, and how it is said (Iteration 2 upgrade, 2026-12-17).
STORY_FLAGS = (("answers_question", False, "major", "the video never says the actual answer to its own question"),
               ("slideshow", True, "minor", "feels like a slideshow: the same picture under several captions"),
               ("diagrams_visible", False, "minor", "a diagram or number card is hard to see (cut off, faded or covered)"),
               ("payoff_clear", False, "minor", "the final answer isn't one of the biggest, clearest things on screen"),
               ("ending_natural", False, "minor", "the ending sounds like a pushy engagement request"))


def story_problems(ans):
    """[{frame, issue, severity}] from the review's story check (only answers it actually gave)."""
    st = ans.get("story") if isinstance(ans, dict) and isinstance(ans.get("story"), dict) else {}
    return [{"frame": None, "issue": issue, "severity": sev} for key, bad, sev, issue in STORY_FLAGS
            if isinstance(st.get(key), bool) and st[key] is bad]


def _sections(ans):
    """{section: one-line guess} for the known sections only. Labelled as a guess: no viewer data behind it."""
    got = (ans or {}).get("sections") if isinstance(ans, dict) else None
    if not isinstance(got, dict):
        return {}
    return {k: str(got[k])[:160] for k in SECTIONS if str(got.get(k) or "").strip()}


def _improve(ans):
    """{"script", "pictures"}: the reviewer's one concrete change for next time (empty parts left out)."""
    got = (ans or {}).get("improve") if isinstance(ans, dict) else None
    if not isinstance(got, dict):
        return {}
    return {k: " ".join(str(got[k]).split())[:200] for k in ("script", "pictures") if str(got.get(k) or "").strip()}


LOW_SCORE = 7          # Connor's bar (2026-12-16): 7/10+ is a good Short; under it, the review leaves notes


def remember_low_score(video_id):
    """Connor (2026-12-17): "when a short passes all checks and uploads but has a low review score, leave notes on
    how to improve for next time so that future shorts can improve". Saves the final review's "next time" notes
    (and its problems, when it gave no notes) as lessons the writer and the picture planner read. Once per video."""
    from studio import lessons
    v = db.video(video_id)
    meta = json.loads((v["meta"] if v else None) or "{}")
    fr = meta.get("final_review") or {}
    score = fr.get("score")
    if not isinstance(score, (int, float)) or score >= LOW_SCORE or meta.get("improve_noted"):
        return []
    tag = f"video {video_id}, {score:g}/10"
    imp = fr.get("improve") or {}
    items = []
    if imp.get("script"):
        items.append(f"improve next time (script, {tag}): {imp['script']}")
    pics = imp.get("pictures") or "; ".join(p.get("issue", "") for p in fr.get("problems") or []
                                            if isinstance(p, dict) and p.get("issue"))[:200]
    if pics:
        items.append(f"improve next time (pictures, {tag}): {pics}")
    if not items:
        return []
    from studio import topics
    lessons.record("video", items, topics.topic(v["topic_id"]) if v["topic_id"] else None, video_id)
    db.set_video(video_id, meta=json.dumps(dict(meta, improve_noted=True)))
    return items


def _num(ans, key):
    try:
        return max(0.0, min(10.0, float((ans or {}).get(key))))
    except (TypeError, ValueError, AttributeError):
        return None


def detail(res):
    if not res:
        return ""
    head = f"score {res['score']}/10, first frame {res['first_frame']}/10" + \
        (f", visual hook {res['visual_hook']}/10" if res.get("visual_hook") is not None else "")
    if not res["problems"]:
        return head + ", no problems"
    return head + "; " + "; ".join(f"{p['severity']}: frame {p['frame']}: {p['issue']}" for p in res["problems"][:4])
