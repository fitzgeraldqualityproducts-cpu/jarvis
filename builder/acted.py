"""The act the words tell, when the plan names another one close to it or draws it in a way nobody can read.

In cartoon 55 the plan was right in most shots and the finished video performed 2 of 26 actions: "you beg him" was a man lying flat because the plan had him "hold on to" the boss; "he shuts the door in her
face" was a boss who stood outside next to her; "shoved out the door" was a push along the pavement beside a closed door; a clock that is held up was picked up from the floor behind a table; and whoever
sat on the couch with a phone only sat. Everything here goes by the words of the shot, for any story. No Claude calls."""
import copy
import math
import re

ANKLE = re.compile(r"\b(?:ankles?|legs?|foot|feet|shins?|knees? of|trouser\w*|pants)\b", re.I)
BEGS = re.compile(r"\b(?:beg\w*|plead\w*|clasp\w*|on (?:his|your|her) knees|(?:to|onto) (?:his|your|her) knees|kneel\w*|hands (?:pressed )?together|praying?)\b", re.I)
UP_HIGH = re.compile(r"\b(?:holds?|holding|held|raises?|raising|lifts?|shows?|waves?) (?:\w+ ){0,4}up\b|\b(?:raises?|raising) (?:an?|the|his|her|their|your)\b|\bup high\b|\bhigh in (?:one|his|her|the) hand\b", re.I)
OWN = re.compile(r"\b(?:own|your|his|her) (?:\w+ )?(?:chest|heart|head|belly|stomach|arm|shoulder|neck|cheek|forehead|face|knee|nose|chin|mouth)\b", re.I)
IN_FRONT = re.compile(r"\bin (?:her|his|your|their|the \w+'s) (?:own )?face\b|\bin (?:the|an?|your|his|her) (?:open )?(?:front )?doorway\b|\bfrom (?:the )?inside\b|\b(?:shuts?|locks?|slams?|closes?) (?:\w+ ){1,3}out(?:side)?\b", re.I)
FROM_OUTSIDE = re.compile(r"\bstands? outside\b(?! and\b)|\blocks? up\b|\bfrom (?:the )?outside\b", re.I)
THROWN_OUT = re.compile(r"\bout (?:of )?(?:the|your|his|her|their) (?:own )?(?:\w+ )?(?:front )?(?:door|doorway|house|home)\b|\bin (?:the|an?) (?:open )?(?:front )?doorway\b|\bout ?on(?:to)? the (?:street|sidewalk|lawn|porch)\b", re.I)
COLLAR = re.compile(r"\b(?:hoodie|hood|collar|shirt|jacket|scruff|neck|ear|back of (?:the|your|his|her))\b", re.I)
AGAIN = re.compile(r"\bso fast\b|\bagain and again\b|\bover and over\b|\bkeeps? \w+ing\b|\b(?:stamp|hammer|pound|bang)(?:s|ing)\b|\bpumping\b|\bnonstop\b", re.I)
GLASS = re.compile(r"\b(?:through|at|behind|outside|against|in) (?:the|your|his|her) (?:\w+ )?window\b", re.I)
SHOVES_OVER = re.compile(r"\b(?:shov\w*|push\w*|slid\w*|wheel\w*) (?:\w+ ){0,5}(?:on ?to|out|outside|across|over to|away|against|through|down|along|aside)\b(?! (?:the |a )?(?:door|window)\b)", re.I)
SHOVES_IN = re.compile(r"\b(?:shov\w*|push\w*|slid\w*|wheel\w*|haul\w*) (?:\w+ ){0,5}in(?:to|side)?\b", re.I)
HAND_STAYS = re.compile(r"\b(?:lays?|laid|rests?|puts?|places?) (?:\w+ ){0,3}hands? (?:\w+ ){0,2}on (?:\S+ ){1,2}shoulder|\bhand rests on (?:\S+ ){1,2}shoulder", re.I)
OPEN_HAND = ("wave", "point", "facepalm", "think", "shrug", "panic", "scream", "cheer", "laugh", "cry", "hips", "nod", "shake head", "gasp", "look around", "victory")
GOES_ALONG = {"walk", "run", "sneak", "jump", "stomp", "dance", "trip", "fall", "stagger", "get up", "stand up", "lean in"}      # the whole body moves, and what is in the hand goes with it
LIES = re.compile(r"\b(?:lies|lying|belly|flat|cheek|face(?:down| down)|face on the)\b", re.I)
ON_TOP = re.compile(r"\bon top\b|\bbelly\b|\blies (?:\w+ ){0,2}on\b|\brid\w+ the \w* ?door\b", re.I)
POINTS_DOWN = re.compile(r"\bfinger (?:\w+ ){0,2}down\b|\bpoints? (?:\w+ )?down\b", re.I)
GUS_IN_HOLE = re.compile(r"\bGus(?:'s)?\b[^.]*\b(?:through|into|out of|in|inside) the (?:\w+ )?(?:hole|wall)\b", re.I)
CALLS = re.compile(r"\bcall(?:s|ing)?\b(?= (?:\w+ )?(?:from|toward\w*|to|into|through|down|up|out|back)\b|[,.!?]|$)|\bas (?:s?he|they) calls?\b", re.I)
YELLS = re.compile(r"\b(?:yell\w*|shout\w*|scream\w*|holler\w*|calls? out|calling out)\b", re.I)
AT_MOUTH = re.compile(r"\b(?:hands? (?:\w+ ){0,2}(?:around|at|to|by|beside) (?:\w+ )?mouth|cup\w* (?:\w+ ){0,2}hands?|hands? cupped)\b", re.I)
STEPS_BACK = re.compile(r"\b(?:(?:steps?|walks?|moves?|edges?) (?:\w+ ){0,2}(?:back(?:wards?)?|away)|backs? (?:\w+ )?(?:up|away|off))\b(?! (?:to|in|into|inside|home|and forth|upstairs|out|at|with))", re.I)
UP_TO = re.compile(r"\bup to (?:the|her|his|your) (?:\w+ )?door\b|\bto the (?:\w+ )?door\b|\b(?:against|in front of) the (?:\w+ )?door\b", re.I)
IN_LAWN = re.compile(r"\bsign\b[^.]{0,40}\b(?:in|into|on|from|out of) (?:the|her|his|your|their) (?:front )?(?:lawn|grass|yard|garden)\b|\bpost of the sign\b", re.I)
OWN_CHEST = re.compile(r"\b(?:lays?|puts?|press\w*|places?|holds?) (?:his|her|one|a|the|both) (?:\w+ )?(?:hands?|palms?) (?:\w+ )?(?:to|on|against|over) (?:his|her) (?:own )?(?:chest|heart)\b", re.I)
THING_FALLS = re.compile(r"\b(?:falls?|fell|drops?|slips?|slides?|tumbles?|pops?) (?:\w+ ){0,2}(?:out|off|from|down)\b", re.I)
HE_FALLS = re.compile(r"\b(?:you|he|she|gus) (?:\w+ )?(?:falls?|fell|trips?|collapses?)\b", re.I)
TOOLS = ("hammer", "pan", "knife", "megaphone", "slipper", "bucket", "rubber stamp", "remote", "bottle")


PAPERY = re.compile(r"\b(?:note|letter|paper|sheet|contract|ticket|bill|receipt|lease|photo|picture|card|form|flyer|list)\b", re.I)
RIPS = re.compile(r"\b(?:rips?|ripped|ripping|tears?|tore|tearing|shreds?)\b", re.I)
BACKSIDE = re.compile(r"\b(?:on|slaps|pats|rubs|feels|smacks|grabs) (?:to )?(?:his|her|their|your|gus's) (?:own )?(?:[\w-]+ ){0,2}(?:backside|butt|bottom|ass|rear)\b", re.I)


GIVES_ALL = re.compile(r"\b(?:holds?|stretch\w*|offers?|reach\w*|hands?) (?:\w+ ){0,2}?(?:out|over|up)?\b[^.]{0,20}\b(?:money|cash|bills?|savings)\b", re.I)
CARRIES_STACK = re.compile(r"\b(?:carr(?:y|ies)|lugs?|hauls?|brings?|balances?) [^.]{0,30}\b(?:boxes|parcels?|packages)\b", re.I)
PLANTS = re.compile(r"\b(?:push|plant|stick|hammer|shov|driv|pound)\w* [^.]{0,30}\b(?:sign|post|board)\b[^.]{0,20}\b(?:lawn|grass|ground|yard)\b", re.I)
LOOKS_ROUND = re.compile(r"\b(?:turns? (?:her|his|their) head|looks? (?:around|round|from)|scans?|glares? (?:around|round|across)|eyes? (?:sweep|scan|dart)\w*)\b", re.I)
TO_WINDOW = re.compile(r"\b(?:points?|sweeps?|gestures?|waves?|jabs?|arm|finger)\b[^.]{0,40}\b(?:to|toward|towards|at) the (?:\w+ )?window\b", re.I)
TOWARD = re.compile(r"\b(?:arms?|hands?) [^.]{0,12}\b(?:to|toward|towards|at) (?:the|his|her|all the) (\w+(?: \w+)?)\b", re.I)
LEANS_OVER = re.compile(r"\b(?:leans?|bends?|stoops?) (?:\w+ ){0,2}?over (?:the|his|her|an?) ((?:\w+ )?\w+)\b", re.I)
IN_THE_FACE = re.compile(r"\b(?:scream|yell|shout|sob|weep|cr(?:y|ie)|bawl|gasp|grin|smil|glar|wink)\w*", re.I)
AT_SOMEBODY = re.compile(r"\b(?:at|to|into) (?:the|his|her|gus|him)\b", re.I)
UNNOTICED = re.compile(r"\b(?:hasn't|has not|didn't|doesn't|not) (?:even |yet )?notic\w*|\bunaware\b|\bno idea\b|\bwithout notic\w*", re.I)
SHOVELS = re.compile(r"\b(?:shovel|stuff|cram|shov|inhal|gobbl|wolf)\w*\b[^.]*\bboth hands\b|\bboth hands\b[^.]*\b(?:shovel|stuff|cram|shov)\w*|\bcookie after cookie\b", re.I)
HOLDS_TO = re.compile(r"\b(?:holds?|stretch\w*|sticks?|reach\w*|keeps?) (?:the|his|her|a|an) (?:\w+ )??{kind} (?:\w+ )?(?:to|toward|towards|at|against|over|near|into|in front of) (?:the|a|an) (?:(?:burning|open|hot|crackling|big|other|whole) )?(\w+)\b".replace("{kind}", r"(\w+)"), re.I)
HOLDS_HIGH = re.compile(r"\bholds? (?:the|a|an|his|her|up) (?:[\w-]+ ){0,4}?(?:high|up)\b|\bholds? up\b", re.I)
EYES_ON_PHONE = re.compile(r"\bphone (?:before|in front of|at|close to) (?:his|her) (?:eyes|face)\b|\b(?:staring|stares|looks?|looking|eyes) (?:\w+ )?(?:at|on) (?:his|her) phone\b", re.I)
GRABS_HEAD = re.compile(r"\b(?:grabs?|clutch\w*|holds?) (?:his|her) (?:own )?head\b|\bhands? (?:\w+ ){0,2}(?:on|to) (?:his|her) (?:own )?head\b", re.I)
AS_KIND = {"flames": "fire", "flame": "fire"}
FROM_TABLE = re.compile(r"\b(?:plate|bowl|tray|dish)\b[^.]*\b(?:on (?:the|his|her) (?:\w+ )?table|empt\w+)", re.I)
ON_KNEES = re.compile(r"\b(?:kneels?|kneeling|on (?:his|her|your|both) knees)\b", re.I)
CARRIES_IN = re.compile(r"\b(?:carr(?:y|ies)|walks?|comes?|marches|brings?|strolls?)\b", re.I)
SETS_DOWN = re.compile(r"\b(?:puts?|sets?|drops?|places?|lays?|throws?|lets? go)\b", re.I)


HUGS_WALL = re.compile(r"\b(?:hugs?|hugging|embraces?|kisses|cuddles?|(?:both )?arms? (?:\w+ ){0,3}(?:around|against)|presses? (?:himself|herself|his \w+|her \w+) (?:\w+ )?against) (?:the |a )?(?:\w+ ){0,2}wall\b", re.I)
EAR_ON = re.compile(r"\bear\b (?:\w+ ){0,2}(?:against|on|to|onto|at) (?:the |her |his )?(?:\w+ ){0,3}(?:door|wall)\b", re.I)
DUSTY = re.compile(r"\b(?:covered in|white with|full of|wip\w+|brush\w+) (?:\w+ )?(?:dust|plaster|flour|powder|powdered sugar|snow)\b|\b(?:dusty|dust-covered)\b", re.I)
AT_PAGE = re.compile(r"\b(?:points?|taps?|jabs?) (?:\w+ ){0,3}(?:at|on|to) (?:the|her|his|that|this) (?:\w+ )?(?:note|letter|paper|sheet|contract|ticket|bill|receipt|lease|photo|notice|page|list|form)\b", re.I)
WINKS = re.compile(r"\bwink(?:s|ed|ing)?\b", re.I)
BOTH_WIDE = re.compile(r"\b(?:both|two) (?:\w+ )?arms\b[^.]*\b(?:wide|out|apart)\b|\barms (?:spread|flung|thrown|wide)\b", re.I)


BOTH_UP = re.compile(r"\bboth (?:his |her )?(?:hands|arms)\b|\blike a (?:\w+ )?(?:trophy|champion)\b", re.I)
RAINS = re.compile(r"\b(crumbs|dust|flour|sugar|glitter|sand|cereal) (?:rains?|falls?|pours?|trickles?|sprinkles?|drops?)\b|\bfalling (crumbs|dust|flour|sugar|glitter|sand|cereal)\b", re.I)
KNEES = re.compile(r"\bknees (?:\w+ ){0,2}(?:together|against each other|locked)\b|\b(?:squeez|clamp|press)\w* (?:\w+ ){0,3}(?:legs|knees)\b", re.I)
BODY_ALONE = (("duck down", re.compile(r"(?:ducks?|crouch\w*|cowers?)\b(?! tape)", re.I)), ("arms up", re.compile(r"(?:throws?|flings?|shoots?|raises?) (?:both |his |her |both his |both her )arms (?:up|high|in the air|into the air)\b", re.I)),
              ("shrug", re.compile(r"shrugs?\b", re.I)), ("cry", re.compile(r"(?:sobs?|cries|weeps?|bawls?)\b", re.I)), ("nod", re.compile(r"nods?\b", re.I)), ("shake head", re.compile(r"shakes? (?:his|her) head\b", re.I)),
              ("look around", re.compile(r"looks? (?:all )?(?:around|round)\b(?! at\b)", re.I)))
MORE_TO_DO = re.compile(r"\b(?:and|then|while|before|until)\b (?!(?:his|her|the|both|up|down)\b)", re.I)      # "flings his arms up and drops flat on his back"
CHEERS = re.compile(r"\b(?:cheer\w*|joy\w*|happy|happily|triumph\w*|victor\w*|beams?|celebrat\w*|free)\b", re.I)


def _told_act(a, words):
    """Do the words have this act, or what it is done with?"""
    verb = {"put": "put|set|plac|lay", "throw": "throw|toss|hurl|fling|chuck", "clutch": "clutch|hug|press", "pick up": "pick|take|lift|grab"}.get(a["do"], re.escape(a["do"].split()[0][:5]))
    words = re.sub(r"\bthrows? (?:\w+ ){1,2}arms\b", "", words, flags=re.I)
    return bool(re.search(rf"\b(?:{verb})", words, re.I))


def told(x):
    return " ".join(str(x.get(k) or "") for k in ("say", "deed", "touch", "shows", "joke"))


def meant(x, place=""):
    """The shot with the act its own words tell."""
    x = dict(x, action=overhead_things(x))
    text, acts, cast = told(x), [], [dict(c) for c in x["cast"]]
    by = {c["who"]: c for c in cast}
    said = f"{x.get('say') or ''} {x.get('deed') or ''}"
    from builder import relations
    for w, k in (x.get("wears") or {}).items():                     # the story has it on him, and the plan forgot it for one shot (cartoon 72, shot 37: a helmet that came from nowhere in the next)
        if w in by and not by[w].get("wears") and relations.worn_on(k):
            by[w]["wears"] = k
    lawn = IN_LAWN.search(text) and any(t["kind"] in ("sign", "notice") for t in x["things"]) or IN_LAWN.search(text) and any("notice" in (a.get("what"), a.get("to")) for a in x.get("action") or [])
    if lawn and not any(a["do"] in ("attach", "put") for a in x.get("action") or []):      # a board on its post, and not a sheet that lies in the grass (cartoon 38, shots 29 to 35)
        x = dict(x, things=[dict(t, kind="sign", size=max(1.45, t["size"])) if t["kind"] in ("sign", "notice") else t for t in x["things"]],
                 action=[{**a, **{k: "sign" for k in ("what", "to") if a.get(k) == "notice"}} for a in x.get("action") or []])
    for a in x.get("action") or []:
        c, to = by.get(a.get("who")), a.get("to")
        if c and OWN_CHEST.search(x.get("deed") or "") and x.get("doer") == a["who"] and to != a["who"] and a["do"] in ("hit", "tap", "pat", "press", "put", "push") and not a.get("kept") and not re.search(rf"\b{re.escape(str(a.get('what') or a.get('with') or to))}\b", x["deed"], re.I):
            a = dict(a, do="feel", what=None, to=a["who"], part="chest", ends="", **{"with": None})      # "I mailed it" was a rubber stamp on a parcel (cartoon 37, shot 35)
            c["holds"], to = None, a["who"]
        if c and to == a["who"] and a.get("part") != "backside" and BACKSIDE.search(f"{x.get('deed') or ''} {x.get('touch') or ''}") and a["do"] in ("slap", "pat", "feel", "rub", "tap", "scratch"):
            a = dict(a, part="backside")                            # his knee got it (cartoon 33, shot 32)
        if c and a["do"] in ("put", "drop") and a.get("what") and to in (None, "floor") and not a.get("kept") and x.get("doer") == a["who"] and CARRIES_IN.search(x.get("deed") or "") and not SETS_DOWN.search(said + " " + str(x.get("shows") or "")) \
                and re.search(rf"\b{re.escape(a['what'])}\b[^.,]{{0,16}}\bin (?:his|her|both) (?:\w+ )?(?:hands?|arms?)\b", x.get("touch") or "", re.I):
            c["holds"] = a["what"]                                  # it stays in the hand: her suitcase stood behind her, where nobody saw it (scoreboard 12, cartoon 38, shot 28)
            continue
        sheet = next((a.get(k) for k in ("to", "what") if PAPERY.search(str(a.get(k) or ""))), None)
        if c and sheet and a["do"] in ("smash", "break", "hit", "tear off", "pull", "tap") and RIPS.search(said):      # ripped in two and not smashed: a whole sheet with a crack lay on the ground (scoreboard 2, cartoon 33, shot 37)
            a = dict(a, do="snap", what="paper", to=None, ends="breaks", **{"with": None})
            if c.get("holds") and PAPERY.search(c["holds"]):
                c["holds"] = "paper"
        if a["do"] == "peek out" and a["who"] == "gus" and re.search(r"\bGus\b", x.get("shows") or "") and not GUS_IN_HOLE.search(x["shows"]):
            continue                                                # he stands beside it, somebody else is in it (cartoon 56, shot 11: he was stuck there for five shots)
        if a["do"] == "push" and to == "wall" and re.search(r"\bback (?:out of|through|into)\b", text):
            continue                                                # she goes back through it
        if c and a["do"] == "hold on to" and "kneel" in (c["does"], (c.get("next") or {}).get("does")) and BEGS.search(text) and not ANKLE.search(re.sub(r"\bon (?:his|your|her) knees\b|\bknees\b", "", said)):
            continue                                                # on the knees with the hands together, not flat on the floor for five shots
        if c and a["do"] == "pick up" and c["holds"] == a.get("what") and UP_HIGH.search(said) and not re.search(r"\b(?:from|off) the (?:floor|ground|table|bed|couch)\b", said, re.I):
            c.update(does="raise", next=None)
            continue
        if c and to in by and to != a["who"] and a["do"] in ("tap", "pat") and HAND_STAYS.search(text):
            acts.append(dict(a, do="feel", part="shoulder"))      # a hand that is laid there stays there
            continue
        if c and to == a["who"] and a["do"] in ("tap", "pat", "touch", "poke", "feel") and x.get("deed") and x.get("doer") in (None, a["who"]) and not OWN.search((x.get("touch") or "") + " " + re.split(r",| and ", x["deed"])[0]):
            tag = next((t for t in x["things"] if re.search(rf"\b{re.escape(t['kind'])}\b", x["deed"], re.I)), None)
            if tag and _touchable(tag["kind"]):                     # "lifts the tag", and he patted his own chest
                a = dict(a, to=tag["kind"], do="tap")
            elif tag:
                c["next"] = {"does": "point", "mood": None, "word": ""} if c["does"] in ("sit", "stand") else c.get("next")
                continue
        acts.append(a)
    for c in cast:
        own = [a for a in acts if a.get("who") == c["who"] and not a.get("kept")]
        if c["does"] == "scream" and own and all(a.get("to") == c["who"] and a["do"] in ("pat", "tap", "feel", "slap", "rub", "clutch") for a in own):      # the yell is in the face: the other arm went up like a hello (cartoon 33, shot 19)
            c.update(does="stand", mood="scream" if c["mood"] in ("neutral", "worried", "scared", "scream") else c["mood"])
        then = (c.get("next") or {}).get("does")
        if then in ("fall", "trip") and any(a["do"] == "drop" and a.get("what") for a in own) and THING_FALLS.search(x.get("say") or "") and not HE_FALLS.search(said):      # "and the remote falls out of your hoodie": he flew off (cartoon 33, shot 41)
            c["next"] = None
    for a in [a for a in acts if SNIFFS.search(x.get("deed") or "") and a["do"] in ("put", "drop") and a.get("to") in (None, "floor", "left", "right", "front") and a.get("what") and a["what"] not in said.lower() and not a.get("kept")]:      # he bent down behind the table with the bucket while he should sniff (cartoon 83, shot 8): it stands there already
        acts.remove(a)
        x = dict(x, things=[t for t in x["things"] if t["kind"] != a["what"]] + [{"kind": a["what"], "spot": a["to"] if a.get("to") in ("left", "right", "front") else "right", "size": 1.0, "color": "", "text": "", "enters": ""}])
        by[a["who"]]["holds"] = None if by.get(a["who"], {}).get("holds") == a["what"] else by[a["who"]].get("holds")
    more = {}
    me = by.get(x.get("doer")) or (cast[0] if len(cast) == 1 else None)
    mine = [a for a in acts if me and a.get("who") == me["who"]]
    if me and YELLS.search(said) and AT_MOUTH.search(text) and not me.get("holds") and all(a.get("to") == me["who"] for a in mine):      # one fist at the chin looked like a giggle (story 68, shot 8)
        acts, more["cups"] = [a for a in acts if a not in mine], me["who"]
        me.update(does="stand", next=None, mood=me["mood"] if me["mood"] in ("scream", "angry") else "scream")
    elif me and len(cast) == 1 and not mine and me["does"] in ("call", "lean in") and not me.get("holds") and CALLS.search(said) and not re.search(r"\b(?:phone|number|rings?)\b", said, re.I):      # through the house, not on the phone; and she bent out of the picture (cartoon 82, shots 8 and 11)
        more["cups"] = me["who"]
        me.update(does="stand", next=None)
    elif me and not mine and not me.get("holds") and me["does"] in ("stand", "look around", "gasp", "point", "startle", "cheer", "victory", "arms up") and LOOKS_UP.search(x.get("deed") or "") and any(_called(t["kind"], LOOKS_UP.split(x["deed"])[-1]) for t in x["things"]):      # he cheered at us before the boxes he should look up at (cartoon 86, shot 8)
        more["gazes_up"] = me["who"]
        me.update(does="stand", next=None)
    elif me and SNIFFS.search(f"{x.get('deed') or ''}. {x.get('say') or ''}") and not me.get("phone") and all(a["do"] in ("put", "drop", "kiss", "sniff", "feel", "rub", "pat", "tap", "lean on", "sit", "carry") for a in mine):      # before anything else: it's what the deed tells (cartoon 83)
        more["sniffs"] = me["who"]
        acts = [a for a in acts if a not in mine or a["do"] in ("put", "drop", "sit", "carry")]
        me.update(does="sit" if "sit" in me["does"] else "stand", next=None)
    elif me and STEPS_BACK.search(said) and all(a.get("to") not in by and a["do"] in ("push", "lean on", "pull", "try", "feel", "tap", "open", "touch") for a in mine):      # "take ten steps back", and she walked up to the door and pushed it (story 68, shot 29)
        acts, more["backs"] = [a for a in acts if a not in mine], me["who"]
        me.update(does="stand", next=None)
    loses = next((a for a in mine if a["do"] in ("drop", "throw") and a.get("what") == "money" and not a.get("to")), None)
    if loses and GIVES_ALL.search(x.get("deed") or "") and not re.search(r"\b(?:fl(?:y|ies)|flutter|drop|fall|lose|blow)\w*", said, re.I):      # she holds it out, it doesn't fly off (scoreboard 12, cartoon 38, shot 27)
        acts = [a for a in acts if a is not loses]
        me.update(does="stand", next=None, holds="money")
        more["gives_all"] = me["who"]
    if me and LOOKS_ROUND.search(x.get("deed") or "") and not x.get("touch") and any(a["do"] == "search" and not a.get("kept") for a in mine):      # she only looks round: bent over the couch she hid him (scoreboard 12, cartoon 33, shot 4)
        acts = [a for a in acts if not (a in mine and a["do"] == "search" and not a.get("kept"))]
        me.update(does="look around", next=None, facing="camera", looks=None)
    if me and not mine and place == "living_room" and TO_WINDOW.search(x.get("deed") or "") and not any(t["kind"] in ("window", "door") for t in x["things"]):      # the big window is behind the couch: she pointed at the curtain and the camera ran after it (shot 11)
        me.update(spot="left", facing="right", does=me["does"] if me["does"] in ("present", "point") else "point", looks=None)
        more["camera"] = {**{k: v for k, v in (x.get("camera") or {}).items() if k != "to"}, "from": "front", "shot": "medium", "move": "still"}
    if me and not [a for a in mine if not a.get("kept")] and LEANS_OVER.search(x.get("deed") or ""):
        more["looks_over"] = me["who"]
    deed = str(x.get("deed") or "").strip()
    if me and TOWARD.search(deed) and "present" in (me["does"], (me.get("next") or {}).get("does")):
        more["sweeps"] = me["who"]
    if me and len(cast) > 1 and (x.get("must") or {}).get("people") == [me["who"]] and IN_THE_FACE.match(deed) and not AT_SOMEBODY.search(deed) \
            and not any(a.get("who") != me["who"] and a.get("word") and not a.get("kept") and re.search(rf"\b{re.escape(str(a['word']))}\b", x.get("say") or "", re.I) for a in acts):      # "he offers ice, so you scream": the one who offers was a hand with a bucket (scoreboard 15, cartoon 33, shot 26)
        more["by_face"] = me["who"]
    if me and not mine and me["does"] in ("victory", "cheer") and ON_KNEES.search(f"{x.get('shows') or ''} {x.get('touch') or ''}"):      # he knelt one shot ago and one shot later, and cheered on his feet in between (scoreboard 14, cartoon 33, shot 35)
        me.update(does="kneel", next=None)
        more["kneels_up"] = me["who"]
    from builder import aimed
    goal = next((a for a in mine if not a.get("kept") and a.get("to") in ("window", "door") and not a.get("what")), None) if me and len([a for a in mine if not a.get("kept")]) == 1 else None
    if goal and LUNGE.match(deed) and goal["do"] in ("push", "touch", "reach", "feel", "press", "hit", "tap", "open") and not re.search(r"\b(?:into|in|through|out of) the (?:\w+ )?(?:window|door)", deed, re.I):      # he walked up to it and pushed the air (cartoon 80, shot 7)
        goal.update(lunges=True, ends="", do="push")
        me.update(does="stand", next=None)
    elif goal and HOPS.match(deed) and goal["do"] in ("open", "touch", "feel", "tap", "push"):      # the window is open when he gets there; he walked, and opened it (shot 17)
        goal["hops"] = True
        me.update(does="stand", next=None)
    body = me and next((d for d, rx in BODY_ALONE if rx.match(deed)), None)
    if body and not MORE_TO_DO.search(deed) and [a for a in mine if not a.get("kept")] and not any(a["do"] in aimed.GENTLE or _told_act(a, f"{deed} {x.get('shows') or ''}") for a in mine if not a.get("kept")):      # "ducks down", and the plan had him throw the page at the wall; "throws both arms up in a cheer", and he clutched it (cartoon 77, shots 10 and 38)
        seated = [a for a in mine if body not in ("duck down", "arms up") and a["do"] in ("sit", "lie")]      # that goes on while the head shakes
        acts, mine = [a for a in acts if a not in mine or a.get("kept") or a in seated], [a for a in mine if a.get("kept") or a in seated]
        if aimed.sets_down(x, me.get("holds") or " "):      # it stands beside him already
            me["holds"] = None
        if body == "arms up":
            body = "cheer" if CHEERS.search(told(x)) else "arms up"
        me.update(does=body, next=None)
    if me and not mine and me["does"] == "zombie walk" and STAGGERS.search(deed) and not re.search(r"\b(?:zombie|arms? (?:\w+ )?out)", f"{deed} {x.get('say') or ''}", re.I):      # wobbly legs, and not the arms stretched out (cartoon 86, shot 16)
        from builder import recorded
        me.update(does="stagger" if recorded.on() else "stumble", next=None)
    if me and (TO_KNEES.search(deed) and me["does"] == "kneel" or DOWN_AT.search(deed) or TURNS_OVER.search(f"{x.get('say') or ''}. {deed}")):
        more["small"] = me["who"]
    from builder import action
    m = HOLDS_TO.search(deed)
    if me and m and me.get("holds") and m.group(1).lower() in me["holds"] and AS_KIND.get(m.group(2).lower(), m.group(2).lower()) in {t["kind"] for t in x["things"]} | set(action.FURNITURE.get(place, {})) - {me["holds"]} and all(a.get("kept") or a["do"] in ("feel", "touch", "tap", "reach") for a in mine):      # "holds the phone out to the flames" was a hand on the couch (cartoon 72, shots 30 and 31)
        acts, more["holds_to"] = [a for a in acts if a not in mine or a.get("kept")], [me["who"], me["holds"], AS_KIND.get(m.group(2).lower(), m.group(2).lower())]
        me.update(does="stand", next=None)
    elif me and not mine and me.get("holds") and me["does"] == "hold" and HOLDS_HIGH.search(deed) and not _two_hands(me["holds"]):      # up beside the face: the page hung at his side (shot 14)
        me.update(does="raise", next=None)
    over = me and me.get("holds") and (_two_hands(me["holds"]) or BOTH_UP.search(told(x))) and re.search(rf"\b{re.escape(me['holds'].split()[-1])} (?:\w+ ){{0,2}}(?:over|above) (?:his|her|your) head\b", f"{deed} {x.get('touch') or ''} {x.get('shows') or ''}", re.I)
    if over and all(a.get("kept") or a["do"] in ("clutch", "pick up") and a.get("what") == me["holds"] for a in mine):      # he lifted it a shot ago and screams with it up there: it was back before his chest (cartoon 77, shots 23 and 24)
        acts, mine = [a for a in acts if a not in mine or a.get("kept")], []
        me.update(mood="scream" if me["does"] == "scream" else me["mood"], does="raise", next=None)
        more["still_up"] = not re.search(r"\b(?:lifts?|raises?|heaves?|hoists?)\b", deed, re.I)
    if me and mine and GRABS_HEAD.search(deed) and re.search(r"\bboth\b", f"{deed} {x.get('touch') or ''}") and all(a.get("to") == me["who"] and a.get("part") in ("head", "hair", "face") and a["do"] in ("feel", "rub", "touch", "pat", "scratch", "tap") for a in mine):      # one hand rubbed it (cartoon 74, shots 12 and 13)
        acts, mine = [a for a in acts if a not in mine], []
    if me and not mine and not me.get("holds") and GRABS_HEAD.search(deed) and me["does"] not in ("sit", "sleep", "fall"):
        more["grabs_head"] = me["who"]
        me.update(does="kneel" if me["does"] == "kneel" else "stand", next=None)
    page = me and next((k for k in (me.get("holds"), *(a.get(n) for a in mine for n in ("what", "to"))) if k in ("paper", "notice")), None)
    if page and AT_PAGE.search(deed) and (me.get("holds") == page or any(a["do"] == "offer" for a in mine)) and all(a.get("kept") or page in (a.get("what"), a.get("to")) for a in mine):      # she pokes at the page in her own hand: it was edge-on, and the finger went to somebody's chest (cartoon 75, shots 38 and 39)
        words = next((a["text"] for a in mine if a.get("text")), "") or me.get("text") or ""
        acts, mine = [a for a in acts if a not in mine or a.get("kept")], []
        me.update(does="stand", next=None, holds=page, text=words, facing="camera", looks="camera")
        more["shows_page"] = me["who"]
    if me and not mine and me["does"] in ("demand", "stand", "hold", "present") and (me.get("next") or {}).get("does") in (None, "stand", "hold", "demand", "shrug", me["does"]) and BOTH_WIDE.search(deed) and not any(a.get("to") == me["who"] for a in acts) and (not me.get("holds") or me["holds"] in ("paper", "notice")):
        me.update(does="open arms", next=None)
        if me.get("holds") or PAPERY.search(f"{deed} {x.get('touch') or ''}"):      # with the page in one of the hands (openhand.py does that)
            me["does"], more["flings"] = "stand", me["who"]
    if me and HUGS_WALL.search(deed) and "ear" not in deed.split() and all(a.get("kept") or a.get("to") == "wall" for a in mine):      # he stood in the room with his arms out (cartoon 75, shot 28)
        acts, mine = [a for a in acts if a not in mine or a.get("kept")], []
        me.update(does="stand", next=None)
        more["hugs_wall"] = me["who"]
    if me and EAR_ON.search(f"{deed} {x.get('touch') or ''}") and all(a.get("kept") or a.get("to") in ("door", "wall") for a in mine):
        acts, mine = [a for a in acts if a not in mine or a.get("kept")], []
        me.update(does="stand", next=None, looks=None)
        more["ear_on"] = me["who"]
    if me and not mine and me["does"] in ("stand", "sit", "look around", "think") and re.match(r"scratch\w* (?:his|her) (?:own )?head\b", deed, re.I):      # both arms flew up (cartoon 77, shot 3)
        acts = [*acts, {"who": me["who"], "do": "scratch", "what": None, "to": me["who"], "with": None, "ends": "", "text": "", "word": "", "part": "head"}]
        me.update(does="stand" if me["does"] != "sit" else "sit", next=None)
    if me and DUSTY.search(said):
        more["dusty"] = me["who"]
        more["things"] = [t for t in x["things"] if t["kind"] != "smoke"]
    winks = next((c for c in cast if c["who"] == x.get("doer") and WINKS.search(f"{x.get('say') or ''} {x.get('shows') or ''}")), None)
    if winks:
        more["winks"] = winks["who"]
    board = next((t for t in x["things"] if t["kind"] == "sign"), None)
    if me and not mine and board and PLANTS.search(x.get("deed") or ""):      # planned as a notice and refused: it stood there, and nobody put it up (shot 26)
        acts = [*acts, {"who": me["who"], "do": "plant", "what": "sign", "to": None, "with": None, "ends": "", "text": board.get("text") or "", "word": ""}]
        me.update(does="stand", next=None, holds=None)
    stack = next((t for t in x["things"] if t["kind"] in ("boxes", "parcel")), None)
    if me and not mine and stack and CARRIES_STACK.search(x.get("deed") or ""):      # "carries a towering stack of boxes into the room" was a pile beside her and empty arms (scoreboard 12, cartoon 38, shot 10)
        acts = [*acts, {"who": me["who"], "do": "clutch", "what": stack["kind"], "to": None, "with": None, "ends": "", "text": "", "word": ""}]
        me.update(does="stand", next=None, holds=None)
    up = next((c for c in cast if "raise" in (c["does"], (c.get("next") or {}).get("does")) and c.get("holds") and (_two_hands(c["holds"]) or over and c is me and action.can(c["holds"])) and not any(a.get("who") == c["who"] for a in acts)), None)
    if up:
        more["lifts"] = up["who"]
    for c in cast:
        if c["does"] in ("trip", "fall") and (c.get("next") or {}).get("does") in OPEN_HAND and LIES.search(f"{x.get('shows') or ''} {x.get('touch') or ''}"):
            c["next"] = None                                        # he points from where he lies, and doesn't stand up for it
    if not more and len(acts) == len(x.get("action") or []) and cast == x["cast"] and all(a is b for a, b in zip(acts, x.get("action") or [])):
        return x
    return dict(x, cast=cast, action=acts, **more)


