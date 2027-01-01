"""The hands-on actions, each drawn alone: `python -m builder.tryout <folder> [names]`.

stock.py tries what a body does alone. This tries what hands do to a thing or to somebody: each action below is planned like a real shot
(stage.tidy, stage.order) in a room with nothing else in it and drawn at six moments, six actions to a sheet. Looking at the sheets says which
routines read with nothing in the way; what fails here fails in every story. No Claude calls; Blender has to be installed.

On 2026-12-30 these sheets showed about 60 of 70 reading at once; what didn't (handshake, drag, carry, a kissed sheet, shaking somebody) was put right
in moves.py, relations.py and action.py and drawn again.
`who`, `to` and `size` draw the same actions done by somebody else ("neighbor" to "gus", or a "big" brother)."""


def _act(who, do, what=None, to=None, with_=None, ends="", text=""):
    return {"who": who, "do": do, "what": what, "to": to, "with": with_, "ends": ends, "text": text, "word": ""}


def _two(who, to, size=""):
    return [{"who": who, "spot": "left", "does": "stand", "mood": "angry", "size": size}, {"who": to, "spot": "right", "does": "stand", "mood": "worried"}]


def _one(who, **more):
    return [{"who": who, "spot": "left", "does": "stand", "mood": "happy", **more}]


def _thing(kind, spot="right"):
    return [{"kind": kind, "spot": spot}]


