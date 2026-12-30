"""Cartoon TikTok maker: studies one TikTok Connor saves and makes original 3D cartoon stories in that format.

    reference video -> measured + looked at -> FORMAT BLUEPRINT -> three channel ideas (Connor picks one)
    -> story ideas -> script -> checks -> voice -> Blender -> captions and sound -> quality gate -> ready-to-post folder

Connor posts the videos himself (his pick, 2026-12-22): TikTok's posting API keeps videos from unreviewed apps private and
doesn't accept tools made for one's own accounts. Nothing here signs in anywhere or uploads anything.

HussUniversity always goes first: heavy work here waits whenever the studio has a Short to build, and Claude calls come
out of the studio's own daily limit, at most "claude_per_day" of them (budgeting in ask.py).

Modules:
    db              studio_data/builder/builder.db: projects, references, tasks, ideas, videos, log
    options         the settings Connor can change on the page (kept in the database)
    ask             Claude Code on Connor's plan, inside the shared daily limit
    intake          a TikTok file (or a link's public details)
    analyze         measures the reference: cuts, camera, colours, captions, voice, music, timing
    blueprint       the structured format blueprint, from the measurements plus one look by Claude
    concept         three channel ideas and the chosen one's strategy document and artwork
    original        similarity checks against the reference and against earlier videos
    write           story ideas, the story plan (three storylines, the funniest wins), scripts and the script quality gate
    artist          learns to draw what isn't on the lists yet, from the story's wishes and the last check's list of errors
    examples        the standard example stories the writer learns the sound from
    listener        hears a finished story once, knowing nothing else: one problem, one thing at a time, every step with a reason
    drawable        the finished story against what can be drawn, before the voice: learns what is missing, or changes the line
    moves           actions where hands touch something, as recipes: knock on, scrub, shake, poke... and the learned ones
    learn           keeps every draft and Connor's remarks, and gives the writer the lessons (weekly note in Obsidian)
    blender_worker  draws the shots (runs inside the blender environment)
    cover           the cover picture: the best drawings with the title on them
    preview         quick stills of every shot, checked by Claude before the drawing; broken ones get new pictures
    noises          real sound effects: which one, when and how loud
    check           the finished video: every shot in the version that is really in it, then all of them in a row; repaired shots next to how they were
    quality         which picture stays and why, the list of repairs, and the report
    continuity      does the story stay where it is
    export          is the exported video really made of the approved pictures
    move            takes the cartoons to another computer and switches them off here
    statusfile      a page that says whether anything is stuck, for the check that messages Connor
    compose         frames + voice + sounds + captions -> the finished video

Data lives in studio_data/builder/, which updates and self-edits already never touch."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def home():
    from studio import home as studio_home
    return studio_home() / "builder"


def data_dir(*parts):
    p = home().joinpath(*parts)
    p.mkdir(parents=True, exist_ok=True)
    return p


def video_dir(video_id):
    """One video's folder: on the PC's big D: drive when there is one (Connor's storage rule), else with the data."""
    from studio import videos_base
    base = videos_base()
    if base is not None:
        try:
            p = base.parent / "builder" / str(int(video_id))
            p.mkdir(parents=True, exist_ok=True)
            return p
        except OSError:
            pass
    return data_dir("videos", str(int(video_id)))