def _two_hands(kind):
    from builder import action
    return action.can(kind) and (action.size(kind)[0] > action.BOTH or kind in ("parcel", "tv", "boxes", "printer", "toilet", "chair", "cat", "dog", "cake"))


def _touchable(kind):
    from builder import moves
    return kind in moves.touchable()


def put_away(world, s):
    """A tool nobody in this scene uses, holds or talks about isn't carried into it: the hammer was still in his hand three scenes after the hole (cartoon 55)."""
    words = " ".join(told(x) for x in s["shots"])
    used = {n for x in s["shots"] for n in (*(c["holds"] for c in x["cast"]), *(t["kind"] for t in x["things"]), *(a.get(k) for a in x.get("action") or [] for k in ("what", "to", "with")))}
    for k in [k for k, w in world.items() if k in TOOLS and w.get("held") and k not in used and not re.search(rf"\b{re.escape(k)}\b", words, re.I)]:
        world.pop(k)


# ------------------------------------------------------------------------------------------ the choreography
def free_hand(S, who, kind):
    """What they still have from before goes into the other hand, down at the side, and the gesture stays: he pointed with a page in front of his chest and no arm (cartoon 55, shots 7 to 9)."""
    from builder import action
    c = S.cast[who]
    lift = "raise" in (c["does"], (c.get("next") or [None])[0])
    if not lift and (c["does"] not in OPEN_HAND and not (c["does"] == "stand" and kind == "paper" and any(q["who"] == who and q.get("still_has") for q in S.shot["cast"])) or (c.get("next") or [None])[0] not in (None, "stand", *OPEN_HAND)) or action.size(kind)[2] >= .6:
        return False
    if not lift and re.search(rf"\b{re.escape(kind)}\b", S.shot.get("say") or "", re.I):
        return False
    does, then = c["does"], c.get("next")
    both, how, _ = action._grip(S, who, kind, "R" if lift else "L")
    if both == "both" or lift and BOTH_UP.search(told(S.shot)) and action.OVERHEAD.search(f"{S.shot.get('deed') or ''} {S.shot.get('shows') or ''}"):
        return lift and _up_in_both(S, who, kind, how)
    b = S.beats(who)
    if lift and kind in ("paper", "notice"):                        # the whole page, not half of it at the edge (cartoon 77, shots 29 and 38)
        S.see += [(S.at(who)[0] - .85 * S.h(who), S.at(who)[1], 2.2 * S.h(who)), (S.at(who)[0] + .5, S.at(who)[1], 1.0)]
    if lift:                                                        # up beside the head, where everybody sees it
        t = min(.45, S.n * .3)
        S.event(kind, 0, "held", by=who, hand="R", **{**how, "mode": "up", "yaw": 0})
        S.hand(who, "R", (0, action._b(-.3, -.34, 1.0)), (t, action._b(-.42, -.3, 1.72)), (S.n, action._b(-.42, -.3, 1.76)))
        S.see.append((*S.at(who), 2.15 * S.h(who)))
    else:
        sheet = kind in ("paper", "notice")
        S.event(kind, 0, "held", by=who, hand="L", **({"mode": "up", "yaw": 0, "off_by": [0, -.05, -.3]} if sheet else how))
        S.hand(who, "L", (0, action._b(.36, -.16, .8)), (S.n, action._b(.36, -.16, .8)))
        c["does"] = does
        if then:
            c["next"] = then
            c.pop("was_next", None)
    S.objects[kind]["events"].sort(key=lambda e: e["t"])
    S.has[who] = kind
    b.pop("L" if lift else "R", None)
    return True


def _up_in_both(S, who, kind, how):
    """What takes two hands goes up in both of them: a cake floated over one fist (story 68, shot 10). "Up to the door" is held out to that door, else it's lifted over the head."""
    from builder import action
    c, rest = S.cast[who], action._grip(S, who, kind, "R")[2]
    if set(rest) != {"R", "L"} and BOTH_UP.search(told(S.shot)) and action.OVERHEAD.search(f"{S.shot.get('deed') or ''} {S.shot.get('shows') or ''}"):      # a plate like a trophy, with a hand on either side of it (cartoon 80, shot 36)
        wide = max(.1, action.size(kind)[0] * S.objects[kind]["size"] * .46)
        rest = {"R": (-wide, -.38, 1.05), "L": (wide, -.38, 1.05)}
        how = dict(how, mode="up")
    if set(rest) != {"R", "L"} or {"root", "seat"} & set(c.get("beats") or {}):
        return False
    w, t = abs(rest["R"][0]), min(.5, S.n * .35)
    if action.OVERHEAD.search(f"{S.shot.get('deed') or ''} {S.shot.get('touch') or ''} {S.shot.get('shows') or ''}") and not (S.wall and S.wall["kind"] == "door" and UP_TO.search(told(S.shot))):
        how = dict(how, off_by=[0, 0, -.02])                        # over the head and not before the face: one sees who screams (cartoon 77, shots 23 and 24)
    c["does"] = "stand"
    c.pop("next", None), c.pop("was_next", None)
    S.event(kind, 0, "held", by=who, hand="both", **how)
    if S.wall and S.wall["kind"] == "door" and UP_TO.search(told(S.shot)):
        x, y = S.wall["x"], action.WALL_Y
        k = -1 if x > 0 else 1
        at = (round(x + k * .86, 3), round(y - .62, 3))
        c["at"], c["turn"] = [*at], round(-k * 58)
        S.beats(who).pop("R", None), S.beats(who).pop("L", None)
        for s in "RL":
            q = rest[s]
            S.hand(who, s, (0, action._b(*q)), (t, action._b(q[0], -.5, 1.2)), (S.n, action._b(q[0], -.52, 1.24)))
        S.look(who, (0, [x, y, 1.4]), (round(S.n * .6, 3), "camera"))
        S.see += [(x - k * .5, y, 2.05), (x, y, .1), (at[0] + k * .35, at[1], 1.75)]
    else:
        S.beats(who).pop("R", None), S.beats(who).pop("L", None)
        if S.shot.get("still_up"):
            t = .01
        for s in "RL":
            S.hand(who, s, (0, action._b(*rest[s]) if t > .01 else action._b(-w if s == "R" else w, -.22, 1.92)), (t, action._b(-w if s == "R" else w, -.22, 1.92)), (S.n, action._b(-w if s == "R" else w, -.22, 1.95)))
        S.see.append((*S.at(who), 1.95 * S.h(who) + action.size(kind)[2]))
        m = RAINS.search(told(S.shot))
        if m:                                                       # out of it, down into the face that looks up (shot 37)
            x, y = S.at(who)
            high = 1.9 * S.h(who)
            S.wet = getattr(S, "wet", []) + [{"kind": "splash", "at": [round(x + u, 3), round(y - .26, 3), round(high, 3)], "to": [round(x + u * .8, 3), round(y - .3, 3), round(high - .55, 3)], "start": round(t + .15 + .3 * i, 3), "last": .4, "n": 22, "up": 0, "fine": True,
                                                              "color": "#a8622c" if "crumb" in m.group(0).lower() else "#f4ede0"} for i, u in enumerate((-.05, .07, 0, -.08, .05)) if t + .15 + .3 * i < S.n]
            S.look(who, (0, "camera"), (t + .1, [x, y - .5, 2.6]), (S.n, [x, y - .5, 2.6]))
    S.objects[kind]["events"].sort(key=lambda e: e["t"])
    S.has[who] = kind
    return True


def _phone_first(S, order, shot):
    """Out of the door with his eyes on the phone: first we see him look at it, then he goes. From behind nobody knew what he held (cartoon 72, shot 34)."""
    from builder import action
    out = next((a for a in shot.get("action") or [] if a["do"] == "open" and a.get("way") == "out" and not a.get("kept")), None)
    who = out and out["who"]
    c = S.cast.get(who) or {}
    rows = (c.get("beats") or {}).get("root") or []
    if "phone" not in (c.get("holds") or {}) or len(rows) < 2 or not EYES_ON_PHONE.search(told(shot)) or {"R", "L"} & set(c["beats"]):
        return
    d, x, y = round(min(.65, S.n * .36), 3), *rows[0][1:3]
    later = lambda t: round(d + t * (S.n - d) / S.n, 3)             # noqa: E731
    side, k = ("R", -1) if c["holds"]["phone"] == "R" else ("L", 1)
    c["beats"]["root"] = [[0, x, y, 24], [round(d - .1, 3), x, y, 24], *[[later(r[0]), *r[1:]] for r in rows]]
    c["beats"]["look"] = [[0, [round(x + .1, 3), round(y - .5, 3), 1.2]], *[[later(r[0]), *r[1:]] for r in c["beats"].get("look") or []]]
    S.hand(who, side, (0, action._b(k * .2, -.52, 1.14)), (S.n, action._b(k * .2, -.52, 1.14)))
    for e in (S.objects.get("door") or {}).get("events") or []:
        e["t"] = later(e["t"])
    S.see.append((x, y, 1.9 * S.h(who)))


def _page_shown(S, shot):
    """A page held up before the chest, words to us, and the other hand taps on it."""
    from builder import action
    who = shot.get("shows_page")
    c = S.cast.get(who)
    kind = S.has.get(who) if c else None
    if kind not in ("paper", "notice") or {"seat", "ride"} & set(c.get("beats") or {}):
        return
    x, y = S.at(who)
    other = next((S.at(w)[0] for w in S.cast if w != who), x + 1)
    k = 1 if other > x else -1                                      # the page is on the side of whoever it's shown to
    s, free = ("L", "R") if k > 0 else ("R", "L")
    for w, q in S.cast.items():                                     # nobody stands before the page
        if w != who and not {"root", "seat", "ride"} & set(q.get("beats") or {}) and abs(S.at(w)[0] - x) < 1.6:
            q["at"] = [round(x + k * .98, 3), round(y + .12, 3)]
    c["turn"] = 8 * k
    S.beats(who).clear()
    S.objects[kind]["events"] = []
    S.event(kind, 0, "held", by=who, hand=s, mode="up", yaw=0, off_by=[-k * .24, -.05, .1 if kind == "notice" else 0])
    S.hand(who, s, (0, action._b(k * .3, -.4, .98)), (S.n, action._b(k * .3, -.4, .98)))
    rows, t = [(.1, None)], min(.45, S.n * .3)
    while t < S.n - .1 and len(rows) < 8:
        rows += [(t, action._b(-k * .3, -.5, 1.1)), (t + .2, action._b(-k * .2, -.52, 1.06))]
        t += .5
    S.hand(who, free, *rows, (max(S.n, rows[-1][0] + .1), action._b(-k * .2, -.52, 1.06)))
    S.look(who, (0, [other, y, 1.4]), (S.n * .45, "camera"))
    S.see += [(x + k * .3, y - .4, .75), (x + k * .5, y - .4, 1.2)]


ON_DOOR = 1.4                                                       # how big a sheet on a door is, in every shot
LOW_NOTE = .84                                                      # the second sheet on a door, under the first


def _pushed_open(S, shot):
    """"Pushes the door open": it opens, away from the hand. He pushed it, and it stayed shut (cartoon 77, shot 35)."""
    a = next((a for a in shot.get("action") or [] if a.get("to") == "door" and a["do"] == "push" and not a.get("kept") and "open" in f"{a.get('ends') or ''} {shot.get('deed') or ''}"), None)
    if not a or not S.wall or S.wall["kind"] != "door" or S.wall.get("open") or "door" not in S.objects or any(e["do"] in ("open", "fall", "drive") for e in S.objects["door"]["events"]):
        return
    at = min([q["t"] for q in S.contacts if q["who"] == a["who"] and q["what"] == "door" and not q.get("end")] or [S.n * .4])
    S.objects["door"]["events"] = [e for e in S.objects["door"]["events"] if e["do"] != "hit"]
    S.event("door", round(at, 3), "open", was=0, deg=-78, secs=.4)


BEHIND_IT = re.compile(r"\b(?:behind|through|in|beyond|past) (?:the |it\b|her |his )?(?:\w+ )?(?:door|doorway|it)\b|\bbedroom door\b|\bempty (?:bed|room|bedroom)\b", re.I)


def _with_the_door(S):
    """What is taped to a door swings along with it: the two notes hung in the air of the doorway (cartoon 77, shot 35)."""
    from builder import action
    e = next((e for e in (S.objects.get("door") or {}).get("events") or [] if e["do"] == "open"), None)
    if not e or not S.wall or S.wall["kind"] != "door" or e.get("was"):
        return
    wide, deg, hinge = action.size("door")[0], e.get("deg", 72), S.wall["x"] - action.size("door")[0] / 2
    for o in (*S.objects.values(), *S.loose):
        if not o.get("taped") or o["events"] or o["kind"] != "notice":
            continue
        for i in range(1, 9):
            r = action.math.radians(-deg * (i / 8))
            at = [hinge + action.math.cos(r) * wide / 2 + action.math.sin(r) * .05, action.WALL_Y + .05 + action.math.sin(r) * wide / 2 - action.math.cos(r) * .05, o["at"][2]]
            o["events"].append({"t": round(e["t"] + e.get("secs", .3) * i / 8, 3), "do": "rest", "at": [round(v, 3) for v in at], "rot": [0, 0, round(r, 3)], "tape": True})


def _asleep_in_front(S, shot):
    """Who drops on the living-room floor lands in front of the coffee table, not behind it; and who drops asleep has the eyes shut and doesn't leap with a scream (cartoon 77, shot 42, the last joke)."""
    from builder import moves
    who = shot.get("doer")
    c = S.cast.get(who)
    if not c or c["does"] != "fall" or S.wall or not any(a["who"] == who and a["do"] == "fall onto" and a.get("to") == "floor" and not a.get("kept") for a in shot.get("action") or []):
        return
    if S.place == "living_room":
        x, y = -.35, -1.0
        dx, dy = x - c["at"][0], y - c["at"][1]
        c["at"] = [x, y]
        for w, q in S.cast.items():
            if w != who and not {"root", "seat", "ride"} & set(q.get("beats") or {}):
                q["at"], q["turn"] = [round(x + 1.05, 3), -.45], -48
        S.see, S.keys = [], []
        S.see += [(x - 1.1, y, .1), (x + 1.0, y, .1), (x, y, 1.75), *[(*S.at(w), 1.75 * S.h(w)) for w in S.cast if w != who]]
    if moves.LIMP.search(told(shot)) or re.search(r"\basleep\b", told(shot), re.I):
        k = 1 if (c.get("shift") or [[0, 1]])[0][1] >= 0 else -1
        hit = round(min(S.n * .35, 1.0), 3)
        c.update(then=["yawning", round(hit * .5, 2)], mood="dead inside", limp=True, late=round(max(0, hit - .3), 3))
        c["shift"] = [[0, k * .75, 0, 0], [round(max(.02, hit - .45), 3), k * .7, 0, 0], [hit, 0, 0, 0], [round(S.n + .1, 3), 0, 0, 0]]
        c["looks"] = [[0, "camera"]]
        S.shake = False


def _room_behind(S, order, shot):
    """The bed of the room behind the door is seen through the open door. It stood in front of it, in the living room (cartoon 77, shot 35)."""
    from builder import action
    if not S.wall or S.wall["kind"] != "door" or not BEHIND_IT.search(told(shot)) or not any(a.get("to") == "door" and not a.get("kept") and (a["do"] in ("open", "kick", "push") or "open" in (a.get("ends") or "")) for a in shot.get("action") or []):
        return
    bed = next((p for p in order["props"] if p["kind"] == "bed"), None)
    if not bed or any("bed" in (a.get("to"), a.get("what")) for a in shot.get("action") or []):
        return
    bed.update(at=[round(S.wall["x"] + .42, 3), round(action.WALL_Y + .62, 3), 0], size=.7, start=0, flat=True)
    S.wall["room"] = True
    doer = shot.get("doer")
    for w, c in S.cast.items():                                     # whoever only watches stands clear of the doorway
        if w != doer and not {"root", "seat", "ride"} & set(c.get("beats") or {}) and abs(c["at"][0] - S.wall["x"]) < 1.2:
            k = 1 if doer not in S.cast or S.at(doer)[0] <= S.wall["x"] else -1
            c["at"], c["turn"] = [round(S.wall["x"] + k * 1.25, 3), .1], -k * 50
            S.see.append((c["at"][0] + k * .25, .1, 1.7 * S.h(w)))
    S.see.append((S.wall["x"], action.WALL_Y, 1.9))


def _page_pointed_at(S, order, shot):
    """The page somebody points at is held up, its words to us, on the side of the finger."""
    from builder import action
    who, by = shot.get("at_page"), shot.get("doer")
    if who not in S.cast or by not in S.cast:
        return
    kind = S.has.get(who) or next((k for k in ("paper", "notice") if k in (S.cast[who].get("holds") or {})), None)
    if kind in ("paper", "notice") and kind not in S.objects:
        S.cast[who]["holds"].pop(kind, None)
        action._add(S, action._entry({}, kind, S.place, text=S.cast[who].get("text") or ""), {}, S.place)
        S.has[who] = kind
        order["objects"] = [*S.objects.values(), *S.loose]
    if kind not in ("paper", "notice") or {"seat", "ride"} & set(S.cast[who].get("beats") or {}):
        return
    (x, y), (ox, _) = S.at(who), S.at(by)
    k = 1 if ox > x else -1
    S.cast[who]["turn"] = 8 * k
    for r in S.beats(who).get("root") or []:
        r[3] = 8 * k
    S.objects[kind]["events"] = []
    S.event(kind, 0, "held", by=who, hand="L" if k > 0 else "R", mode="up", yaw=0, off_by=[k * .1, -.05, .06])
    S.beats(who).pop("R", None), S.beats(who).pop("L", None)
    S.hand(who, "L" if k > 0 else "R", (0, action._b(k * .36, -.36, 1.0)), (S.n, action._b(k * .36, -.36, 1.0)))
    for s in "RL":
        for r in S.beats(by).get(s) or []:
            if r[1] and "w" in r[1]:
                r[1]["w"][2] = 1.12
    S.see += [(x + k * .5, y - .4, .8)]


def _on_the_door(S, order, shot):
    """The sheets taped to a door can be read: both the same kind of sheet, one under the other, and who is there alone stands beside them. The second one hung in the first, and he had his back before both (cartoon 77, shots 14 to 31)."""
    from builder import action
    if not S.wall or S.wall["kind"] != "door" or S.wall.get("open"):
        return
    hang = [w["kind"] for w in shot.get("world") or [] if w.get("on") == "door" and w["kind"] in ("paper", "notice") and w["kind"] in S.objects]
    new = [a["what"] for a in shot.get("action") or [] if a["do"] == "attach" and a.get("to") == "door" and a.get("what") in ("paper", "notice") and a["what"] in S.objects]
    for k in dict.fromkeys(hang + new):
        o = S.objects[k]
        if k == "paper" and str(o.get("text") or "").strip():
            o["kind"] = "notice"
            for e in o["events"]:
                if e["do"] == "rest":
                    e["tape"] = True
        if k in hang and not o["events"]:
            o["taped"], o["at"] = True, [S.wall["x"], o["at"][1], LOW_NOTE if k == "paper" and "notice" in hang + new else 1.42]
        o["size"] = ON_DOOR
    under = next((w.get("under") for w in shot.get("world") or [] if w["kind"] == "door"), None)
    if under:                                                       # the second one, while he already has the next page in his hand (action.carry)
        S.loose.append({"kind": "notice", "at": [S.wall["x"], action.WALL_Y - .05, LOW_NOTE], "rot": [0, 0, 0], "size": ON_DOOR, "color": "", "text": under, "events": [], "taped": True})
        order["objects"] = [*S.objects.values(), *S.loose]
        hang = [*hang, "under"]
    if not hang or new or len(S.cast) != 1:
        return
    from builder import stage
    (who, c), = S.cast.items()
    if {"root", "seat", "ride"} & set(c.get("beats") or {}) or c["does"] in (*stage.GOES, *stage.LYING, "fall", "trip", "sit") or shot.get("ear_on") or shot.get("backs"):
        return
    k = -1 if S.at(who)[0] <= S.wall["x"] else 1
    x = S.wall["x"] + k * (1.05 if c["does"] in ("startle", "arms up", "cheer", "panic") else .9)
    c["at"], c["turn"] = [round(x, 3), .32], -k * (30 if c.get("holds") or c["does"] in ("raise", "hold") else 42)
    S.see += [(S.wall["x"] - k * .5, action.WALL_Y, 1.7), (x + k * .45, .32, 1.75 * S.h(who)), (x + k * .3, .32, .5 if len(hang) < 2 else .35)]
    order["camera"].pop("view", None)
    order["camera"].update(shot="act", angle=0)


def _ear_on(S, order, shot):
    """An ear against the door or the wall: side on to it, the head tipped over until it touches, a flat hand beside it, the face to us. He leaned on it with his back to us (cartoon 77, shot 13)."""
    from builder import action
    who = shot.get("ear_on")
    c = S.cast.get(who)
    if not c or not S.wall or {"seat", "ride"} & set(c.get("beats") or {}):
        return
    h, y, t = S.h(who), action.WALL_Y, round(min(.5, S.n * .3), 3)
    k = -1 if S.at(who)[0] <= S.wall["x"] else 1
    wide = .6 if S.wall["kind"] == "door" else .5
    x, y0, yaw = S.wall["x"] + k * wide, y - .3, -k * 26
    c.update(at=[round(x + k * .3, 3), round(y0 - .3, 3)], does="stand")
    c.pop("next", None)
    S.beats(who).clear()
    S.beats(who)["root"] = [[0, round(x + k * .3, 3), round(y0 - .3, 3), yaw], [t, round(x, 3), round(y0, 3), yaw], [S.n, round(x, 3), round(y0, 3), yaw]]
    S.beats(who)["cock"] = [[0, 0], [t, -k * .34], [S.n, -k * .38]]
    c["reel"] = [[0, 0], [round(t * .4, 3), 0], [t, -k * .3], [S.n + .1, -k * .32]]      # the whole body tips over to the side until the ear is on it
    s = "L" if k < 0 else "R"                                       # the hand on the side of the door
    spot = action._w(round(x - k * .74, 3), y - .03, 1.12 * h)
    S.hand(who, s, (t * .4, None), (t, spot), (S.n, spot))
    S.look(who, (0, "camera"))
    S.contacts = [q for q in S.contacts if q.get("who") != who] + [{"t": t, "who": who, "with": s, "what": S.wall["kind"], "at": None, "own": True}]
    S.see = [(x - .6, y - .3, 1.8 * h), (x + .6, y - .3, 1.8 * h), (x, y - .3, .4), (S.wall["x"] - k * .5, y, 1.6)]
    order["camera"].pop("view", None)
    order["camera"].update(shot="act", angle=0)


def _wall_hugged(S, shot):
    """Chest and cheek on the wall, both arms spread flat on it, the face to our side of it."""
    from builder import action
    who = shot.get("hugs_wall")
    c = S.cast.get(who)
    if not c or not S.wall or S.wall["kind"] != "wall" or {"seat", "ride"} & set(c.get("beats") or {}):
        return
    x, y, h = S.wall["x"], action.WALL_Y, S.h(who)
    k = -1 if S.at(who)[0] <= x else 1
    t = min(.5, S.n * .3)
    c["at"] = [round(x + k * .1, 3), round(y - .85, 3)]
    S.beats(who).clear()
    S.beats(who)["root"] = [[0, x + k * .1, round(y - .85, 3), -k * 100], [round(t, 3), x, round(y - .3, 3), -k * 128], [round(S.n, 3), x, round(y - .29, 3), -k * 128]]
    for s, side in (("R", -1), ("L", 1)):
        wide = -side * .62                                          # his back is to us, so his right is on our right
        S.hand(who, s, (t * .4, None), (t, action._w(x + wide, y - .02, 1.42 * h)), (S.n, action._w(x + wide, y - .02, 1.45 * h)))
    S.beats(who)["lean"] = [[0, 0], [round(t, 3), .08], [round(S.n, 3), .1]]
    S.look(who, (0, [x, y, 1.4]), (t, [x - k * 1.2, y - .5, 1.45]))
    c["mood"] = c["mood"] if c["mood"] in ("happy", "smug", "excited") else "happy"
    S.contacts.append({"t": round(t, 3), "who": who, "with": "both", "what": "wall", "at": None, "own": True})
    S.see += [(x - .7, y - .1, 1.5), (x + .7, y - .1, 1.5), (x, y - .3, .1), (x, y - .3, 1.85 * h)]


def _more_holes(S, order, shot):
    """Every wall is smashed: more holes beside the one he makes or stands at."""
    hole = S.objects.get("hole")
    if not hole or not shot.get("many_holes"):
        return
    x, y, _ = hole["at"]
    size = min(1.5, hole.get("size") or 1.5)
    if hole["size"] > 2.2:                                          # one among many, not the only one
        hole["size"] = 1.9
    for i, (dx, z, k) in enumerate(((-1.28, 1.75, .8), (1.22, 2.05, .7), (1.5, .95, .85), (-1.5, .8, .6))):
        if abs(x + dx) < 2.9:
            S.loose.append({"kind": "hole", "at": [round(x + dx, 3), y, z], "rot": [0, 0, 0], "size": round(size * k, 2), "color": "", "text": "", "events": []})
    S.see += [(x - 1.2, y, 1.9), (x + 1.2, y, 1.9)]
    order["objects"] = [*S.objects.values(), *S.loose]


