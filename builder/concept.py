"""Three original channel ideas from the blueprint. Connor picks one (2026-12-22); then its strategy document, profile
picture, banner and description are made here, on this computer, from shapes and text."""
import json
import re
from pathlib import Path

from builder import ask, blueprint, data_dir, db

FIELDS = ("name", "handle", "description", "niche", "audience", "categories", "personality", "visual_identity",
          "profile_picture", "banner", "video_format", "series", "production", "why", "example_titles", "risk")
PROMPT = """Develop three clearly different concepts for a NEW faceless YouTube Shorts channel built on the format below.
The format stays; the subject is chosen fresh for lasting audience interest, endless original ideas and what this studio
can make (AI voice, AI illustrations, stock clips, free photos, text cards and motion graphics on a home PC; no actors,
no filmed presenter, no game or film clips). Don't default to the reference's own subject. It was: {subject}.

{brief}

Avoid: general science facts (Connor's other channel does that), medical, legal or money advice, politics, real private
people, true crime about living people, content for children, copyrighted characters, brands. Videos must differ from each
other in substance: YouTube doesn't pay for interchangeable template videos.{avoid}

JSON: {{"concepts": [3 of {{"name": "1-3 words, not an existing big channel", "handle": "letters and numbers, no @",
"description": "channel description, 2-4 sentences", "niche", "audience", "categories": [4-6], "personality",
"visual_identity": "colours and look in a sentence", "colors": ["#dark background", "#main", "#accent"],
"profile_picture": "simple concept", "banner": "one-line tagline, under 9 words", "video_format",
"series": [{{"name", "idea"}} x3], "production": "how the week runs, what is made how", "why": "why this subject suits this
format and an audience", "example_titles": [5], "risk": "the biggest weakness, honestly"}}]}}"""


def suggest(project, avoid=()):
    past = "\nAlready turned down, go somewhere else: " + "; ".join(avoid) if avoid else ""
    ans = ask.data(PROMPT.format(subject=project["blueprint"]["subject"] or "unknown",
                                 brief=blueprint.brief(project["blueprint"]), avoid=past), "channel ideas")
    out = [c for c in map(tidy, (ans or {}).get("concepts") or []) if c] if isinstance(ans, dict) else []
    if len(out) < 2:
        from studio.jobs import Transient
        raise Transient("too few usable channel ideas came back")
    for c in out:
        c["handle_status"] = handle_status(c["handle"])
    return out[:3]


def tidy(c):
    if not isinstance(c, dict) or not all(str(c.get(k) or "").strip() for k in ("name", "niche", "description")):
        return None
    out = {}
    for k in FIELDS:
        v = c.get(k)
        out[k] = v if isinstance(v, list) else str(v or "")[:900]
    for k in ("categories", "example_titles"):
        out[k] = [str(x)[:120] for x in out[k] if x][:8] if isinstance(out[k], list) else []
    out["series"] = [{"name": str(s.get("name"))[:60], "idea": str(s.get("idea"))[:240]} for s in
                     (out["series"] if isinstance(out["series"], list) else []) if isinstance(s, dict)][:5]
    out["handle"] = re.sub(r"[^A-Za-z0-9._-]", "", out["handle"] or out["name"])[:30]
    cols = [x for x in c.get("colors") or [] if re.fullmatch(r"#[0-9a-fA-F]{6}", str(x))]
    out["colors"] = (cols + ["#101418", "#f2f5ff", "#ffb020"][len(cols):])[:3]
    return out


def handle_status(handle):
    """"taken", "not found" (only YouTube itself can confirm it's free) or "unknown"."""
    from studio import branding
    return branding.check_handle(handle) if len(handle) >= 3 else "unknown"


def choose(project_id, index):
    p = db.project(project_id)
    if not 0 <= index < len(p["concepts"]):
        raise ValueError("that channel idea isn't there any more")
    if db.one("SELECT 1 FROM channels WHERE project_id=? AND confirmed=1", project_id):
        raise ValueError("this project already has its YouTube channel; start a new project for another idea")
    c = p["concepts"][index]
    db.update("projects", project_id, concept=c, name=c["name"], status="chosen")
    db.run("DELETE FROM ideas WHERE project_id=? AND status='new'", project_id)
    folder = brand(project_id, c, p["blueprint"])
    db.log(f"You picked {c['name']}. Its artwork, description and strategy are ready.", project_id)
    return folder


