"""Getting the reference TikTok in.

A saved video file is the way in: everything is then done on this computer. For a TikTok link, only its public details
(title, creator) are read, through TikTok's own oEmbed address, which is made for that; it doesn't give the video, and
TikTok's terms don't allow automated downloads, so Jarvis never downloads from TikTok and asks for the saved file.

The reference is only studied. It's never edited, reposted or used as footage."""
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from builder import data_dir, db

TYPES = (".mp4", ".mov", ".m4v", ".webm", ".mkv")
MAX_MB = 500
MAX_SECONDS = 600
OEMBED = "https://www.tiktok.com/oembed?url="
FETCH = None                    # tests swap this: url -> dict


class Refused(Exception):
    """Said to Connor as it is."""


def is_tiktok(url):
    p = urllib.parse.urlparse(str(url).strip())
    host = (p.hostname or "").lower()
    return p.scheme == "https" and (host == "tiktok.com" or host.endswith(".tiktok.com"))


def link_details(url):
    """{"title", "creator", "link"} for a public TikTok link."""
    url = str(url).strip()
    if not is_tiktok(url):
        raise Refused("That isn't a TikTok link (it should start with https://www.tiktok.com/).")
    try:
        if FETCH:
            d = FETCH(OEMBED + urllib.parse.quote(url, safe=""))
        else:
            from clipper import youtube
            req = urllib.request.Request(OEMBED + urllib.parse.quote(url, safe=""), headers={"User-Agent": "jarvis"})
            with urllib.request.urlopen(req, timeout=15, context=youtube._ctx()) as r:
                d = json.loads(r.read(1 << 20))
    except Exception:
        return {"link": url, "title": "", "creator": "", "note": "TikTok didn't share this video's details"}
    return {"link": url, "title": str(d.get("title") or "")[:300], "creator": str(d.get("author_name") or "")[:100]}


def save_upload(stream, length, filename, project_id=None, link=""):
    """Streams an uploaded video to disk, checks it's a video and starts its analysis."""
    ext = Path(str(filename or "")).suffix.lower()
    if ext not in TYPES:
        raise Refused(f"I can use {', '.join(TYPES)} files, not {ext or 'that'}.")
    if not 0 < length <= MAX_MB << 20:
        raise Refused(f"The file has to be under {MAX_MB} MB and not empty.")
    dest = data_dir("references") / f"{time.time_ns()}{ext}"
    part = dest.with_suffix(".part")
    try:
        with open(part, "wb") as f:
            left = length
            while left:
                b = stream.read(min(left, 1 << 20))
                if not b:
                    raise Refused("The upload stopped part way. Please try again.")
                f.write(b)
                left -= len(b)
        os.replace(part, dest)
    finally:
        part.unlink(missing_ok=True)
    return add_file(dest, project_id, link, name=Path(str(filename)).stem, owned=True)


def add_file(path, project_id=None, link="", name="", owned=False):
    """Registers a video already on this computer as a reference; a new project is made when none is given."""
    from clipper import media
    path = Path(path)
    try:
        info = media.probe(str(path))
        problem = "" if info["has_video"] else "That file has no picture in it."
        if not problem and not 3 <= info["duration"] <= MAX_SECONDS:
            problem = f"The video has to be between 3 seconds and {MAX_SECONDS // 60} minutes long."
    except Exception:
        problem = "I can't read that file as a video."
    if problem:
        if owned:
            path.unlink(missing_ok=True)
        raise Refused(problem)
    details = link_details(link) if link else {}
    if project_id is None:
        project_id = db.insert("projects", name=(re.sub(r"[_\W]+", " ", name).strip() or "New channel")[:60])
    elif not db.project(project_id):
        raise Refused("That project doesn't exist any more.")
    ref = db.insert("refs", project_id=project_id, path=str(path), link=link, details=details, status="waiting")
    db.insert("tasks", project_id=project_id, kind="analyze", target=ref)
    db.update("projects", project_id, status="analyzing")
    db.log("Got the reference video. Starting the analysis.", project_id)
    return project_id
