"""TikTok to YouTube Channel Builder: turns one TikTok Connor saves into a new, separate YouTube Shorts channel.

    reference video -> measured + looked at -> FORMAT BLUEPRINT -> three channel ideas (Connor picks one)
    -> guided channel setup + channel lock -> ideas -> script -> checks -> voice -> pictures -> render
    -> quality gate -> YouTube -> numbers -> careful improvements -> repeat

It is a separate module: its own database, its own YouTube sign-in and its own channel lock. It never changes
HussUniversity (studio/) or the clipper, and it can never post to HussUniversity or @sauce2010 (guard.py). It borrows
their tools (voice, picture, music and video engines, transcription, Google client), so nothing is installed twice.

HussUniversity always goes first: heavy work here waits whenever the studio has a Short to build, and Claude calls come
out of the studio's own daily limit, at most "claude_per_day" of them (budgeting in ask.py).

Modules:
    db        studio_data/builder/builder.db: projects, references, tasks, ideas, videos, channels, numbers, log
    options   the settings Connor can change on the page (kept in the database)
    guard     the channel lock and the never-publish list
    ask       Claude Code on Connor's plan, inside the shared daily limit
    intake    a TikTok file (or a link's public details)
    analyze   measures the reference: cuts, camera, colours, captions, voice, music, timing
    blueprint the structured format blueprint, from the measurements plus one look by Claude
    concept   three channel ideas, the chosen one's strategy document and artwork
    channel   the guided YouTube setup, sign-in and identity check
    original  similarity checks against the reference and against earlier videos
    write     video ideas, scripts and the script quality gate
    make      voice, visuals, captions, sound and the render
    check     the finished video's quality gate
    publish   uploads to the verified channel only, never twice
    learn     the channel's numbers and one careful change at a time
    worker    the background worker, retries and recovery after a restart
    api       what the page (/builder) shows and its buttons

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