def cases(who="gus", to="brother", size=""):
    """name: (place, the words, cast, things, action)"""
    return {
        "slap": ("living_room", "You slap your brother right across the face.", _two(who, to, size), [], _act(who, "slap", to=to)),
        "shake by the collar": ("living_room", "You grab your brother by the collar and shake him.", _two(who, to, size), [], dict(_act(who, "shake", to=to), part="collar")),
        "give parcel": ("living_room", "You hand the parcel over to your brother.", [dict(_two(who, to, size)[0], holds="parcel"), _two(who, to, size)[1]], [], _act(who, "give", "parcel", to)),
        "give money": ("living_room", "You hand the money over to your brother.", [dict(_two(who, to, size)[0], holds="money"), _two(who, to, size)[1]], [], _act(who, "give", "money", to)),
        "pick up parcel": ("living_room", "You pick the parcel up off the floor.", _one(who), _thing("parcel", "middle"), _act(who, "pick up", "parcel")),
        "pick up phone": ("living_room", "You pick your phone up off the floor.", _one(who), _thing("phone", "middle"), _act(who, "pick up", "phone")),
        "put bucket on head": ("living_room", "You put the bucket right on your brother's head.", [dict(_two(who, to, size)[0], holds="bucket"), _two(who, to, size)[1]], [], _act(who, "put", "bucket", to)),
        "put vase on table": ("living_room", "You put the vase down on the table.", _one(who, holds="vase"), [], _act(who, "put", "vase", "table")),
        "pat": ("living_room", "You pat your brother on the shoulder kindly.", _two(who, to, size), [], _act(who, "pat", to=to)),
        "clap on the shoulder": ("living_room", "You clap a hand on your brother's shoulder: no problem.", _two(who, to, size), [], dict(_act(who, "pat", to=to), part="arm")),
        "push": ("living_room", "You push your brother with both hands.", _two(who, to, size), [], _act(who, "push", to=to)),
        "drag": ("living_room", "You drag your brother along by the arm.", _two(who, to, size), [], _act(who, "drag", to=to)),
        "drag ankles": ("living_room", "You drag your brother off by the ankles.", _two(who, to, size), [], _act(who, "drag", to=to, ends="by the ankles")),
        "kick tv": ("living_room", "You kick the tv as hard as you can.", _one(who), _thing("tv"), _act(who, "kick", to="tv")),
        "throw slipper": ("living_room", "You throw the slipper at your brother's head.", [dict(_two(who, to, size)[0], holds="slipper"), _two(who, to, size)[1]], [], _act(who, "throw", "slipper", to)),
        "hit with pan": ("living_room", "You hit your brother with the frying pan.", [dict(_two(who, to, size)[0], holds="pan"), _two(who, to, size)[1]], [], _act(who, "hit", to=to, with_="pan")),
        "attach notice chest": ("living_room", "You slap a notice right on your brother's chest.", _two(who, to, size), [], _act(who, "attach", "notice", to, text="KEVIN")),
        "attach notice door": ("living_room", "You tape a notice right on the front door.", _one(who), [], _act(who, "attach", "notice", "door", text="KEEP OUT")),
        "hug": ("living_room", "You hug your brother with both arms.", _two(who, to, size), [], _act(who, "hug", to=to)),
        "hug leg": ("street", "The builder throws himself down and hugs your leg.", _two(who, to, size), [], dict(_act(who, "hug", to=to), part="knee")),
        "shake hands": ("living_room", "You shake hands with your brother on it.", _two(who, to, size), [], _act(who, "shake hands with", to=to)),
        "poke": ("living_room", "You poke your brother in the chest hard.", _two(who, to, size), [], _act(who, "poke", to=to)),
        "tap": ("living_room", "You tap your brother on the shoulder twice.", _two(who, to, size), [], _act(who, "tap", to=to)),
        "sit couch": ("living_room", "You sit down on the couch.", _one(who), [], _act(who, "sit", to="couch")),
        "pour bucket": ("living_room", "You pour the whole bucket over your brother's head.", [dict(_two(who, to, size)[0], holds="bucket"), _two(who, to, size)[1]], [], _act(who, "pour", "bucket", to)),
        "kiss": ("living_room", "You kiss your brother right on the cheek.", _two(who, to, size), [], _act(who, "kiss", to=to)),
        "kiss paper": ("living_room", "You kiss the paper in your hands.", _one(who, holds="paper"), [], _act(who, "kiss", to="paper")),
        "kiss paycheck": ("living_room", "You kiss the paycheck in your hands.", _one(who, holds="paper", text="PAYCHECK"), [], _act(who, "kiss", to="paper")),
        "knock on": ("street", "You knock on your own front door.", _one(who), [], _act(who, "knock on", to="door")),
        "bang on": ("street", "You bang on the front door with both fists.", _one(who), [], _act(who, "bang on", to="door")),
        "open door": ("living_room", "You pull the front door wide open.", _one(who), [], _act(who, "open", to="door")),
        "hold door open": ("street", "You hold the door open for your old neighbor.", _one(who), [], dict(_act(who, "open", to="door", ends="holds it open"), holds=True)),
        "flush toilet": ("bathroom", "You press the flush and the toilet roars.", _one(who), [], _act(who, "press", to="toilet")),
        "sit in car": ("street", "You get in the car and it drives off.", _one(who), _thing("car", "road left"), _act(who, "sit", to="car")),
        "press thermostat": ("living_room", "You press the button on the thermostat.", _one(who), _thing("thermostat"), _act(who, "press", to="thermostat")),
        "drop": ("living_room", "You drop the vase and it hits the floor.", _one(who, holds="vase"), [], _act(who, "drop", "vase")),
        "snap": ("living_room", "You snap the remote in two with your hands.", _one(who, holds="remote"), [], _act(who, "snap", "remote")),
        "hide": ("living_room", "You stuff the cookie up your own hoodie.", _one(who, holds="cookie"), [], _act(who, "hide", "cookie")),
        "lift": ("living_room", "You lift the parcel up over your head.", _one(who), _thing("parcel", "middle"), _act(who, "lift", to="parcel")),
        "shake": ("living_room", "You shake your brother with both hands.", _two(who, to, size), [], _act(who, "shake", to=to)),
        "tickle": ("living_room", "You tickle your brother with both hands.", _two(who, to, size), [], _act(who, "tickle", to=to)),
        "smash tv": ("living_room", "You smash the tv with the hammer.", _one(who, holds="hammer"), _thing("tv"), _act(who, "smash", to="tv", with_="hammer")),
        "offer": ("living_room", "You hold the parcel out to your brother.", [dict(_two(who, to, size)[0], holds="parcel"), _two(who, to, size)[1]], [], _act(who, "offer", "parcel", to)),
        "clutch": ("living_room", "You press the parcel to your chest.", _one(who, holds="parcel"), [], _act(who, "clutch", "parcel")),
        "carry": ("living_room", "You carry your brother across the living room.", _two(who, to, size), [], _act(who, "carry", to=to)),
        "get on": ("living_room", "You climb onto your brother's shoulders.", _two(who, to, size), [], _act(who, "get on", to=to)),
        "wrap": ("living_room", "You wrap the blanket around your brother.", _two(who, to, size), [], _act(who, "wrap", "blanket", to)),
        "unfold": ("living_room", "You unfold the paper and read it.", _one(who, holds="paper"), [], _act(who, "unfold", "paper")),
        "stroke": ("living_room", "You kneel down and stroke the cat.", _one(who), _thing("cat", "middle"), _act(who, "stroke", to="cat")),
        "eat": ("living_room", "You eat the whole cookie in one bite.", _one(who, holds="cookie"), [], _act(who, "eat", "cookie")),
        "scrub": ("living_room", "You scrub the tv clean with both hands.", _one(who), _thing("tv"), _act(who, "scrub", to="tv")),
        "search": ("living_room", "You search the couch with both hands.", _one(who), [], _act(who, "search", to="couch")),
        "wipe": ("living_room", "You wipe the tv with one long stroke.", _one(who), _thing("tv"), _act(who, "wipe", to="tv")),
        "feel forehead": ("living_room", "You feel your brother's forehead with a flat hand.", _two(who, to, size), [], dict(_act(who, "feel", to=to), part="forehead")),
        "close door": ("living_room", "You push the front door shut.", _one(who), [], _act(who, "close", to="door")),
        "slam door": ("living_room", "You slam the front door as hard as you can.", _one(who), [], _act(who, "slam", to="door")),
        "lie in bathtub": ("bathroom", "You lie down in the bathtub.", _one(who), [], _act(who, "lie", to="bathtub")),
        "lean on door": ("living_room", "You lean on the front door with one arm.", _one(who), [], _act(who, "lean on", to="door")),
        "hold on to": ("living_room", "You hang on to your brother's ankle.", _two(who, to, size), [], _act(who, "hold on to", to=to)),
        "rub": ("living_room", "You rub your own belly round and round.", _one(who), [], dict(_act(who, "rub", to=who), part="belly")),
        "scratch head, parcel in the hands": ("living_room", "You scratch your own head and think.", _one(who, holds="parcel"), [], dict(_act(who, "scratch", to=who), part="head")),
        "hand in own pocket, it buzzes": ("living_room", "You put your hand in your pocket and it buzzes.", _one(who), [], dict(_act(who, "feel", to=who), part="belly")),
        "wind toilet paper around oneself": ("living_room", "You wind yourself in toilet paper up to the eyes.", _one(who), [], _act(who, "wrap", "toilet paper", who)),
        "push palms down through the air": ("living_room", "You push both palms down through the air at the window: go back down!", _one(who), [], _act(who, "push", to="window")),
        "tap own chest": ("living_room", "You tap your own chest: me.", _one(who), [], dict(_act(who, "tap", to=who), part="chest")),
        "scratch": ("living_room", "You scratch your own head and think.", _one(who), [], dict(_act(who, "scratch", to=who), part="head")),
        "set thermostat": ("living_room", "You turn the thermostat up to ninety.", _one(who), _thing("thermostat"), _act(who, "set", to="thermostat", text="90")),
        "try door": ("street", "You rattle the handle and the door stays locked.", _one(who), [], _act(who, "try", to="door")),
        "stand on": ("living_room", "You climb up and stand on the table.", _one(who), [], _act(who, "stand on", to="table")),
        "hide behind": ("living_room", "You duck down and hide behind the couch.", _one(who), [], _act(who, "hide behind", to="couch")),
        "lay in bathtub": ("bathroom", "You lay your brother down in the bathtub.", _two(who, to, size), [], _act(who, "lay", "bathtub", to)),
        "plant": ("street", "You push a sign into your own lawn.", _one(who, holds="sign"), [], _act(who, "plant", "sign", text="FOR SALE")),
        "support": ("living_room", "You hold your brother up so he can walk.", _two(who, to, size), [], _act(who, "support", to=to)),
        "pile on": ("living_room", "You jump and land right on top of your brother.", _two(who, to, size), [], _act(who, "pile on", to=to)),
        "couch lands on": ("living_room", "A couch lands right on top of you.", _one(who), _thing("couch"), _act(None, "land on", "couch", who)),
        "parcel lands on": ("living_room", "A parcel lands right on your head.", _one(who), [], _act(None, "land on", "parcel", who)),
        "get stuck": ("living_room", "You get stuck halfway through the window.", _one(who), [], _act(who, "get stuck", to="window")),
        "lean out": ("street", "You lean out of the window and yell.", _one(who), [], _act(who, "lean out", to="window")),
        "open fridge": ("kitchen", "You pull the fridge door wide open.", _one(who), [], _act(who, "open fridge", to="fridge")),
        "explode": ("living_room", "The tv blows up right in front of you.", _one(who), _thing("tv"), _act(who, "explode", to="tv")),
        "break through": ("living_room", "You crash right through the front door.", _one(who), [], _act(who, "break through", to="door")),
        "run over": ("street", "A truck drives right over your foot.", _one(who), [], _act(None, "run over", "truck", who)),
    }