def _digs(S, order, shot):
    """Digging through a couch or a bed: the hands go down into it, and the cushions fly (cartoon 75, shot 12: he only bent over in front of it)."""
    a = next((a for a in shot.get("action") or [] if a["do"] == "search" and a.get("to") in ("couch", "bed") and not a.get("kept") and a.get("who") in S.cast), None)
    b = a and S.cast[a["who"]].get("beats") or {}
    rows = [(t, p["w"]) for s in ("R", "L") for t, p in b.get(s) or [] if p and "w" in p]
    if not rows:
        return
    for s in ("R", "L"):
        for i, (t, p) in enumerate(b.get(s) or []):
            if p and "w" in p:
                p["w"] = [p["w"][0], p["w"][1], round(p["w"][2] - .2 if i % 2 == 0 else p["w"][2] + .1, 3)]
    b["lean"] = [[t, round(v * 1.25, 3)] for t, v in b.get("lean") or []]
    x, y, _ = rows[0][1]
    first, (px, _) = min(t for t, _ in rows), S.at(a["who"])
    for i in range(3):
        t0, way = round(first + .1 + i * max(.25, (S.n - first - .8) / 3), 3), (-1, 1, -1)[i]
        end = [x + way * (.75 + .2 * i), y - .95 - .15 * i, .1]
        mid = [(x + end[0]) / 2, (y + end[1]) / 2, 1.75]
        path = [[0, x, y, .5, 0], [t0, x, y, .5, 0], [round(t0 + .22, 3), *mid, way * 2.2], [round(t0 + .48, 3), *end, way * 3.14], [round(S.n + 1, 3), *end, way * 3.14]]
        S.loose.append({"kind": "pillow", "at": [x, y, .5], "rot": [0, 0, 0], "size": .85, "color": ("#f2b84b", "#e2574c", "#5b8def")[i], "text": "", "events": [{"t": 0, "do": "drive", "lean": .3, "yaw": .4 * way, "path": [[round(v, 3) for v in r] for r in path], "sizes": [[0, .0001], [t0, .0001], [round(t0 + .06, 3), 1], [round(S.n + 1, 3), 1]]}]})
    S.see += [(x - .8, y - .6, .1), (x + .8, y - .6, .1)]
    order["objects"] = [*S.objects.values(), *S.loose]


def _winks(S, shot):
    """One eye shuts while the other one stays open, with the face to us (cartoon 75, shot 4: the whole story hung on it)."""
    c = S.cast.get(shot.get("winks"))
    if not c:
        return
    a, b = S.n * .1, S.n * .55
    c["winks"] = [round(a, 2), round(b, 2)]
    b_ = c.get("beats")
    if b_:
        late = [r for r in b_.get("look") or [] if r[0] > b]
        b_["look"] = [[0, "camera"], [round(b + .1, 2), "camera"], *late]
    else:
        c["looks"] = [[0, "camera"]]
    c["mood"] = c["mood"] if c["mood"] in ("smug", "happy", "love") else "smug"


def after(S, order, shot):
    """Both hands beside the mouth for a yell, and steps back from what is in front of them."""
    from builder import action
    looks_up(S, order, shot)
    sniffs(S, order, shot)
    who, m = shot.get("doer"), TOWARD.search(shot.get("deed") or "")
    if m and who in S.cast and not S.cast[who].get("beats") and "present" in (S.cast[who]["does"], (S.cast[who].get("next") or [None])[0]):      # "sweeps his arm toward the boxes", and it went the other way (scoreboard 12, cartoon 38, shot 20)
        words = [w.rstrip("s") for w in m.group(1).lower().split() if len(w) > 2]
        xs = [o["at"][0] for o in (*S.objects.values(), *S.props) if any(w in o["kind"].lower() for w in words) and abs(o["at"][0] - S.at(who)[0]) > .5]
        if xs:
            S.cast[who]["turn"] = 50 if xs[0] > S.at(who)[0] else -50
    for w, c in S.cast.items():                                     # on their knees and straight to us the shins are behind them: it looked like standing on short legs (scoreboard 13, cartoon 33, shot 43)
        rows = (c.get("beats") or {}).get("root") or []
        if "kneel" in (c["does"], c.get("was")) and len(S.cast) == 1 and all(a["do"] == "drop" or a.get("kept") for a in shot.get("action") or []) and not any(e.get("do") == "held" and e.get("by") == w for o in S.objects.values() for e in o["events"]) and not S.wall and all(abs(r[3]) < 20 for r in rows) and abs(c["turn"]) < 20:
            c["turn"] = 38
            for r in rows:
                r[3] = 38
    at_it = [a["who"] for a in shot.get("action") or [] if a.get("to") == "door" and a["do"] in ("open", "close", "slam") and not a.get("kept")]
    if at_it and S.wall and S.wall["kind"] == "door":                # guests in front of the door: it shut by itself behind them (scoreboard 13, cartoon 37, shot 26)
        for p in order["props"]:
            if p["kind"] == "crowd" and not p.get("ring"):
                p["at"][0] = round(min(p["at"][0], S.wall["x"] - 3.5), 3)
    if "pillow" in ((shot.get("must") or {}).get("things") or []) and "pillow" in S.objects and any(e.get("do") == "held" for e in S.objects["pillow"]["events"]):
        S.objects["pillow"]["size"] = max(S.objects["pillow"]["size"], 1.4)      # the joke is the pillow he brings: it was a white spot behind his hand (scoreboard 13, cartoon 38, shot 40)
    eats = next((a for a in shot.get("action") or [] if a["do"] == "eat" and not a.get("kept") and a.get("what") in S.objects and a.get("who") in S.cast), None)
    if eats and SHOVELS.search(shot.get("deed") or "") and "L" not in S.beats(eats["who"]) and S.beats(eats["who"]).get("R") and action.size(eats["what"])[0] * S.objects[eats["what"]]["size"] < .6:      # one after the other, out of both hands: a single big cookie before the mouth was taken for a plate (scoreboard 14, cartoon 38, shot 8)
        o, rows = S.objects[eats["what"]], S.beats(eats["who"])["R"]
        o["size"] = round(min(o["size"], .8), 3)
        later = .19
        other = copy.deepcopy(o)
        other["events"] = [dict(e, **({"hand": "L"} if e.get("do") == "held" else {}), t=round(min(S.n, e["t"] + (later if e["do"] == "bite" else 0)), 3)) for e in other["events"]]
        S.loose.append(other)
        S.hand(eats["who"], "L", *[(round(min(S.n, t + (later if t > .05 else 0)), 3), action._b(-k["b"][0], *k["b"][1:]) if k and "b" in k else None) for t, k in rows])
        plate = next((p for p in order["props"] if p["kind"] in ("empty plate", "plate") and .3 < p["at"][2] < .9), None)
        if plate and FROM_TABLE.search(told(shot)) and not S.wall and len(S.cast) == 1 and "seat" not in S.beats(eats["who"]):      # bent over the plate, and it gets empty: he stood across the room from it (scoreboard 15, cartoon 38, shot 8)
            w, (px, py, pz) = eats["who"], plate["at"]
            S.beats(w)["root"] = [[0, round(px, 3), round(py + .62, 3), 0]]
            S.beats(w)["lean"] = [[0, .2], [S.n, .2]]
            for i in range(5):
                one = {k: copy.deepcopy(v) for k, v in o.items() if k != "events"}
                one.update(at=[round(px + .2 * _cos(72 * i) * .8, 3), round(py + .2 * _sin(72 * i) * .8, 3), round(pz + .03 + .02 * i, 3)], size=.7, events=[{"t": round(.25 + (S.n * .8 - .25) * (i + 1) / 5, 3), "do": "bite", "left": 0}])
                S.loose.append(one)
            S.see = [(px - .45, py + .62, 1.85), (px + .45, py + .62, 1.0), (px, py, pz - .25)]
        order["objects"] = [*S.objects.values(), *S.loose]
    _phone_first(S, order, shot)
    busy = {a.get(k) for a in shot.get("action") or [] if not a.get("kept") for k in ("who", "to")} | {shot.get("flings")}
    for e in (S.objects.get("notice") or {}).get("events") or []:   # who only holds the page has it by its edge: the fist was on the "$0" (cartoon 75, shot 35)
        if e["do"] == "held" and e.get("by") in S.cast and e["by"] not in busy and e.get("hand") in ("R", "L") and e.get("off_by") == [0, -.05, .1] and abs(S.turn(e["by"])) < 40:
            e["off_by"] = [.2 if e["hand"] == "R" else -.2, -.05, .1]
    _pushed_open(S, shot), _room_behind(S, order, shot), _on_the_door(S, order, shot), _with_the_door(S), _asleep_in_front(S, shot), _ear_on(S, order, shot), _page_pointed_at(S, order, shot), _page_shown(S, shot), _winks(S, shot), _wall_hugged(S, shot), _more_holes(S, order, shot), _digs(S, order, shot)
    if shot.get("ceiling_sags") and S.cast:
        who = shot.get("doer") if shot.get("doer") in S.cast else next(iter(S.cast))
        x = min(.9, max(-.9, S.at(who)[0]))
        order["ceiling_sags"] = {"at": [round(x, 3), .15], "now": shot["ceiling_sags"] == "now"}
        if shot["ceiling_sags"] == "now":
            S.see += [(x - .5, .1, 2.45), (x + .5, .1, 2.45)]
    if shot.get("dusty") in S.cast:
        S.cast[shot["dusty"]].update(mess=1, dusty=True)
    who_ = shot.get("grabs_head")
    if who_ in S.cast and not {"R", "L", "seat"} & set(S.cast[who_].get("beats") or {}):
        S.cast[who_]["turn"] = max(-22, min(22, S.cast[who_].get("turn") or 0))      # from the side one hand hid the other, like a salute (cartoon 74, shot 12)
        for s, k in (("R", -1), ("L", 1)):
            S.hand(who_, s, (.08, None), (.34, action._b(k * .25, -.13, 1.66)), (S.n, action._b(k * .24, -.13, 1.68)))
    w, kind, to = shot.get("holds_to") or (None, None, None)
    near = next((q for q in (*S.objects.values(), *order["props"]) if q["kind"] == to), {})
    goal = near.get("at") or (action.FURNITURE.get(S.place, {}).get(to) or [None])[0]
    if w in S.cast and goal and len(goal) > 2 and "seat" not in (S.cast[w].get("beats") or {}):
        k = 1 if S.at(w)[0] >= goal[0] else -1
        gx, gy, gz = goal[0] + k * (.3 + .17 * near.get("size", 1) if to == "fire" else .4), goal[1] - .35, min(1.35, max(.75, goal[2] + .45))
        stand, side = (round(gx + k * .5, 3), round(gy - .3, 3)), "L" if k < 0 else "R"
        if kind not in S.objects:
            S.cast[w]["holds"].pop(kind, None)
            action._add(S, action._entry({}, kind, S.place, text=S.cast[w].get("text") or ""), {}, S.place)
        S.beats(w).clear()
        S.beats(w)["root"] = [[0, *stand, -k * 38]]
        S.objects[kind]["events"] = []
        S.event(kind, 0, "held", by=w, hand=side, **action._grip(S, w, kind, side)[1])
        S.has[w] = kind
        S.hand(w, side, (0, action._b(-.2 if side == "R" else .2, -.34, 1.15)), (min(.5, S.n * .35), action._w(gx, gy, gz)), (S.n, action._w(gx, gy, gz)))
        S.look(w, (0, [gx, gy, gz]), (round(S.n * .7, 3), "camera"))
        S.cast[w]["phone"] = False
        S.see += [(goal[0] - k * .35, goal[1], gz), (*stand, 1.8 * S.h(w)), (*stand, .5)]
        order["objects"] = [*S.objects.values(), *S.loose]
    who_ = shot.get("kneels_up")
    if who_ in S.cast and "seat" not in (S.cast[who_].get("beats") or {}):
        for s, k in (("R", -1), ("L", 1)):
            S.beats(who_).pop(s, None)
            S.hand(who_, s, (0, action._b(k * .3, -.3, 1.0)), (.3, action._b(k * .5, -.1, 1.66)), *[(round(.3 + .28 * i, 3), action._b(k * (.5 if i % 2 else .42), -.1, 1.72 if i % 2 else 1.6)) for i in range(1, max(2, int((S.n - .3) / .28)))])
        S.look(who_, (0, "camera"))
        S.cast[who_]["mood"] = "happy"
    m = LEANS_OVER.search(shot.get("deed") or "")
    there = [(q["kind"].lower(), q["at"]) for q in (*S.objects.values(), *S.props)] if m and not any(not a.get("kept") and a.get("who") == who for a in shot.get("action") or []) else []
    over = next((at for k, at in there if k == m.group(1).lower()), None) or next((at for k, at in there if k.split()[-1] == m.group(1).lower().split()[-1]), None)
    if over and who in S.cast and "seat" not in (S.cast[who].get("beats") or {}) and who not in S.rides and not S.wall:      # she stood across the room from the plate she looks into (scoreboard 12, cartoon 38, shot 9)
        (ox, oy, oz), c = over, S.cast[who]
        S.beats(who).clear()
        S.see = []
        k = -1 if S.at(who)[0] <= ox else 1
        stand = (round(ox + k * .7, 3), round(oy + .12, 3))
        S.go(who, [[0, *stand, -k * 62]])
        S.beats(who)["lean"] = [[round(S.n * .15, 3), .05], [round(S.n * .45, 3), .42], [S.n, .46]]
        S.look(who, (0, [ox, oy, oz]), (S.n * .8, "camera"))
        c["does"] = "stand"
        c.pop("next", None)
        for w, q in S.cast.items():                                 # the others on the far side of it, a step back
            if w != who and not q.get("beats") and w not in S.rides:
                q["at"] = [round(ox - k * .5, 3), round(oy + .62, 3)]
                S.see.append((*q["at"], 1.7 * S.h(w)))
        S.see += [(ox, oy, oz), (ox - .25, oy, oz), (ox + .25, oy, oz), (*stand, 1.75 * S.h(who)), (*stand, .5)]
    who = shot.get("gives_all")
    if who in S.cast and not {"R", "L", "seat", "ride"} & set(S.cast[who].get("beats") or {}):
        S.cast[who]["rich"] = True
        for side, k in (("R", -1), ("L", 1)):
            S.hand(who, side, (0, action._b(k * .12, -.34, 1.06)), (S.n * .25, action._b(k * .12, -.34, 1.06)), (S.n * .5, action._b(k * .1, -.66, 1.1)), (S.n, action._b(k * .1, -.66, 1.12)))
        S.look(who, (0, "camera"))
    who = shot.get("lifts")
    kind = next(iter(S.cast[who].get("holds") or {}), None) if who in S.cast else None
    if kind and action.can(kind) and kind not in S.objects:
        S.cast[who]["holds"].pop(kind)
        action._add(S, action._entry({}, kind, S.place, text=S.cast[who].get("text") or ""), {}, S.place)
        wet = len(getattr(S, "wet", []))
        if not _up_in_both(S, who, kind, action._grip(S, who, kind, "R")[1]):
            action._has(S, who, kind)
        order["props"] = [*order["props"], *getattr(S, "wet", [])[wet:]]
        order["objects"] = [*S.objects.values(), *S.loose]
    who = shot.get("cups")
    if who in S.cast and not {"R", "L"} & set(S.cast[who].get("beats") or {}):
        for s, k in (("R", -1), ("L", 1)):
            S.hand(who, s, (.05, None), (.24, action._b(k * .3, -.34, 1.33)), (S.n, action._b(k * .29, -.35, 1.35)))
        S.cast[who]["turn"] = max(-28, min(28, S.cast[who]["turn"]))
        S.beats(who)["lean"] = [[0, 0], [.2, -.1], [.42, .16], [round(S.n, 3), .1]]
    who = shot.get("backs")
    if who in S.cast and not {"root", "seat", "ride"} & set(S.cast[who].get("beats") or {}):
        c, n = S.cast[who], S.n
        other = next((o for w, o in S.cast.items() if w != who), None)
        x, y = c["at"]
        if S.wall and S.wall["kind"] == "door":
            x, y = S.wall["x"], action.WALL_Y - .5
            k = -1 if x > -.4 else 1
            a, z, face = (x + k * .62, y - .1), (x + k * 1.95, y - .35), (x, y)
        elif other:
            k = -1 if x < other["at"][0] else 1
            a, z, face = (other["at"][0] + k * .7, y), (other["at"][0] + k * 1.6, y), other["at"]
        else:
            a, z, face = (x, min(y, -.4)), (x, 1.0), (x, -3)
        turn, steps = action._yaw(a, face, 62) if abs(face[0] - a[0]) > .1 else 0, max(2, round(n / .42))
        S.go(who, [[0, *a, turn]] + [[round(.1 + (n - .25) * i / steps, 3), a[0] + (z[0] - a[0]) * i / steps, a[1] + (z[1] - a[1]) * i / steps, turn] for i in range(1, steps + 1)])
        S.look(who, (0, [*face[:2], 1.4]))
        S.see += [(a[0], a[1], 1.75), (z[0], z[1], 1.75), (z[0], z[1], .05)] + ([(S.wall["x"] - k * .5, action.WALL_Y, 2.05)] if S.wall else [])


def shut_out(S, a, t, end):
    """Somebody in the doorway shuts the door in the face of whoever is outside: seen from the street, his face in the gap until it's closed. True when that's what the words tell."""
    from builder import action
    text = told(S.shot)
    others = [w for w in S.cast if w != a["who"]]
    if S.place != "street" or a["do"] not in ("close", "slam") or not others or not IN_FRONT.search(text) or FROM_OUTSIDE.search(f"{S.shot.get('say') or ''} {S.shot.get('deed') or ''}"):
        return False
    who, x, y = a["who"], S.wall["x"], action.WALL_Y
    S.wall["open"] = 78
    shut = t + max(.55, min(end - t - .35, (end - t) * .62))
    go = shut - (.22 if a["do"] == "slam" else .42)
    S.go(who, [[0, x + .08, y + .5, 0], [round(go, 3), x + .08, y + .5, 0], [round(shut, 3), x + .12, y + .72, 0]])
    edge = lambda d, z=1.08: action._w(x - .47 + .8 * _cos(d), y + .1 + .8 * _sin(d), z)      # noqa: E731
    S.hand(who, "R", (max(.02, go - .4), None), (go, edge(70)), ((go + shut) / 2, edge(45)), (shut, None))
    S.event("door", go, "open", was=78, deg=0, secs=round(shut - go, 3), slam=a["do"] == "slam")
    S.touch(go, who, "R", "door", at=edge(70)["w"])
    for i, w in enumerate(others):                                  # right in front of it, from the side, so that the face is seen
        c = S.cast[w]
        k = 1 if i == 0 else -1
        if "beats" not in c:
            c.update(at=[round(x + k * (.74 + .1 * i), 3), round(y - .5, 3)], turn=-k * 72)
            c["looks"] = [[0, [x, y, 1.5]], [round(min(S.n, shut + .5), 2), "camera" if S.n - shut > .8 else [x, y, 1.5]]]
            S.see += [(*c["at"], 1.75), (*c["at"], .1)]
    S.look(who, (0, [*S.cast[others[0]]["at"], 1.45]))
    S.shake = S.shake or a["do"] == "slam"
    S.see += [(x - .5, y, 2.05), (x + .5, y, .1)]
    return True


SHUTS_BEHIND = re.compile(r"\b(?:shuts?|closes?|closed|falls? shut|clicks?|swings?|slams?)\b[^.]{0,30}\bbehind (?:him|her|you|them|gus|his back|her back|your back)\b|\b(?:swings?|falls?|clicks?) shut (?:on its own|by itself)\b", re.I)


def shuts_behind(S, a, t, end):
    """The door falls shut behind somebody who has come out: they stand before it with their back to it and hear it click. She bent down to the handle and shut herself out (scoreboard 2, cartoon 37, shots 11 and 17)."""
    from builder import action
    who = a["who"]
    if a["do"] not in ("close", "slam") or who not in S.cast or not S.wall or S.wall["kind"] != "door" or not SHUTS_BEHIND.search(told(S.shot)):
        return False
    x, y = S.wall["x"], action.WALL_Y
    S.wall["open"] = 78
    shut = t + max(.6, min(end - t - .7, (end - t) * .5))
    if shut > end - .2:                                             # half a second is all there is for "and, click.": it stood ajar at the end (scoreboard 4, cartoon 37, shot 17)
        shut = t + (end - t) * .55
    takes = round(min(.4, max(.1, shut - .02)), 3)
    S.event("door", round(shut - takes, 3), "open", was=78, deg=0, secs=takes, slam=a["do"] == "slam")
    c = S.cast[who]
    for k in ("beats", "next"):
        c.pop(k, None)
    S.go(who, [[0, x + .34, y - .62, 4], [S.n, x + .34, y - .62, 4]])
    calm = UNNOTICED.search(told(S.shot))                           # she has no idea yet: with both hands up and her mouth open the joke was told twice and Gus was nobody's business (scoreboard 14, cartoon 37, shot 9)
    for s, k in (("R", -1), ("L", 1)):                              # stiff, the hands up at the click
        if not S.has.get(who) and not calm:
            S.hand(who, s, (shut, None), (min(S.n - .02, shut + .16), action._b(k * .36, -.34, 1.16)), (S.n, action._b(k * .34, -.34, 1.12)))
    if calm:
        c["mood"] = "happy"
        c.pop("then", None)
    else:
        S.beats(who)["lean"] = [[0, .04], [round(shut, 3), .04], [round(min(S.n - .01, shut + .14), 3), -.16], [S.n, -.06]]
        c["then"] = ["shocked", round(shut, 2)]
    S.look(who, (0, "camera"))
    S.contacts.append({"t": round(shut, 3), "who": who, "with": "R", "what": "door", "at": None, "own": True})
    for i, w in enumerate(w for w in S.cast if w != who and not {"root", "seat", "ride"} & set(S.cast[w].get("beats") or {})):
        S.cast[w].update(at=[round(x - .82 - .62 * i, 3), round(y - .75, 3)], turn=48)
        S.look(w, (0, who), (round(max(.02, shut - .1), 3), [x + .5, y - .95, 1.35]))      # they see it happen and go on staring that way, the face still half to us: at the end he looked at the camera
        S.cast[w]["then"] = ["shocked", round(shut, 2)]
        S.see += [(x - 1.1 - .62 * i, y - .75, 1.7)]
    S.see += [(x - .5, y, 2.05), (x + .62, y - .6, .1), (x + .34, y - .6, 1.7)]
    return True


def thrown_out(S, a, t, end):
    """Out of the front door and onto the street: the one who shoves stands in the open door, the other flies towards us. True when that's what the words tell."""
    from builder import action
    who, to = a["who"], a["to"]
    if S.place != "street" or a["do"] != "push" or to not in S.cast or not S.wall or S.wall["kind"] != "door" or not THROWN_OUT.search(told(S.shot)):
        return False
    x, y = S.wall["x"], action.WALL_Y
    S.wall["open"], S.wall["door_open"] = 80, True
    at = t + max(.5, min(end - t - .75, (end - t) * .42))
    S.go(who, [[0, x - .2, y + .36, 12], [round(at - .3, 3), x - .2, y + .36, 12], [round(at, 3), x - .1, y + .16, 12], [round(min(S.n, at + .8), 3), x - .08, y + .16, 0]])      # her face beside his and not behind it (cartoon 80, shot 8)
    for s, k in (("R", -1), ("L", 1)):
        S.hand(who, s, (max(.02, at - .42), None), (at - .2, action._b(k * .16, -.16, 1.2)), (at, action._b(k * .15, -.52, 1.16, swing=1)), (min(S.n - .02, at + .6), action._b(k * .15, -.5, 1.18)))
    S.beats(who)["lean"] = [[0, 0], [at - .2, -.12], [at, .28], [S.n, .12]]
    c = S.cast[to]
    for k in ("beats", "next"):
        c.pop(k, None)
    c.update(at=[round(x + .2, 3), round(y - .3, 3)], turn=0, does="stand")
    action._react(S, to, "flies", at, 1)
    c["shift"] = [[r[0], r[1] * .55, round(-1.25 * u, 3), r[3] if len(r) > 3 else 0] for r, u in zip(c["shift"], (0, .2, .4, .6, .8, 1))]
    S.see = [p for p in S.see if p[0] < x + 1.9]
    S.touch(at, who, "both", to, on=to)
    S.look(who, (0, [x, y - 1, 1.3]))
    S.see += [(x - .5, y, 2.05), (x + 1.6, y - 1.4, .1), (x - .5, y - .3, .3)]
    return True


def beside_hole(S, shot, acts):
    """The hole a shot is about is seen: whoever only watches stands at the side of it, and the camera has it in (cartoon 55, shots 13 and 14)."""
    hole = S.objects.get("hole")
    if any(a["do"] == "peek out" for a in acts):                    # relations.peek_out has put everybody beside it
        return
    if not hole or not S.wall or S.wall["kind"] != "wall" or any(e["do"] == "appear" for e in hole["events"]) or any(o.get("in_wall") for o in S.objects.values()) or len(S.cast) < 1:
        return
    x, wide = hole["at"][0], .42 * hole["size"]
    busy = {a.get(k) for a in acts for k in ("who", "to")}
    taken = [S.at(w)[0] for w in S.cast if w in busy]
    for i, (who, c) in enumerate((w, c) for w, c in S.cast.items() if w not in busy):
        if {"root", "seat", "ride"} & set(c.get("beats") or {}) or c.get("shift"):
            continue
        k = (-1 if taken[0] > x else 1) if taken else -1 if c["at"][0] <= min(q["at"][0] for q in S.cast.values()) and len(S.cast) > 1 else 1
        c["at"] = [round(x + k * (wide * .62 + .14), 3), min(c["at"][1], .25)]
        taken.append(c["at"][0])
        S.see.append((*c["at"], 1.75))
    S.see += [(x - wide * .8, action_y(), 2.0), (x + wide * .8, action_y(), .9)]


def action_y():
    from builder import action
    return action.WALL_Y


def clear_view(S, order, doing):
    """No piece of furniture from the plan stands between us and who does something at a wall: the boss waved his staff in from behind an office chair (cartoon 55, shot 17)."""
    S.see += [(p["at"][0] - .25, p["at"][1], p["at"][2] + z) for p in order["props"] if p["kind"] == "tag" and p.get("beside") for z in (0, .4)]
    if not S.wall:
        return
    for p in order["props"]:
        if "at" not in p or p.get("wear") or p.get("face") or p["kind"] in ("papers", "flood", "crowd", "line", "ducks") or p["at"][2] > .6:
            continue
        for who in doing:
            if who in S.cast and p["at"][1] < S.at(who)[1] + .1 and abs(p["at"][0] - S.at(who)[0]) < .6:
                p["at"][0] = round(S.at(who)[0] + 1.05, 3)
                p["at"][1] = round(max(p["at"][1], S.at(who)[1]), 3)


def _cos(d):
    import math
    return math.cos(math.radians(d))


def _sin(d):
    import math
    return math.sin(math.radians(d))


def by_the_collar(S, a, t, end):
    """A fist in the back of the hoodie: the one who is grabbed is pulled backwards, away from where he was going, heels first. With the grip on the front it looked like a hug (cartoon 55, shot 37)."""
    from builder import action
    who, to = a["who"], a["to"]
    if to not in S.cast or not COLLAR.search(f"{S.shot.get('say') or ''} {S.shot.get('deed') or ''} {S.shot.get('touch') or ''} {a.get('ends') or ''}"):
        return False
    x, y = S.at(to)
    k = action._side(S, who, x)
    stand = (x + k * .66, y + .1)
    at = t + max(.35, min(.8, (end - t) * .35))
    stop = max(at + .5, end)
    far = min(.8, .65 * (stop - at))
    x0 = x - k * far / 2                                            # it stays in the middle of the picture
    c = S.cast[to]
    does = c.get("was") or c["does"]
    c.pop("beats", None)
    c.update(at=[round(x0, 3), y], turn=-k * 48, next=["stumble", round(at, 2)], then=["scared", round(at, 2)], does=does if does in ("dance", "walk", "jump", "cheer") else "stand")
    c["shift"] = [[round(at + .06, 3), 0, 0], [round(stop, 3), k * far, 0]]
    c["reel"] = [[round(at, 3), 0], [round(at + .16, 3), k * .34], [round(stop, 3), k * .26]]
    stand = (stand[0] - k * far / 2, stand[1])
    turn = action._yaw(stand, (x0, y), 74)
    action._path(S, who, stand, turn, t, max(t + .1, at - .2), .5)
    S.go(who, [[at + .06, *stand, turn], [stop, stand[0] + k * far, stand[1], turn]])
    s = "L" if k > 0 else "R"                                       # the arm on our side
    grip = {"p": to, "at": [round(k * .2, 3), .02, round(1.22 * S.h(to), 3)]}
    S.hand(who, s, (max(.02, at - .3), None), (at, dict(grip, swing=1)), (S.n, dict(grip, at=[round(k * .34, 3), .02, round(1.18 * S.h(to), 3)])))
    S.beats(who)["lean"] = [[max(.02, at - .2), 0], [at + .2, -.22], [stop, -.2]]
    S.touch(at, who, s, to, on=to, tool=.1)
    S.look(who, (0, [x0, y, 1.4]))
    S.see += [(x0 - k * .5, y, 1.75), (x0 - k * .35, y, .1), (stand[0] + k * (far + .3), y, 1.75), (stand[0] + k * far, y, .1)]
    return True


def pounds(S, a, t, end, place):
    """Down on a low table again and again, on the knees behind it with the face to us: one swing at a table as high as a shin folded him up in the paper (cartoon 55, shot 30)."""
    from builder import action
    who, tool = a["who"], a.get("with") or S.has.get(a["who"])
    if a["to"] != "table" or a["do"] != "hit" or "tip" in (a.get("ends") or "") or "break" in (a.get("ends") or "") or not AGAIN.search(f"{S.shot.get('say') or ''} {S.shot.get('deed') or ''}"):
        return False
    home = S.objects["table"]["at"] if "table" in S.objects else action.FURNITURE.get(place, {}).get("table")
    if not home or tool and action.size(tool)[2] > .6:
        return False
    x, y, top = home[0], home[1], action.size("table")[2]
    c = S.cast[who]
    S.beats(who)
    c.update(does="kneel", knelt=True, at=[round(x, 3), round(y + .62, 3)])
    c["beats"].pop("root", None)
    S.go(who, [[0, x, y + .62, 0], [S.n, x, y + .62, 0]])
    c["beats"].pop("L", None), c["beats"].pop("R", None)
    if tool and tool in S.objects:
        S.objects[tool]["events"] = [e for e in S.objects[tool]["events"] if e.get("by") != who]
        S.event(tool, 0, "held", by=who, hand="R", mode="up", yaw=0, off_by=[0, 0, -action.size(tool)[3] - .04])
    high = action.size(tool)[2] * .6 if tool else .04
    down, up, u, i, rows = action._w(x - .1, y - .02, top + high), action._b(-.3, -.36, 1.62), t + .16, 0, [(0, action._b(-.3, -.36, 1.5))]
    while u < S.n - .05 and i < 14:
        rows += [(u, dict(up)), (u + .12, dict(down, swing=1)), (u + .17, down)]
        if i == 0:
            S.touch(u + .12, who, "R", "table", at=down["w"], tool=.1)
        if "table" in S.objects:
            S.event("table", u + .12, "hit", way=1 if i % 2 else -1)
        u, i = u + .34, i + 1
    S.hand(who, "R", *rows)
    S.hand(who, "L", (0, action._w(x + .26, y + .08, top + .03)), (S.n, action._w(x + .26, y + .08, top + .03)))
    S.beats(who)["lean"] = [[0, .12], [S.n, .2]]
    S.look(who, (0, [x, y, top]), (max(.1, S.n * .75), "camera"))
    S.see += [(x - .55, y, .05), (x + .55, y, .05), (x, y + .6, 1.5), (x - .35, y, 1.55)]
    S.shake = True
    return True


