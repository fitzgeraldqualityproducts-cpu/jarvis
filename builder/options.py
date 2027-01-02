"""Settings for the channel builder, changed on the page and kept in its database (never in config.json, so a voice
self-edit can't change them)."""
from builder import db

DEFAULTS = {
    "videos_per_day": 1,            # at most this many new videos started a day
    "claude_per_day": 15,           # its share of the studio's daily Claude calls (Connor, 2026-12-22)
    "studio_reserve": 20,           # calls left alone for HussUniversity until it has a finished Short waiting
    "min_seconds": 60,              # Connor picked 60-90 seconds (2026-12-22)
    "max_seconds": 90,
    "short_seconds": 45,            # short cartoons: a story is written for at most this many seconds, whatever the two numbers above say; 0 = the usual length (simple.seconds; Connor's pick A, 2027-01-01)
    "draw_fps": 15,                 # drawings a second; the finished video is 30 frames a second
    "draw_height": 1280,            # pixels, scaled up to 1920
    "draw_samples": 24,
    "music": 1,
    "rehearse": 1,                  # look through the camera before drawing, and step back when somebody is out of the picture
    "preview": 1,                   # Claude looks at a quick still of every shot before the drawing, and the broken ones are planned again (2 more calls at most, and 2 to 4 when it learns to draw something new)
    "preview_again": 0,             # and once more at the new ones, with one more try for what is still broken (2 more calls at most). Off since 2026-12-28 (Connor): ~25 minutes that didn't raise the score of cartoons 33 and 37
    "repair": 1,                    # draw shots again when the finished video shows something wrong
    "repair_rounds": 1,             # rounds of repairs, 2 at most. One since 2026-12-28 (Connor): the second took ~29 minutes and left 33, 37 and 38 on the score they had
    "own_calls": 1,                 # the cartoons' Claude calls count against "claude_per_day" only, not against the Shorts studio's daily number as well (Connor, 2026-12-28); 0 = both, as before
    "story_check": 1,               # before the voice: every line is held against what can be drawn; what is missing is learned, or the line changes (1 more call)
    "beats": 1,                     # before the shots: the story is cut into beats, each with what a viewer has to see; the pictures are held against that (1 more call)
    "learn_new": 1,                 # learn to draw things, places, people and moves that aren't on the lists yet (2 to 4 Claude calls each time)
    "learn_calls": 6,               # Claude calls one cartoon may spend on learning to draw, all its steps together
    "joke_check": 1,                # before the voice: the big moments are drawn as test pictures and have to be understood without the words (1 call, 1 more when some aren't)
    "body_moves": 1,                # movements of real bodies (builder/motions) beside the plain gestures; 0 = plain gestures only
    "only_shown": 1,                # a story whose main object can't be drawn, or whose big jokes mostly can't be seen, isn't made: the next idea is (Connor, 2026-12-27)
    "report_card": 1,               # the lists stories are written from say how each action and thing really came out in the latest cartoons (no calls; Connor, 2026-12-28)
    "gags": 1,                      # stories are built on pictures that were tried out beforehand (gags.py; no calls)
    "simple": 1,                    # stories the drawing can already do: gus and two others at most, about thirty shots, no movement that reads badly alone (simple.py; Connor, 2026-12-30)
    "voice_lean": 1,                # a line whose first take is already right isn't recorded two more times (delivery.weak); 0 = three takes of every line, as before
    "pass_rule": 1,                 # a finished cartoon is ready when 8 of 10 shots are right and most big jokes are clear; else it stays held, unposted, and the next idea is made (verdict.py; Connor, 2026-12-30)
    "carry_check": 1,               # the plan is checked for things that don't carry on from shot to shot, and a letter or money that leaves a hand is put away instead of lying on the ground (carryon.py; no calls)
    "deed_check": 1,                # the plan is checked for shots whose ordered action doesn't perform the deed their words tell (deeds.py)
    "solo": 1,                      # stories mostly with gus alone: one other person where the joke needs them, a second one only for the ending (simple.solo; Connor, 2027-01-01)
    "one_act": 1,                   # what a shot has to show is one act; a second one the writer joined on is left to the whole sentence beside it (beats._one)
    "lessons": 1,                   # an action no drawing shows, or that still isn't seen in the finished video, is written down for a lesson (lessons.py)
    "alone": 1,                     # a beat whose act needs nobody else shows only the one who does it, from near, and a short shot shows two things at most (beats._alone)
    "clothes": 1,                   # what somebody has on (from the lists) is kept in the beat sheet from where the words put it on, and the planner is told when a shot forgot it (beats.tidy)
    "hang_rewrite": 1,              # a story that starts from or ends on what was tried and can't be drawn is rewritten once around it, like one whose big jokes can't be seen (write.hangs)
    "deed_again": 1,                # the shots whose plan can't show what their beat says is done (nobody there, the doer missing or only standing) are planned once more, alone: one call (write.again)
    "closeup": 1,                   # a broken shot no new plan mends gets a close look at what can be shown (the note, or the face of whoever it happens to), kept only when it tells the words better (closeup.py; no calls)
    "odds": 1,                      # a storyline standing on what rarely came out in finished cartoons ranks lower, and the report card also counts an action by what it is done to (odds.py; no calls; Connor's pick B, 2027-01-01)
    "eye": 1,                       # the finished pictures get a look of their own for what is broken in itself whatever the story (somebody through a bed, furniture inside furniture): a failure, repaired first (eye.py; one more call for each look at the finished video; Connor's pick A, 2027-01-02)
    "caption_moves": 1,             # a caption that would cover what its shot is about stands a little lower or higher for that shot (words.py; no calls)
    "caption_words": 3,             # words on screen at once; 3 = phrases that turn yellow (Connor picked them, 2026-12-22)
}
LIMITS = {"videos_per_day": (0, 3), "claude_per_day": (0, 400), "studio_reserve": (0, 40), "min_seconds": (10, 180), "max_seconds": (15, 180), "short_seconds": (0, 90), "eye": (0, 1),
          "draw_fps": (8, 30), "draw_height": (320, 1920), "draw_samples": (1, 128), "music": (0, 1), "rehearse": (0, 1), "preview": (0, 1), "preview_again": (0, 1), "repair": (0, 1), "repair_rounds": (0, 2), "own_calls": (0, 1), "story_check": (0, 1), "beats": (0, 1), "learn_new": (0, 1), "learn_calls": (0, 20), "joke_check": (0, 1), "body_moves": (0, 1), "only_shown": (0, 1), "report_card": (0, 1), "gags": (0, 1), "simple": (0, 1), "voice_lean": (0, 1), "pass_rule": (0, 1), "carry_check": (0, 1), "deed_check": (0, 1), "one_act": (0, 1), "lessons": (0, 1), "alone": (0, 1), "solo": (0, 1), "hang_rewrite": (0, 1), "clothes": (0, 1), "deed_again": (0, 1), "closeup": (0, 1), "caption_moves": (0, 1), "odds": (0, 1), "caption_words": (1, 4)}


LEAN = "lean_2026_12_28"         # the second look was a saved 1 on Connor's PC: switched off there once, and after that the page's word counts again


def all():
    saved = db.get("options", {}) or {}
    if not db.get(LEAN):
        if saved.get("preview_again"):
            saved = dict(saved, preview_again=0)
            db.put("options", saved)
        db.put(LEAN, 1)
    return {k: _fit(k, saved.get(k, v)) for k, v in DEFAULTS.items()}


def _fit(k, v):
    lo, hi = LIMITS[k]
    try:
        return min(hi, max(lo, int(v)))
    except (TypeError, ValueError):
        return DEFAULTS[k]


def save(changes):
    now = all()
    now.update({k: _fit(k, v) for k, v in (changes or {}).items() if k in DEFAULTS})
    db.put("options", now)
    return now
