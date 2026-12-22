# Jarvis: notes for coding sessions

Jarvis is Connor's voice assistant plus a YouTube Shorts studio (`studio/`) and a Twitch/Shorts
clipper (`clipper/`). It runs on his Mac (M1, 8 GB) and his Windows PC (RTX 2060, 16 GB).
Jarvis's own Claude Code calls run from an empty folder (`brain.quiet_room()`, `studio/claude.py _room()`),
so this file only reaches coding sessions and Jarvis's self-edits.

## Environment
PC: Windows, folder `C:\Users\fitzd\Jarvis`, Python `.venv\Scripts\python.exe` (set `$env:PYTHONUTF8=1`).
Jarvis starts only from `Start Jarvis.bat` / the Desktop shortcut and must never auto-start at logon.
Live state: `http://127.0.0.1:8765` (`/state`, `/studio/state`, `/clipper/state`); log: `jarvis.log` in the folder.
- Claude does NOT have admin rights. For admin-only changes (DNS, services, system settings), print the
  exact elevated command for Connor to run instead of trying it.
- Set `$ProgressPreference = 'SilentlyContinue'` before `Invoke-WebRequest` downloads or speed tests;
  the progress bar badly skews throughput.
- Before cache cleanup (uv cache, browser caches), check for locks from running Jarvis processes and open
  browsers. Base space estimates only on what is actually unlocked.

## Jarvis update workflow
When asked to "update Jarvis" after a PR merge (PC, PowerShell, in the Jarvis folder):
1. Pull main and 2. install dependencies: let Jarvis's own updater do it, so it merges with his local
   edits, runs `uv pip install -r requirements.txt` if it changed, self-checks and rolls back on failure:
   `$s = irm http://127.0.0.1:8765/state; irm -Method Post http://127.0.0.1:8765/say -Headers @{'X-Jarvis-Token'=$s.token} -ContentType 'application/json' -Body '{"text":"update"}'`
   (same as typing "update" in his box). While a Short or clip is being made he installs it once that ends. If he's down (no answer on 8765), ask Connor to open him first.
3. Restart all Jarvis processes: he restarts himself once idle (he waits for clipper/studio jobs,
   `jarvis.background_busy()`). Never kill him mid-job; if he must be restarted by hand, ask Connor.
4. Confirm the new commit is running: `git rev-parse --short HEAD` matches the merge commit, `jarvis.log`
   shows `(update: installing <sha>` then a fresh `Jarvis is listening.` after it, and `/state` answers.
   "already up to date" or "put myself back" in the log means it did NOT install: stop and report.
5. Only then start a test Short.
Report the PR number and the running commit hash when done.

## Testing
### Pre-flight before any test Short
Before starting a test render, check and report all of these:
- (a) C: free space: `(Get-PSDrive C).Free/1GB`; warn if under ~20 GB (the studio itself refuses under 6).
- (b) Whether the studio is paused: `python -m studio status` -> `"paused"`.
- (c) Claude calls used today against the studio's 40/day cap:
  `python -c "from studio import claude, config; print(claude.used_today(), config.general()['claude_calls_per_day'])"`
  (the cap is `claude_calls_per_day` under `"studio"` in `config.json`).
- (d) Whether the clipper is busy, from Jarvis's own state, not an external flag:
  `python -c "from studio import health; print(health.clipper_busy(), health.clipper_jobs_running())"`
  (reads the clipper's job table, which the running Jarvis keeps), or `/clipper/state`.
If any check fails, stop and tell Connor instead of starting the test.
Test Short: `python -m studio test` (pauses, renders, holds it as "TEST SHORT", resumes; never uploads).
- Never run a studio or clipper command just to see its options (`--help`, no args): some start real work
  (that is how an unwanted test Short got made). Read its argparse code or `__main__.py` instead.
- If a measuring or render run started before an update installed, it is still on the old code: tell
  Connor, and restart it only once nothing else is mid-job.

### Raising the daily Claude-call cap
- Only on a clear yes from Connor to raising the cap itself. A casual reply ("run it now instead") is not
  approval: ask a plain yes/no question naming the new number.
- Change the cap first and confirm it took effect; only then stop or restart any running job.
- Every raise must undo itself (put the old number back when the run ends or by end of day), and report
  when it has been put back.

## Status reporting
- Do not predict when a queued job will start unless you have read the actual queue position and recent
  job durations. If you can't, say "unknown" and offer to check again later.
- Use Jarvis's own status endpoint, logs or DB as the source of truth for pipeline state
  (`python -m studio status`, `/studio/state`, `jarvis.log`).

## Shipping
- Anything merged to `main` installs itself on both computers (`updater.py`, with a self-check and
  rollback). Treat every merge as a release. Work on a branch and open a PR; never push to `main`.
- Before a PR: `python -m compileall -q .` and `python -m pytest -q -p no:cacheprovider`.
  GitHub CI runs the same on every PR. A few tests need ffmpeg/yt-dlp and may fail in a bare cloud box.
- Every change must work on macOS and Windows. Launchers come in pairs (`X.command` and `X.bat`);
  Windows code paths check `WINDOWS`/`sys.platform == "win32"`. Use `pathlib`, never hard-coded `/`.

## Never
- Touch Connor's main channel @sauce2010 (`studio/guard.PERMANENT_PROTECTED`). Only the locked
  HussUniversity channel may get uploads.
- Change the channel-safety files without Connor's OK: `studio/guard.py`, `studio/publish.py`,
  `studio/ytauth.py`, `studio/config.py`, `studio/backup.py`, `selfedit.py`, `nightschool.py`,
  `repair.py` (`studio/guard.GUARDED_FILES`). `.claude/settings.json` asks before editing them.
- Commit `config.json`, `*.db`, tokens, media (`*.mp4`, `*.wav`...) or `studio_data/` / `clipper_data/`.
- Add anything that costs money: no API keys, no paid services. Claude use goes through Connor's
  Claude plan via the `claude` CLI (`brain.find_claude()`), kept lean (see `brain.lean`).

## Habits
- New studio engines and styles ship switched OFF in config and are turned on only after Connor
  approves a sample.
- PC storage: app code and venvs on C:, big things (clips, Shorts, model downloads) on D:\Jarvis.
- Connor isn't a programmer. Explain results in plain words, not code names.