def at_the_window(S, order, shot):
    """Whoever looks in through the window is behind the glass, and not in the room in front of it (cartoon 55, shot 29)."""
    from builder import action, relations
    if not S.wall or S.wall["kind"] != "window" or not relations.inside(S.place) or not GLASS.search(shot.get("say") or "") or not re.search(r"\boutside\b|\bthrough\b", told(shot), re.I):
        return
    out = [w for w in S.cast if w != "gus"] or (list(S.cast) if re.search(r"\byou(?:'re| are)? (?:\w+ )?outside\b", shot.get("say") or "", re.I) else [])
    for i, w in enumerate(out[:2]):
        c = S.cast[w]
        if {"root", "seat", "ride"} & set(c.get("beats") or {}):
            continue
        c.update(at=[round(S.wall["x"] + (.23 if len(out) < 2 else (-.24, .24)[i]), 3), round(action.WALL_Y + .3, 3)], turn=0)      # behind one pane, not behind the bar between the two
        c["looks"] = [[0, "camera"]]
    order["props"] = [p for p in order["props"] if p["kind"] != "papers"]      # sheets in the air were in front of the face
    x = S.wall["x"]
    S.see = [(x - .5, action.WALL_Y, 1.85), (x + .5, action.WALL_Y, .95)] + [p for w, c in S.cast.items() if w not in out for p in ((*c["at"], 1.75), (*c["at"], .8))]


def points_down(S, shot, doing):
    """The finger goes down to the floor, again and again: with an arm straight out he pointed at whoever stood there (cartoon 56, shot 22)."""
    from builder import action
    if not shot.get("points_down") and not POINTS_DOWN.search(f"{shot.get('deed') or ''} {shot.get('shows') or ''}"):
        return
    who = shot.get("doer") if shot.get("doer") in S.cast else next((w for w, c in S.cast.items() if "point" in (c["does"], (c.get("next") or [None])[0])), None)
    if not who or who in doing or "point" not in (S.cast[who]["does"], S.cast[who].get("was"), (S.cast[who].get("next") or [None])[0]):
        return
    rows, t, up, low = [(0, action._b(.34, -.3, 1.1))], .25, action._b(.32, -.4, .98), action._b(.3, -.46, .66)
    while t < S.n - .1 and len(rows) < 12:
        rows += [(t, dict(low, swing=1)), (t + .2, up)]
        t += .42
    side = "R" if any(q.get("by") == who and q.get("hand") == "L" for o in S.objects.values() for q in o["events"]) or S.at(who)[0] > .5 else "L"      # the hand that has nothing in it, and is in the picture
    S.beats(who).pop(side, None)
    S.cast[who].update(does="stand", next=None)
    S.cast[who].pop("next")
    S.hand(who, side, *[(u, dict(b, b=[-b["b"][0] if side == "R" else b["b"][0], *b["b"][1:]])) for u, b in rows])
    S.beats(who)["lean"] = [[0, 0], [.25, .16], [S.n, .12]]
    x, y = S.at(who)
    S.cast[who]["turn"] = max(-25, min(25, S.cast[who]["turn"]))
    S.look(who, (0, [x, y - .6, .1]), (S.n * .6, "camera"))
    S.see += [(x, y, 1.75 * S.h(who)), (x, y, .1)]


def rides_door(S, who, x, at):
    """He comes down with the door and lies on it, when that's what is told, and doesn't run in over it (cartoon 56, shot 16)."""
    from builder import action
    c = S.cast[who]
    if not ON_TOP.search(told(S.shot)) or not {"trip", "fall"} & {c.get("was"), (c.get("was_next") or [None])[0]}:
        return
    kind = S.has.get(who)
    for k in ("beats", "next", "was_next"):
        c.pop(k, None)
    y, go = .2, round(max(.05, at - .1), 3)
    c.update(at=[round(x, 3), y], turn=0, does="stand", next=["trip", go])
    c["shift"] = [[0, 0, round(action.WALL_Y + .75 - y, 3)], [round(go - .02, 3), 0, round(action.WALL_Y + .75 - y, 3)], [go, 0, round(action.WALL_Y - .1 - y - 1.3, 3)], [round(go + .5, 3), 0, 0]]
    if kind in S.objects:
        S.objects[kind]["events"] = []
        S.event(kind, 0, "held", by=who, hand="R", **action._grip(S, who, kind, "R")[1])
    S.see += [(x, y - 1.5, .1), (x, y, .5)]


# ------------------------------------------------------------------------------------------ at a window: stuck in it, on its sill, on the way to it (cartoon 80)
OUT_OF_IT = re.compile(r"\b(?:out of|free of|from|clear of) (?:the |his |her )?(?:\w+ )?(?:window|frame)\b|\b(?:drag|pull|haul|yank|tug|heave)\w* (?:\w+ ){1,3}(?:out|free|in|inside)\b", re.I)
IS_OUT = re.compile(r"\b(?:lands?|drops?|falls?|tumbles?|flops?|slides?|climbs?|crawls?|wriggles?|pops?) (?:\w+ ){0,3}(?:on|onto|out|free|down|to|into|inside)\b|\bback on (?:his|her) feet\b|\bstands? (?:on|in|face)\b", re.I)
REACHES = re.compile(r"\b(?:stretch|reach|hold|strain|grab|grasp)\w* (?:\w+ ){0,4}(?:arms?|hands?|fingers?|out|for|toward\w*)\b|\bbeg(?:s|ging)?\b", re.I)
PULLS = ("drag", "pull", "shake", "hug", "pick up", "carry", "push")
HOPS = re.compile(r"^\W*(?:\w+ )?hops?\b", re.I)
LUNGE = re.compile(r"^\W*(?:\w+ )?(?:lunges?|dives?|leaps?|jumps?|throws? (?:him|her)self)\b (?:\w+ ){0,3}?(?:at|for|toward\w*|to|after)\b", re.I)
SILL = .97                                                          # the top of it, as in blender_worker.front_wall


def out_of_window(x, who):
    """Is somebody who was stuck in the window out of it from the start of this shot? He lies on the rug, or the plan has him on his feet and its words don't have the window any more."""
    if who in (x.get("prone") or {}) or who in (x.get("down") or ()):
        return True
    words = f"{x.get('deed') or ''}. {x.get('full') or ''}"
    here = f"{words} {x.get('shows') or ''} {x.get('touch') or ''}"
    return x.get("doer") == who and bool(IS_OUT.search(words)) and not re.search(r"\b(?:stuck|hangs? in|hangs? out|window frame|halfway)\b", here, re.I)


def in_window(acts, pose, x, before):
    """Stuck there since an earlier shot is not getting stuck again, and whoever is pulled out of it is out."""
    acts = [dict(a) for a in acts]
    for a in acts:
        was = before.get(a["who"])
        if a["do"] == "get stuck" and was and not a.get("kept"):
            a["kept"] = True
            pose[a["who"]] = {**was, "ends": a.get("ends") or ""}
    held = {a["who"] for a in acts if a["do"] == "get stuck"}
    for a in acts:
        if a.get("to") in held and a["who"] != a["to"] and a["do"] in PULLS and OUT_OF_IT.search(f"{x.get('deed') or ''}. {x.get('say') or ''}") and not re.search(r"\b(?:can't|cannot|won't|doesn't|tries|trying)\b", told(x), re.I):
            a["frees"] = True
    return acts


def on_sill(to, kind):
    """A small thing put on the window stands on its sill; a sheet is stuck to the glass."""
    from builder import action
    return to == "window" and not PAPERY.search(kind) and kind not in ("notice", "sign", "poster", "doorbell") and action.size(kind)[0] < .7 and action.size(kind)[2] < .75


def sill(S, kind, size=1.0, x=None):
    """Where it is there, and how it is turned: a plate or a cookie leans against the frame, so one sees what it is."""
    from builder import action
    w, d, h, _ = (v * size for v in action.size(kind))
    flat = h < .35 * min(w, d)
    return (round(S.wall["x"] + .14 if x is None else x, 3), round(action.WALL_Y - (.1 if flat else .07), 3), round(SILL + (d / 2 * .92 if flat else 0), 3)), ([1.2, 0, 0] if flat else [0, 0, 0])


def put_on_sill(S, a, t, end, place):
    """One reach up to the sill, and it stands there: it was taped to the middle of the glass with three pats (cartoon 80, shot 5)."""
    from builder import action
    who, kind = a["who"], a["what"]
    x = S.wall["x"]
    hand, t = action._ready(S, who, kind, t, end, place, x)
    k = action._side(S, who, x)
    at, rot = sill(S, kind, S.objects[kind]["size"])
    plan = action.fit([("go", .5, .2, True), ("lift", .35, .2, False), ("set", .2, .15, False), ("off", .5, .3, False)], end - t)
    stand = (x + k * .74, action.WALL_Y - .5)
    turn = -k * 112
    action._path(S, who, stand, turn, t, t + plan["lift"][0] + .06, .9)
    s = "R" if hand == "both" else hand
    done = t + plan["set"][1]
    for q in "RL" if hand == "both" else s:
        off = {"R": -.07, "L": .07}[q] if hand == "both" else 0
        S.hand(who, q, (t + plan["lift"][1], action._w(at[0] + k * .12 + off, at[1] - .14, at[2] + .2)), (done, action._w(at[0] + k * .1 + off, at[1] - .07, at[2] + .05)), (done + .15, action._w(at[0] + k * .1 + off, at[1] - .07, at[2] + .05)), (min(S.n, done + .5), None))
    S.event(kind, done, "rest", at=[*at], rot=rot, tape=False)
    S.touch(done, who, s, kind, at=at)
    S.go(who, [[done + .15, *stand, turn], [min(S.n, done + .55), stand[0] + k * .16, stand[1] - .1, -k * 50]])
    S.look(who, (t, [*at]), (done + .15, [*at]), (min(S.n, done + .4), "camera"))
    S.see += [(x - k * .45, action.WALL_Y, 1.5), (*at[:2], .8), (*stand, 1.65)]
    S.has.pop(who, None)


def from_window(S, acts):
    """Somebody stuck in the window can't walk over to anybody: what he does to them he does with his arms from there. Shaking her he flew out of the window sideways (cartoon 80, shot 21)."""
    who = next((a["who"] for a in acts if a["do"] == "get stuck" and a["who"] in S.cast and "leg" not in (a["ends"] or "")), None)
    if not who or not S.wall:
        return acts
    S.held_there, out = {"who": who, "to": None, "tease": None}, []
    for a in acts:
        if a["who"] == who and a.get("to") in S.cast and a["to"] != who and not a.get("kept"):
            S.held_there["to"] = a["to"]
        elif a["do"] == "offer" and a.get("to") == who and a["who"] in S.cast and a.get("what"):
            S.held_there["tease"] = (a["who"], a["what"])
        else:
            out.append(a)
    return out


def stuck_there(S, shot):
    """Whoever is with him stands beside the window and not behind a curtain, and his arms go out to them; what he can't get is a hand's breadth further than his fingers (cartoon 80, shots 20 to 29)."""
    from builder import action
    had = getattr(S, "held_there", None)
    if not had or had["who"] not in S.cast or not S.wall:
        return
    who, x, n = had["who"], S.wall["x"], S.n
    seat = (S.beats(who).get("seat") or {})
    if seat.get("until"):
        return
    k = -1
    for i, w in enumerate(w for w in S.cast if w != who):
        c = S.cast[w]
        if {"root", "seat", "ride"} & set(c.get("beats") or {}) or c.get("shift"):
            continue
        k = 1 if c["at"][0] > x else -1
        c["at"] = [round(x + k * (1.0 + .5 * i), 3), .2]
        c["turn"] = round(action._yaw(c["at"], (x, .4), 58))
        c.pop("looks", None)
        S.look(w, (0, [x, .2, 1.45])) if c.get("beats") else c.update(looks=[[0, [x, .2, 1.45]]])
        S.see += [(c["at"][0] + k * .3, c["at"][1], 1.75), (c["at"][0], c["at"][1], .9)]
    deed, tease = f"{shot.get('deed') or ''}", had["tease"]
    b = S.beats(who)
    if tease and tease[0] in S.cast and tease[1] in S.objects:
        h = S.has.get(tease[0]) == tease[1] and next((e.get("hand") for e in S.objects[tease[1]]["events"] if e["do"] == "held"), None)
        for s in ("R", "L") if h == "both" else (h or "R",):
            S.beats(tease[0]).pop(s, None)
            S.hand(tease[0], s, (0, action._w(x + k * .72, -.06, 1.12)), (n * .4, action._w(x + k * .67, -.08, 1.15)), (n * .7, action._w(x + k * .73, -.06, 1.12)), (n, action._w(x + k * .67, -.08, 1.15)))
        S.look(who, (0, [x + k * 1.0, -2.0, 1.3]))
    own = next((a for a in shot.get("action") or [] if a["who"] == who and a.get("to") == who and a.get("part") in ("forehead", "head", "face", "hair", None) and a["do"] in ("slap", "hit", "tap", "feel")), None)
    if own and {"R", "L"} & set(b):                                 # the head is before the body there and not on top of it: the hand went past it (cartoon 80, shot 25)
        at = max(.3, min(n - .4, n * .45))
        b.pop("L", None), b.pop("R", None), b.pop("lean", None)
        S.contacts = [q for q in S.contacts if not (q["who"] == who and str(q.get("what")).startswith("own "))]
        S.cast[who]["does"] = "stand"
        S.hand(who, "L", (0, action._w(x + .3, action.WALL_Y - .2, 1.02)), (n, action._w(x + .3, action.WALL_Y - .2, 1.02)))
        S.hand(who, "R", (0, action._w(x - .3, action.WALL_Y - .2, 1.02)), (at - .2, action._w(x - .32, -.1, 1.75)), (at, dict(action._w(x - .06, .0, 1.66), swing=1)), (n, action._w(x - .06, .0, 1.66)))
        return
    if {"R", "L"} & set(b):
        return
    if not (had["to"] or tease or REACHES.search(deed)):
        was = S.cast[who].get("was")
        S.cast[who]["does"] = was if was in ("nod", "shake head", "wave", "point") else "stand"
        for s, q in (("R", -1), ("L", 1)) if S.cast[who]["does"] not in ("wave", "point") else (("L", 1),):      # pushes himself up on the sill, one hand after the other, and it doesn't help: flailing he looked down at the floor (shots 24 to 27)
            rows, t = [(0, action._w(x + q * .36, action.WALL_Y - .24, 1.02))], .25 if s == "R" else .45
            while t < n:
                rows += [(round(t, 3), action._w(x + q * .38, action.WALL_Y - .3, 1.2)), (round(t + .16, 3), dict(action._w(x + q * .36, action.WALL_Y - .24, 1.02), swing=1))]
                t += .5
            S.hand(who, s, *rows)
        return
    near = "R" if k < 0 else "L"
    far = "L" if near == "R" else "R"
    S.cast[who]["does"] = "stand"
    for s, off in ((near, 0), (far, .16)) if re.search(r"\bboth\b|\barms\b|\bhands\b", deed) else ((near, 0),):
        rows = [(0, None), (.3, action._w(x + k * (.48 - off), -.06, 1.3 - off * .3))]
        t = .6
        while t < n:                                                # straining
            rows.append((round(t, 3), action._w(x + k * ((.54 if len(rows) % 2 else .47) - off), -.08, 1.31 - off * .3)))
            t += .24
        S.hand(who, s, *rows)
    if not tease:
        other = had["to"] or next((w for w in S.cast if w != who), None)
        S.look(who, (0, [S.at(other)[0], -1.4, 1.4]) if other else (0, "camera"))


def by_window(S, a, t, end):
    """Done here: pulled out of the window, the lunge for what stands on its sill, the hops on the way to it. True when it was one of these."""
    from builder import action
    if a.get("frees") and a["who"] in S.cast and a["to"] in S.cast and (S.beats(a["to"]).get("seat") or {}).get("kind") == "stuck" and S.wall:
        return _pulled_out(S, a, t, end)
    if a.get("lunges") and a["who"] in S.cast and S.wall and S.wall["kind"] == a["to"]:
        return _lunge(S, a, t, end)
    if a.get("hops") and a["who"] in S.cast and S.wall and S.wall["kind"] == a["to"]:
        return _hop_to(S, a, t, end)
    if a["do"] == "bang on" and a.get("to") == "door" and a["who"] in S.cast and S.wall and S.wall["kind"] == "door" and not a.get("with") and a["who"] not in S.has:
        return _fists(S, a, t, end)
    return False


def _pulled_out(S, a, t, end):
    """By one arm: a tug that doesn't help, a second one, and he comes out of the frame and stumbles into the room behind her."""
    from builder import action
    who, to, x = a["who"], a["to"], S.wall["x"]
    k = -1 if S.at(who)[0] <= x else 1
    grab, pop = t + max(.2, (end - t) * .2), t + (end - t) * .55
    stop = max(pop + .35, min(end, pop + .7))
    stand, grip = (x + k * 1.0, .12), (x + k * .5, .1, 1.18)
    S.cast[who]["at"] = [round(stand[0], 3), stand[1]]
    for w in (who, to):
        for s in "RL":
            S.beats(w).pop(s, None)
    c, turn = S.cast[to], action._yaw(stand, (x, .3), 80)
    S.go(who, [[0, *stand, turn], [round(pop, 3), *stand, turn], [round(stop, 3), stand[0] + k * .42, -.05, turn]])
    S.objects.pop(S.has.pop(who, None), None)                       # two hands for his arm
    for s, q in (("R", -.06), ("L", .06)):
        S.hand(who, s, (max(.02, grab - .25), None), (grab, action._w(grip[0] + q, grip[1], grip[2])), (grab + .2, action._w(grip[0] + q + k * .07, grip[1], grip[2])), (pop, action._w(grip[0] + q, grip[1], grip[2])),
               (stop, action._w(grip[0] + q + k * .42, -.05, 1.0)), (S.n, action._w(grip[0] + q + k * .42, -.05, 1.0)))
    near = "R" if k < 0 else "L"
    S.hand(to, near, (max(.01, grab - .2), None), (grab, action._w(*grip)), (grab + .2, action._w(grip[0] + k * .07, *grip[1:])), (pop, action._w(*grip)), (stop, action._w(grip[0] + k * .42, -.05, 1.0)), (S.n, action._w(grip[0] + k * .42, -.05, 1.0)))
    S.beats(to)["seat"]["until"] = [round(pop, 3), round(pop + .28, 3)]
    S.beats(to)["root"] = [[0, x, action.WALL_Y - .1, 0], [round(pop, 3), x, action.WALL_Y - .1, 0], [round(pop + .2, 3), x + k * .06, .36, k * 30], [round(stop, 3), x + k * .22, .05, k * 60]]
    c["does"], c["then"] = "stand", ["shocked", round(pop, 2)]
    for q in ("next", "shift"):
        c.pop(q, None)
    S.beats(who)["lean"] = [[round(grab, 3), 0], [round(grab + .2, 3), -.3], [round(pop, 3), -.2], [round(pop + .15, 3), -.36], [round(stop, 3), -.1]]
    S.look(who, (0, [x, .2, 1.4]))
    S.touch(grab, who, "both", to, on=to)
    S.see += [(x - k * .5, action.WALL_Y, 1.8), (stand[0] + k * .5, 0, 1.7), (x, 0, .1)]
    return True


def _lunge(S, a, t, end):
    """A run and the whole body thrown forward, one arm out, the fingers a hand's breadth short of it."""
    from builder import action
    who, x = a["who"], S.wall["x"]
    after = next((w["kind"] for w in S.shot.get("world") or [] if w.get("on") == a["to"] and w["kind"] in S.objects), None)
    goal = S.objects.get(after, {}).get("at") or [x, action.WALL_Y - .08, 1.15]
    k = -1 if S.at(who)[0] <= x else 1
    at = t + max(.35, min(.75, (end - t) * .5))
    a0, a1 = (x + k * 1.5, .0), (x + k * .98, .3)
    turn = action._yaw(a1, goal, 96)
    S.beats(who).pop("root", None)
    S.go(who, [[0, *a0, turn], [round(at - .3, 3), *a0, turn], [round(at, 3), *a1, turn], [round(S.n, 3), *a1, turn]])
    reach = [goal[0] + k * .22, goal[1] - .2, max(1.05, goal[2] + .02)]
    near, far = ("R", "L") if k < 0 else ("L", "R")                 # the arm on our side, in front of the body
    rows = [(max(.01, at - .32), None), (at - .12, action._b(-.2 if near == "R" else .2, .1, 1.15)), (at, dict(action._w(*reach), swing=1))]
    u, i = at + .2, 0
    while u < S.n:
        rows.append((round(u, 3), action._w(reach[0] + k * (.04 if i % 2 else 0), reach[1], reach[2] + (.03 if i % 2 else 0))))
        u, i = u + .2, i + 1
    S.hand(who, near, *rows)
    S.hand(who, far, (max(.01, at - .3), None), (at, action._b(.34 if far == "L" else -.34, .2, 1.0)), (S.n, action._b(.34 if far == "L" else -.34, .2, 1.0)))
    S.beats(who)["lean"] = [[round(at - .3, 3), -.1], [round(at, 3), .42], [S.n, .46]]
    S.beats(who)["foot"] = {"side": far, "from": round(at, 3), "back": .7}
    S.look(who, (0, [*goal]))
    S.contacts.append({"t": round(at, 3), "who": who, "with": near, "what": after or a["to"], "at": None, "own": True})
    S.see += [(goal[0] - k * .35, goal[1], goal[2] + .35), (a1[0] + k * .5, a1[1], 1.6), (a1[0], a1[1], .05)]
    return True


def _hop_to(S, a, t, end):
    """Little jumps with both feet, along the wall, and there he is in front of it."""
    from builder import action
    who, x = a["who"], S.wall["x"]
    k = -1 if x > 0 else 1                                          # the long way
    there = t + (end - t) * .8
    a0, a1 = (x + k * 2.0, .28), (x + k * .66, .3)
    S.beats(who).pop("root", None)
    S.go(who, [[0, *a0, -k * 72], [round(there, 3), *a1, -k * 72], [round(min(S.n, there + .2), 3), *a1, -k * 110]])
    S.beats(who)["hops"] = True
    for s, q in (("R", -1), ("L", 1)):
        S.hand(who, s, (0, action._b(q * .09, -.24, .68)), (S.n, action._b(q * .09, -.24, .68)))
    S.look(who, (0, "camera"), (there * .6, [x, action.WALL_Y, 1.3]))
    S.cast[who]["does"] = "stand"
    S.wall["open"] = max(S.wall.get("open") or 0, 75)
    S.contacts.append({"t": round(there, 3), "who": who, "with": "seat", "what": a["to"], "at": None, "own": True})
    S.see += [(a0[0] + k * .1, a0[1], 1.8), (a0[0], a0[1], .05), (x - k * .4, action.WALL_Y, 1.7)]
    return True


def _fists(S, a, t, end):
    """Both fists from above the head down onto the door, one after the other, seen from the side: his own back hid them (cartoon 80, shots 11 and 12)."""
    from builder import action
    who, x, y = a["who"], S.wall["x"], action.WALL_Y
    k = action._side(S, who, x)
    stand, turn = (x + k * .84, y - .46), -k * 98
    go = 0 if math.hypot(S.at(who)[0] - stand[0], S.at(who)[1] - stand[1]) < .15 or end - t < .9 else .35
    action._path(S, who, stand, turn, t, t + max(.06, go), .5)
    t += go
    up = {s: action._w(x + k * (.4 if s == "R" else .46), y - (.5 if s == "R" else .3), 1.72 * S.h(who)) for s in "RL"}
    on = {s: action._w(x + k * (.16 if s == "R" else .3), y - .07, (1.3 if s == "R" else 1.24) * S.h(who)) for s in "RL"}
    for j, s in enumerate("RL"):
        rows, u, high = [(t, None), (t + .18, up[s])], t + .18 + .16 * (j + 1), False
        while u < S.n:
            rows.append((round(u, 3), dict(up[s] if high else on[s], swing=1)))
            if not high:
                S.event("door", round(u, 3), "hit", way=1 if j else -1)
            u, high = u + .16, not high
        S.hand(who, s, *rows)
    S.beats(who)["lean"] = [[round(t, 3), 0], [round(t + .3, 3), .03], [S.n, .03]]
    S.touch(t + .34, who, "R", "door", at=(x + k * .16, y - .07, 1.42))
    S.look(who, (0, [x, y, 1.45]))
    S.see += [(x - k * .45, y, 2.0), (stand[0] + k * .35, stand[1], 1.9), (x, y, .2)]
    return True


# ------------------------------------------------------------------------------------------ a wall that cracks, a pile that buries somebody
CRACK_UP = re.compile(r"\bcracks? (?:\w+ ){0,4}(?:up|down|across|along|through|in|to) (?:\w+ ){0,4}(?:wall|ceiling|plaster)\b|\b(?:wall|plaster) (?:\w+ ){0,2}(?:cracks?|splits?)\b|\bcracked wall\b", re.I)
THE_CRACK = re.compile(r"\bcrack\b(?! of dawn)", re.I)
SPITS = re.compile(r"\b(?:spits?|shoots?|blasts?|sprays?|squirts?|gush\w*|bursts?)\b[^.]{0,40}\b(?:out|back|from)\b", re.I)
WATERY = re.compile(r"\b(?:water|bucket\w*|soak\w*|wet|flood\w*)\b", re.I)
BURIES_HIM = re.compile(r"\b(?:stack|pile|tower|mountain|wall|boxes)\b (?:\w+ ){0,3}(?:bur(?:y|ies|ied)|falls? (?:right )?on(?:to)?|comes? down on|lands? on|crash\w* down on|collapses on) (?:top of )?(?:you|him|gus)\b", re.I)
ON_BACK = re.compile(r"\b(?:lands?|falls?|drops?|comes? down|slams?|crash\w*|thumps?) (?:\w+ ){0,3}on(?:to)? (?:your|his|her) back\b", re.I)


def cracked(x, before, world, place):
    """The crack that runs up the wall: drawn in a bare wall, and there as long as the story is at that wall. Learned as a thing it lay on the floor behind the couch, or wasn't to be seen (dropped story 78)."""
    from builder import relations
    if not relations.inside(place) or (world.get("hole") or {}).get("place") == place:
        return x
    said = " ".join(str(x.get(k) or "") for k in ("say", "joke", "deed", "shows"))
    was = (before or {}).get("cracks")
    new = CRACK_UP.search(said) and not re.search(r"\bfloor\b", x.get("say") or "", re.I) and not was
    if not new and not was:
        return x
    wet = bool(was and SPITS.search(said) and WATERY.search(said))
    x = dict(x, cracks="new" if new else "seen" if wet or THE_CRACK.search(said) else "there", things=[t for t in x["things"] if "crack" not in t["kind"] and not (wet and t["kind"] in ("jet", "flood", "puddle"))])
    return dict(x, spits=True) if wet else x


def buries(x):
    """"The whole stack buries you", planned as a man who stands in front of a heap: it comes down on him (dropped story 78)."""
    acts, here = x.get("action") or [], {c["who"] for c in x["cast"]}
    if "gus" not in here or not BURIES_HIM.search(x.get("say") or "") or any(not a.get("kept") and "gus" in (a.get("who"), a.get("to")) for a in acts):
        return x
    from builder import blocked
    act = {"who": None, "do": "land on", "what": "boxes", "to": "gus", "with": None, "ends": "", "text": "", "word": ""}
    return dict(x, action=[*acts, act], things=[t for t in x["things"] if not blocked._a_pile(t["kind"])], cast=[dict(c, does="stand", next=None, holds=None) if c["who"] == "gus" else c for c in x["cast"]])


def crack_seen(S, order, shot):
    """The crack and who stands by it: on one side of it, startled, with the whole run of it in the picture."""
    from builder import action
    S.see += [(*S.at(w), 2.3 * S.h(w)) for w, c in S.cast.items() if (c.get("body") or {}).get("fume")]      # the smoke over a head that boils is the joke
    how = shot.get("cracks")
    if not how or not S.wall or S.wall["kind"] != "wall":
        return
    who = shot.get("doer") if shot.get("doer") in S.cast else next(iter(S.cast), None)
    c = S.cast.get(who) or {"at": [-.6, 0]}
    k = 1 if c["at"][0] <= 0 else -1
    x = S.wall["x"] if how == "there" else round(k * .5, 3)
    order["wall_crack"] = {"x": x, "t": round(min(.35, S.n * .15), 3) if how == "new" else None}
    if how == "there":
        return
    if who in S.cast and not {"root", "seat", "ride"} & set(c.get("beats") or {}) and not c.get("shift"):
        c["at"] = [round(x - k * 1.0, 3), .1]
        S.look(who, (0, "camera"), (.3, [x, action.WALL_Y, 1.2]), (round(S.n * .5, 3), [x, action.WALL_Y, 2.2]))
    S.see += [(x - .3, action.WALL_Y, .1), (x + k * .75, action.WALL_Y, 2.5), (c["at"][0], c["at"][1], 1.8)]
    if how == "new":
        S.shake = True
    if shot.get("spits"):                                           # the water he poured in comes back out, into his face
        at, (fx, fy) = [x, action.WALL_Y - .06, 1.45], S.at(who)
        face = [round(fx + k * .12, 3), round(fy - .1, 3), round(1.55 * S.h(who), 3)]
        S.wet = getattr(S, "wet", []) + [{"kind": "splash", "at": at, "to": face, "start": round(.25 + .07 * i, 3), "last": .4, "n": 46, "up": .1, "fat": True, "color": "#5aa9e6"} for i in range(24) if .25 + .07 * i < S.n - .2]