def brand(project_id, c, bp):
    folder = data_dir("brand", str(project_id))
    picture(folder / "profile.png", c)
    banner(folder / "banner.png", c)
    (folder / "description.txt").write_text(description(c), encoding="utf-8")
    (folder / "strategy.md").write_text(strategy(c, bp), encoding="utf-8")
    return folder


def description(c):
    return (c["description"].strip() + "\n\nNarration is AI-generated, and many pictures are too.")[:1000]


def strategy(c, bp):
    p = bp["production"]
    li = lambda xs: "\n".join(f"- {x}" for x in xs) or "- none"      # noqa: E731
    return f"""# {c['name']}: channel strategy

**Handle:** @{c['handle']} | **Niche:** {c['niche']} | **Audience:** {c['audience']}

## Why this channel
{c['why']}

**Biggest risk:** {c['risk']}

## The format it's built on
{bp['formula']}

{li(bp['rules'])}

About {p['seconds']:.0f} seconds, {p['words']} words, a new picture every {p['shot_s']} s.

## What it makes
{c['video_format']}

**Categories**
{li(c['categories'])}

**Series**
{li(f"{s['name']}: {s['idea']}" for s in c['series'])}

**First titles to try**
{li(c['example_titles'])}

## Personality and look
{c['personality']}

{c['visual_identity']} (colours: {', '.join(c['colors'])})

Profile picture: {c['profile_picture']}
Banner line: {c['banner']}

## How it runs
{c['production']}

Every video is original: new words, a synthetic voice, and pictures made for it or free to use. Nothing from the reference
video is shown or repeated. Hard for this setup: {'; '.join(bp['hard_to_copy']) or 'nothing found'}.
"""


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _readable(bg):
    return (16, 18, 24) if 0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2] > 150 else (245, 247, 255)


def picture(path, c):
    from PIL import Image, ImageDraw
    from studio.branding import _font
    bg, main, accent = map(_rgb, c["colors"])
    im = Image.new("RGB", (800, 800), bg)
    d = ImageDraw.Draw(im)
    d.ellipse([70, 70, 730, 730], fill=main)
    d.arc([40, 40, 760, 760], 215, 325, fill=accent, width=26)
    words = re.findall(r"[A-Za-z0-9]+", c["name"]) or ["?"]
    ini = "".join(w[0] for w in words[:2]).upper()
    d.text((400, 400), ini, font=_font(330 if len(ini) > 1 else 420), fill=_readable(main), anchor="mm")
    im.save(path)


def banner(path, c):
    """2048x1152 with everything inside the 1235x338 middle that every device shows."""
    from PIL import Image, ImageDraw
    from studio.branding import _font
    bg, main, accent = map(_rgb, c["colors"])
    im = Image.new("RGB", (2048, 1152), bg)
    d = ImageDraw.Draw(im)
    for k in range(14):
        d.line([(-200 + k * 190, 1152), (260 + k * 190, 0)], fill=tuple((3 * b + m) // 4 for b, m in zip(bg, main)), width=3)
    d.rectangle([420, 415, 1628, 737], fill=bg)

    def fit(text, size, bold):
        while size > 24 and d.textlength(text, font=_font(size, bold)) > 1150:
            size -= 4
        return _font(size, bold)
    d.text((1024, 540), c["name"], font=fit(c["name"], 130, True), fill=_readable(bg), anchor="mm")
    d.line([924, 625, 1124, 625], fill=accent, width=8)
    d.text((1024, 680), c["banner"], font=fit(c["banner"], 48, False), fill=_readable(bg), anchor="mm")
    im.save(path)


def files(project_id):
    folder = data_dir("brand", str(project_id))
    return [f for f in ("profile.png", "banner.png", "description.txt", "strategy.md") if Path(folder / f).exists()]


def text(project):
    return json.dumps({k: project["concept"][k] for k in ("name", "niche", "audience", "categories", "personality",
                                                         "video_format", "series")})
