"""Ideas and scripts in the channel's format, and the script quality gate.

A script is one Claude call: words, scenes, what each scene shows, on-screen text, sounds and the upload details.
problems() checks it with code (length, pace, hook, scenes, variety, originality); judge() is one more call that scores
it and checks its facts on the web. A script that fails is rewritten with the notes, at most twice, then dropped."""
import json
import re

from builder import ask, blueprint, concept, db, original
from studio.jobs import Permanent, Transient

IDEAS = 10
REWRITES = 2
SCORES = ("logic", "progression", "engagement", "clarity", "no_repetition", "hook", "ending", "format_match", "visuals")
PASS_EACH, PASS_AVERAGE = 6, 7
CARDS = ("title", "number", "list", "compare")

IDEA_PROMPT = """Channel: {channel}

{brief}

Think up {n} video ideas for this channel. Each must suit the format's hook and payoff, be true or clearly framed as
fiction, be understood by anyone in one listen, and be about something genuinely different from the others. Spread them
over the categories. No real private people, brands, tragedies, or medical, legal, money or political claims.
{learned}Already used or planned: {used}

JSON: {{"ideas": [{{"title": "under 70 characters", "hook": "opening line, original words", "angle": "the surprising part and
the payoff", "category", "why": "why someone would stay to the end"}}]}}"""

SCRIPT_PROMPT = """Write one YouTube Short for this channel: {channel}

{brief}
{learned}
IDEA: {idea}

VISUALS the studio can make, one or more "shots" per scene (a shot lasts about {shot_s} s, so a scene of n seconds needs
about n/{shot_s} shots, at most 4):
- picture: an AI illustration. "art": 12-30 words, concrete: who or what, doing what, where, from which angle. No text in it.
- footage: a stock clip. "search": 1-3 plain words a stock library would have (city rain, chess board).
- photo: a real photo of a specific named place or thing. "name": its exact name.
- card: motion graphics. "card": one of title, number, list, compare; "lines": 1-4 short texts (compare: exactly two like
  "Blue whale | 190 tons").
Aim for this mix: {mix}. Every shot must show what its words MEAN at that moment, not one keyword; say how in "shows".
Never use the same idea for two shots. People in pictures are anonymous.

Every sentence is new wording. Facts must be true; put each checkable fact in "claims". Fiction must be obvious.

JSON: {{"title": "under 70 characters, honest", "scenes": [{{"beat": "beat name", "say": "exact spoken words",
"overlay": "0-5 words shown on screen, or empty", "sfx": "whoosh|pop|hit|rise|none", "transition": "cut|fade",
"shots": [{{"kind", "art"|"search"|"name"|"card"+"lines", "motion": "zoom in|zoom out|pan|tilt|still", "shows": ""}}]}}],
"music": "10-20 words: instrumental, mood", "call_to_action": "or empty", "claims": ["..."],
"description": "2 sentences", "hashtags": [3-5 without #], "tags": [5-10], "category_id": "YouTube category number"}}{fix}"""

JUDGE_PROMPT = """You are the strict editor of this channel. Check the script against its format and the facts.

{brief}

SCRIPT:
{script}

Score 1-10 (8 = ready to film): logic, progression, engagement, clarity, no_repetition, hook, ending, format_match, visuals
(does every shot show what its words mean, with variety?). Look up each checkable claim, listed or not; "wrong" only when a
source you opened contradicts it, "unsure" when you can't find it. Obvious fiction isn't a claim.

JSON: {{"scores": {{...}}, "claims": [{{"claim", "verdict": "right|wrong|unsure", "source": "url", "fix": ""}}],
"fixes": ["what to change, concretely"]}}"""


def _learned(project):
    notes = [n["advice"] for n in project["learned"] if n.get("active")]
    return "WHAT THIS CHANNEL'S NUMBERS SAY (small changes, keep the format): " + " ".join(notes) + "\n" if notes else ""