def heaped(S, kind, x, y, at):
    """The boxes lie on top of whoever they came down on, and around the shoulders. The stack stood upright behind his head, and he seemed to sit in the floor (dropped story 78). at = when they're down; 0 = they lie there already."""
    low = getattr(S, "heap", None)
    if low:
        return
    S.heap = True
    for i, (dx, dy, z, turn, big) in enumerate(((-.62, .1, 0, .3, 1.2), (.64, .14, 0, -.25, 1.25), (0, .5, .3, .1, 1.35), (-.5, .55, .42, -.2, 1.15), (.52, .6, .46, .3, 1.2), (-.2, .62, .86, .25, 1.15), (.28, .66, .9, -.15, 1.05), (-1.02, .0, 0, -.5, 1.0), (1.06, -.05, 0, .6, 1.05))):
        px, py = round(x + dx, 3), round(y + dy, 3)
        u = round(max(.05, at + .03 * i), 3)
        path = [[0, px, py, z, 0], [S.n + .1, px, py, z, 0]] if not at else [[0, px, py, 4.4, .4], [round(max(.02, u - .35), 3), px, py, 4.4, .4], [u, px, py, z, .1], [round(u + .1, 3), px, py, z + .07, -.06], [round(u + .2, 3), px, py, z, 0], [round(max(S.n, u + .2) + .1, 3), px, py, z, 0]]
        S.loose.append({"kind": "parcel", "at": [px, py, z if not at else 4.4], "size": big, "events": [{"t": 0, "do": "drive", "sharp": True, "lean": 0, "yaw": turn, "path": path}]})


# ------------------------------------------------------------------------------------------ a bucket over the door, and on the head
OVER_DOOR = re.compile(r"\b(?:on top of|atop|above|over|top (?:edge )?of) (?:the|your|her|his|a) (?:\w+ )?(?:door|doorway|door frame)\b", re.I)
HEAD_ON = re.compile(r"\b(?:on|onto|over|upon) (?:top of )?(?:your|his|her|gus's) (?:\w+ )?head\b|\bupside[- ]down\b", re.I)
DOOR_TOP = 2.17                                                     # the upper edge of its frame


def overhead_things(x):
    """Marks what stands on top of the door, and what comes down over the head and stays there."""
    said, out = told(x), []
    for a in x.get("action") or []:
        if a["do"] in ("attach", "put") and a.get("to") == "door" and a.get("what") not in ("notice", "paper", "sign", None) and OVER_DOOR.search(f"{said} {a.get('ends') or ''}"):
            a = dict(a, do="attach", tops=True)
        elif a["do"] == "land on" and a.get("what") == "bucket" and not a.get("kept") and HEAD_ON.search(said):
            a = dict(a, caps=True)
        out.append(a)
    return out


def on_door_top(S, a, t, end, place):
    """Both arms up, and it stands on top of the door frame. It hung on the front of the door like a note (cartoon 81, shot 6)."""
    from builder import action
    who, kind = a["who"], a["what"]
    x, y, h = S.wall["x"], action.WALL_Y, S.h(who)
    size = S.objects[kind]["size"]
    top = [round(x, 3), round(y - .06, 3), round(DOOR_TOP + max(0, action.size(kind)[3] - action.size(kind)[2] / 2) * size, 3)]
    S.objects[kind]["events"] = []
    S.cast[who].pop("holds", None), S.cast[who].pop("next", None)
    k = -1 if S.at(who)[0] <= x else 1
    at, stand = round(max(t + .5, S.n * .5), 3), (round(x + k * .34, 3), round(y - .44, 3))
    S.beats(who).clear()
    S.go(who, [[0, round(x + k * .8, 3), round(y - .95, 3), -k * 150], [round(at * .45, 3), *stand, -k * 150], [round(at + .25, 3), *stand, -k * 150], [round(min(S.n, at + .6), 3), round(x + k * .62, 3), round(y - .6, 3), -k * 20]])
    S.cast[who].update(does="stand", shift=[[0, 0, 0, 0], [round(at * .6, 3), 0, 0, 0], [round(at - .05, 3), 0, 0, .1], [round(at + .15, 3), 0, 0, .1], [round(at + .35, 3), 0, 0, 0], [round(S.n + .1, 3), 0, 0, 0]])      # on his toes
    for s, j in (("R", -1), ("L", 1)):
        S.hand(who, s, (0, action._b(j * .17, -.4, 1.02)), (round(at * .45, 3), action._b(j * .17, -.4, 1.1)), (at, action._w(x - j * .15, y - .2, DOOR_TOP + .08)), (round(at + .1, 3), action._w(x - j * .15, y - .2, DOOR_TOP + .08)), (round(min(S.n, at + .5), 3), None))
    S.event(kind, 0, "held", by=who, hand="both", mode="up", off_by=[0, 0, round(-action.size(kind)[3] * size, 3)])
    S.event(kind, at, "rest", at=top, rot=[0, 0, 0], tape=False)
    S.touch(at, who, "R", kind, at=(top[0], top[1], top[2] + .1))
    S.look(who, (0, [x, y, 1.8]), (at, [*top]), (round(at + .45, 3), "camera"))
    S.has.pop(who, None)
    S.see += [(x, y, DOOR_TOP + .42), (x - .55, y, 1.2), (x + .55, y, 1.2), (*stand, .3)]


def over_head(S, a, t, end, place):
    """The bucket tips off the door and lands upside down on the head, water and all, and there it stays. It bounced off and lay on the floor (cartoon 81, shot 7)."""
    from builder import action
    who, kind = a["to"], a["what"]
    o, c, h = S.objects[kind], S.cast[who], S.h(who)
    falls = bool(S.wall and S.wall["kind"] == "door" and ((a.get("from") or {}).get(kind) or {}).get("on") == "door")
    x, y = (S.wall["x"], action.WALL_Y - .62) if falls else S.at(who)
    hit = round(max(.3, min(S.n - .5, a["at"] if a.get("at") is not None else S.n * .4)), 3)
    for q in ("beats", "next", "holds", "shift", "late"):
        c.pop(q, None)
    c.update(at=[round(x, 3), round(y, 3)], turn=0, does="stand", then=["dead inside", round(hit + .15, 2)], shift=[[0, 0, 0, 0], [hit, 0, 0, 0], [round(hit + .08, 3), 0, 0, -.1], [round(hit + .26, 3), 0, 0, 0], [round(S.n + .1, 3), 0, 0, 0]])
    o["at"] = [round(x, 3), round(action.WALL_Y - .06, 3), DOOR_TOP] if falls else [round(x, 3), round(y, 3), 3.1]
    o["events"] = []
    S.event(kind, round(max(.02, hit - .3), 3), "fly", to=[round(x, 3), round(y - .02, 3), round(1.95 * h, 3)], secs=.28, arc=.12, spin=3.14)
    S.event(kind, hit, "worn", by=who, at="head")
    S.look(who, (0, "camera"))
    for s, j in (("R", -1), ("L", 1)):
        S.hand(who, s, (0, None), (hit, None), (round(hit + .14, 3), action._b(j * .5, -.3, 1.25)), (round(min(S.n, hit + .6), 3), action._b(j * .4, -.28, .85)))
    S.wet = getattr(S, "wet", []) + [{"kind": "splash", "at": [round(x + u * .4, 3), round(y - .2, 3), round(1.75 * h, 3)], "to": [round(x + u * 1.5, 3), round(y - .45, 3), .1], "start": round(hit + .03 * i, 3), "last": .45, "n": 30, "up": .15, "fat": True, "color": "#5aa9e6"}
                                     for i, u in enumerate((-.5, .5, 0, -.3, .35, -.15, .2))]
    for i, q in enumerate(q for w, q in S.cast.items() if w != who and not {"root", "seat", "ride"} & set(q.get("beats") or {})):
        j = -1 if q["at"][0] <= x else 1
        q["at"] = [round(x + j * 1.15, 3), round(y - .1, 3)]
        S.see.append((*q["at"], 1.7))
    S.shake = True
    S.contacts.append({"t": hit, "who": who, "with": "seat", "what": kind, "at": None, "own": True})
    S.see += [(x, y, 2.35 * h), (x - .55, y, .2), (x + .55, y, .2)] + ([(x, action.WALL_Y, DOOR_TOP + .4)] if falls else [])


def off_head(S, a, t, end):
    """Both hands to the bucket on the own head, up with it, and it's held out beside him (cartoon 81, shot 8)."""
    from builder import action
    who, kind = a["who"], a["what"]
    x, y = S.at(who)
    grab, up = round(t + max(.25, (end - t) * .3), 3), round(t + max(.5, (end - t) * .55), 3)
    S.go(who, [[0, x, y, 6]])
    for s, j in (("R", -1), ("L", 1)):
        S.hand(who, s, (0, None), (grab, action._b(j * .27, -.06, 1.62)), (round(grab + .05, 3), action._b(j * .27, -.06, 1.62)), (up, action._b(j * .24, -.12, 2.02)), *([(round(min(S.n, up + .35), 3), None)] if j > 0 else [(round(min(S.n, up + .35), 3), action._b(-.36, -.36, 1.0))]))
    S.event(kind, round(grab + .04, 3), "held", by=who, hand="both", mode="up", off_by=[0, .1, .12])
    S.event(kind, round(up + .05, 3), "held", by=who, hand="R", **action._grip(S, who, kind, "R")[1])
    S.touch(round(grab + .04, 3), who, "R", kind, on=who)
    S.look(who, (0, "camera"))
    S.see += [(x, y, 2.5 * S.h(who)), (x - .6, y, .9), (x + .4, y, .5)]
    S.has[who] = kind


# ------------------------------------------------------------------------------------------ a puddle, a slip in it, and a couch on one end
FLOODS = re.compile(r"\b(?:flood\w*|(?:knee|ankle|waist|neck|hip)[- ](?:deep|high)|under water|underwater|swim\w*|float\w*|ris(?:es|ing)|(?:fills?|covers?|across|over|all over) the (?:whole |entire )?(?:\w+ )?(?:floor|room|house|kitchen|hallway)|everywhere|lake|ocean|sea|pool|burst|pipe|sinks?)\b", re.I)
PUDDLE = re.compile(r"\b(?:puddle|bucket\w*|spill\w*|wet floor)\b", re.I)
SLIPS = re.compile(r"\bslips?\b(?! (?:into|on (?:his|her|your|a|the) (?:\w+ )?(?:shoe|slipper|sock|jacket|ring)))[^.]{0,50}\b(?:puddle|water|wet|spill|ice|peel|backwards?|on(?:to)? (?:your|his|her) back)\b|\bpuddle (?:\w+ ){0,2}takes? (?:your|his|her) (?:feet|legs)\b|\bfeet (?:\w+ ){0,2}(?:fly|slide|shoot|go) (?:\w+ ){0,2}(?:out|forward)\b", re.I)
TIPS = re.compile(r"\b(?:tips?|tilts?|leans?|heaves?|props?) (?:the couch|the sofa|the bed|it|one end(?: of \w+ \w+)?) (?:\w+ ){0,2}up\b|\bup on (?:one|its) (?:end|side)\b", re.I)


def puddles(scenes):
    """One bucket of water is a puddle on the floor; it stood from wall to wall, and nobody saw a puddle to slip in (cartoon 81, shots 7 to 18)."""
    words = " ".join(" ".join(str(x.get(k) or "") for k in ("say", "deed", "joke", "shows")) for s in scenes for x in s["shots"])
    if not PUDDLE.search(words) or FLOODS.search(words) or not any(t["kind"] == "flood" and (t.get("size") or 1) <= .7 for s in scenes for x in s["shots"] for t in x["things"]):
        return scenes
    def dry(x):
        if not any(t["kind"] == "flood" for t in x["things"]):
            return x
        was = next(t for t in x["things"] if t["kind"] == "flood")
        rest = [t for t in x["things"] if t["kind"] != "flood"]
        return dict(x, things=rest if any(t["kind"] == "stain" for t in rest) else [*rest, dict(was, kind="stain", size=2.0, color=was.get("color") or "#6fb7e8")])
    return [dict(s, shots=[dry(x) for x in s["shots"]]) for s in scenes]


def one_pan(scenes):
    """"Sets a pan on your head, with the lasagna inside": the plan had a frying pan in one shot and the lasagna pan in the next, and both ended up on his head (cartoon 82, shots 20 to 23). It is the
    second one from the start, and it's put there once."""
    for s in scenes:
        rows = s["shots"]
        for x, y in zip(rows, rows[1:]):
            puts = [[a for a in q.get("action") or [] if a["do"] in ("put", "attach", "land on", "lay") and a.get("what")] for q in (x, y)]
            pair = next(((a, b) for a in puts[0] for b in puts[1] if a.get("to") == b.get("to") and (b["what"] == a["what"] and a["do"] == b["do"] == "put" or b["what"].endswith(" " + a["what"]))), None)
            if not pair:
                continue
            short, long = pair[0]["what"], pair[1]["what"]
            for q in rows:
                for a in q.get("action") or []:
                    a.update({k: long for k in ("what", "to", "with") if a.get(k) == short})
                for c in q["cast"]:
                    if c.get("holds") == short:
                        c["holds"] = long
                q["things"] = [dict(t, kind=long) if t["kind"] == short else t for t in q["things"]]
                if (q.get("must") or {}).get("things"):
                    q["must"] = dict(q["must"], things=list(dict.fromkeys(long if k == short else k for k in q["must"]["things"])))
            pair[1].update(do="feel", what=None, to=long)
    return scenes


INTO_FRIDGE = re.compile(r"\b(?:climb|crawl|squeez|hid|sit|sat|curl|step|crouch|cram|jam|wedg|fold|sleep|slept|stuck|lie|lying)\w*\b(?: (?!out\b|on\b|by\b|behind\b)\w+){0,4}? in(?:to|side)?(?: of)? (?:the|your|his|her|their|a) (?:\w+ )?fridge\b|\b(?:get|gets|getting|got) (?:yourself |himself |herself )?in(?:to|side)? (?:the|your|his|her|a) fridge\b", re.I)
HIM_IN_IT = re.compile(r"\b(?:find|finds|found|sees?|saw|there|gus|you|you're)\b(?: \w+){0,4}? in(?:side)? (?:the fridge|it)\b", re.I)
IN_FRIDGE = re.compile(r"\bin(?:to|side)?(?: of)? (?:the|your|his|her|their|a) (?:\w+ )?fridge\b", re.I)
LEAVES_IT = re.compile(r"\b(?:climb|crawl|step|get|got|come|fall|roll|tumbl|jump|pull|drag|haul)\w*\b(?: \w+){0,3}? out\b", re.I)


def in_the_fridge(scenes):
    """"Then you climb in yourself": whoever gets into the fridge sits in it with the knees out, and stays there in every shot of the kitchen until they're out again. Nothing could be ordered for it, so he
    stood in the middle of the kitchen (looked at before idea 252 was made)."""
    for s in scenes:
        who, seen = None, False                                     # seen = the fridge is what this is about
        for x in s["shots"] if s.get("place") == "kitchen" else ():
            told, here = f"{x.get('deed') or ''}. {x.get('say') or ''}", [c["who"] for c in x["cast"]]
            doer = x.get("doer") if x.get("doer") in here else here[0] if here else None
            opens = next((a.get("who") for a in x.get("action") or [] if a["do"] == "open fridge"), None)
            if who in here and doer == who and LEAVES_IT.search(told):
                who = None
            elif not who and doer and INTO_FRIDGE.search(told) and not any(a["do"] in ("put", "throw", "shove") and a.get("what") for a in x.get("action") or []):
                who, goes = doer, not re.search(r"\b(?:sit|sat|stuck|sleep|slept|lie|lying|hiding)\w*\b", str(x.get("deed") or ""), re.I)
                _sits_in_it(x, who, kept=not goes)
                continue
            elif not who and opens and HIM_IN_IT.search(told):
                who = next((w for w in here if w != opens), None)
            if who in here:
                _sits_in_it(x, who, kept=True)
    return scenes


def _sits_in_it(x, who, kept):
    """Their own place in the order: in the fridge. What the hands do there stays."""
    acts = [a for a in x.get("action") or [] if not (a.get("who") == who and (a["do"] in ("sit", "lie", "hide", "hide behind", "get stuck", "open fridge") or a.get("to") == "fridge"))]
    x["action"] = [{"who": who, "do": "sit", "what": None, "to": "fridge", "with": None, "ends": "inside", "text": "", "word": "", "by": None, **({"kept": True} if kept else {})}, *acts]
    for c in x["cast"]:
        if c["who"] == who and c["does"] in ("walk", "run", "sneak", "crawl", "kneel", "sit", "stand"):
            c["does"] = "stand"
    x["things"] = [t for t in x.get("things") or [] if t["kind"] != "fridge"]


def on_their_head(S, a, t, end):
    """A finger or a hand in what somebody else has on the head: from above, with the thing itself in the picture. She poked the air before his face (cartoon 82, shot 23). False when it isn't there."""
    from builder import action
    who, kind = a["who"], a.get("to")
    on = next((e.get("by") for e in reversed((S.objects.get(kind) or {}).get("events") or []) if e["do"] == "worn" and e.get("at") == "head" and e["t"] <= .05), None)
    if on not in S.cast or on == who or who not in S.cast or {"seat", "ride"} & set((S.cast[who].get("beats") or {})):
        return False
    x, y = S.at(on)
    k = 1 if S.at(who)[0] > x else -1
    top = round(1.78 * S.h(on) + min(.2, action.size(kind)[2] * S.objects[kind].get("size", 1)), 3)
    side, at = "L" if k < 0 else "R", round(t + min(.5, (end - t) * .4), 3)
    b = S.beats(who)
    for q in ("R", "L", "root", "lean"):
        b.pop(q, None)
    S.go(who, [[0, round(x + k * .58, 3), round(y - .3, 3), -k * 66], [S.n, round(x + k * .58, 3), round(y - .3, 3), -k * 66]])
    S.cast[who]["z"] = .385      # on a stool: no arm is long enough from the floor
    S.objects["stool"] = {"kind": "stool", "at": [round(x + k * .58, 3), round(y - .3, 3), 0], "rot": [0, 0, 0], "size": .7, "color": "", "text": "", "events": []}
    over, i = [round(x + k * .16, 3), round(y - .1, 3)], 0
    rows, v = [(.05, None), (round(at - .15, 3), action._w(*over, top + .22)), (at, action._w(*over, top + .02))], at + .3
    while v < S.n - .1 and a["do"] in ("poke", "tap", "feel"):      # once more: that's where it is still cold
        rows.append((round(v, 3), action._w(*over, top + (.15 if i % 2 == 0 else .04))))
        v, i = v + .28, i + 1
    S.hand(who, side, *rows, *([(S.n, action._w(*over, top + .02))] if rows[-1][0] < S.n - .05 else []))      # and stays in it
    S.touch(at, who, side, kind, at=(*over, top))
    S.look(who, (0, [*over, top]), (round(max(at + .5, S.n * .7), 3), [x, y, 1.45]))
    S.see += [(x - k * .35, y, top + .3), (x + k * .85, y, 2.15), (x + k * .6, y, .05), (x, y, .8)]
    return True


def on_the_couch(shot, acts):
    """Is the couch part of this picture? Then the hole is shown in the room, and not in a bare wall without any furniture (cartoon 83, shots 12, 16 and 17)."""
    return any(a.get("to") == "couch" and not a.get("kept") for a in acts) or bool(re.search(r"\bcouch\b", " ".join(str(shot.get(k) or "") for k in ("say", "deed", "touch")), re.I))


def water_out(S, order, shot, place):
    """Water bursts out of the hole itself, wherever that is drawn, and nothing stands in front of it. It came out of the wall above the hole behind the floor lamp, and in front of the bare wall there
    was none at all (cartoon 83, shots 12 to 23)."""
    from builder import relations
    if not relations.inside(place):
        return
    hole = next((o for o in order.get("objects") or [] if o["kind"] == "hole"), None) or next((p for p in order["props"] if p["kind"] == "hole"), None)
    if not hole or hole["at"][2] < .5:
        return
    jets = [p for p in order["props"] if p["kind"] == "jet"]
    plan = next((t for t in shot.get("things") or [] if t["kind"] == "jet"), None)
    if not jets and plan:
        jets = [{"kind": "jet", "size": plan["size"], "seed": 5, "color": plan.get("color") or "#2f9be8", "start": 0}]
        order["props"] = [*order["props"], *jets]
    x, y, z = hole["at"]
    acts = [a for a in shot.get("action") or [] if not a.get("kept") and a.get("who") in S.cast]
    to = [round(x + (.95 if x < -1 else 0), 3), round(y - (1.0 if x < -1 else .8), 3), .1]
    if any(a.get("to") == "hole" for a in acts):                    # past whoever presses a hand on it, and not over them
        to = [round(x - .2, 3), round(y - 1.1, 3), .1]
    thrown = next((a for a in acts if a["do"] == "fall onto" and re.search(r"\bwater\b", str(shot.get("say") or ""), re.I)), None)
    if thrown:                                                      # it's what throws him
        cx, cy = S.cast[thrown["who"]]["at"]
        to = [round(cx - .3 if x < cx else cx + .3, 3), round(cy - .05, 3), .75]
    for p in jets:
        p.update(at=[x, round(y - .05, 3), round(z, 3)], to=to)
    if x < -1 and place == "living_room":
        order["without"] = sorted({*(order.get("without") or []), "lamp"})


STINKS = re.compile(r"\b(?:stink\w*|stank|stench|smell\w*|reek\w*)\b", re.I)
STINK_GONE = re.compile(r"\bsmells? (?:absolutely |fucking )?(?:nothing|clean|fresh|like (?:flowers|roses|soap))\b|\b(?:stink|smell|stench)(?:'s| is| has)? (?:finally |all |totally |completely )?gone\b|\bno (?:more )?(?:stink|smell|stench)\b|\b(?:doesn't|don't|stops?|stopped) (?:stink|smell|reek)\w*", re.I)
STINKS_LESS = re.compile(r"\b(?:stink|smell|reek)\w*(?:'s| is)? (?:a (?:little|bit) )?(?:less|weaker|fading|better)\b", re.I)
STINKS_BARELY = re.compile(r"\b(?:stink|smell|stench)(?:'s| is| has)? (?:almost|nearly) gone\b|\b(?:almost|nearly|barely|hardly) (?:stinks?|smells?)\b", re.I)


def stinks(scenes):
    """A stink is a green cloud: smaller once it "stinks less", a wisp when it's "almost gone", and away for good when he "smells nothing". It stood there as big as ever until the last shot (cartoon 83)."""
    size, full, gone, out = 1.0, False, False, []
    for s in scenes:
        rows = []
        for x in s["shots"]:
            said = str(x.get("say") or "")
            full = full or any(t["kind"] == "smoke" for t in x["things"]) and bool(STINKS.search(told(x)))
            if not full or x.get("when", "now") != "now":
                rows.append(x)
                continue
            was = size
            if STINKS_BARELY.search(said):
                size = min(size, .3)
            elif STINK_GONE.search(said):
                gone = True
            elif STINKS_LESS.search(said):
                size = min(size, .6)
            smoke = [t for t in x["things"] if t["kind"] == "smoke"]
            rest = [t for t in x["things"] if t["kind"] != "smoke"]
            if gone:
                x = dict(x, things=rest, gone=list(dict.fromkeys([*(x.get("gone") or []), "smoke"])))
            elif smoke:
                cloud = dict(smoke[0])
                x = dict(x, things=[*rest, *(dict(t, size=round(t["size"] * size, 3)) for t in smoke)])
            elif size != was:
                x = dict(x, stink=size / was)      # the cloud that is there from before
            rows.append(x)
        out.append(dict(s, shots=rows))
    return out


ROOM_WORDS = re.compile(r"\b(?:kitchen|fridge|stove|oven|counter|toaster|sink|bath\w*|toilet|shower|tub|mirror|office|desk|boss|work|printer|(?:her|his|your|the) (?:\w+ )?wall|hole in the|store|shop|basement|cellar|garage|attic|room|downstairs|upstairs|next door|hallway|restaurant|school|later|then you|goes?|runs?|walks?)\b", re.I)


def _could_be_here(a, s):
    """One shot in another room of the house that has nothing of that room in it: no word, no thing, nobody new."""
    from builder import action, continuity, relations
    x = s["shots"][0]
    if not (relations.inside(a["place"]) and relations.inside(s["place"]) and {a["place"], s["place"]} <= {"living_room", "kitchen", "bathroom"}) or x.get("when") not in (None, "", "now"):
        return False
    words = f"{x.get('say') or ''} {x.get('deed') or ''} {x.get('shows') or ''} {x.get('touch') or ''}"
    own = set(action.FURNITURE.get(s["place"], {}))
    used = {t["kind"] for t in x["things"]} | {q.get(k) for q in x.get("action") or [] for k in ("what", "to", "with")}
    return not ROOM_WORDS.search(words) and not continuity.GOES.search(str(x.get("say") or "")) and not used & own and {c["who"] for c in x["cast"]} <= {c["who"] for q in a["shots"] for c in q["cast"]}


def one_place(scenes):
    """One shot out on the street with the flooded couch, the hole and the water of the living room in it: it is the living room (cartoon 83, shot 15)."""
    from builder import continuity
    here = lambda s: {t["kind"] for x in s["shots"] for t in x["things"] if t["kind"] in ("hole", "jet", "flood", "couch", "fire", "papers")}      # noqa: E731
    out = [dict(s) for s in scenes]
    for a, s, b in zip(out, out[1:], out[2:]):
        if a["place"] == b["place"] != s["place"] and len(s["shots"]) == 1 and _could_be_here(a, s):      # "and the bill says $9,000", read in the kitchen between two shots beside the bed (cartoon 86, shot 7)
            from builder import stage
            spots = stage.places()[a["place"]]["spots"]
            s["place"], s["night"] = a["place"], a.get("night")
            s["shots"] = [dict(x, cast=[dict(c, spot=c["spot"] if c["spot"] in spots else "middle") for c in x["cast"]], things=[dict(t, spot=t["spot"] if t["spot"] in spots else "right") for t in x["things"]] + [dict(t, spot="back") for t in a["shots"][-1]["things"] if t["kind"] == "bed"][:1]) for x in s["shots"]]
        elif a["place"] == b["place"] != s["place"] and len(s["shots"]) == 1 and len(here(s) & (here(a) | here(b))) >= 2 and not continuity.GOES.search(re.sub(r"\b(?:let|keep|leave)\w* (?:it|the water) run\w*", "", s["shots"][0].get("say") or "", flags=re.I)) and s["shots"][0].get("when", "now") == "now":
            from builder import stage
            spots = stage.places()[a["place"]]["spots"]
            s["place"], s["night"] = a["place"], a.get("night")
            s["shots"] = [dict(x, cast=[dict(c, spot=c["spot"] if c["spot"] in spots else "middle") for c in x["cast"]], action=[q for q in x.get("action") or [] if q.get("to") != "window"],
                               things=[dict(t, spot="wall" if t["kind"] in ("hole", "jet") else t["spot"] if t["spot"] in spots else "right") for t in x["things"] if t["kind"] != "couch" or a["place"] != "living_room"]) for x in s["shots"]]
    return out


SNIFFS = re.compile(r"\bsniff\w*|\bbreath\w* in (?:\w+ )?(?:through|with) (?:his|her|the) nose\b|\bsmells? (?:the air|nothing)\b|\btakes? (?:a|one) (?:deep |long |big )?(?:sniff|whiff)\b", re.I)


def sniffs(S, order, shot):
    """The nose goes up and forward in little jerks and a hand wafts the air towards it. Somebody who is held or right beside them: the nose goes into their hair. There was no sniff at all, or a kiss
    with hearts (cartoon 83, shots 8, 13, 17, 23 and 24)."""
    who = shot.get("sniffs")
    c = S.cast.get(who)
    if not c:
        return
    b, (x, y) = S.beats(who), S.at(who)
    rider = next((w for w, q in S.cast.items() if ((q.get("beats") or {}).get("ride") or {}).get("by") == who), None)
    if rider:
        rows, t, i = [[0, 0]], .25, 0
        while t < S.n:
            rows.append([round(t, 3), .3 if i % 2 == 0 else .2])
            t, i = t + .2, i + 1
        b["lean"] = rows
        S.look(who, (0, [x - .55, y - .25, 1.05]))
        S.see += [(x - .8, y, 1.0), (x + .7, y, 1.0), (x, y, 1.8), (x, y, .4)]
        return
    if "ride" in b:
        return
    seat = "seat" in b
    if not seat and not b.get("root"):
        c.update(does="stand", turn=46)
        c.pop("next", None)
    rows, t, i = [[0, 0]], .15, 0
    while t < S.n:                                                  # sniff, sniff, sniff, and a long one
        rows.append([round(t, 3), .1 if i % 2 == 0 else -.03])
        t, i = t + .16, i + 1
    if not seat:
        b["lean"] = rows
    S.look(who, (0, [x + 1.2, y - 1.0, 2.5]), (round(S.n * .8, 3), [x + 1.0, y - 1.3, 2.2]))
    if "R" not in b and "R" not in (c.get("holds") or {}).values():
        from builder import action
        up, t = [(.03, None)], .25
        while t < S.n:
            up += [(round(t, 3), action._b(-.2, -.74, 1.08)), (round(t + .2, 3), action._b(-.14, -.5, 1.2))]
            t += .42
        S.hand(who, "R", *up)


LOOKS_UP = re.compile(r"\b(?:head back|looks? (?:straight |slowly )?up|looking up|stares? up|gapes? up) (?:\w+ )??(?:to look up )?(?:at|to)\b", re.I)


def _called(kind, words):
    """Do the words name this thing? "The wall of boxes" is the box wall."""
    words = words.lower()
    return kind in words or kind == "box wall" and bool(re.search(r"\bbox(?:es)?\b", words))


DOWN_AT = re.compile(r"\b(?:head (?:\w+ )?down|(?:stares?|looks?|gapes?|glares?|gazes?) (?:\w+ )?down)\b(?: to (?:stare|look))?(?: \w+)? at (?:the |his |her |a )?([\w ]+)", re.I)
TO_KNEES = re.compile(r"\b(?:drops?|falls?|sinks?|collapses?|goes|slumps?|crashes) (?:down )?(?:to|on|onto) (?:his|her|both|your) (?:\w+ )?knees\b", re.I)


PADDED = re.compile(r"\b(?:wide|big|huge|fat|thick|round) as (?:a|an|the)\b|\b(?:hugely|enormously|ridiculously|absurdly|far too|way too|twice as) (?:wide|thick|fat|big|round)\b|\bwider than\b", re.I)
IN_ARMS = re.compile(r"\bin (?:his|her|your|both|both his|both her|both your) arms\b|\barms (?:wrapped |tight )?(?:around|round) (?:the|it|his|her)\b|\bhugg?(?:s|ing)\b", re.I)
WONT_FIT = re.compile(r"\b(?:won't|doesn't|don't|can't|cannot|will not|never) (?:\w+ ){0,2}(?:fit|go|get|squeeze) through\b|\btoo (?:wide|big|fat|large) for the (?:\w+ )?(?:door|doorway)\b|\b(?:stuck|jammed|wedged) in the (?:\w+ )?(?:door|doorway)\b|\bagainst the door ?(?:frame|way)\b", re.I)
PULLS_BACK = re.compile(r"\b(?:yank|jerk|snatch|whip|pull)(?:s|es)? (?:his|her|your) (?:\w+ )?(?:arm|hand|sleeve|finger|elbow)s? (?:back|away)\b", re.I)


