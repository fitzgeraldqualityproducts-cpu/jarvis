"""The first-3-seconds test (Connor's pick 4, 2026-12-04): a viewer decides in about three seconds whether to keep
watching, so the opening alone must say what the Short is about. The local brain (Ollama on this computer, free, no
Claude calls) is shown ONLY the hook line, as a viewer would hear and read it, and says what it thinks the video is
about; a second local read compares that guess with the Short's real point (1-5).

A clear miss (MISS_AT or lower) tries the script's other fact-checked hooks, best-rated first, and the first one
that reads clearly (CLEAR_AT or higher) becomes the opening: still no Claude call, and every hook was already
checked in the same fact-check. When none reads clearly the Short keeps its hook and an editor note is recorded.
Skipped (None) when the local brain isn't ready or config "opening_test" is false."""
import json

MISS_AT = 2          # the "same subject" rating (1-5) at or under this counts as a confusing opening
CLEAR_AT = 4         # an alternative hook needs at least this to take over
TRY_MAX = 3          # alternative hooks tried at most (each is two short local reads)
ALT_MIN_SCORE = 6.0  # an alternative hook's fact-check rating (0-10) must be at least this

SYSTEM = ("You are scrolling YouTube Shorts. You have seen only the first 3 seconds of one video. You know nothing "
          "else about it. Answer in JSON.")
JUDGE = "You compare two short descriptions of a video's subject. Answer in JSON."


def on():
    try:
        from studio import config
        return config.general().get("opening_test", True) is not False
    except Exception:
        return True


def _local():
    try:
        from studio.claude import _local as get
        local = get()
    except Exception:
        return None
    try:
        return local if local and local.ready("studio_json")[0] else None
    except Exception:
        return None


def _rating(v):
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        return None
    return n if 1 <= n <= 5 else None


def read(hook, point, local=None):
    """{"guess", "question", "match" 1-5} for one opening line, or None when the local brain can't say."""
    local = local or _local()
    if not local:
        return None
    first = local.chat_json([{"role": "system", "content": SYSTEM},
                             {"role": "user", "content":
                              f"The narrator's first words, also shown as big text on screen: \"{hook}\"\n\n"
                              "What do you think this video is about, and what question do you expect it to answer? "
                              'Reply as {"guess": "what it is about, one short sentence", '
                              '"question": "the question you expect answered"}'}],
                            max_tokens=120, timeout=45, first_timeout=30, temperature=0.2)
    if not isinstance(first, dict) or not str(first.get("guess") or "").strip():
        return None
    guess = " ".join(str(first["guess"]).split())[:200]
    question = " ".join(str(first.get("question") or "").split())[:200]
    second = local.chat_json([{"role": "system", "content": JUDGE},
                              {"role": "user", "content":
                               f"What the video is really about: {point}\n"
                               f"What a viewer guessed from its first 3 seconds: {guess} (expected question: "
                               f"{question})\n\nIs the viewer's guess about the same subject and question? "
                               'Reply as {"match": 1-5} (5 = the same subject and question, 3 = the right subject '
                               'but a different question, 1 = something else entirely)'}],
                             max_tokens=40, timeout=45, first_timeout=30, temperature=0.0)
    match = _rating((second or {}).get("match")) if isinstance(second, dict) else None
    if match is None:
        return None
    return {"guess": guess, "question": question, "match": match}


def point_of(topic):
    topic = dict(topic or {})
    return f"{topic.get('title') or ''}. {topic.get('angle') or ''}".strip(". ")[:300]


def check(topic, draft, rev, hook_checks, hook_score, fits):
    """Tests the chosen hook; on a clear miss tries the other checked hooks. Returns (new hook index or None,
    report) or (None, None) when skipped. hook_checks / hook_score / fits(hook) -> bool come from studio.script."""
    if not on():
        return None, None
    local = _local()
    if not local:
        return None, None
    hooks = list(draft.get("hooks") or [])
    hook, hi = rev.get("hook") or "", rev.get("hook_index")
    point = point_of(topic)
    if not hook or not point:
        return None, None
    try:
        first = read(hook, point, local)
    except Exception:
        first = None
    if not first:
        return None, None
    rep = {"hook": hook, **first, "tried": []}
    if first["match"] > MISS_AT:
        return None, rep
    ratings = rev.get("hook_ratings") or {}
    alts = sorted(((hook_score(ratings.get(i) or ratings.get(str(i)) or {}), i) for i, h in enumerate(hooks)
                   if i != hi and h != hook and not hook_checks(h) and fits(h)), reverse=True)
    for score, i in alts[:TRY_MAX]:
        if score < ALT_MIN_SCORE:
            break
        try:
            got = read(hooks[i], point, local)
        except Exception:
            got = None
        if not got:
            continue
        rep["tried"].append({"hook": hooks[i], "match": got["match"], "guess": got["guess"]})
        if got["match"] >= CLEAR_AT:
            rep["swapped_to"] = hooks[i]
            return i, rep
    rep["note"] = (f"editor: opening: from the hook alone a viewer would think it's about \"{first['guess'][:120]}\" "
                   f"(match {first['match']}/5 with the real point); say the subject in the first words")
    return None, rep


def summary(rep):
    """One plain line for the pack / reports."""
    if not rep:
        return ""
    if rep.get("swapped_to"):
        return f"opening test: swapped to a clearer hook (\"{rep['swapped_to']}\")"
    return f"opening test: {rep.get('match')}/5 (viewer guessed: {rep.get('guess', '')[:100]})"


def dumps(rep):
    return json.dumps(rep)[:2000]