def ideas(project_id):
    """Adds new ideas to the project's list; returns how many."""
    p = db.project(project_id)
    used = [r["title"] for r in db.q("SELECT title FROM ideas WHERE project_id=? ORDER BY id DESC LIMIT 60", project_id)]
    ans = ask.data(IDEA_PROMPT.format(channel=concept.text(p), brief=blueprint.brief(p["blueprint"]), n=IDEAS,
                                      learned=_learned(p), used="; ".join(used) or "nothing yet"), "ideas")
    n = 0
    for i in (ans.get("ideas") if isinstance(ans, dict) else None) or []:
        title = str(i.get("title") or "").strip()[:100] if isinstance(i, dict) else ""
        if title and i.get("hook") and original.new_idea(project_id, title, i.get("angle")):
            db.insert("ideas", project_id=project_id, title=title, hook=str(i["hook"])[:300],
                      angle=str(i.get("angle") or "")[:500], category=str(i.get("category") or "")[:60],
                      why=str(i.get("why") or "")[:300])
            n += 1
    if not n:
        raise Transient("no new, original ideas came back")
    db.log(f"Added {n} video ideas.", project_id)
    return n


def next_idea(project_id):
    """The next unused idea, from the category used longest ago, so the videos keep varying."""
    rows = db.q("SELECT * FROM ideas WHERE project_id=? AND status='new' ORDER BY id", project_id)
    last = {r["category"]: r["m"] for r in db.q("SELECT category, MAX(video_id) m FROM ideas WHERE project_id=? AND "
                                                "video_id IS NOT NULL GROUP BY category", project_id)}
    return min(rows, key=lambda r: (last.get(r["category"], 0), r["id"])) if rows else None


def spoken(script):
    return " ".join(s["say"] for s in script["scenes"])


def tidy(ans):
    if not isinstance(ans, dict) or not isinstance(ans.get("scenes"), list):
        raise Transient("the script came back without scenes")
    scenes = []
    for s in ans["scenes"]:
        say = " ".join(str(s.get("say") or "").split()) if isinstance(s, dict) else ""
        if not say:
            continue
        shots = [t for t in (_shot(x) for x in s.get("shots") or []) if t][:4]
        scenes.append({"beat": str(s.get("beat") or "")[:40], "say": say, "shots": shots,
                       "overlay": " ".join(str(s.get("overlay") or "").split())[:60],
                       "sfx": s.get("sfx") if s.get("sfx") in ("whoosh", "pop", "hit", "rise") else "none",
                       "transition": "fade" if s.get("transition") == "fade" else "cut"})
    if not scenes:
        raise Transient("the script came back empty")
    words = lambda k, n: [re.sub(r"[#<>]", "", str(x)).strip()[:40] for x in ans.get(k) or [] if str(x).strip()][:n]  # noqa: E731
    cat = str(ans.get("category_id") or "")
    return {"title": re.sub(r"[<>]", "", str(ans.get("title") or "")).strip()[:95], "scenes": scenes,
            "music": str(ans.get("music") or "")[:200], "call_to_action": str(ans.get("call_to_action") or "")[:160],
            "claims": [str(c)[:300] for c in ans.get("claims") or []][:12],
            "description": re.sub(r"[<>]", "", str(ans.get("description") or ""))[:800],
            "hashtags": [re.sub(r"\W", "", h) for h in words("hashtags", 5)], "tags": words("tags", 10),
            "category_id": cat if cat in ("1", "2", "15", "17", "19", "20", "22", "23", "24", "26", "27", "28") else "24"}


def _shot(x):
    if not isinstance(x, dict) or x.get("kind") not in blueprint.KINDS:
        return None
    k = x["kind"]
    out = {"kind": k, "motion": x.get("motion") if x.get("motion") in blueprint.MOTIONS else "zoom in",
           "shows": str(x.get("shows") or "")[:200]}
    if k == "card":
        lines = [str(ln).strip()[:60] for ln in x.get("lines") or [] if str(ln).strip()][:4]
        style = x.get("card") if x.get("card") in CARDS else "title"
        if not lines or (style == "compare" and len(lines) != 2):
            return None
        return dict(out, card=style, lines=lines)
    key = {"picture": "art", "footage": "search", "photo": "name"}[k]
    v = " ".join(str(x.get(key) or "").split())[:300]
    return dict(out, **{key: v}) if v else None


def shot_text(x):
    return x.get("art") or x.get("search") or x.get("name") or " ".join(x.get("lines") or [])