def handles_big(S, a, t, end):
    """What is done to a big thing, by the sentence: the arm jerked back from it, the thing carried along in both arms, or pushed at a door it's too wide for (cartoon 87, shots 5, 8 and 9: he tapped
    the tree, dragged it with a gap between them, and pushed it past a shut door). True when it was one of these."""
    from builder import action
    who, to = a.get("who"), a.get("to")
    o, told_ = S.objects.get(to), told(S.shot)
    if not o or who not in S.cast or who in S.rides or to in action.WALLED or o["events"] or a.get("kept"):
        return False
    wide, tall = action.size(to)[0] * o["size"], action.size(to)[2] * o["size"]
    (x, y), n = o["at"][:2], end - t
    if PULLS_BACK.search(str(S.shot.get("deed") or "")) and tall > .5:
        k = action._side(S, who, x)
        near, turn = (x + k * (wide / 2 + .34), y - .12), action._yaw((x + k, y), (x, y), 62)
        action._path(S, who, near, turn, t, t + min(.3, n * .15), .2)
        at, off, z = t + n * .34, t + n * .34 + .16, min(1.15, tall * .5)
        hand = "L" if k > 0 else "R"                                # the one on our side
        edge = x + k * wide * .36
        S.hand(who, hand, (t + .05, action._b(.2 if hand == "L" else -.2, -.35, 1.0)), (at - .05, action._w(edge + k * .1, y - .16, z)), (at, action._w(edge + k * .08, y - .16, z)), (off, dict(action._w(near[0] + k * .62, near[1] - .4, 1.62), swing=1)), (S.n, action._w(near[0] + k * .62, near[1] - .4, 1.58)))
        S.beats(who)["lean"] = [[t, 0], [at, .2], [off, -.3], [S.n, -.2]]
        S.go(who, [[at, *near, turn], [off + .1, near[0] + k * .3, near[1], turn], [S.n, near[0] + k * .3, near[1], turn]])
        S.cast[who]["then"] = ["shocked", round(at, 3)]
        S.look(who, (0, [edge, y, z]), (off + .4, "camera"))
        S.touch(at - .02, who, hand, to, at=(edge + k * .08, y - .16, z))
        S.see += [(x - k * wide / 2, y, .1), (x, y, tall), (near[0] + k * .9, near[1], 1.6)]
        return True
    if S.wall and S.wall["kind"] == "door" and a["do"] in ("push", "drag", "pull", "put", "hug", "carry") and wide > .5 and WONT_FIT.search(told_):
        S.wall["open"] = 95
        x, y = S.wall["x"], action.WALL_Y - .12 - min(.5, wide * .36)
        k = -1 if S.wall["x"] >= 0 else 1
        o["at"] = [x, round(y, 3), 0]
        near, turn = (x + k * (wide / 2 + .3), y - .42), action._yaw((x + k * .9, y - .42), (x, y), 112)
        S.beats(who).pop("root", None)
        rows, lean, u, hands = [[0, *near, turn]], [[0, .1]], t + .25, {"L": [], "R": []}
        while u < S.n - .25:                                        # again and again, and it only shakes
            rows += [[round(u, 3), near[0] + k * .14, near[1] - .05, turn], [round(u + .14, 3), near[0] - k * .06, near[1] + .05, turn], [round(u + .34, 3), near[0], near[1], turn]]
            lean += [[round(u, 3), -.05], [round(u + .14, 3), .4], [round(u + .34, 3), .15]]
            S.event(to, round(u + .14, 3), "hit", way=-k)
            u += .6
        S.go(who, rows)
        S.beats(who)["lean"] = lean
        z = min(1.15, tall * .5)
        for s, dz in (("R", .12), ("L", -.1)):
            S.hand(who, s, (0, action._w(x + k * wide * .33, y - .3 + (.1 if s == "L" else -.05), z + dz)), (S.n, action._w(x + k * wide * .33, y - .3 + (.1 if s == "L" else -.05), z + dz)))
        S.touch(min(S.n - .05, t + .4), who, "R", to, at=(x + k * wide * .33, y - .35, z + .12))
        S.look(who, (0, [x, y, 1.3]), (S.n * .6, "camera"))
        S.shake = True
        S.see += [(x - .75, action.WALL_Y, 2.1), (x + .75, action.WALL_Y, .1), (near[0] + k * .35, near[1], 1.7)]
        return True
    if a["do"] in ("drag", "pull", "push", "carry") and .7 < tall and wide < 1.6 and IN_ARMS.search(f"{S.shot.get('deed') or ''} {S.shot.get('touch') or ''}"):
        k = -1 if (S.wall or {"x": 1})["x"] < x else 1              # to the door, or across the picture
        go = min(.85, .45 * n)
        x0 = x - k * go / 2
        y = min(y, .1)
        o["at"] = [round(x0, 3), round(y, 3), o["at"][2]]
        gap = min(wide * .3, .36) + (.1 if S.cast[who].get("wraps") else 0)
        here, turn = (x0 - k * gap, y - .1), k * 52
        S.beats(who).pop("root", None)
        rows, lean, steps = [[0, *here, turn]], [], max(2, int((S.n - .15) / .32))
        for i in range(steps + 1):                                  # tiny steps, rocking from foot to foot
            u = .1 + (S.n - .15) * i / steps
            rows.append([round(u, 3), round(here[0] + k * go * i / steps, 3), here[1], turn + (7 if i % 2 else -7)])
            lean.append([round(u, 3), -.14 if i % 2 else -.06])
        S.go(who, rows)
        S.beats(who)["lean"] = lean
        for s, dy, z in (("R", -.26, .82), ("L", .22, 1.05)) if k > 0 else (("L", -.26, .82), ("R", .22, 1.05)):      # one arm round the front of it, one behind
            S.hand(who, s, *((0 if i == 0 else S.n, action._w(x0 + k * (.1 + go * i), y + dy, z)) for i in (0, 1)))
        S.event(to, .1, "with", by=who)
        S.touch(S.n * .5, who, "both", to, on=None, at=(x0 + k * (.1 + go * .5), y - .2, .9))
        S.look(who, (0, "camera"))
        S.see += [(x0 + k * (go + wide / 2), y, tall), (here[0] - k * .45, y, .05)]
        return True
    return False


def hand_from_hole(S, order, shot):
    """Up in the hole with something in one hand, the other one free: she points down at what the sentence says, or holds the thing out over it. She sat there with both arms round the suitcase three times
    (cartoon 87, shots 16, 17 and 19). And the basement gets no second hole in its floor."""
    from builder import action, aimed, events
    up = [w for w in getattr(S, "up", []) if w in S.cast]
    if not shot.get("overhead") or not up:
        return
    hole = S.objects.get("hole")
    if hole:
        del S.objects["hole"]
        order["objects"] = [o for o in order.get("objects") or [] if o is not hole]
    who, deed = shot.get("doer") if shot.get("doer") in up else up[0], str(shot.get("deed") or "")
    held = next((o for o in S.objects.values() if any(e["do"] == "held" and e.get("by") == who for e in o["events"])), None)
    points = aimed.POINTS.search(deed) or re.search(r"\bjabs? (?:his|her|a) finger\b", deed, re.I)
    gives = held and re.search(rf"\b(?:holds?|stretch\w*|dangles?|swings?|lowers?) (?:out )?(?:the |her |his )?(?:\w+ )?{re.escape(held['kind'])}\b.*\b(?:out|over|above|down)\b", deed, re.I)
    if not (points or gives):
        return
    x, y = S.cast[who]["beats"]["root"][0][1], events.HOLE_UP[0]
    spots = [(p["kind"], [*p["at"][:2], action.size(p["kind"])[2] * p.get("size", 1) * .7]) for p in [*S.objects.values(), *order["props"]] if p is not held]
    folk = [(w, [*S.at(w)[:2], 1.3]) for w in S.cast if w not in up]
    goal = next((at for k, at in [*folk, *spots] if re.search(rf"\b{re.escape(k)}\b", deed, re.I)), None) or (folk[0][1] if folk else [x, -.3, 1.0])
    side = -1 if goal[0] < x - .05 else 1                           # the free hand is the one on its side
    free, full = ("R", "L") if side < 0 else ("L", "R")
    c, n = S.cast[who], S.n
    for s in "LR":
        S.beats(who).pop(s, None)
    c["does"], c["legs_up"] = "stand", True
    seat = S.beats(who)["seat"]
    seat["at"] = [seat["at"][0], round(seat["at"][1] - .04, 3), round(seat["at"][2] - .14, 3)]      # further out, so that the arm is seen
    if held:
        for e in held["events"]:
            if e["do"] == "held" and e.get("by") == who:
                e.update(hand=full if points else free, mode="up", off_by=[0, 0, -.34])
    if points:
        top = (x + side * .26, y - .05, 2.62)
        d = [g - p for g, p in zip(goal, top)]
        far = math.sqrt(sum(v * v for v in d)) or 1
        out = [round(p + v / far * .6, 3) for p, v in zip(top, d)]
        back = [round(p + v / far * .3, 3) for p, v in zip(top, d)]
        rows, u = [(0, action._w(*back)), (min(.35, n * .25), dict(action._w(*out), swing=1))], min(.35, n * .25) + .3
        while u < n - .3 and re.search(r"\bjabs?\b", deed, re.I):
            rows += [(u, action._w(*back)), (u + .14, dict(action._w(*out), swing=1))]
            u += .5
        S.hand(who, free, *rows, (n, action._w(*out)))
        if held:
            S.hand(who, full, (0, action._w(x - side * .5, y - .12, 2.5)), (n, action._w(x - side * .5, y - .12, 2.5)))
    else:                                                           # from close to her, out and down over it
        S.hand(who, free, (0, action._w(x + side * .2, y - .1, 2.68)), (min(.6, n * .4), action._w(x + side * .5, y - .3, 2.42)), (n, action._w(x + side * .5, y - .3, 2.42)))
        S.see.append((x + side * .8, y - .3, 1.9))
    S.beats(who).pop("look", None)
    S.look(who, (0, goal))


def stays_in_it(S, order, shot):
    """A big thing that stood in this room a moment ago and that this picture needs is still there when the camera is on the wall. The christmas tree was gone as soon as the wall broke (cartoon 87, shots 10 to 12)."""
    from builder import action
    must = (shot.get("must") or {}).get("things") or []
    if not S.wall or shot.get("overhead"):
        return
    for w in shot.get("world") or []:
        k = w["kind"]
        if k not in must or k in S.objects or k in action.WALLED or k in action.VEHICLES or k == "hole" or w.get("held") or w.get("on") or action.size(k)[2] < .6 or any(p["kind"] == k for p in order["props"]):
            continue
        wide = action.size(k)[0] * (w.get("size") or 1)
        hole = S.objects.get("hole")
        taken = [S.wall["x"], *([hole["at"][0]] if hole else []), *(r[1] for c in S.cast.values() for r in ((c.get("beats") or {}).get("root") or [[0, *c["at"]]]))]
        left, right = min(taken) - .5 - wide / 2, max(taken) + .5 + wide / 2
        if S.wall["kind"] == "wall" and hole:
            left, right = min(left, hole["at"][0] - .42 * hole["size"] - wide * .4), max(right, hole["at"][0] + .42 * hole["size"] + wide * .4)
        mid = sum(taken) / len(taken)
        x = left if abs(left - mid) <= abs(right - mid) else right
        o = S.objects[k] = {"kind": k, "at": [round(max(-2.3, min(2.3, x)), 3), .3, 0], "rot": [0, 0, 0], "size": w.get("size") or 1.0, "color": w.get("color") or "", "text": "", "events": []}
        order["objects"] = [*(order.get("objects") or []), o]
        S.see += [(x + (wide * .35 if x > mid else -wide * .35), .3, 1.0)]


AT_HOLE = re.compile(r"\b(?:turns?|snaps?|looks?|stares?|gapes?|spins?|whips?|glares?)\b.* (?:at|to|towards?) (?:the|her|his|your) (?:\w+ )?(?:hole|wall)\b", re.I)
SHOWERS = re.compile(r"\bshower(?:s|ing|ed)?\b(?! (?:curtain|cap|head|rod|door))", re.I)


def in_the_shower(x, place):
    """Who showers stands in the tub with the water coming down on them: he stood on the bath mat in the dry."""
    who = x.get("doer") or next((c["who"] for c in x["cast"]), None)
    c = next((c for c in x["cast"] if c["who"] == who), None)
    if place != "bathroom" or not c or not SHOWERS.search(told(x)) or any(a.get("who") == who and a["do"] in ("sit", "lie") for a in x.get("action") or []) or re.search(r"\b(?:after|out of|before) (?:the |a |his |her |your )?shower|\bwon't shower|\bno shower", told(x), re.I):
        return x
    return dict(x, showers=who, cast=[dict(q, spot="bathtub", **({"does": "stand", "next": None} if q["does"] in ("walk", "sit", "sleep") else {})) if q is c else q for q in x["cast"]])


HEAD_FIRST = re.compile(r"\bhead[- ]?first\b|\bheadbutt\w*|\bwith (?:his|her|your) (?:own )?(?:head|skull|forehead)\b|\bhead down\b|\blike a (?:\w+ )?(?:bull|ram)\b", re.I)
BAREHEADED = re.compile(r"\bbare[- ]?headed\b|\bhatless\b|\bwith no hat\b|\bwithout (?:the|a|his|her|your) (?:hat|helmet|bucket)\b|\bhat(?:'s| is) (?:gone|off)\b", re.I)
BY_CAR = re.compile(r"\b(?:car|truck|van|driv\w*|drove|wheel|engine|bus|taxi)\b", re.I)
LIFTED = re.compile(r"\b(?:chair|seat|spring|screw\w*|crank\w*|stool|rises?|rising|lift\w*)\b", re.I)
ONE_ARM = re.compile(r"\bhugs? (?:\w+ ){1,3}with one arm\b", re.I)
FALLS_APART = re.compile(r"\b(?:fell|falls?|falling|breaks?|broke|cracks?|comes?|came) (?:\w+ ){0,2}(?:to (?:\w+ )?pieces|apart|into pieces|in (?:two|half))\b", re.I)
ANOTHER = re.compile(r"\b(?:second|another|new|spare|one more|made two|made (?:\w+ )?more)\b", re.I)
GRIPS = re.compile(r"\b(?:shak|pull|tug|yank|grab|grip|feel|hold|clutch|twist)\w*\b", re.I)
COMES_DOWN = re.compile(r"\b(?:house|roof|building|ceiling|upstairs|home)\b(?: \w+){0,3} (?:lands?|falls?|collaps\w*|comes? down|crash\w*|drops?|caves? in)\b", re.I)
IN_RUINS = re.compile(r"\b(?:ruin\w*|rubble|collapsed|destroyed|wreck\w*)\b", re.I)


def head_first(x, place):
    """Somebody who goes at a door, a wall or the ceiling with the head does it with the head: a car nobody spoke of came through the living room, and a chair took him up to the ceiling he was to headbutt
    (cartoon 88, shots 7, 9 and 12)."""
    say, deed = x.get("say") or "", x.get("deed") or ""
    who = x.get("doer") or (x["cast"][0]["who"] if len(x["cast"]) == 1 else None)
    c = next((c for c in x["cast"] if c["who"] == who), None)
    hat = BAREHEADED.search(f"{say} {deed}") and next((w["kind"] for w in x.get("world") or [] if w.get("on") == who and w["kind"] != "notice"), None)
    if c and hat:                                                   # it is off already, and lies beside them: he had it on, and then in his hand (Connor on cartoon 88, shot 14)
        return dict(x, action=[a for a in x.get("action") or [] if not (a["do"] == "tear off" and a.get("what") == hat)], world=[dict(w, on=None, spot="floor") if w["kind"] == hat else w for w in x["world"]])
    if not c or not HEAD_FIRST.search(f"{say} {deed}"):
        return x
    acts = [dict(a) for a in x.get("action") or []]
    mine = [a for a in acts if a.get("who") == who and not a.get("kept")]
    up = next((a for a in mine if a["do"] in ("rise", "hit", "smash", "tap", "push", "poke", "touch") and re.search(r"\bceiling", f"{say} {deed}", re.I)), None)
    if up and not LIFTED.search(f"{say} {deed}"):
        seat = up.get("to") if up["do"] == "rise" else None
        new = seat and (any(w["kind"] == seat and w.get("new") for w in x["world"]) if x.get("world") is not None else True)
        return dict(x, butts=who, action=[a for a in acts if a is not up and not (a.get("who") == who and a["do"] == "sit")], cast=[dict(q, does="stand", next=None) if q is c else q for q in x["cast"]],
                    **({"things": [t for t in x["things"] if t["kind"] != seat], **({"world": [w for w in x["world"] if w["kind"] != seat]} if x.get("world") is not None else {})} if new else {}))
    through = next((a for a in mine if a["do"] in ("break through", "drive through") and a.get("to") in ("door", "wall")), None)
    if not through or through.get("what") and BY_CAR.search(say) or relations_inside(place) is False:
        return x
    ride = through.get("what")
    through["what"] = None
    return dict(x, rams=who, action=acts, things=[t for t in x["things"] if t["kind"] != ride or not ride], noises=[n for n in x.get("noises") or [] if not (ride and n[0] in ("engine", "car horn", "tires"))])


def relations_inside(place):
    from builder import relations
    return bool(relations.inside(place))


def rams(S, a, t, end, place):
    """Head down, arms back, straight into the door or the wall with the top of the head, seen from the side so that it's seen."""
    from builder import action
    who, x, far, door = a["who"], S.wall["x"], action.WALL_Y, a["to"] == "door"
    at = round(t + max(.6, min(end - t - .5, (end - t) * .5)), 3)
    k = -1 if S.at(who)[0] <= x else 1
    b = S.beats(who)
    for q in ("R", "L", "root", "lean", "look"):
        b.pop(q, None)
    S.go(who, [[0, x + k * .5, -.95, 180 + k * 20], [max(.05, at - .42), x + k * .45, -.9, 180 + k * 20], [at, x, far - .62, 180], [round(at + .1, 3), x, far - .5, 180], [min(S.n - .02, at + .42), x, far + .55, 180], [S.n, x, far + .7, 180]])
    b["lean"] = [[0, .1], [max(.04, round(at - .5, 3)), .25], [round(at - .2, 3), 1.05], [round(at + .2, 3), 1.05], [round(at + .5, 3), .3]]
    for s, q in (("R", -.34), ("L", .34)):                          # back along the sides, like wings
        S.hand(who, s, (max(0, at - .5), None), (round(at - .2, 3), action._b(q * 1.35, .3, .98)), (round(at + .2, 3), action._b(q * 1.35, .3, .98)), (S.n, None))
    S.look(who, (0, [x, far, 1.3]))
    S.cast[who].pop("next", None)
    if door:
        S.event("door", max(.02, at - .03), "hit", way=1)
        S.event("door", at, "break", way=-1)
    else:
        o = action._add(S, action._entry({}, "hole", place, spot="wall", size=action.HOLE * 1.15), {}, place)
        o["at"], o["rot"] = [round(x, 3), round(far - .056, 3), 1.0], [0, 0, 0]
        S.event("hole", at, "appear", way=1)
    S.wall["bright"] = True
    S.contacts.append({"t": at, "who": who, "with": "seat", "what": a["to"], "at": None, "own": True})
    S.shake, S.aslant = True, True
    for i, (w, c) in enumerate((w, c) for w, c in S.cast.items() if w != who):
        if "beats" not in c:
            c["at"], c["turn"], c["next"] = [round(x - k * (1.2 + .3 * i), 3), .1], k * 40, ["gasp", at]
            S.aslant = False
    S.see += [(x + k * 1.15, -.95, 2.1), (x + k * .5, -.95, .05), (x - k * .8, far, 2.1), (x, far, .05)]


def butts_ceiling(S, shot):
    """He jumps and hits the ceiling with the top of his head, again and again."""
    from builder import action, relations
    who = shot.get("butts")
    if who not in S.cast or not relations.inside(S.place) or {"seat", "ride"} & set(S.cast[who].get("beats") or {}):
        return
    x, y = S.at(who)
    b, n = S.beats(who), S.n
    hat = max([action.size(k)[2] * o.get("size", 1) + .06 for k, o in S.objects.items() if any(e["do"] == "worn" and e.get("by") == who and e.get("at") == "head" for e in o["events"])] or [0])
    high = round(max(.3, relations.CEILING - .02 - 1.76 * S.h(who) - hat), 3)
    for q in ("R", "L", "root", "lean", "look"):
        b.pop(q, None)
    S.go(who, [[0, x, y, 8], [n, x, y, 8]])
    rows, hits, t = [[0, 0, 0]], [], .3
    while t + .3 < n:
        rows += [[round(t, 3), 0, 0], [round(t + .2, 3), 0, high], [round(t + .27, 3), 0, high - .03], [round(t + .47, 3), 0, 0]]
        hits.append(round(t + .2, 3))
        t += .68
    b["dive"] = [*rows, [round(max(n, rows[-1][0]) + .1, 3), 0, 0]]
    for s, q in (("R", -1), ("L", 1)):                              # the fists down at the sides
        S.hand(who, s, (0, action._b(q * .36, -.06, .82)), (n, action._b(q * .36, -.06, .82)))
    for h in hits:
        S.stars.append({"t": h, "who": who})
        S.contacts.append({"t": h, "who": who, "with": "seat", "what": "wall", "at": None, "own": True})
    S.look(who, (0, [x, y - .8, 2.6]))
    S.cast[who]["does"], S.shake = "stand", True
    S.cast[who].pop("next", None)
    S.see = [*S.see, (x - .55, y, 3.3), (x + .55, y, 3.3), (x, y, .05)]


def grips_hat(S, shot):
    """Both hands on what sits on the own head, and it is shaken: he stood there with one hand at his ear (cartoon 88, shots 8 and 11)."""
    from builder import action
    who = shot.get("doer")
    deed = f"{shot.get('deed') or ''}"
    kind = next((k for k, o in S.objects.items() if any(e["do"] == "worn" and e.get("by") == who and e.get("at") == "head" and e["t"] <= .05 for e in o["events"])), None)
    if who not in S.cast or not kind or not GRIPS.search(deed) or kind not in deed.lower() and not re.search(r"\b(?:hat|helmet)\b", deed, re.I) or not re.search(r"\bboth (?:\w+ )?hands\b", f"{deed} {shot.get('touch') or ''}", re.I):      # not one hand that grabs the other (cartoon 57)
        return
    if any(a.get("who") == who and not a.get("kept") and a.get("to") not in (who, kind, None) or a.get("who") == who and a["do"] in ("tear off", "wrap") for a in shot.get("action") or []):
        return
    b, n = S.beats(who), S.n
    wide, high = action.size(kind)[0] * S.objects[kind].get("size", 1) / 2, action.size(kind)[2] * S.objects[kind].get("size", 1)
    z = 1.72 * S.h(who) + min(.22, high * .45)
    hard = bool(re.search(r"\b(?:shak|yank|tug|pull|twist)\w*", deed, re.I))
    for s, q in (("R", -1), ("L", 1)):
        b.pop(s, None)
        rows, t, i = [(.02, None), (.3, action._b(q * (wide + .05), -.17, z))], .45, 0
        while t < n:
            rows.append((round(t, 3), action._b(q * (wide + .05) + (.07 if i % 2 else -.07) * hard, -.17, z + (0 if hard else .05 * (i % 2)))))
            t, i = t + (.13 if hard else .35), i + 1
        S.hand(who, s, *rows)
    if hard:
        S.cast[who]["reel"] = [[0, 0], [.4, 0], *([round(.45 + .13 * i, 3), .11 if i % 2 else -.11] for i in range(max(1, int((n - .45) / .13))))]
    S.see.append((S.at(who)[0], S.at(who)[1], z + high * .7))


def held_shown(S, order, shot):
    """The thing somebody points at is held up towards the finger."""
    from builder import action
    who, by = shot.get("at_held"), shot.get("doer")
    if who not in S.cast or by not in S.cast or {"seat", "ride"} & set(S.cast[who].get("beats") or {}):
        return
    k, c = (1 if S.at(by)[0] > S.at(who)[0] else -1), S.cast[who]
    side = "L" if k > 0 else "R"
    kind = next(iter(c.get("holds") or {}), None) or S.has.get(who)
    if not kind:
        return
    if kind in (c.get("holds") or {}):
        c["holds"][kind] = side
    for e in (S.objects.get(kind) or {}).get("events") or []:
        if e["do"] == "held" and e.get("by") == who and e.get("hand") in ("R", "L"):
            e["hand"] = side
    S.beats(who).pop("R", None), S.beats(who).pop("L", None)
    S.hand(who, side, (0, action._b(k * .42, -.3, 1.42)), (S.n, action._b(k * .42, -.3, 1.42)))
    for s in "RL":
        for r in S.beats(by).get(s) or []:
            if r[1] and "w" in r[1]:
                r[1]["w"][2] = 1.2


def clear_of_heap(S, order, shot):
    """Outside, a heap as big as a house stands behind the people and the small things, not around them: the hat lay inside the rubble, and she came out of it (cartoon 88, shots 15 and 19). And a second one
    of something is whole."""
    from builder import action, relations
    for a in shot.get("action") or []:
        if a["do"] in ("put", "give", "offer", "pick up") and not a.get("kept") and ANOTHER.search(f"{shot.get('deed') or ''} {shot.get('say') or ''}") and (S.objects.get(a.get("what")) or {}).get("broken"):
            S.objects[a["what"]].pop("broken")
    if S.wall or relations.inside(S.place):
        return
    for k, o in S.objects.items():
        wide, deep, high, _ = (v * (o.get("size") or 1) for v in action.size(k))
        if o["events"] or k in action.VEHICLES or relations.seat(k) or high < 1 or deep < 1 or any(k in (a.get("what"), a.get("to")) for a in shot.get("action") or []) or re.search(rf"\b{re.escape(k.split()[-1])}\b", f"{shot.get('deed') or ''} {shot.get('touch') or ''}", re.I) and not re.search(rf"\b(?:on|before|in front of) the (?:\w+ )?{re.escape(k.split()[-1])}\b", f"{shot.get('touch') or ''}", re.I):
            continue
        spots = [r[1:3] for c in S.cast.values() for r in ((c.get("beats") or {}).get("root") or [[0, *c["at"]]])] + [q["at"][:2] for n, q in S.objects.items() if n != k and action.size(n)[2] * (q.get("size") or 1) < high]
        inside = [y for x, y in spots if abs(x - o["at"][0]) < wide / 2 + .15 and y > o["at"][1] - deep / 2 - .1]
        if inside:
            o["at"] = [o["at"][0], round(max(inside) + deep / 2 + .3, 3), o["at"][2]]


def off_the_couch(S, shot):
    """What was left standing in the room stands on free floor and not inside the couch or the coffee table (Connor on cartoon 88, shots 10 and 11: the chair in the couch)."""
    from builder import action
    if S.wall:
        return
    rooms = {k: (at, action.size(k)) for k, at in action.FURNITURE.get(S.place, {}).items() if k in ("couch", "table", "bed") and k not in S.objects}
    used = {a.get(k) for a in shot.get("action") or [] for k in ("what", "to")}
    hits = lambda x, y, w, d, at, s: abs(x - at[0]) < (w + s[0]) / 2 - .06 and abs(y - at[1]) < (d + s[1]) / 2 - .06      # noqa: E731
    for k, o in S.objects.items():
        wide, deep, high, _ = (v * (o.get("size") or 1) for v in action.size(k))
        if o["events"] or k in used or k in action.WALLED or high < .6 or (o.get("size") or 1) >= 2 or o.get("broken") and wide < 1 or o["at"][2] > .1 or o.get("taped") or o.get("over") or not any(hits(*o["at"][:2], wide, deep, *r) for r in rooms.values()):
            continue
        folk = [S.at(w) for w in S.cast]
        rest = [(q["at"], [v * (q.get("size") or 1) for v in action.size(n)]) for n, q in S.objects.items() if n != k and n not in action.WALLED and not any(e["do"] in ("held", "worn") for e in q["events"])]
        free = [(x, y) for x, y in ((-1.5, .1), (-1.45, -.5), (-1.75, -.9), (1.85, -.8), (1.5, -1.0)) if not any(hits(x, y, wide, deep, *r) for r in [*rooms.values(), *rest]) and not any(abs(x - a) < wide / 2 + .25 and abs(y - b) < deep / 2 + .25 for a, b in folk)]
        if free:
            o["at"] = [*free[0], o["at"][2]]
            if _called(k, shot.get("say") or ""):                   # the words are about it: in the picture, all the same
                S.see += [(free[0][0] - wide * .3, free[0][1], .1), (free[0][0] + wide / 2, free[0][1], high)]


def comes_down_here(scenes):
    """The house falls on him where he is, and the ruins are the next picture: it lay there in ruins already before it fell (cartoon 88, shot 13)."""
    out = [dict(s, shots=[under_it(head_first(x, s["place"])) for x in s["shots"]]) for s in scenes]
    for a, s in zip(out, out[1:]):
        x = s["shots"][0] if s["shots"] else None
        if x and len(s["shots"]) > 1 and a["shots"] and IN_RUINS.search(s["place"]) and not IN_RUINS.search(a["place"]) and relations_inside(a["place"]) and any(q["do"] == "land on" for q in x.get("action") or []) and COMES_DOWN.search(f"{x.get('say') or ''}. {x.get('deed') or ''}"):
            from builder import stage
            spots = stage.places()[a["place"]]["spots"]
            fits = lambda q: dict(q, spot=q["spot"] if q.get("spot") in spots else "middle")      # noqa: E731
            a["shots"].append(dict(x, cast=[fits(c) for c in x["cast"]], things=[fits(t) for t in x["things"]]))
            s["shots"] = s["shots"][1:]
    return out


STAYS_DOWN = re.compile(r"\b(?:stays? (?:put |right )?on the (?:floor|ground)|(?:has(?:n't| not)|does(?:n't| not)|won't) (?:even )?(?:move|moved|budge|budged|lift|come up)|not an inch)\b", re.I)
HEAVES = ("shake", "pull", "pick up", "drag", "touch", "feel")
AFTER_THEM = re.compile(r"\b(?:after|behind|follow(?:s|ing)?) (?:the |your |his |her )?\w+", re.I)
SHOWS_ARMS = re.compile(r"\b(?:flex\w*|muscles?|biceps|both arms (?:come |go |shoot |fly )?up|cheer\w*)\b", re.I)


def under_it(x):
    """A thing lands on somebody who lies on their back: they stay under it, in the next shots too. It fell out of the sky onto him twice (cartoon 89, shots 8 and 9)."""
    from builder import action
    text = f"{x.get('say') or ''}. {x.get('deed') or ''}. {x.get('touch') or ''}. {x.get('shows') or ''}"
    acts = [dict(a, flat=True) if a["do"] == "land on" and a.get("what") and not a.get("caps") and not a.get("flat") and FLAT_UNDER.search(text) and action.size(a["what"])[2] > .25 and action.size(a["what"])[1] > .1 else a for a in x.get("action") or []]
    return dict(x, action=acts) if any(a is not b for a, b in zip(acts, x.get("action") or [])) else x


