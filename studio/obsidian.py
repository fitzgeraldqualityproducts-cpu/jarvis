"""The weekly report, also written into Connor's Obsidian vault on the PC (a plain Markdown note).

vault()        the vault folder: config "obsidian_vault", else the first of the usual places that exists
               (OneDrive\\Documents\\Obsidian Vault, Documents\\Obsidian Vault). None when there's no vault.
write(text)    saves the note as <vault>/HussUniversity/Weekly reports/<date>.md. Returns the path or None.
review(idx)    the "what worked / what flopped / what changes next" part, from real results only.
home(v)        keeps the vault's Home note pointing at every report, Jarvis conversation and the About Connor
               note (Connor's pick A, 2026-12-18), so nothing in the vault is a loose dot in the graph.

Only the report folder and the list between the markers in Home.md are ever written: anything Connor types
in Home.md outside the markers is kept, and nothing else in the vault is changed."""
import time
from pathlib import Path

FOLDER = ("HussUniversity", "Weekly reports")
HOME = "Home"
BACK = "Back to [[Home]]"
START, END = "<!-- jarvis:start -->", "<!-- jarvis:end -->"
TALKS = ("Jarvis", "Conversations")
MAX_TALKS = 30
WORKED_AT = 55.0          # index 50 = this channel's typical Short
FLOPPED_AT = 45.0


def on():
    try:
        from studio import config
        return config.general().get("obsidian_report", True) is not False
    except Exception:
        return True


def vault():
    try:
        from studio import config
        set_to = config.general().get("obsidian_vault")
    except Exception:
        set_to = None
    if set_to:
        p = Path(str(set_to)).expanduser()
        return p if p.is_dir() else None
    home = Path.home()
    for p in (home / "OneDrive" / "Documents" / "Obsidian Vault", home / "Documents" / "Obsidian Vault",
              home / "Obsidian Vault"):
        if p.is_dir():
            return p
    return None


def write(text, now=None):
    if not on():
        return None
    v = vault()
    if not v:
        return None
    folder = v.joinpath(*FOLDER)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{time.strftime('%Y-%m-%d', time.localtime(now or time.time()))}.md"
    tags = "---\ntags: [youtube, weekly-report]\n---\n\n"
    out.write_text(tags + text.rstrip("\n") + f"\n\n{BACK}\n", encoding="utf-8")
    try:
        home(v)
    except Exception as e:
        print(f"(couldn't update the Obsidian Home note: {str(e)[:160]})")
    return out


def _day(stem):
    try:
        d = time.strptime(stem, "%Y-%m-%d")
    except ValueError:
        return stem
    return time.strftime("%a %b ", d) + str(d.tm_mday) + time.strftime(", %Y", d)


def _links(folder, rel, limit=None):
    if not folder.is_dir():
        return []
    notes = sorted((f for f in folder.glob("*.md")), key=lambda f: f.stem, reverse=True)[:limit]
    return [f"- [[{rel}/{f.stem}|{_day(f.stem)}]]" for f in notes]


def home(v=None):
    """Writes the list part of <vault>/Home.md (made if missing). Returns the path or None."""
    v = v or vault()
    if not v:
        return None
    path = v / f"{HOME}.md"
    reports = _links(v.joinpath(*FOLDER), "/".join(FOLDER))
    talks = _links(v.joinpath(*TALKS), "/".join(TALKS), MAX_TALKS)
    cartoons = ["- [[Cartoon maker]] (what I learn from the cartoons; add your own notes there)"] if (v / "Cartoons" / "Cartoon maker.md").exists() else []
    block = [START, "", "## Me", "", "- [[About Connor]] (Jarvis reads this before every answer: edit it to teach him)",
             "- [[Jarvis/What Jarvis learned|What Jarvis learned]] (rules he follows)", "",
             "## The studio's brain", "",
             "- [[Studio brain]] (every Short, lesson, picture subject and topic, linked; add your own notes there)",
             *cartoons, "", "## HussUniversity weekly reports", ""] + (reports or ["- None yet."])
    block += ["", "## Talks with Jarvis", ""] + (talks or ["- None yet."])
    block += ["", "_Jarvis keeps this list up to date. Write your own notes above or below it._", END]
    block = "\n".join(block)
    old = path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""
    if START in old and END in old:
        head, rest = old.split(START, 1)
        new = head + block + rest.split(END, 1)[1]
    elif old:
        new = old.rstrip("\n") + "\n\n" + block + "\n"
    else:
        new = "# Home\n\nThe start page of this vault.\n\n" + block + "\n"
    if new != old:
        path.write_text(new, encoding="utf-8")
    return path


def _row(r):
    hold = "" if r.get("hook_hold") is None else f", {100 * r['hook_hold']:.0f}% still watching at 10%"
    return f"- {r.get('title') or 'Short'}: index {r['index']:.0f}, {int(r.get('views') or 0):,} views{hold}"


def review(idx):
    """Markdown lines: what worked, what flopped, what changes next."""
    rows = sorted((r for r in (idx or {}).values() if r.get("index") is not None), key=lambda r: -r["index"])
    worked = [r for r in rows if r["index"] >= WORKED_AT][:3]
    flopped = [r for r in reversed(rows) if r["index"] <= FLOPPED_AT][:3]
    lines = ["## What worked", ""]
    lines += [_row(r) for r in worked] or ["Nothing clearly above typical yet (index 55 or more)."]
    lines += ["", "## What flopped", ""]
    lines += [_row(r) for r in flopped] or ["Nothing clearly below typical (index 45 or less)."]
    lines += ["", "## What changes next", ""]
    nxt = []
    try:
        from studio import abtest, analytics, packaging, retention, viewers
        for t in (viewers.advice(), packaging.openings_advice(), packaging.advice(), abtest.advice(),
                  retention.advice(), analytics.hint()):
            if t:
                nxt.append(t)
    except Exception:
        pass
    try:
        from studio import db
        nud = db.get("studio_pillar_nudges", {}) or {}
        if nud:
            nxt.append("Topic picking leans: " + ", ".join(f"{k} {v:+.1f} points" for k, v in sorted(nud.items())))
    except Exception:
        pass
    lines += [f"- {t}" for t in nxt] or ["No change yet: Jarvis waits for at least 3 measured Shorts that agree "
                                          "before it changes anything."]
    return lines