def problems(project, script, video_id=None):
    """What code can tell is wrong ([] = nothing)."""
    p = project["blueprint"]["production"]
    out, text = [], spoken(script)
    n, want = len(text.split()), p["words"]
    if not 0.8 * want <= n <= 1.15 * want:
        out.append(f"it has {n} spoken words; the format needs {int(want * 0.85)}-{int(want * 1.1)}")
    first = re.split(r"(?<=[.!?])\s", script["scenes"][0]["say"])[0]
    if len(first.split()) > p["hook_words"] + 4:
        out.append(f"the first sentence has {len(first.split())} words; at most {p['hook_words'] + 2}")
    if not script["title"]:
        out.append("it has no title")
    seen, shots = [], 0
    for i, s in enumerate(script["scenes"], 1):
        secs = len(s["say"].split()) / p["pace"]
        if not s["shots"]:
            out.append(f"scene {i} has nothing to show")
        elif secs / len(s["shots"]) > max(2.6 * p["shot_s"], 4.5):
            out.append(f"scene {i} runs about {secs:.0f} s with only {len(s['shots'])} shot(s); the format changes the picture "
                       f"every {p['shot_s']} s")
        for x in s["shots"]:
            shots += 1
            t = shot_text(x)
            if any(original.same_topic(t, u) > 0.85 for u in seen):
                out.append(f"scene {i} shows nearly the same thing as an earlier shot (\"{t[:60]}\")")
            seen.append(t)
    sents = [" ".join(original.words(s)) for s in re.split(r"(?<=[.!?])\s+", text)]
    if len(set(sents)) < len(sents):
        out.append("it says the same sentence twice")
    return out + original.problems(project["id"], first, text, video_id)


def write(video_id, beat=lambda s: None):
    """The passed script for a video. Resumes: a saved draft isn't written again."""
    v = db.video(video_id)
    p = db.project(v["project_id"])
    idea = db.one("SELECT * FROM ideas WHERE id=?", v["idea_id"])
    bp = p["blueprint"]
    prod = bp["production"]
    meta = v["meta"]
    notes, draft = meta.get("fix") or [], v["script"]
    for turn in range(int(meta.get("rewrites") or 0), REWRITES + 1):
        if draft is None or notes:
            beat("Writing the script" if draft is None else "Rewriting the script")
            fix = ""
            if draft is not None:
                fix = ("\n\nYour last draft:\n" + json.dumps(draft) + "\nRewrite it. Keep what works and fix all of this:\n- "
                       + "\n- ".join(notes))
            draft = tidy(ask.data(SCRIPT_PROMPT.format(
                channel=concept.text(p), brief=blueprint.brief(bp), learned=_learned(p), shot_s=prod["shot_s"],
                idea=json.dumps({k: idea[k] for k in ("title", "hook", "angle", "category")}),
                mix=", ".join(f"{k} {x:.0%}" for k, x in prod["mix"].items() if x), fix=fix), "script"))
            db.update("videos", video_id, script=draft, title=draft["title"])
        notes = problems(p, draft, video_id)
        verdict = None
        if not notes:
            beat("Checking the script and its facts")
            verdict = judge(bp, draft)
            notes = verdict["fixes"]
        db.merge_meta(video_id, rewrites=turn + 1, fix=notes, judge=verdict)
        if not notes:
            return draft
        db.log(f"Script \"{draft['title']}\" needs work: " + "; ".join(notes)[:300], p["id"])
    raise Permanent("the script didn't pass its checks after two rewrites: " + "; ".join(notes)[:400])


def judge(bp, script):
    """{"scores", "average", "claims", "fixes"}: fixes is empty only when it passed."""
    show = {"title": script["title"], "claims": script["claims"],
            "scenes": [{k: s[k] for k in ("beat", "say", "overlay", "shots")} for s in script["scenes"]]}
    ans = ask.data(JUDGE_PROMPT.format(brief=blueprint.brief(bp), script=json.dumps(show)), "script check", web=True)
    raw = ans.get("scores") if isinstance(ans, dict) and isinstance(ans.get("scores"), dict) else {}
    try:
        scores = {k: min(10.0, max(0.0, float(raw[k]))) for k in SCORES}
    except (KeyError, TypeError, ValueError):
        raise Transient("the script check came back without all its scores")
    claims = [c for c in ans.get("claims") or [] if isinstance(c, dict)]
    fixes = [f"wrong fact: {c.get('claim')}. {c.get('fix') or 'Remove it.'}" for c in claims if c.get("verdict") == "wrong"]
    average = sum(scores.values()) / len(scores)
    weak = [k.replace("_", " ") for k, x in scores.items() if x < PASS_EACH]
    if weak or average < PASS_AVERAGE:
        fixes += [f"weak: {', '.join(weak)}"] if weak else [f"the average score is {average:.1f}, it needs {PASS_AVERAGE}"]
        fixes += [str(f)[:300] for f in ans.get("fixes") or []][:6]
    return {"scores": scores, "average": round(average, 1), "claims": claims, "fixes": fixes}