DROPS_IT = re.compile(r"\b(?:out of (?:his|her|your) (?:hands?|arms)|(?:up )?in (?:his|her|your) (?:hands?|arms)\b.*\b(?:drops?|falls?|slips?|crashes))\b", re.I)
FLAT_UNDER = re.compile(r"(?<!\bit )\b(?:falls?|drops?|lies|lying) (?:\w+ ){0,2}on (?:your|his|her) back\b|\b(?:your|his|her) back on the (?:floor|ground)\b", re.I)


def _in_hands(S, kind, who):
    return any(e["do"] == "held" and e.get("by") == who and e["t"] <= .05 for e in (S.objects.get(kind) or {}).get("events") or [])


def _over_head(S, who, kind, till=None):
    """It's up there on both hands from the start, until `till`."""
    from builder import action
    w = max(.16, action.size(kind)[0] * S.objects[kind]["size"] * .4)
    for s, k in (("R", -1), ("L", 1)):
        rest = [r for r in S.beats(who).get(s) or [] if till is not None and r[0] > till]
        S.beats(who)[s] = []
        S.hand(who, s, (0, action._b(k * w, -.2, 1.9)), (round(till if till is not None else S.n, 3), action._b(k * w, -.2, 1.9)))
        S.beats(who)[s] += rest


def _forward(S, who, kind):
    """Both of them off the coffee table, towards us."""
    from builder import action
    o, table = S.objects[kind], action.FURNITURE.get(S.place, {}).get("table")
    if S.wall or not table or "table" in S.objects or o["at"][2] > .1 or abs(o["at"][0] - table[0]) > 1.1 or o["at"][1] < -.5:
        return
    dy = round(-.75 - o["at"][1], 3)
    o["at"][1] = -.75
    c, b = S.cast[who], S.beats(who)
    c["at"] = [c["at"][0], round(c["at"][1] + dy, 3)]
    for r in b.get("root") or []:
        r[2] = round(r[2] + dy, 3)
    for s in "RL":
        for r in b.get(s) or []:
            if r[1] and "w" in r[1]:
                r[1]["w"][1] = round(r[1]["w"][1] + dy, 3)
    for r in b.get("look") or []:
        if isinstance(r[1], list):
            r[1][1] = round(r[1][1] + dy, 3)
    for q in S.contacts:
        if q.get("what") == kind and q.get("at"):
            q["at"] = [q["at"][0], round(q["at"][1] + dy, 3), q["at"][2]]


def _on_the_chest(S, a):
    """On the back across the picture, the thing on the chest and both legs kicking: he lay on his belly, and one saw a head (shots 8 and 9)."""
    from builder import action
    who, kind = a["to"], a["what"]
    o, b, c = S.objects[kind], S.beats(who), S.cast[who]
    wide, deep, high, _ = (v * (o.get("size") or 1) for v in action.size(kind))
    x, y = round(max(-.3, min(.05, S.at(who)[0] + .3)), 3), -.8
    at = 0 if a.get("kept") else b["seat"]["t"] + .04
    up = [x - .42, y + .1]                                          # the chest: the head is on the left, the feet on the right
    if not a.get("kept"):
        _over_head(S, who, kind, max(.02, at - .04))
    b["root"] = [[0, x, y, 90]]
    b["seat"] = {"at": [x, y, .2], "kind": "stuck", "tip": -1.5, "t": b["seat"]["t"] if not a.get("kept") else 0, "quick": .2, "kicks": True}
    flat = min(wide, high) > deep * 1.3
    path = lambda t, px, py, z, r: [round(t, 3), round(px, 3), round(py, 3), round(z, 3), r]      # noqa: E731
    base = [up[0], up[1] + (-high * .5 if flat else 0), .42]
    rows = [] if a.get("kept") else [path(0, x, y - .2, 1.86, 0), path(max(.01, at), x, y - .2, 1.83, 0)]
    t, i = at + (.24 if rows else 0), 0
    while t < S.n + .2:
        rows.append(path(t, base[0], base[1], base[2] + (.07 if i % 2 else 0), .05 if i % 2 else 0))
        t, i = t + .17, i + 1
    o["events"] = [{"t": 0, "do": "drive", "sharp": True, "lean": -1.5 if flat else 0, "path": rows}]
    for s in "RL":
        b[s] = [r for r in b.get(s) or [] if not a.get("kept") and r[0] <= at] + [[round(at + .02, 3), None]] * (not a.get("kept"))
        t, i = at + .26 if not a.get("kept") else 0, s == "R"
        while t < S.n + .2:                                         # beats on it with both fists
            b[s].append([round(t, 3), action._w(up[0] + (.12 if s == "L" else -.2), y - .2, .78 if i % 2 else .98)])
            t, i = t + .2, i + 1
    b.pop("look", None), b.pop("lean", None)
    S.look(who, *([(0, "camera")] if a.get("kept") else [(0, [x, y - .5, 3.0]), (round(at + .3, 3), "camera")]))
    c.pop("next", None), c.pop("shift", None)
    c["does"] = "stand"
    S.above = .55
    S.see[:] = [(x - 1.2, y, .1), (x + .85, y, .1), (x, y, 1.1)] + ([] if a.get("kept") else [(x, y, 1.95 + high)])


def weighs(S, order, shot):
    """What is too heavy, stays so: it stands on the floor while somebody heaves at it, it's up there while the knees give way, and it comes down with them (cartoon 89, shots 4, 7, 8 and 12)."""
    from builder import action
    text = f"{shot.get('deed') or ''}. {shot.get('touch') or ''}. {shot.get('shows') or ''}"
    for a in shot.get("action") or []:
        kind, who = a.get("to") if a.get("to") in S.objects else a.get("what"), a.get("who")
        if a.get("kept") or a["do"] not in HEAVES or who not in S.cast or kind not in S.objects or kind in action.WALLED or not STAYS_DOWN.search(f"{a.get('ends') or ''}. {text}") or {"seat", "ride"} & set(S.cast[who].get("beats") or {}):
            continue
        o, b, c = S.objects[kind], S.beats(who), S.cast[who]
        wide, deep, high, _ = (v * (o.get("size") or 1) for v in action.size(kind))
        k = 1 if S.at(who)[0] <= o["at"][0] else -1                 # which way the thing is
        x, y = o["at"][0], min(o["at"][1], -.1)
        o.update(at=[x, y, 0], events=[])
        S.has = {w: v for w, v in S.has.items() if v != kind}
        (c.get("holds") or {}).pop(kind, None)
        for q in ("R", "L", "root", "lean", "look"):
            b.pop(q, None)
        c.pop("next", None), c.pop("was_next", None)
        c["does"] = "stand"
        px = round(x - k * (wide / 2 + .5), 3)
        S.go(who, [[0, px, y, k * 62], [S.n, px, y, k * 62]])
        t, i, lean = .1, 0, [[0, .3]]
        while t < S.n:                                              # back with all his weight, and again
            lean += [[round(t + .18, 3), .36], [round(t + .42, 3), -.3], [round(t + .7, 3), -.2]]
            t, i = t + .85, i + 1
        b["lean"] = lean
        grip = lambda s: action._w(x - k * wide * .12, y + (-.09 if (s == "R") == (k > 0) else .09), high + .04)      # noqa: E731
        for s in "RL":
            S.hand(who, s, (0, grip(s)), (S.n, grip(s)))
        S.look(who, (0, [x, y, high]), (round(S.n * .55, 3), "camera"))
        S.see += [(px - k * .35, y, 1.8 * S.h(who)), (x + k * wide / 2, y, .05)]
    who = shot.get("lifts")
    c = S.cast.get(who)
    kind = S.has.get(who)
    if c and kind in S.objects and _in_hands(S, kind, who) and not {"seat", "ride", "root"} & set(c.get("beats") or {}) and not any(a.get("who") == who and not a.get("kept") for a in shot.get("action") or []):
        if not any(r[1] and r[1].get("b", [0, 0, 0])[2] > 1.7 for r in (c.get("beats") or {}).get("R") or []):
            _over_head(S, who, kind)
        for e in S.objects[kind]["events"]:
            if e["do"] == "held":
                e.update(hand="both", mode="up", off_by=[0, 0, -.02])
        S.see.append((*S.at(who), 1.95 * S.h(who) + action.size(kind)[2] * S.objects[kind]["size"]))
    for a in shot.get("action") or []:
        if a["do"] == "land on" and a.get("flat") and a["to"] in S.cast and a["what"] in S.objects and "quick" in (S.beats(a["to"]).get("seat") or {}) and action.size(a["what"])[2] * action.size(a["what"])[0] <= action.BURIES:
            _on_the_chest(S, a)
        if a["do"] in ("poke", "tap", "touch") and not a.get("kept") and "tip" in str(a.get("ends")) and a.get("to") in S.objects and a.get("who") in S.cast:      # one finger, and over it goes (shot 14)
            o = S.objects[a["to"]]
            hits = [e for e in o["events"] if e["do"] == "hit"]
            if hits and not any(e["do"] == "tip" for e in o["events"]):
                last = hits[min(1, len(hits) - 1)]
                o["events"] = [e for e in o["events"] if e["t"] < last["t"]]
                S.event(a["to"], last["t"], "tip", way="front" if action.size(a["to"])[2] > 1.5 * action.size(a["to"])[1] else 1 if S.at(a["who"])[0] <= o["at"][0] else -1)
                _forward(S, a["who"], a["to"])
    for who, kind in (shot.get("lets_go") or {}).items():
        if kind not in S.objects:
            action._add(S, action._entry({}, kind, S.place, size=next((t["size"] for t in shot["things"] if t["kind"] == kind), None) or 1.0), {"middle": (0, -.1, 0)}, S.place)
            order["props"] = [p for p in order["props"] if p["kind"] != kind]
            order["objects"] = [*S.objects.values(), *S.loose]
        o, c = S.objects.get(kind), S.cast.get(who)
        if not o or not c or {"seat", "ride"} & set(c.get("beats") or {}):
            continue
        x, y = S.at(who)
        k = 1 if S.turn(who) >= 0 else -1
        at = round(min(S.n * .5, 1.1) + .1, 3)
        _, how, rest = action._grip(S, who, kind, "R")
        o["events"] = []
        S.event(kind, 0, "held", by=who, hand="both", **how)
        S.event(kind, at, "fly", to=[round(x + k * .95, 3), round(y - .35, 3), .25], secs=.26, arc=0, spin=.5, land=[round(x + k * 1.05, 3), round(y - .35, 3), .03], flat=0)
        for s in "RL":
            later = [r for r in S.beats(who).get(s) or [] if r[0] >= at - .12]
            S.beats(who)[s] = []
            S.hand(who, s, (0, action._b(*(rest.get(s) or ((-.3 if s == "R" else .3), -.4, .95)))), (round(at - .11, 3), action._b(*(rest.get(s) or ((-.3 if s == "R" else .3), -.4, .95)))))
            S.beats(who)[s] += [r for r in later if r[1] is not None]
        S.see.append((x + k * 1.35, y - .35, .05))


def bent_over(S, shot):
    """Whoever is bent in half stays so whatever they do next, and fits into the picture (cartoon 89, shots 13 to 21)."""
    from builder import action
    for who in shot.get("stoop") or {}:
        c = S.cast.get(who)
        b = (c or {}).get("beats") or {}
        if not c or {"seat", "ride"} & set(b) or not b.get("lean") or who in S.rides or who in S.floor:
            continue
        now = shot["stoop"][who] == "now"
        mine = [a for a in shot.get("action") or [] if a.get("who") == who and not a.get("kept")]
        if mine and not now and max(v for _, v in b["lean"]) < .5:
            b["lean"] = [[0, .8], [round(S.n / 2, 3), .86], [S.n, .8]]
        by = next((a["who"] for a in shot.get("action") or [] if a.get("to") == who and a.get("who") in S.cast and a["who"] != who and not a.get("kept")), None)
        if by and not now and not mine:                             # the back towards whoever pats it, and not the face into theirs
            k = -1 if S.at(by)[0] > S.at(who)[0] else 1
            x, y = S.at(who)
            x = round(x + k * .12, 3)
            S.go(who, [[0, x, y, k * 62], [S.n, x, y, k * 62]])
            for s, up in (("R", k > 0), ("L", k < 0)):
                b.pop(s, None)
                S.hand(who, s, (0, action._b((-.1 if s == "R" else .1), .29, .8) if not up else action._b((-.24 if s == "R" else .24), -.34, .74)))
        x, y = S.at(who)
        k = 1 if (b.get("root") or [[0, x, y, S.turn(who)]])[-1][3] >= 0 else -1
        if not mine and SHOWS_ARMS.search(f"{shot.get('deed') or ''}. {shot.get('shows') or ''}") and not now:      # both arms up, as bent as he is (shot 16)
            t = min(.45, S.n * .3)
            b["lean"] = [[0, 1.0], [round(t, 3), .9], [S.n, .95]]
            for s, q in (("R", -1), ("L", 1)):
                b.pop(s, None)
                rows, v, i = [(0, action._b(q * .2, -.3, .8)), (round(t, 3), action._b(q * .5, -.12, 1.62))], t + .3, 0
                while v < S.n:
                    rows.append((round(v, 3), action._b(q * (.42 if i % 2 == 0 else .52), -.12, 1.66 if i % 2 == 0 else 1.58)))
                    v, i = v + .3, i + 1
                S.hand(who, s, *rows)
            for r in b.get("root") or []:
                r[3] = k * 40
            S.see += [(x - .6, y, 1.6), (x + .6, y, 1.6)]
        ahead = next((w for w in S.cast if w != who and w not in S.rides and (S.cast[w].get("was") or S.cast[w]["does"]) in ("walk", "strut", "run") and AFTER_THEM.search(f"{shot.get('deed') or ''}. {shot.get('say') or ''}")), None)
        if ahead and not mine:                                      # she in front, he behind her, both on the move: she was gone behind him (shot 18)
            go = min(.5, S.n * .2)
            x0, x1 = -.75, .55
            c["at"], S.cast[ahead]["at"] = [x0, y], [x1, y]
            for w, a0 in ((who, x0), (ahead, x1)):
                S.beats(w).pop("root", None)
                S.go(w, [[0, round(a0 - go / 2, 3), y, 68], [S.n, round(a0 + go / 2, 3), y, 68]])
            S.cast[ahead].pop("shift", None)
            S.look(ahead, (0, [x1 + 3, y - .6, 1.5]))
            S.see[:] = [(x1 + .5, y, 1.8 * S.h(ahead)), (x1 + .5, y, .05), (x0 - .55, y, .05)]
            x, k = x0, 1
        S.see += [(round(x + k * 1.15, 3), y, 1.0)]


def at_boxes(S, order, shot):
    """A wall of boxes that somebody looks up at or points at is in the picture, and they face it (cartoon 89, shots 19 and 21)."""
    from builder import action
    pile = next((p for p in [*S.objects.values(), *order["props"]] if p["kind"] == "box wall"), None)
    deed = shot.get("deed") or ""
    if not pile or not re.search(r"\bbox", deed, re.I) or not S.cast:
        return
    who = shot.get("doer") if shot.get("doer") in S.cast else next(iter(S.cast))
    wide, _, high, _ = (v * (pile.get("size") or 1) for v in action.size("box wall"))
    px, py = pile["at"][:2]
    if shot.get("gazes_up") == who:
        pass
    elif LOOKS_AT_IT.search(deed) and not {"seat", "ride"} & set(S.cast[who].get("beats") or {}):
        k = 1 if px >= S.at(who)[0] else -1
        x, y = round(px - k * (wide / 2 + 1.0), 3), round(py - .25, 3)
        bent = who in (shot.get("stoop") or {})
        S.cast[who]["at"] = [x, y]
        S.beats(who).pop("look", None), S.beats(who).pop("root", None)
        S.go(who, [[0, x, y, k * 62], [S.n, x, y, k * 62]])
        if not bent:
            S.beats(who)["lean"] = [[0, 0], [round(min(.5, S.n * .3), 3), -.2], [S.n, -.24]]
        S.look(who, (0, [px, py - 1.0, .9]), (round(min(.6, S.n * .35), 3), [px, py - 1.0, 2.6]), (round(S.n * .72, 3), [px, py - 1.0, 3.0]), (round(S.n * .72 + .3, 3), "camera"))
        S.see += [(x - k * .5, y, 1.5), (x, y, .05)]
    elif POINTS_THERE.search(deed) and not {"seat", "ride"} & set(S.cast[who].get("beats") or {}):      # the arm on our side, straight over whoever stands in between
        x, y = S.at(who)
        k = 1 if px >= x else -1
        b = S.beats(who)
        for q in ("R", "L", "root", "look"):
            b.pop(q, None)
        S.cast[who].pop("next", None), S.cast[who].pop("was_next", None)
        S.cast[who]["does"] = "stand"
        S.go(who, [[0, x, y, k * 48], [S.n, x, y, k * 48]])
        s, t = ("R" if k > 0 else "L"), round(min(.4, S.n * .25), 3)
        S.hand(who, s, (.03, None), (t, action._w(x + k * .78, y - .3, 1.24)), (round(t + .15, 3), action._w(x + k * .74, y - .3, 1.2)), (S.n, action._w(x + k * .78, y - .3, 1.24)))
        S.look(who, (0, [px, py, 1.3]), (round(S.n * .6, 3), "camera"))
        S.see += [(x - k * .4, y, 1.75 * S.h(who)), (x, y, .05)]
    S.see += [(px - wide / 2, py, .05), (px + wide / 2, py, high + .05)]


POINTS_THERE = re.compile(r"\b(?:points?|waves? at|shows?|presents?)\b", re.I)
LOOKS_AT_IT = re.compile(r"\b(?:looks?|cranes?|stares?|gapes?|tilts?|gazes?)\b", re.I)
STAGGERS = re.compile(r"\b(?:stagger|sway|wobbl|reel|totter)\w*", re.I)
TURNS_OVER = re.compile(r"\b(?:turns?|flips?) (?:it|(?:the|his|her|your) (?:\w+ )?(\w+)) (?:\w+ side up|over|upside down|(?:on)?to (?:the|its) other side)\b", re.I)


def small_moves(S, order, shot):
    """The small moves a shot is about, done big enough to be seen: down on the knees after a moment on the feet, the head down at what is in the hands, a finger from the bed at the clock with the clock in
    the picture, a head shaken at a thing and not at us (cartoon 86, shots 3, 4, 5, 13 and 22)."""
    from builder import action, aimed
    bed_by_the_door(S, order, shot)
    runs_to_the_door(S, order, shot)
    hand_from_hole(S, order, shot)
    stays_in_it(S, order, shot)
    clear_of_heap(S, order, shot)
    weighs(S, order, shot)
    bent_over(S, shot)
    at_boxes(S, order, shot)
    held_shown(S, order, shot)
    off_the_couch(S, shot)
    grips_hat(S, shot)
    butts_ceiling(S, shot)
    if shot.get("sags"):                                            # the floor moves under him: the arms out to the sides, and he rocks. He stood there (cartoon 87, shot 12)
        w = "gus" if "gus" in S.cast else next(iter(S.cast), None)
        if w and w not in S.rides and not any(a.get("who") == w and not a.get("kept") for a in shot.get("action") or []):
            for s, k in (("R", -1), ("L", 1)):
                S.beats(w).pop(s, None)
                S.hand(w, s, *((round(i * .22, 3), dict(action._b(k * .78, -.12, 1.12 + (.2 if (i % 2) == (k > 0) else -.14)), swing=1)) for i in range(int(S.n / .22) + 2)))
            S.cast[w]["turn"] = 8
            S.beats(w)["lean"] = [[round(i * .3, 3), .2 if i % 2 else -.2] for i in range(int(S.n / .3) + 2)]
    hole = S.objects.get("hole")
    for w, c in S.cast.items() if hole and S.wall and AT_HOLE.search(str(shot.get("deed") or "")) else ():      # turned to it, and the eyes get there while we watch: she stood with her back to it (cartoon 87, shot 18)
        if w == (shot.get("doer") or w) and w not in S.rides and not {"root", "seat"} & set(c.get("beats") or {}) and not c.get("shift"):
            k, t = (1 if hole["at"][0] > S.at(w)[0] else -1), round(min(.6, S.n * .35), 3)
            c["turn"] = k * 58
            S.beats(w).pop("look", None)
            S.look(w, (0, "camera"), (t, [hole["at"][0], hole["at"][1], 1.45]))
            if c["does"] in ("head snap", "look around", "turn", "walk"):
                c["does"] = "stand"
    bed, pillow, abed = S.objects.get("bed"), S.objects.get("pillow"), [c for c in S.cast.values() if c.get("bed")]
    if bed and pillow and abed and not pillow["events"] and math.hypot(pillow["at"][0] - bed["at"][0], pillow["at"][1] - bed["at"][1]) < 1.1:      # at the head of the bed: his own stood on his belly (cartoon 86, shot 2)
        pillow["at"], pillow["size"] = [round(bed["at"][0] - .74, 3), round(bed["at"][1] + .12, 3), .56], max(1.35, pillow.get("size") or 1)
    if bed and len(S.cast) == 1 and abed and not S.cast[next(iter(S.cast))].get("awake") and [a["do"] for a in shot.get("action") or [] if not a.get("kept")] == ["lie"]:      # asleep: his face and the blanket, not the whole bed far away
        x, y = bed["at"][:2]
        S.see = [(x - 1.1, y, .5), (x + .25, y, .5), (x - .6, y, 1.35)]
    who = shot.get("doer") if shot.get("doer") in S.cast else next(iter(S.cast), None) if len(S.cast) == 1 else None
    if not who:
        return
    m = TURNS_OVER.search(f"{shot.get('say') or ''}. {shot.get('deed') or ''}")
    mine = next((o for o in S.objects.values() if m and o["kind"] not in ("paper", "notice") and (not m.group(1) or m.group(1).lower() in o["kind"]) and any(e["do"] == "held" and e.get("by") == who and e["t"] <= .05 for e in o["events"])), None)
    if mine:                                                        # seen before it's handed on (cartoon 86, shot 20: the turned pillow is the joke, and nobody turned it)
        mine["events"].append({"t": .12, "do": "over", "secs": round(max(.3, min(.6, S.n * .25)), 3)})
    c, deed, n = S.cast[who], str(shot.get("deed") or ""), S.n
    b = c.get("beats") or {}
    busy = any(a.get("who") == who and not a.get("kept") and a["do"] not in ("sit", "lie") for a in shot.get("action") or [])
    if c["does"] == "kneel" and not c.get("knelt") and not c.get("shift") and not busy and "root" not in b and TO_KNEES.search(deed):
        c["kneels_at"] = round(min(.9, n * .32), 3)
    spots = [*S.objects.values(), *order["props"]]
    m = DOWN_AT.search(deed)
    thing = m and (next((p for p in spots if _called(p["kind"], m.group(1))), None) or next(({"kind": k, "events": [{"do": "held", "by": who}]} for k in c.get("holds") or {} if _called(k, m.group(1))), None))
    if thing and not busy and who not in S.rides and not c.get("bed"):
        x, y = S.at(who)
        k = math.radians(c.get("turn") or 0)
        held = any(e["do"] == "held" and e.get("by") == who for e in thing.get("events") or [])
        low = [round(x + math.sin(k) * .5, 3), round(y - math.cos(k) * .5, 3), .75] if held else [*thing["at"][:2], thing["at"][2] + .1]
        t = round(min(.5, n * .25), 3)
        S.beats(who).pop("look", None)
        S.look(who, (0, "camera"), (t, low))
        S.beats(who)["lean"] = [[0, 0], [t, 0], [round(t + .16, 3), .16], [round(n, 3), .14]]
    if not (b.get("seat") and not busy):
        return
    at = aimed.POINTS.search(deed) and next((p for p in spots if p["kind"] not in ("bed", "couch", "chair") and not p.get("text") and re.search(rf"\bat (?:\w+ ){{0,2}}{re.escape(p['kind'])}\b", deed, re.I)), None)
    if at and not any(e["do"] == "held" for e in at.get("events") or []):
        if S.place == "living_room" and not S.wall and abs(at["at"][0] - 1.02) < .6 and abs(at["at"][1] + .07) < .45 and at["at"][2] < .1 and action.size(at["kind"])[2] * at.get("size", 1) < .9:      # on the table, not in it
            at["at"] = [.95, -.07, .39]
        x, y, z = *b["seat"]["at"][:2], b["seat"]["at"][2] + .72 * S.h(who)
        hi = action.size(at["kind"])[2] * at.get("size", 1) * .5
        d = [at["at"][0] - x, at["at"][1] - y, at["at"][2] + hi - z]
        far, side, t = math.sqrt(sum(v * v for v in d)) or 1, "L" if d[0] >= 0 else "R", round(min(.6, n * .3), 3)
        end = action._w(*(round(p + v / far * .66, 3) for p, v in zip((x + (.2 if side == "L" else -.2), y, z), d)))
        S.beats(who).pop(side, None)
        c["does"] = "stand"
        c.pop("next", None)
        S.hand(who, side, (round(t * .5, 3), None), (t, end), (n, end))
        S.beats(who).pop("look", None)
        S.look(who, (0, "camera"), (round(t * .6, 3), [at["at"][0], at["at"][1], at["at"][2] + hi]), (round(max(t + .5, n * .65), 3), "camera"))
        w = action.size(at["kind"])[0] * at.get("size", 1) / 2
        S.see += [(at["at"][0] - w, at["at"][1], at["at"][2]), (at["at"][0] + w, at["at"][1], at["at"][2] + hi * 2)]
    on = aimed.SHAKES.search(deed) and "shake head" in (c["does"], (c.get("next") or [None])[0], (c.get("was_next") or [None])[0], c.get("was")) or shot.get("shakes") == who
    at = on and next((p for p in spots if re.search(rf"\bhead (?:\w+ )?at (?:\w+ ){{0,2}}{re.escape(p['kind'])}\b", deed, re.I)), None)
    if at:                                                          # down at it first, and then no, no, no, with the hands on the bed
        sx, sy, sz = b["seat"]["at"]
        k = 1 if at["at"][0] >= sx else -1
        if abs(at["at"][0] - sx) < .5 and at["kind"] not in ("bed", "couch", "chair", "table") and not any(e["do"] == "held" for e in at.get("events") or []):      # beside them and not behind their back
            at["at"] = [round(sx + k * .62, 3), round(sy - .02, 3), at["at"][2]]
        c.update(does="shake head", hands_down=True)
        for q in ("next", "then"):
            c.pop(q, None)
        t = round(n * .36, 3)
        S.beats(who).pop("look", None)
        S.look(who, (0, [at["at"][0], at["at"][1] - .2, at["at"][2]]), (t, [sx + k * .7, sy - 1.3, .9]))
        S.beats(who)["lean"] = [[0, 0], [round(t * .6, 3), -.16], [round(n, 3), -.16]]
        S.see += [(at["at"][0] + k * .3, at["at"][1], at["at"][2] + .2)]


def in_the_bed(x, acts, world, pose, place):
    """Who sleeps where the bed stands lies in it, under the blanket with the face to us. He lay on his stomach halfway into the mattress with a hand out under the bed (cartoon 86, shot 2: Connor marked it)."""
    bed = next((t for t in x["things"] if t["kind"] == "bed"), None) or (world.get("bed") if (world.get("bed") or {}).get("place") == place else None)
    if not bed:
        return
    for c in x["cast"]:
        who = c["who"]
        if c["does"] == "sleep" and c["spot"] == bed["spot"] and not (c.get("next") or {}).get("does") and not any(who in (a.get("who"), a.get("to")) for a in acts) and (pose.get(who) or {}).get("to") in (None, "bed"):
            acts.append({"who": who, "do": "lie", "what": None, "to": "bed", "with": None, "ends": "", "text": "", "word": ""})


def knocks_on_top(S, a, t, end):
    """What is no higher than the hip is knocked on from above, on the knees behind it with the face to us: bent over a stool with yellow sparks under his chin he was being sick (story 94). True when it drew it."""
    from builder import action
    who, to = a["who"], a["to"]
    o = S.objects.get(to)
    if not o or to in action.WALLED or who in S.rides or S.has.get(who) or a.get("with") or o["at"][2] > .1 or o.get("broken") or "seat" in (S.cast[who].get("beats") or {}):
        return False
    w, d, h, _ = (v * (o.get("size") or 1) for v in action.size(to))
    if not .25 < h < 1.0 or w > 1.5:
        return False
    x, y = o["at"][:2]
    low, both, b = h < .62, a["do"] == "bang on", S.beats(who)
    for q in ("root", "R", "L", "lean", "look"):
        b.pop(q, None)
    at = [round(x, 3), round(y + d / 2 + .3, 3)]
    S.cast[who].update(at=at, turn=0, **({"does": "kneel", "knelt": True} if low else {"does": "stand"}))
    S.go(who, [[0, *at, 0], [S.n, *at, 0]])
    top, step, u, i = h + .05, .22 if both else .26, t + .2, 0
    rows = {"R": [(0, action._b(-.24, -.38, 1.3))], "L": [(0, action._b(.24, -.38, 1.3) if both else action._w(x + min(.3, w * .4), y + d * .3, top))]}
    while u < S.n - .05 and i < 24:
        s, q = ("R", -1) if i % 2 == 0 or not both else ("L", 1)
        up = action._w(x + q * min(.14, w * .25), y + .04, top + (.36 if both else .26))
        down = action._w(x + q * min(.14, w * .25), y, top)
        rows[s] += [(round(u - .09, 3), up), (round(u, 3), dict(down, swing=1)), (round(u + .05, 3), down), (round(u + .13, 3), up)]
        if i == 0:
            S.touch(u, who, s, to, at=down["w"])
        S.event(to, round(u, 3), "hit", way=1 if i % 2 else -1)
        u, i = u + step, i + 1
    if not both:
        rows["L"].append((S.n, rows["L"][0][1]))
    for s, r in rows.items():
        S.hand(who, s, *r)
    b["lean"] = [[0, .12], [S.n, .18]]
    S.look(who, (0, [x, y, h]), (round(S.n * .55, 3), "camera"))
    S.see += [(x - w / 2 - .2, y, .05), (x + w / 2 + .2, y, .05), (*at, (1.35 if low else 1.8) * S.h(who)), (x - .45, at[1], 1.4)]
    S.shake = S.shake or both
    return True


TO_THE_DOOR = re.compile(r"\b(?:to|at|toward\w*|for) (?:the|her|his|your) (?:\w+ )?door\b", re.I)


