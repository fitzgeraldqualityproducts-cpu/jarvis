"""Asking Claude (through Jarvis's brain: Claude Code on Connor's plan, no API key) for JSON.

Every call is read-only (no tools), has a timeout, and is retried once if the answer isn't valid
JSON. Tests swap RUNNER for a fake."""
import json
import re
import sys

from clipper import ROOT, settings


class LLMError(Exception):
    pass


def _claude(prompt, timeout):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import brain
    claude = brain.find_claude()
    if not claude:
        raise LLMError("Claude Code isn't installed or logged in")
    cmd = [claude, "-p", prompt, "--disallowedTools", "Edit Write NotebookEdit Bash WebSearch WebFetch Task"]
    model = settings.general().get("llm_model")
    if model:
        cmd += ["--model", model]
    r = brain.run_background(cmd, timeout, who="clipper")
    if r.returncode != 0:
        raise LLMError((r.stderr or r.stdout or "Claude Code failed").strip()[-300:])
    return r.stdout


RUNNER = _claude          # (prompt, timeout) -> text


def _claude_look(prompt, timeout, images):
    """Claude with pictures to look at: they are copied into an empty folder of their own, and the Read tool (nothing
    else) is allowed there."""
    import shutil
    import tempfile
    from pathlib import Path
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import brain
    claude = brain.find_claude()
    if not claude:
        raise LLMError("Claude Code isn't installed or logged in")
    room = Path(tempfile.mkdtemp(prefix="jarvis-clip-look-"))
    try:
        names = []
        for src in images:
            shutil.copyfile(str(src), room / Path(src).name)
            names.append(Path(src).name)
        prompt += "\n\nThe picture files (open each with the Read tool before you answer): " + ", ".join(names)
        cmd = [claude, "-p", prompt, "--allowedTools", "Read",
               "--disallowedTools", "Edit Write NotebookEdit Bash WebSearch WebFetch Task Glob Grep"]
        model = settings.general().get("llm_model")
        if model:
            cmd += ["--model", model]
        r = brain.run_background(cmd, timeout, cwd=str(room), who="clipper")
        if r.returncode != 0:
            raise LLMError((r.stderr or r.stdout or "Claude Code failed").strip()[-300:])
        return r.stdout
    finally:
        shutil.rmtree(room, ignore_errors=True)


LOOKER = _claude_look     # (prompt, timeout, picture files) -> text


def look_json(prompt, images, timeout=300):
    """ask_json for a question about pictures. One try: a second look costs as much as the first."""
    try:
        return parse_json(LOOKER(prompt, timeout, list(images)))
    except LLMError:
        raise
    except Exception as e:
        raise LLMError(f"{type(e).__name__}: {e}") from e


def available():
    if RUNNER is not _claude:
        return True
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        import brain
        return bool(brain.find_claude())
    except Exception:
        return False


def parse_json(text):
    """The first JSON object/array in text (Claude sometimes wraps it in prose or ```json)."""
    text = text.strip()
    blocks = re.findall(r"```(?:json)?\s*(.+?)```", text, re.S)
    if len(blocks) > 1:                 # e.g. the model in one block and the drafts in the next: one answer
        parts = []
        for b in blocks:
            try:
                parts.append(json.loads(b.strip()))
            except ValueError:
                parts = []
                break
        if parts and all(isinstance(x, dict) for x in parts):
            merged = {}
            for x in parts:
                merged.update(x)
            return merged
    if blocks:
        text = blocks[0].strip()
    pairs = sorted((("[", "]"), ("{", "}")), key=lambda p: text.find(p[0]) if text.find(p[0]) >= 0 else len(text))
    tried = None                        # where the first bracket's broken piece ended
    for opener, closer in pairs:
        a = text.find(opener)
        if a < 0:
            continue
        if tried is not None and a < tried:
            break                       # inside the broken answer: a fragment of it isn't the answer (Short 53)
        depth, instr, esc = 0, False, False
        for i in range(a, len(text)):
            ch = text[i]
            if instr:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    instr = False
            elif ch == '"':
                instr = True
            elif ch == opener:
                depth += 1
            elif ch == closer:
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[a:i + 1])
                    except ValueError:
                        tried = i + 1
                        break
        else:
            tried = len(text)           # never closed: cut off part-way
    raise LLMError("no valid JSON in Claude's answer")


def ask_json(prompt, timeout=300, tries=2):
    last = None
    for _ in range(tries):
        try:
            return parse_json(RUNNER(prompt, timeout))
        except LLMError as e:
            last = e
        except Exception as e:                  # timeouts etc.
            last = LLMError(f"{type(e).__name__}: {e}")
    raise last