def sheets(folder, names=None, who="gus", to="brother", size="", shape=(216, 384), when=(.08, .28, .46, .64, .82, 1)):
    """Draws each action alone, a row of pictures each, six rows to a sheet. Returns (the sheets' paths, {name: what went wrong} for those that couldn't be planned or drawn)."""
    from pathlib import Path
    from PIL import Image, ImageDraw
    from builder import blender, stage
    folder, (w, h), all_ = Path(folder), shape, cases(who, to, size)
    names, shots, wrong = list(names or all_), [], {}
    for n in names:
        place, say, cast, things, act = all_[n]
        try:
            x = stage.tidy({"cast": cast, "things": things, "action": act if isinstance(act, list) else [act], "camera": {"shot": "medium", "move": "still", "on": None}, "say": say}, place)
            x["say"] = say
            shots.append(stage.order(x, place, True, max(3.0, len(say.split()) / 3.2), folder / "shots" / n.replace(" ", "_")))
        except Exception as e:      # one action that can't be planned mustn't stop the sheet
            shots.append(None)
            wrong[n] = f"couldn't be planned: {e!r}"[:200]
    clips = iter(blender.each([s for s in shots if s], lambda part: blender.run({"shots": part, "W": w, "H": h, "fps": 30, "engine": blender.engine(), "samples": 6, "bounces": 2, "only": list(when)}, blender.WORKER, 3000, strict=False)))
    out = []
    for k in range(0, len(names), 6):
        part = names[k:k + 6]
        im = Image.new("RGB", (w * len(when), h * len(part)))
        d = ImageDraw.Draw(im)
        for j, n in enumerate(part):
            s = shots[k + j]
            if s:
                c = next(clips)
                if not c["ok"]:
                    wrong[n] = f"couldn't be drawn: {c.get('error')}"[:200]
                for i in range(len(when)):
                    p = Path(s["out"]) / f"still{i}.jpg"
                    if p.exists():
                        im.paste(Image.open(p), (i * w, j * h))
            d.rectangle((0, j * h, w * 2, j * h + 14), fill="black")
            d.text((4, j * h + 1), n + (" FAILED" if n in wrong else ""), "yellow")
        out.append(folder / f"hands-{k // 6 + 1}.jpg")
        im.save(out[-1], quality=85)
    return out, wrong


if __name__ == "__main__":
    import sys
    paths, wrong = sheets(sys.argv[1] if len(sys.argv) > 1 else "tryout", sys.argv[2:] or None)
    for p in paths:
        print(p)
    for n, why in wrong.items():
        print(n, "|", why)