def runs_to_the_door(S, order, shot):
    """Who runs to the door gets there and stops at it. She ran past it and out of the picture (story 94)."""
    door = S.objects.get("door")
    if not door or not S.wall or S.wall["kind"] != "door" or not TO_THE_DOOR.search(f"{shot.get('say') or ''}. {shot.get('deed') or ''}"):
        return
    for who, c in S.cast.items():
        if c["does"] not in ("run", "walk") or {"root", "seat", "ride"} & set(c.get("beats") or {}) or c.get("shift") or who in S.rides or any(a.get("who") == who and not a.get("kept") for a in shot.get("action") or []):
            continue
        x, busy = S.wall["x"], [S.at(w)[0] for w in S.cast if w != who]
        k = 1 if not busy or min(busy) < x else -1                  # from the side where nobody is
        at = round(min(S.n * .6, .9 if c["does"] == "run" else 1.3), 3)
        c["does"] = "stand"
        c["at"] = [round(x + k * 1.35, 3), .1]
        S.go(who, [[0, x + k * 1.35, .1, -k * 72], [at, x + k * .5, .3, -k * 72], [round(at + .35, 3), x + k * .5, .3, -k * 40], [S.n, x + k * .5, .3, -k * 40]])      # nobody there, and back to us
        if isinstance(c.get("holds"), dict):                        # on our side of her
            c["holds"] = {q: ("L" if k > 0 else "R") if h in ("L", "R") else h for q, h in c["holds"].items()}
        S.look(who, (0, [x, .6, 1.3]), (round(at + .3, 3), "camera"))
        S.see += [(x + k * 1.6, .1, 1.75 * S.h(who)), (x + k * 1.3, .1, .05)]


# ------------------------------------------------------------------------------------------ one thing in another, and one look of it at a time
SHUTS = r"(?:shut|clos|lock|trap|stuff|cram|slam|zip|seal|jam)\w*"
STAYS_PUT = {"table", "couch", "bed", "door", "window", "wall", "fridge", "tree", "house", "tv", "stool", "chair", "sign", "box", "parcel", "car", "truck"}      # those have rules of their own


def one_look(x, world, place):
    """The suitcase that hops is the suitcase he shut: learned as a drawing of its own, it stood next to the plain one for the rest of cartoon 97. Whichever this shot is planned with takes the other's place."""
    from builder import relations, stage
    if re.search(r"\b(?:another|other|second|two|new|both) (?:\w+ )?\w+\b", str(x.get("say") or ""), re.I):
        return x
    used = {n for n in (*(t["kind"] for t in x["things"]), *(a.get(k) for a in x.get("action") or [] for k in ("what", "to"))) if n}
    for look in [k for k in {*used, *world} if " " in str(k) and k in stage.learned("thing")]:
        plain = look.split()[-1]
        if plain in STAYS_PUT or relations.worn_on(look) or relations.worn_on(plain):
            continue
        if look in used and plain in used:                          # both in one shot: the special one is meant
            x = dict(x, things=[t for t in x["things"] if t["kind"] != plain or not any(q["kind"] == look for q in x["things"])],
                     **({"action": [{**a, **{k: look for k in ("what", "to") if a.get(k) == plain}} for a in x["action"]]} if x.get("action") else {}))
            x["things"] = [dict(t, kind=look) if t["kind"] == plain else t for t in x["things"]]
        here, other = (look, plain) if look in used else (plain, look) if plain in used else (look, plain)
        was = world.get(other)
        if was and was["place"] == place:
            world.pop(other)
            if here not in world:
                world[here] = dict(was, kind=here, size=1.0 if here == look else was["size"])
    return x


def shut_in(x, world, place, shut):
    """What is shut up in something is seen going in, and is out of the room from then on. "You trap it under the lid of a big old suitcase": the clock stood on the table till the end, beside "what clock?" (cartoon 97,
    shots 8 to 19). shut = {thing: what it's in}, kept from shot to shot."""
    text = f"{x.get('full') or x.get('deed') or ''}. {x.get('shows') or ''}. {x.get('deed') or ''}"
    acts = x.get("action") or []
    for k in [k for k in shut if k in world]:
        world.pop(k)
    for k in list(shut):
        name = re.escape(k.split()[-1])
        if any(k in (a.get("what"), a.get("to")) for a in acts) or any(c.get("holds") == k for c in x["cast"]) or re.search(rf"\b(?:tak|pull|lift|get|jump|fall|roll|fl)\w* (?:\w+ ){{0,4}}{name}\b.{{0,20}}\bout\b|\b{name} (?:\w+ ){{0,3}}(?:out of|falls out|jumps out)", text, re.I):
            shut.pop(k)
        elif any(t["kind"] == k for t in x["things"]):
            x = dict(x, things=[t for t in x["things"] if t["kind"] != k])
    going = {}
    for k, w in world.items():
        name = re.escape(k.split()[-1])
        if k in shut or k in STAYS_PUT or w["place"] != place or not re.search(rf"\b{SHUTS} (?:the |a |his |her |your |that )?(?:\w+ ){{0,2}}{name} (?:up |away )?(?:inside|in|into|under)\b|\b{name} (?:is )?(?:already |still |now |safely )*(?:shut |locked |trapped )?inside\b", text, re.I):
            continue
        to = next((a.get("to") for a in acts if a.get("to") not in (None, k, *stage_people()) and a["to"] not in ("table", "couch", "bed", "door")), None)
        if to:
            going[k] = to
    if going:
        shut.update(going)
        x = dict(x, goes_in={k: to for k, to in going.items()}, things=[t for t in x["things"] if t["kind"] not in going])
    return x


def stage_people():
    from builder import stage
    return stage._people()


def goes_in(S, shot):
    """It is in the hand at first, and the hand that comes down on the lid takes it in."""
    from builder import action
    for kind, to in (shot.get("goes_in") or {}).items():
        o, c = S.objects.get(kind), S.objects.get(to)
        who = next((a["who"] for a in shot.get("action") or [] if a.get("to") == to and a.get("who") in S.cast and not a.get("kept")), None)
        if not o or not c:
            continue
        high, mine = action.size(to)[2] * c["size"], action.size(kind)
        spot = [c["at"][0], c["at"][1] + .02, round(c["at"][2] + max(.02, (high - mine[2] * o["size"]) / 2) + (mine[2] * o["size"] / 2 if mine[3] == 0 else 0), 3)]
        b = S.beats(who) if who else {}
        row = [r for r in b.get("R") or [] if r[1] and "w" in r[1]]
        if not row:
            o["events"], o["at"] = [], spot
            continue
        o["size"] = round(min(o["size"], .8 * high / mine[2], .9 * action.size(to)[0] * c["size"] / mine[0]), 3)
        t, rest = row[0][0], action._grip(S, who, kind, "R")
        extra = dict(rest[1])
        start = next((r[0] for r in b["R"] if r[1] is None), 0)
        top, late = c["at"][2] + high, round(min(t + .35, (t + S.n) / 2), 3)
        over = lambda z: {"w": [round(c["at"][0] - .08, 3), round(c["at"][1] - .12, 3), round(top + z, 3)]}      # held up over it, and down      # noqa: E731
        tall = mine[2] * o["size"]
        b["R"] = [[0, action._b(*rest[2]["R"])], [start, action._b(*rest[2]["R"])], [t, over(.1 + tall)], [round(t + .15, 3), over(.1 + tall)], [late, over(.0)], *(r for r in b["R"] if r[0] > late)]
        o["events"] = []
        S.event(kind, 0, "held", by=who, hand="R", **extra)
        above = [spot[0], spot[1], round(top + .06 + (tall / 2 if mine[3] == 0 else 0), 3)]      # its face to us while it goes in
        for i in range(9):
            q = i / 8
            S.event(kind, t if not i else t + .15 + (late - t - .15) * q, "rest", at=[spot[0], spot[1], round(above[2] + (spot[2] - above[2]) * q, 3)], rot=[0, 0, 0])
        S.see += [(c["at"][0] + k * action.size(to)[0] * c["size"] / 2, c["at"][1], .05) for k in (-1, 1)]


WALKS_TO = re.compile(r"\b(?:sleepwalk|walk|shuffl|creep|march|stomp|stagger|stumbl|tiptoe|sneak)\w* (?:\w+ ){0,2}towards? (?:the|his|her|your|that) (?:\w+ ){0,3}?(\w+)", re.I)


def minded(S):
    """What nobody touches and this shot is still about: looked at on purpose, or walked up to. The suitcase that hops at him was moved out of the way, half out of the picture (cartoon 97, shots 9 to 13)."""
    m = WALKS_TO.search(S.shot.get("deed") or "")
    return {c["at_thing"] for c in S.shot.get("cast") or [] if c.get("at_thing")} | {k for k in S.objects if m and k.split()[-1] == m.group(1).lower()}


def walks_up_to(S, order, shot):
    """Towards the thing it says, and not past the camera: he sleepwalked away from the suitcase he was about to fall on (cartoon 97, shot 13)."""
    m = WALKS_TO.search(shot.get("deed") or "")
    who = shot.get("doer") if shot.get("doer") in S.cast else next(iter(S.cast), None)
    c = S.cast.get(who)
    if not m or not c or not ("walk" in c["does"] or c["does"] in ("sneak", "shuffle", "strut")) or {"root", "seat", "ride"} & set(c.get("beats") or {}) or c.get("shift") or any(a.get("who") == who and not a.get("kept") for a in shot.get("action") or []):
        return
    o = next((o for o in [*S.objects.values(), *order["props"]] if o["kind"].split()[-1] == m.group(1).lower() and o["at"][2] < .2 and o["at"][1] < .9), None)
    if not o:
        return
    from builder import action
    (ox, oy), wide = o["at"][:2], action.size(o["kind"])[0] * o.get("size", 1) / 2
    k = -1 if S.at(who)[0] <= ox + .2 else 1                         # the side he comes from
    ox = o["at"][0] = -k * .45
    far, near, y = ox + k * (wide + 1.5), ox + k * (wide + .55), round(oy + .05, 3)
    zombie = "zombie" in c["does"] or re.search(r"\bsleepwalk|arms? (?:\w+ )?(?:stretched )?out\b", f"{shot.get('deed') or ''} {shot.get('say') or ''}", re.I)
    S.go(who, [[0, far, y, -k * 62], [round(S.n * .8, 3), near, y, -k * 62], [S.n, near, y, -k * 62]])
    if zombie and not c.get("holds"):
        for s, q in (("R", -1), ("L", 1)):
            S.hand(who, s, *((t, action._b(q * .17, -.62, z)) for t, z in ((0, 1.36), (S.n * .25, 1.3), (S.n * .5, 1.38), (S.n * .75, 1.3), (S.n, 1.36))))
    S.look(who, (0, [ox, oy, .8]))
    S.see += [(far, y, 1.8 * S.h(who)), (ox - k * wide, oy, .05), (ox - k * wide, oy, action.size(o["kind"])[2] * o.get("size", 1))]


BED_SIZE = 1.15


def one_bed(scenes):
    """A place has one bed, where it was the last time and no longer than a person and a bit: it was shoved out three metres long, and then there were two of them on the lawn (cartoon 92, shots 10 to 20)."""
    spots = {}
    for s in scenes:
        for x in s["shots"]:
            beds = [t for t in x["things"] if t["kind"] == "bed"]
            if not beds:
                continue
            moved = any("bed" in (a.get("to"), a.get("what")) and a["do"] in ("push", "drag", "pull", "put", "throw", "carry", "pick up") for a in x.get("action") or [])
            lies = any(c["spot"] == beds[0]["spot"] and c["does"] in ("sleep", "sit") for c in x["cast"])
            if s["place"] not in spots or moved or lies or relations_inside(s["place"]):      # in a room the plan says where: kept at the back wall it was gone as soon as the shot had a door (cartoon 86, shots 10 to 15)
                spots[s["place"]] = beds[0]["spot"]
            one = dict(beds[0], spot=spots[s["place"]], size=min(BED_SIZE, beds[0].get("size") or 1))
            x["things"] = [t if t["kind"] != "bed" else one for t in x["things"] if t["kind"] != "bed" or t is beds[0]]
    return scenes


def bed_by_the_door(S, order, shot):
    """Who is thrown out of the door lands beside the bed on the lawn: it stands clear of the way, and the picture has the near end of it in."""
    bed = next((p for p in [*S.objects.values(), *order["props"]] if p["kind"] == "bed"), None)
    if not bed or S.place != "street" or any("bed" in (a.get("to"), a.get("what")) for a in shot.get("action") or []):
        return
    bed["behind"] = True
    if not S.wall or S.wall["kind"] != "door":
        size = bed.get("size") or 1
        bed["at"] = [round(.35 + sum(S.at(w)[0] for w in S.cast) / max(1, len(S.cast)), 3), round(max([S.at(w)[1] for w in S.cast], default=0) + .55 + .5 * size, 3), 0]
        S.see += [(bed["at"][0] - .8, bed["at"][1], .9), (bed["at"][0] + .8, bed["at"][1], .5)]
        return
    bed["at"] = [round(S.wall["x"] + 1.3 + 1.03 * (bed.get("size") or 1), 3), .2, 0]
    S.see.append((S.wall["x"] + 1.75, .2, .5))


HEADBOARD = re.compile(r"\b(?:bang|knock|hit|crack|smack|bump|slam|drop)\w* (?:\w+ ){0,8}headboard\b", re.I)
BANGS_HEAD = re.compile(r"\b(?:crack|hit|bang|bump|knock|smack|whack|slam)\w* (?:the (?:top|back|side) of )?(?:his|her|your) (?:own )?(?:head|skull|forehead) (?:right |hard |straight )?(?:on|against|into|at)\b", re.I)
DROPS_FLAT = re.compile(r"\b(?:drops?|falls?|goes|went|lands?|knocked) (?:\w+ ){0,2}(?:flat|down|over|out cold|backwards?)\b|\blies flat\b", re.I)
UNDER_IT = re.compile(r"\b(?:asleep|sleep\w*|snor\w*|naps?|blankets?|covers|tucks?|tucked|(?:closed|shut) eyes|eyes (?:\w+ )?(?:closed|shut))\b", re.I)


def on_top_of_bed(S, a):
    """Somebody who lies down while we watch stands first and lies on it then, and whose head hits the headboard lies on it too: he was under the blanket from the first picture (cartoon 92, shots 8 and 9)."""
    from builder import action
    who, deed = a["who"], str(S.shot.get("deed") or "")
    if S.shot.get("doer") != who or UNDER_IT.search(f"{S.shot.get('say') or ''} {deed}") or action._abed(S):
        return False
    return bool(HEADBOARD.search(deed) or not any(c["who"] == who and c["does"] == "sleep" for c in S.shot["cast"]) and not a.get("kept") and S.n > 1.2 and re.search(r"\b(?:lies?|lays?|lowers?|flops?|drops?|collapses?|sinks?) (?:\w+ ){0,2}(?:down|back|on|onto)\b", deed, re.I))


def on_headboard(S, a, t, end):
    """Lies there with the head up, lets it drop back, and it knocks against the headboard, which shakes."""
    from builder import action
    who, bed = a["who"], S.objects["bed"]
    if not HEADBOARD.search(str(S.shot.get("deed") or "")):
        return
    b, s, (x, y) = S.beats(who), bed.get("size", 1), bed["at"][:2]
    b["seat"]["at"][0], b["seat"]["t"] = round(x - .98 * s + 1.02 * S.h(who), 3), 0
    at = round(max(.45, min(S.n - .5, action._word(S, a, t, end - .4) or S.n * .45)), 3)
    b["lean"] = [[0, .5], [round(at - .22, 3), .62], [at, -.02], [round(at + .12, 3), .12], [round(at + .26, 3), 0], [S.n, 0]]
    S.event("bed", at, "hit", way=-1)
    S.cast[who]["then"] = ["angry" if "angry" in str(S.cast[who].get("then")) else "shocked", at]
    S.contacts.append({"t": at, "who": who, "with": "seat", "what": "bed", "at": None, "own": True})
    S.shake = True
    S.see[:] = [(x - 1.1 * s, y, .1), (x - 1.1 * s, y, 1.35), (b["seat"]["at"][0] + .5, y, .4)]


def bangs_head(S, a, t, end):
    """Comes up from underneath, and the head goes against it; then down flat on the back if the words say so. He only leaned at the cupboard with a fist (cartoon 92, shot 1)."""
    from builder import action
    who, to = a["who"], a["to"]
    if to not in S.objects or to in action.WALLED or who in S.rides or not BANGS_HEAD.search(str(S.shot.get("deed") or "")) or action.size(to)[2] * S.objects[to].get("size", 1) < 1.1:
        return False
    mark, half = action._surface(S, to, None, S.place)
    k = action._side(S, who, mark[0])
    at = round(max(.45, min(S.n * .5, action._word(S, a, t, end - .9) or S.n * .3)), 3)
    x, y = round(mark[0] + k * (half * .5 + .3), 3), round(mark[1] - .2, 3)
    turn, b = -k * 72, S.beats(who)
    for q in ("R", "L", "lean", "look", "root", "seat"):
        b.pop(q, None)
    S.cast[who].pop("next", None)
    b["root"] = [[0, round(x + k * .12, 3), y, turn], [round(at - .2, 3), round(x + k * .12, 3), y, turn], [at, x, y, turn], [round(at + .12, 3), round(x + k * .1, 3), y, turn], [S.n, round(x + k * .1, 3), y, turn]]
    b["lean"] = [[0, .95], [round(at - .22, 3), 1.02], [at, .3], [round(at + .12, 3), -.1], [round(at + .5, 3), -.2], [S.n, -.2]]
    S.event(to, at, "hit", way=-k)
    S.contacts.append({"t": at, "who": who, "with": "seat", "what": to, "at": None, "own": True})
    S.cast[who]["then"] = ["shocked", at]
    S.shake = True
    if DROPS_FLAT.search(f"{S.shot.get('say') or ''}. {S.shot.get('full') or ''}. {S.shot.get('shows') or ''}") and S.n - at > .7:
        b["seat"] = {"at": [round(x + k * .5, 3), y - .1, .1], "kind": "tub", "flat": True, "t": round(at + .22, 3), "quick": .4}
        S.see += [(x + k * 1.5, y, .1)]
    for s, q in (("R", -1), ("L", 1)):                              # both hands up at the skull
        S.hand(who, s, (round(at + .05, 3), None), (round(at + .25, 3), action._b(q * .2, -.1, 1.5)), (S.n, action._b(q * .2, -.1, 1.5)))
    S.look(who, (0, [mark[0], mark[1], .8]), (at, "camera"))
    S.see += [(x, y, 1.8 * S.h(who)), (x, y, .05), (mark[0], mark[1], 1.8)]
    return True


def bedroom(made):
    """Where a bed stands it's a bedroom: one bed, nobody in the mattress, and no couch and coffee table right up against it (cartoon 86: two beds in shots 15 and 16, he stood in one in shot 22, and the sofa
    behind it was taken for another room)."""
    drawn = [p for p in made.get("objects") or [] if p["kind"] == "bed"]
    beds = [*drawn, *(p for p in made.get("props") or [] if p["kind"] == "bed")]
    if not beds:
        return
    one = beds[0]
    made["props"] = [p for p in made["props"] if p["kind"] != "bed" or p is one]
    s = one.get("size", 1)
    (x, y), wide, deep = one["at"][:2], 2.05 * s / 2, 1.0 * s / 2
    for c in made.get("cast") or []:
        if {"root", "seat", "ride"} & set(c.get("beats") or {}) or c["does"] in ("sleep", "fall", "carried", "fly", "sit") or any(c.get(k) for k in ("bed", "z", "on", "lift", "seat")) or len(c["at"]) > 2 and c["at"][2] > .1:
            continue
        if abs(c["at"][0] - x) < wide + .1 and abs(c["at"][1] - y) < deep + .12 and y - deep > -1.0:
            c["at"] = [c["at"][0], round(y - deep - .24, 3), *c["at"][2:]]
    if made.get("set") != "living_room" or made.get("wall"):
        return
    used = {p["kind"] for p in made.get("objects") or []} | {p["kind"] for p in made["props"]}
    sat = any(((c.get("beats") or {}).get("seat") or {}).get("at", [0, -9])[1] > .85 for c in made.get("cast") or [])
    on_table = any(.3 < p["at"][2] < .6 and math.hypot(p["at"][0] - 1.02, p["at"][1] + .07) < .6 for p in [*(made.get("objects") or []), *made["props"]] if len(p.get("at") or []) > 2 and not any(e["do"] == "held" for e in p.get("events") or []))
    gone = {k for k in ("couch", "table") if k not in used and not (k == "couch" and sat) and not (k == "table" and on_table)}
    made["without"] = sorted({*(made.get("without") or []), *gone})


def looks_up(S, order, shot):
    """Somebody small before something tall: seen from the side, the head tipped back. He faced us with his arms out (cartoon 82, shot 13)."""
    who = shot.get("gazes_up")
    c = S.cast.get(who)
    if not c or not LOOKS_UP.search(shot.get("deed") or "") or c.get("beats") or c.get("shift") or any(a.get("who") == who and not a.get("kept") for a in shot.get("action") or []):
        return
    rest = (shot["deed"])[LOOKS_UP.search(shot["deed"]).end():].lower()
    tall = next((p for p in [*S.objects.values(), *order["props"]] if _called(p["kind"], rest)), None)
    if not tall:
        return
    (x, y), tx = c["at"], tall["at"][0]
    k = 1 if tx >= x else -1
    if abs(tx - x) < .9:
        x = round(tx - k * .95, 3)
    c.update(at=[x, y], does="stand", turn=k * 62)
    c.pop("next", None)
    S.beats(who)["lean"] = [[0, 0], [round(min(.5, S.n * .3), 3), -.2], [round(S.n, 3), -.24]]
    S.look(who, (0, [tx, tall["at"][1], 1.5]), (round(min(.5, S.n * .3), 3), [tx, tall["at"][1], 3.4]))
    S.see += [(x - k * .4, y, 1.8), (x, y, .1), (tx + k * .3, tall["at"][1], 2.3)]


def out_of_wreck(x, pose):
    """"The wife stands facing him, the broken chair on the floor between them": she isn't in it any more (cartoon 81, shot 3)."""
    from builder import openhand
    for who, p in list(pose.items()):
        if (p.get("ends") == "in the wreck" or p.get("do") == "sit" and p.get("ends") == "breaks") and re.search(rf"\b(?:{openhand.NAMES.get(who, re.escape(who))}|{re.escape(who)})\b (?:\w+ )?(?:stands?|walks?|gets? up|jumps? up|storms?)\b", f"{x.get('shows') or ''}. {x.get('deed') or ''}", re.I):
            pose.pop(who)


def still_sat(scenes):
    """Who sat on the floor when the last shot ended sits there from the first picture. She stood up between two shots, only to sit down again (cartoon 81, shots 22 and 24)."""
    from builder import having
    for s in scenes:
        down = set()
        for x in s["shots"]:
            fell = {a["who"] for a in x.get("action") or [] if a["do"] == "fall onto" and a.get("to") == "floor"}
            for c in x["cast"]:
                end = (c.get("next") or {}).get("does")
                if c["does"] == "sit" and c["who"] in down and c.get("spot") not in ("couch", "bed"):
                    c["sat"] = True
                rests = c["does"] == "sit" and (not end or end in having.SITTING_STILL) or end == "sit"
                down = down | {c["who"]} if rests or c["who"] in fell or (end or c["does"]) in having.FALLEN else down - {c["who"]}
    return scenes


def falls_clear(S):
    """Who drops to the floor beside somebody who sits there has the floor to themselves: her legs went through his (cartoon 81, shot 20)."""
    for c in S.cast.values():
        if c.get("does") == "fall" and not c.get("z") and not c.get("on"):
            for w, o in S.cast.items():
                if o.get("does") == "sit" and not o.get("beats") and abs(o["at"][0] - c["at"][0]) < 1.7 and abs(o["at"][1] - c["at"][1]) < .8:
                    o["at"] = [round(c["at"][0] + 1.5, 3), o["at"][1]]
                    S.apart = [*getattr(S, "apart", ()), w]
                    S.see.append((o["at"][0] + .3, o["at"][1], 1.2))


LANDS = re.compile(r"\b(?:lands?|crash\w*|falls?|hits?|slams?|drops?|thuds?)\b", re.I)


def from_above(scenes):
    """Who went through the floor comes down from the ceiling in the next place. He stood there first, and then lay down (cartoon 81, shot 19)."""
    out, before = [], None
    for s in scenes:
        rows = []
        for x in s["shots"]:
            hit = before and any(a["do"] == "fall through" and not a.get("kept") for a in before.get("action") or []) and LANDS.search(f"{x.get('say') or ''}. {x.get('deed') or ''}")
            who = x.get("doer") if hit and x.get("doer") in {c["who"] for c in x["cast"]} & {c["who"] for c in before["cast"]} else None
            before = x
            rows.append(dict(x, drops_in=who) if who else x)
        out.append(dict(s, shots=rows))
    return out


def tilted(x, world, place):
    """A couch that is tipped up stands on one end, held by whoever did it, until it comes down. It floated level over his hands, and one shot later it was gone (cartoon 81, shots 11 to 13)."""
    acts = x.get("action") or []
    here = {c["who"] for c in x["cast"]}
    said = f"{x.get('say') or ''}. {x.get('deed') or ''}. {x.get('touch') or ''}"
    lift = next((a for a in acts if a["do"] in ("pick up", "push", "tip", "pull") and not a.get("kept") and "couch" in (a.get("what"), a.get("to")) and a.get("who") in here), None)
    if lift and place == "living_room" and TIPS.search(said) and not any(a["do"] == "land on" and a.get("what") == "couch" for a in acts):      # one that is dropped on somebody isn't
        world["couch"] = {**{"kind": "couch", "place": place, "spot": None, "size": 1.0, "color": "", "text": "", "on": None, "held": None, "state": "whole", "open": 0}, "tipped_by": lift["who"]}
        return dict(x, action=[a for a in acts if a is not lift], tipped={"who": lift["who"], "new": True}, things=[t for t in x["things"] if t["kind"] != "couch"], cast=[dict(c, does="stand", next=None, holds=None) if c["who"] == lift["who"] else c for c in x["cast"]])
    who = (world.get("couch") or {}).get("tipped_by")
    if not who:
        return x
    if world["couch"]["place"] != place or who not in here or any("couch" in (a.get("what"), a.get("to")) and not a.get("kept") for a in acts):
        world["couch"].pop("tipped_by", None)
        return x
    return dict(x, tipped={"who": who, "new": False}, things=[t for t in x["things"] if t["kind"] != "couch"])


def slips(x):
    """Marks who loses his feet on something wet."""
    who = x.get("doer")
    c = next((c for c in x["cast"] if c["who"] == who), None)
    if not c or not SLIPS.search(f"{x.get('say') or ''}. {x.get('deed') or ''}") or any(a.get("who") == who and not a.get("kept") and a["do"] not in ("fall onto",) for a in x.get("action") or []):
        return x
    return dict(x, slides_off=who, action=[a for a in x.get("action") or [] if a.get("who") != who], cast=[dict(c, does="fall", next=None) if c["who"] == who else c for c in x["cast"]])


def tipped_seen(S, order, shot):
    """The couch on one end with somebody under the high side of it, and the slip with both feet in the air."""
    from builder import action
    spec, off = shot.get("tipped"), shot.get("slides_off")
    if spec and spec["who"] in S.cast:
        who, x0, y = spec["who"], -1.25, .3
        if "couch" not in S.objects:
            action._add(S, action._entry({}, "couch", S.place), {}, S.place)
        o, half, high = S.objects["couch"], 1.0, 1.02
        order["without"] = sorted({*(order.get("without") or []), "couch", "table"})
        up = round(min(.9, S.n * .45), 3) if spec["new"] else 0
        def at(v):
            return [round(x0 + half * math.cos(v), 3), y, round(half * math.sin(v), 3), round(-v, 3)]
        end = lambda v: (x0 + 2 * half * math.cos(v), 2 * half * math.sin(v))      # noqa: E731    its high end
        steps = [(round(up * i / 6, 3), high * (.5 - .5 * math.cos(math.pi * i / 6))) for i in range(7)] if spec["new"] else [(0, high)]
        o.update(at=at(steps[0][1])[:3], events=[{"t": 0, "do": "drive", "lean": 0, "path": [*[[u, *at(v)] for u, v in steps], [round(S.n + .1, 3), *at(high)]]}])
        ex, ez = end(high)
        c = S.cast[who]
        for q in ("holds", "next", "shift"):
            c.pop(q, None)
        b = S.beats(who)
        for q in ("root", "seat", "R", "L"):
            b.pop(q, None)
        if who != off:
            b["root"] = [[u, round(end(v)[0] + .46, 3), y - .02, -64] for u, v in steps] + [[round(S.n + .1, 3), round(ex + .46, 3), y - .02, -64]]
            c.update(does="stand", at=b["root"][0][1:3])
            if spec["new"]:
                b["lean"] = [[0, .75], [round(up * .5, 3), .45], [up, .08], [round(S.n, 3), .08]]
            for s, j in (("R", 1), ("L", -1)):
                S.hand(who, s, *[(u, action._w(end(v)[0] - .02, y - .02 + j * .2, max(.12, end(v)[1] - .02))) for u, v in steps], (S.n, action._w(ex - .02, y - .02 + j * .2, ez - .02)))
            S.look(who, (0, [x0 + 1, y, .5]), (round(up + .05, 3), "camera"))
        else:
            c.update(at=[round(ex + .1, 3), -.45])
        S.see += [(x0 - .2, y, .1), (ex + .95, y, .1), (x0 + .3, y, 2.0), (ex + .5, y, 1.85)]
        S.contacts[:] = [q for q in S.contacts if q["who"] != who]
        if not any(q is o for q in order["objects"]):
            order["objects"] = [*S.objects.values(), *S.loose]
    if off in S.cast:                                               # both feet go, he hangs in the air for a blink, and lands on his back
        c = S.cast[off]
        x, y = c["at"][0] if spec else max(-.5, min(.3, c["at"][0])), min(c["at"][1], -.35)
        hit = round(max(.45, min(S.n - .35, S.n * .5)), 3)
        for q in ("next", "beats"):
            c.pop(q, None)
        c.update(at=[round(x, 3), round(y, 3)], turn=8, does="fall", down=False, late=round(max(0, hit - .35), 3), lift=0, then=["scream", round(hit - .3, 2)], rests=True)
        c["shift"] = [[0, .12, 0, 0], [round(hit - .32, 3), .05, 0, 0], [round(hit - .14, 3), 0, 0, .08], [hit, 0, 0, 0], [round(S.n + .1, 3), 0, 0, 0]]
        S.wet = getattr(S, "wet", []) + [{"kind": "splash", "at": [round(x + u * .5, 3), round(y - .1, 3), .05], "to": [round(x + u * 1.6, 3), round(y - .4, 3), .05], "start": hit, "last": .4, "n": 22, "up": .5, "fat": True, "color": "#5aa9e6"} for u in (-.5, .1, .6)]
        S.shake = True
        for p in order["props"]:
            if p["kind"] == "stain":
                p["at"] = [round(x, 3), round(y - .05, 3), p["at"][2]]
        S.see += [(x - 1.0, y, .05), (x + 1.0, y, .05), (x, y, 1.9)]
        S.keys.append(((x, y, .5), hit))
        S.contacts[:] = [q for q in S.contacts if q["who"] != off] + [{"t": round(min(S.n - .05, hit + .05), 3), "who": off, "with": "seat", "what": "floor", "at": None, "own": True}]
