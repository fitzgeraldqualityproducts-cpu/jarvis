"""Draws the cartoon in Blender (runs inside the blender environment, never inside Jarvis).

In: {"shots": [...], "W", "H", "fps", "engine": "eevee"|"cycles", "samples", "only": seconds or null}
Out: {"clips": [{"out", "ok", "error"?, "seconds"}]}
A shot: {"set", "seconds", "out": folder for the frames, "camera": {"shot","move","on"}, "cast": [{"who","at":[x,y],"turn",
"mood","does","mess":0-1}], "props": [{"kind","at":[x,y,z],...}], "mess": 0-1, "tint": "#hex", "night": bool, "seed"}.

Everything is built from simple shapes by this file: no downloaded models, so nothing here belongs to anyone else."""
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

MATS = {}


def rgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


def mat(color, rough=0.55, metal=0.0, glow=0.0, coat=0.0):
    key = (color, rough, metal, glow, coat)
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if glow:
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)        # only its own light, or warm lamps turn flames pink
        b.inputs["Emission Color"].default_value = rgb(color)
        b.inputs["Emission Strength"].default_value = glow
    MATS[key] = m
    return m


# ------------------------------------------------------------------------------------------ shapes
def _place(o, at, m, parent, rot):
    o.location = at
    o.rotation_euler = rot
    if m:
        o.data.materials.append(m)
    if parent:
        o.parent = parent
    return o


def box(size, at=(0, 0, 0), m=None, parent=None, rot=(0, 0, 0), bevel=0.03, seg=3):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments = min(bevel, min(size) * 0.49), seg
        bpy.ops.object.shade_smooth()
    return _place(o, at, m, parent, rot)


def ball(size, at=(0, 0, 0), m=None, parent=None, rot=(0, 0, 0), seg=40):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1)
    o = bpy.context.object
    o.scale = size if isinstance(size, (tuple, list)) else (size,) * 3
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.shade_smooth()
    return _place(o, at, m, parent, rot)


def tube(r, h, at=(0, 0, 0), m=None, parent=None, rot=(0, 0, 0), r2=None, bevel=0.02, seg=40):
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    o = bpy.context.object
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 3, "ANGLE"
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
    return _place(o, at, m, parent, rot)


def lathe(profile, at=(0, 0, 0), m=None, parent=None, rot=(0, 0, 0), seg=40, smooth=2):
    """A turned shape from [(radius, height)...]: bodies, bottles, lamps."""
    verts, faces, n = [], [], len(profile)
    for r, z in profile:
        verts += [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
    for j in range(n - 1):
        for i in range(seg):
            k = (i + 1) % seg
            faces.append((j * seg + i, j * seg + k, (j + 1) * seg + k, (j + 1) * seg + i))
    faces += [tuple(range(seg))[::-1], tuple((n - 1) * seg + i for i in range(seg))]
    me = bpy.data.meshes.new("l")
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new("l", me)
    bpy.context.collection.objects.link(o)
    for p in me.polygons:
        p.use_smooth = True
    if smooth:
        s = o.modifiers.new("s", "SUBSURF")
        s.levels = s.render_levels = smooth
    return _place(o, at, m, parent, rot)


def limb(length, r1, r2, m, parent, at=(0, 0, 0)):
    """A soft tapered limb hanging down from its joint."""
    p = [(0.01, r1 * 0.7), (r1 * 0.8, r1 * 0.45), (r1, 0), (r1 * 0.97, -length * 0.3), (r2, -length * 0.85), (r2 * 0.9, -length),
         (0.01, -length - r2 * 0.6)]
    return lathe(p, at, m, parent, smooth=1, seg=24)


def ribbon(points, r, m, parent=None):
    """A flat band through points, for straps and hoses."""
    c = bpy.data.curves.new("r", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution = "3D", r, 3
    sp = c.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for q, v in zip(sp.points, points):
        q.co = (*v, 1)
    sp.use_endpoint_u, sp.order_u = True, 3
    o = bpy.data.objects.new("r", c)
    bpy.context.collection.objects.link(o)
    return _place(o, (0, 0, 0), m, parent, (0, 0, 0))


def empty(at=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    o = bpy.data.objects.new("e", None)
    bpy.context.collection.objects.link(o)
    return _place(o, at, None, parent, rot)


def text(s, size, at, m, parent=None, rot=(math.pi / 2, 0, 0), depth=0.01):
    c = bpy.data.curves.new("t", "FONT")
    c.body, c.size, c.align_x, c.align_y, c.extrude = s, size, "CENTER", "CENTER", depth
    o = bpy.data.objects.new("t", c)
    bpy.context.collection.objects.link(o)
    return _place(o, at, m, parent, rot)


def key(o, what, t, value, axis=None):
    f = 1 + t * bpy.context.scene.render.fps
    cur = getattr(o, what)
    if axis is None:
        setattr(o, what, value)
        o.keyframe_insert(what, frame=f)
    else:
        cur[axis] = value
        o.keyframe_insert(what, index=axis, frame=f)


# ------------------------------------------------------------------------------------------ people
CAST = {
    # Gus, the star: a tall bean of a man with a tuft of orange hair, a big moustache, mustard shirt and suspenders
    "gus": {"skin": "#f0b48c", "top": "#f2b632", "legs": "#2f6f73", "shoes": "#f6f1e6", "hair": "#d9582b", "style": "tuft",
            "stache": True, "straps": "#8a3b2a", "height": 1.0, "belly": 1.0},
    "wife": {"skin": "#8d5a3b", "top": "#7a5bd0", "legs": "#33304f", "shoes": "#f3c64b", "hair": "#2a1b18", "style": "bun",
             "height": 0.97, "belly": 0.88},
    "neighbor": {"skin": "#f6cfae", "top": "#f08aa5", "legs": "#f08aa5", "shoes": "#ffffff", "hair": "#d8d6dc", "style": "curlers",
                 "height": 0.86, "belly": 1.08},
    "cop": {"skin": "#c98d63", "top": "#27407f", "legs": "#1d2c58", "shoes": "#15151c", "hair": "#1b1b22", "style": "cap",
            "height": 1.03, "belly": 1.05},
    "worker": {"skin": "#a86f48", "top": "#ef7a2d", "legs": "#3e4a59", "shoes": "#5a3b25", "hair": "#ffd23c", "style": "helmet",
               "height": 1.0, "belly": 1.05},
    "boss": {"skin": "#eab999", "top": "#3b3f4c", "legs": "#2b2e39", "shoes": "#111116", "hair": "#6f6f78", "style": "side",
             "height": 1.05, "belly": 1.2},
}
MOODS = {   # brow lift, brow tilt, eye open, mouth width, mouth open, mouth curve
    "neutral": (0, 0, 1, .10, .012, 0), "happy": (.02, -.12, 1, .15, .07, 1), "smug": (.02, .25, .6, .13, .012, 1),
    "worried": (.03, -.45, 1.08, .09, .03, -1), "shocked": (.045, -.2, 1.35, .085, .15, 0), "angry": (-.035, .5, .8, .13, .05, -1),
    "dead inside": (-.005, 0, .45, .11, .01, 0), "scream": (.045, -.35, 1.35, .15, .2, 0)}


class Person:
    """Joints are empties; actions turn them. Facing -Y (toward the camera)."""

    def __init__(self, spec):
        c = dict(CAST[spec["who"]], **(spec.get("look") or {}))
        self.spec, self.c = spec, c
        skin, top, legs = mat(c["skin"], .5), mat(c["top"], .75), mat(c["legs"], .8)
        self.root = empty((*spec.get("at", (0, 0)), spec.get("z", 0)), rot=(0, 0, math.radians(spec.get("turn", 0))))
        s = c["height"]
        self.root.scale = (s, s, s)
        self.hips = empty((0, 0, .62), self.root)
        b = c["belly"]
        lathe([(.02, -.10), (.17 * b, -.09), (.235 * b, .0), (.245 * b, .10), (.238 * b, .16)], (0, 0, 0), legs, self.hips)
        self.spine = empty((0, 0, .10), self.hips)
        lathe([(.2 * b, .0), (.252 * b, .03), (.25 * b, .16), (.225 * b, .34), (.19, .5), (.13, .585), (.02, .6)], (0, 0, 0), top, self.spine)
        if c.get("straps"):
            m = mat(c["straps"], .6)
            for x in (-1, 1):
                ribbon([(x * .11, y * math.sqrt(max(.0, rr * rr - .11 ** 2)) , z) for y, rr, z in
                        ((-1, .252 * b, .02), (-1, .262 * b, .1), (-1, .256 * b, .2), (-1, .236 * b, .32), (-1, .204, .47),
                         (-1, .168, .545), (0, .1, .592), (1, .168, .545), (1, .204, .47), (1, .236 * b, .32), (1, .256 * b, .2),
                         (1, .262 * b, .1), (1, .252 * b, .02))], .021, m, self.spine)
            tube(.253 * b, .05, (0, 0, .015), m, self.spine)
        self.neck = empty((0, 0, .56), self.spine)
        self._head(c, skin)
        self.arm, self.fore, self.hand, self.leg, self.shin = {}, {}, {}, {}, {}
        for side, x in (("L", 1), ("R", -1)):
            self.arm[side] = empty((x * .2, 0, .49), self.spine, (0, 0, 0))
            limb(.2, .078, .066, top, self.arm[side])
            limb(.27, .05, .048, skin, self.arm[side], (0, 0, -.02))
            self.fore[side] = empty((0, 0, -.28), self.arm[side])
            limb(.24, .05, .042, skin, self.fore[side])
            self.hand[side] = empty((0, 0, -.27), self.fore[side])
            ball((.062, .05, .072), (0, 0, -.03), skin, self.hand[side])
            ball((.02, .022, .045), (-x * .055, -.02, .0), skin, self.hand[side], (0, x * .5, 0))
            self.leg[side] = empty((x * .115, 0, -.04), self.hips)
            limb(.27, .098, .078, legs, self.leg[side])
            self.shin[side] = empty((0, 0, -.27), self.leg[side])
            limb(.24, .078, .066, legs, self.shin[side])
            shoe = mat(c["shoes"], .45)
            ball((.082, .14, .06), (0, -.05, -.265), shoe, self.shin[side])
            box((.15, .26, .03), (0, -.05, -.3), mat("#ffffff", .6), self.shin[side], bevel=.014)
        self.rest()

    def _head(self, c, skin):
        h = self.head = empty((0, 0, .0), self.neck)
        # a long egg, wider at the jaw
        lathe([(.02, -.03), (.13, -.02), (.205, .07), (.21, .17), (.185, .29), (.15, .38), (.08, .44), (.01, .455)], (0, 0, 0), skin, h)
        for x in (-1, 1):
            ball((.03, .045, .06), (x * .205, .01, .17), skin, h)
        ball((.05, .062, .05), (0, -.215, .165), mat(_warm(c["skin"]), .45), h)
        self.lid, self.eye, self.brow = {}, {}, {}
        for side, x in (("L", 1), ("R", -1)):
            e = self.eye[side] = empty((x * .075, -.158, .262), h)
            ball((.062, .042, .072), (0, 0, 0), mat("#ffffff", .25, coat=.6), e)
            self.lid[side] = empty((0, -.012, 0), e)
            ball((.026, .016, .034), (-x * .008, -.032, 0), mat("#17130f", .2, coat=1), self.lid[side])
            ball((.008, .006, .009), (-x * .008 + .009, -.047, .013), mat("#ffffff", .2, glow=1), self.lid[side])
            self.brow[side] = empty((x * .078, -.186, .356), h)
            box((.095, .026, .024), (0, 0, 0), mat(c["hair"] if c["style"] not in ("curlers", "helmet") else "#4a3a30", .8), self.brow[side], bevel=.011)
        self.mouth = empty((0, -.192, .062), h, (.12, 0, 0))
        self.inner = ball((1, .035, 1), (0, 0, 0), mat("#4a1218", .6), self.mouth)
        self.teeth = box((1, .02, .2), (0, -.028, .62), mat("#ffffff", .3), self.inner, bevel=0)
        hair = mat(c["hair"], .8)
        if c.get("stache"):
            for x in (-1, 1):
                ball((.082, .034, .034), (x * .062, -.218, .108), hair, h, (0, x * .32, x * .25))
        st = c["style"]
        if st == "tuft":
            for i, (x, y, z, r) in enumerate(((0, -.02, .5, .0), (-.045, .0, .485, -.5), (.045, .0, .485, .5), (.0, .05, .485, .1))):
                ball((.032, .032, .085), (x, y, z), hair, h, (.25, r, 0))
            for x in (-1, 1):
                ball((.035, .10, .07), (x * .178, .075, .235), hair, h)
        elif st == "bun":
            lathe([(.02, .47), (.10, .455), (.175, .385), (.215, .27), (.22, .16), (.20, .08)][::-1], (0, .035, .0), hair, h)
            ball(.095, (0, .06, .53), hair, h)
        elif st == "curlers":
            ball((.2, .19, .15), (0, .045, .35), hair, h)
            for x in (-.12, 0, .12):
                tube(.045, .11, (x, -.05, .47 - abs(x) * .5), mat("#ff5d8f", .5), h, (0, math.pi / 2, 0))
        elif st in ("cap", "helmet"):
            m = mat(c["top"] if st == "cap" else c["hair"], .4)
            lathe([(.205, .34), (.215, .40), (.18, .50), (.08, .545), (.01, .55)], (0, .01, 0), m, h)
            ball((.17, .13, .02), (0, -.17, .355), mat("#14141c", .3) if st == "cap" else m, h, (.15, 0, 0))
            if st == "cap":
                ball((.035, .015, .04), (0, -.2, .43), mat("#ffd54a", .25, .8), h)
        elif st == "side":
            for x in (-1, 1):
                ball((.045, .13, .09), (x * .18, .05, .27), hair, h)

    def rest(self):
        for side, x in (("L", 1), ("R", -1)):
            self.arm[side].rotation_euler = (0, -x * .22, 0)
            self.fore[side].rotation_euler = (-.25, 0, 0)

    def mood(self, name, t=0.0, over=.12):
        lift, tilt, eye, w, o, curve = MOODS.get(name, MOODS["neutral"])
        self.now = (w, o)
        for tt in ((t,) if t == 0 else (t, t + over)):
            last = tt != t or t == 0
            for side, x in (("L", 1), ("R", -1)):
                if last:
                    key(self.brow[side], "location", tt, .356 + lift, 2)
                    key(self.brow[side], "rotation_euler", tt, -x * tilt, 1)
                    key(self.eye[side], "scale", tt, eye, 2)
                else:
                    self.brow[side].keyframe_insert("location", index=2, frame=1 + tt * fps())
                    self.brow[side].keyframe_insert("rotation_euler", index=1, frame=1 + tt * fps())
                    self.eye[side].keyframe_insert("scale", index=2, frame=1 + tt * fps())
            if last:
                key(self.inner, "scale", tt, (w * .55, 1, max(.012, o * .55)))

    def talk(self, a, b, seed=1):
        r, t, (w, o) = random.Random(seed), a, self.now
        while t < b:
            k = r.choice((.03, .055, .085, .015, .07))
            key(self.inner, "scale", t, (w * .55 * r.uniform(.8, 1.1), 1, k))
            t += r.uniform(.07, .12)
        key(self.inner, "scale", b, (w * .55, 1, max(.012, o * .55)))

    def blink(self, seconds, seed=1):
        t = random.Random(seed).uniform(.4, 1.4)
        while t < seconds - .2:
            for side in "LR":
                e = self.eye[side]
                z = e.scale[2]
                for dt, v in ((0, 1), (.05, .08), (.11, 1)):
                    key(e, "scale", t + dt, v * max(z, .3), 2)
            t += 2.3


def _warm(h):
    c = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % (min(255, int(c[0] * 1.0)), int(c[1] * .84), int(c[2] * .80))


def fps():
    return bpy.context.scene.render.fps


def swing(o, axis, pairs):
    for t, v in pairs:
        key(o, "rotation_euler", t, v, axis)


def act(p, does, n):
    """One action over n seconds. Everything also breathes a little so nobody stands frozen."""
    A, F, S, H = p.arm, p.fore, p.spine, p.head
    t = 0.0
    while t <= n + .6:
        key(S, "scale", t, 1.0, 2)
        key(S, "scale", t + .3, 1.018, 2)
        t += .6
    x = {"L": 1, "R": -1}
    if does == "wave":
        swing(A["R"], 1, [(0, .22), (.2, 2.6)])
        swing(F["R"], 1, [(k * .16, (.5 if k % 2 else -.3)) for k in range(int(n / .16) + 1)])
    elif does in ("panic", "scream"):
        for s in "LR":
            swing(A[s], 1, [(0, -x[s] * .3), (.12, -x[s] * 2.5)] + [(.12 + k * .1, -x[s] * (2.5 + (.18 if k % 2 else -.18))) for k in range(1, int(n / .1))])
            swing(F[s], 1, [(0, 0), (.12, -x[s] * .3)])
        swing(H, 2, [(k * .12, .13 if k % 2 else -.13) for k in range(int(n / .12) + 1)])
    elif does == "pour":        # tips something held in the right hand forward
        swing(A["R"], 0, [(0, -.4), (.25, -1.75), (n, -1.7)])
        swing(F["R"], 0, [(0, -.3), (.25, -.15), (n, -.1)])
        swing(S, 0, [(0, 0), (.25, .12), (n, .16)])
    elif does == "hips":
        for s in "LR":
            A[s].rotation_euler = (.35, -x[s] * .95, 0)
            F[s].rotation_euler = (0, x[s] * 1.75, 0)
        swing(S, 0, [(0, 0), (.2, -.12), (n, -.1)])
    elif does == "hold":
        A["R"].rotation_euler = (-.75, .15, 0)
        F["R"].rotation_euler = (-1.15, 0, .3)
        swing(S, 1, [(0, -.04), (n / 2, .05), (n, -.03)])
    elif does == "stumble":
        swing(S, 1, [(0, 0), (.15, .28), (.45, -.2), (n, .05)])
        swing(S, 0, [(0, 0), (.2, .35), (n, .18)])
        swing(A["L"], 1, [(0, -.3), (.18, -1.9), (n, -1.2)])
        swing(A["R"], 0, [(0, -.75), (.18, -1.8), (n, -1.4)])
        F["R"].rotation_euler = (-.4, 0, 0)
    elif does == "swat":        # winds up, then swings down hard
        swing(A["R"], 0, [(0, -1.2), (.35, -3.0), (.5, -.9), (n, -.8)])
        swing(F["R"], 0, [(0, -.6), (.35, -.8), (.5, -.1), (n, -.15)])
        swing(S, 0, [(0, 0), (.35, -.2), (.5, .38), (n, .3)])
        swing(A["L"], 1, [(0, -.3), (.35, -1.1), (.5, -1.5), (n, -1.2)])
    elif does == "raise":       # holds something up, proud of it
        swing(A["R"], 0, [(0, -.3), (.2, -2.5), (n, -2.45)])
        swing(F["R"], 0, [(0, -.6), (.2, -.35), (n, -.3)])
        A["L"].rotation_euler, F["L"].rotation_euler = (.35, -.95, 0), (0, 1.75, 0)
    elif does == "point":
        swing(A["R"], 0, [(0, 0), (.15, -1.6), (n, -1.55)])
        F["R"].rotation_euler = (0, 0, 0)
    elif does == "walk" or does == "run":
        beat, reach = (.34, .55) if does == "walk" else (.2, .95)
        for s in "LR":
            pairs = [(k * beat, (reach if (k + (s == "L")) % 2 else -reach)) for k in range(int(n / beat) + 2)]
            swing(p.leg[s], 0, pairs)
            swing(p.shin[s], 0, [(t, .1 if v < 0 else .6) for t, v in pairs])
            swing(A[s], 0, [(t, -v * .8) for t, v in pairs])
        key(p.root, "location", 0, p.root.location[:])
        d = p.root.rotation_euler[2]
        go = (1.1 if does == "walk" else 2.4) * n
        key(p.root, "location", n, (p.root.location[0] + math.sin(d) * go, p.root.location[1] - math.cos(d) * go, p.root.location[2]))
    else:
        swing(S, 1, [(0, -.02), (n / 2, .03), (n, -.02)])
        swing(H, 1, [(0, .03), (n / 2, -.04), (n, .03)])


# ------------------------------------------------------------------------------------------ things
def bottle(at, parent=None, rot=(0, 0, 0), color="#1d4a2e", label="#f5ecd6"):
    e = empty(at, parent, rot)
    lathe([(.001, 0), (.042, 0), (.044, .02), (.044, .19), (.036, .225), (.016, .26), (.015, .32), (.019, .325), (.019, .345), (.001, .345)],
          (0, 0, 0), mat(color, .12, coat=1), e, smooth=1)
    tube(.0455, .085, (0, 0, .11), mat(label, .8), e, bevel=0)
    return e


def glass(at, parent=None, rot=(0, 0, 0), wine="#8c1026"):
    e = empty(at, parent, rot)
    tube(.036, .006, (0, 0, .003), mat("#e8f0f4", .08, coat=1), e, bevel=0)
    tube(.005, .09, (0, 0, .05), mat("#e8f0f4", .08, coat=1), e, bevel=0)
    lathe([(.004, .09), (.03, .105), (.042, .135), (.041, .165)], (0, 0, 0), mat(wine, .1, coat=1), e, smooth=1)
    lathe([(.042, .165), (.036, .2), (.034, .2), (.04, .165)], (0, 0, 0), mat("#e8f0f4", .08, coat=1), e, smooth=1)
    return e


def slipper(at, parent=None, rot=(0, 0, 0), color="#e2557b"):
    e = empty(at, parent, rot)
    ball((.062, .155, .018), (0, 0, 0), mat("#fff4e4", .9), e)
    ball((.066, .16, .014), (0, 0, -.014), mat("#5a3b46", .7), e)
    ball((.07, .085, .05), (0, -.07, .018), mat(color, .95), e)
    ball(.024, (0, -.09, .068), mat("#ffffff", .95), e)
    return e


def mosquito(at, parent=None, rot=(0, 0, 0), size=1.0, seconds=2.0, fly=False, to=None):
    """A mosquito that is far too pleased with itself."""
    e = empty(at, parent, rot)
    e.scale = (size,) * 3
    dark = mat("#4b3a63", .45)
    ball((.03, .07, .03), (0, .06, .0), dark, e, (.35, 0, 0)), ball((.034, .04, .036), (0, 0, .012), dark, e)
    ball(.032, (0, -.045, .024), dark, e)
    tube(.0055, .1, (0, -.115, -.003), mat("#e0567d", .4), e, (math.pi / 2 + .35, 0, 0), r2=.001, bevel=0)
    for x in (-1, 1):
        ball(.021, (x * .02, -.062, .045), mat("#ffffff", .2, coat=1), e), ball(.0085, (x * .017, -.081, .045), mat("#120e14", .2), e)
        box((.03, .008, .007), (x * .02, -.076, .068), dark, e, (0, -x * .4, 0), .003)
        w = empty((x * .014, .0, .045), e)
        ball((.075, .028, .003), (x * .075, .01, 0), mat("#d5ecff", .15, coat=1), w)
        swing(w, 1, [(k / 30, x * (.75 if k % 2 else -.35)) for k in range(int(seconds * 30) + 2)] if fly else [(0, -x * .5)])
        for y in (-.025, .0, .025):
            tube(.003, .075, (x * .035, y, -.03), dark, e, (0, x * -.65, 0), bevel=0, seg=8)
    if fly:
        a, b = Vector(at), Vector(to or at)
        for k in range(int(seconds * 10) + 1):
            u = k / max(1, seconds * 10)
            q = a.lerp(b, u) + Vector((.07 * math.sin(k * .9), .04 * math.cos(k * 1.3), .06 * math.sin(k * 1.7)))
            key(e, "location", k / 10, q)
    return e


def fire(at, size=1.0, seconds=2.0, seed=1, start=0.0):
    r = random.Random(seed)
    for i in range(9):
        x, h = r.uniform(-.16, .16) * size, r.uniform(.2, .5) * size
        for k, (c, g) in enumerate((("#ff5200", .8), ("#ffb400", 1.3))):
            f = 1 - .42 * k
            o = lathe([(.001, 0), (.055 * f, .03), (.075 * f, .12), (.045 * f, .24), (.001, .42 * f)], (at[0] + x, at[1] - k * .03 + r.uniform(-.04, .04), at[2] + r.uniform(0, .1) * size), mat(c, 1, glow=g), smooth=1, seg=16)
            if start:
                key(o, "scale", 0, (0, 0, 0)), key(o, "scale", start, (0, 0, 0))
            for j in range(int((seconds - start) / .1) + 2):
                t = start + .06 + j * .1
                key(o, "scale", t, (size * r.uniform(.85, 1.2), size * r.uniform(.85, 1.2), h / .42 * r.uniform(1.3, 2.1)))
                key(o, "rotation_euler", t, r.uniform(-.22, .22), 1)
    light("POINT", (at[0], at[1] - .4, at[2] + .4), 16 * size, "#ff8f3f", .3)


def splash(at, to, m, n=26, start=.0, last=.5, seed=3, size=(.012, .04)):
    r = random.Random(seed)
    for i in range(n):
        o = ball(r.uniform(*size), at, m, seg=14)
        t0 = start + last * i / n
        end = Vector(to) + Vector((r.uniform(-.13, .13), r.uniform(-.12, .12), 0))
        key(o, "scale", 0, (0, 0, 0)), key(o, "scale", max(0.001, t0), (0, 0, 0)), key(o, "scale", t0 + .04, (1, 1, 1))
        for k in range(7):
            u = k / 6
            p = Vector(at).lerp(end, u)
            p.z += .38 * math.sin(math.pi * u) * r.uniform(.8, 1.1)
            key(o, "location", t0 + u * .42, p)
        key(o, "scale", t0 + .43, (1, 1, .2)), key(o, "scale", t0 + .5, (0, 0, 0))


def stain(at, r, m, n=0.25, start=0, rot=(0, 0, 0), seed=5):
    rnd, e = random.Random(seed), empty(at, rot=rot)
    ball((r, r * .72, .006), (0, 0, 0), m, e)
    for _ in range(7):
        a, d = rnd.uniform(0, 6.28), rnd.uniform(.75, 1.25)
        ball((r * rnd.uniform(.12, .34), r * rnd.uniform(.1, .26), .006), (math.cos(a) * r * d, math.sin(a) * r * .72 * d, 0), m, e)
    key(e, "scale", 0, (0, 0, 0) if start else (1, 1, 1))
    if start:
        key(e, "scale", start, (0, 0, 0)), key(e, "scale", start + n, (1.08, 1.08, 1)), key(e, "scale", start + n + .1, (1, 1, 1))
    return e


def couch(at, turn=0, color="#f7f1e3", w=2.0):
    e, m = empty(at, rot=(0, 0, math.radians(turn))), mat(color, .85)
    box((w, .85, .26), (0, 0, .25), m, e, bevel=.07)
    for x in (-1, 1):
        box((w / 2 - .22, .66, .2), (x * (w / 4 - .1), -.07, .45), m, e, bevel=.085, seg=5)
        box((w / 2 - .22, .24, .52), (x * (w / 4 - .1), .27, .74), m, e, (-.14, 0, 0), .1, 5)
        box((.24, .9, .58), (x * (w / 2 - .06), 0, .36), m, e, bevel=.1, seg=5)
    box((w, .2, .82), (0, .36, .5), m, e, bevel=.08)
    for x in (-1, 1):
        for y in (-1, 1):
            tube(.03, .13, (x * (w / 2 - .12), y * .3, .065), mat("#3b2618", .5), e, r2=.022)
    return e


def lamp(at, on=True, falls=None):
    e = empty(at)
    if falls is not None:
        swing(e, 1, [(0, 0), (falls, 0), (falls + .12, .25), (falls + .4, 1.25), (falls + .5, 1.18), (falls + .58, 1.25)])
    tube(.16, .03, (0, 0, .015), mat("#2a2a30", .4), e)
    tube(.014, 1.5, (0, 0, .75), mat("#2a2a30", .4), e, bevel=0)
    tube(.24, .3, (0, 0, 1.56), mat("#ffd79a", .8, glow=2.2 if on else 0), e, r2=.15, bevel=.01)
    if on:
        light("POINT", (at[0], at[1], 1.5), 38, "#ffc27a", .16)
    return e


def plant(at):
    tube(.15, .28, (at[0], at[1], .14), mat("#c8643c", .7), r2=.19)
    r = random.Random(4)
    for i in range(11):
        a = i * 2.4
        ball((.07, .018, .27), (at[0] + math.cos(a) * .1, at[1] + math.sin(a) * .1, .5 + r.uniform(0, .2)), mat("#3f8a4b", .6), rot=(r.uniform(-.5, .5), .55 * math.cos(a), a))


def light(kind, at, power, color="#ffffff", size=1.0, look=None):
    d = bpy.data.lights.new("l", kind)
    d.energy, d.color = power, rgb(color)[:3]
    if kind == "AREA":
        d.size = size
    elif kind == "SUN":
        d.angle = size
    else:
        d.shadow_soft_size = size
    o = bpy.data.objects.new("l", d)
    bpy.context.collection.objects.link(o)
    o.location = at
    if look:
        o.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return o


def world(top, power):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = rgb(top), power


# ------------------------------------------------------------------------------------------ places
def living_room(shot):
    wall, trim = mat("#6fb7ac", .9), mat("#f4efe4", .7)
    box((7, 7, .1), (0, 0, -.05), mat("#c98f56", .5), bevel=0)
    for i in range(18):                                              # floor boards
        box((.012, 7, .004), (-3.5 + i * .4, 0, .001), mat("#9d6a3b", .7), bevel=0)
    # back wall with a window hole
    box((2.4, .1, 3), (-2.35, 2, 1.5), wall, bevel=0), box((1.6, .1, 3), (3.0, 2, 1.5), wall, bevel=0)
    box((7, 7, .1), (0, 0, 3.05), mat("#f7efe0", .9), bevel=0)
    box((3.35, .1, .95), (.525, 2, .475), wall, bevel=0), box((3.35, .1, .62), (.525, 2, 2.69), wall, bevel=0)
    box((.1, 7, 3), (-2.6, 0, 1.5), wall, bevel=0), box((.1, 7, 3), (3.2, 0, 1.5), wall, bevel=0)
    box((7, .06, .14), (0, 1.93, .07), trim, bevel=.01), box((.06, 7, .14), (-2.53, 0, .07), trim, bevel=.01)
    # window frame
    for x in (-1.15, .5, 2.15):
        box((.08, .16, 1.5), (x, 1.97, 1.68), trim, bevel=.012)
    for z in (.95, 2.4):
        box((3.4, .2, .09), (.5, 1.95, z), trim, bevel=.012)
    outside(shot)
    for x in (-1.45, 2.45):                                          # curtains
        for i in range(6):
            tube(.052, 2.25, (x - .22 + i * .088, 1.83, 1.45), mat("#f6d9c0", .9), bevel=0, seg=20)
    tube(.02, 4.7, (.5, 1.83, 2.6), mat("#c79a4a", .3, .9), rot=(0, math.pi / 2, 0), bevel=0)
    couch((-.15, 1.1, 0))
    lathe([(.001, 0), (1.45, 0), (1.5, .012), (1.45, .024), (.001, .024)], (0, -.35, 0), mat("#f3dcc4", .95), smooth=0, seg=64)
    e = empty((.0, -.12, 0))
    tube(.46, .05, (1.02, .05, .36), mat("#8f5a33", .35), e)
    for a in range(3):
        tube(.022, .34, (1.02 + .3 * math.cos(a * 2.1), .05 + .3 * math.sin(a * 2.1), .17), mat("#6e4224", .5), e, r2=.03)
    lamp((-1.55, 1.0, 0), falls=shot.get("lamp_falls")), plant((1.45, 1.45))
    for z, c, w in ((1.75, "#ef7f5a", .55), ):
        box((.03, w, .7), (-2.53, .4, z), mat("#2c2a2a", .5)), box((.035, w - .1, .6), (-2.52, .4, z), mat("#fbf3e2", .8), bevel=0)
        ball((.012, .15, .15), (-2.5, .4, z + .08), mat(c, .7)), box((.04, .32, .05), (-2.5, .4, z - .17), mat("#2f6f73", .8), bevel=0)
    night = shot.get("night", True)
    world("#24346b" if night else "#bfe3ff", .35 if night else .9)
    light("AREA", (-1.9, -2.4, 2.85), 125, "#ffe3c2", 1.8, (0, .4, .8))
    light("AREA", (2.6, -1.4, 2.5), 45, "#ffd0a0", 1.4, (0, .5, .9))
    light("AREA", (.5, 1.8, 2.3), 26 if night else 90, "#7fa2ff" if night else "#ffffff", 1.6, (0, -.5, .8))


def outside(shot):
    night = shot.get("night", True)
    box((30, .1, 16), (0, 16, 5), mat("#16245a" if night else "#8fd0f5", 1, glow=.55 if night else 1), bevel=0)
    box((40, 16, .1), (0, 9.8, -.4), mat("#2c5a43" if night else "#77b255", .9), bevel=0)
    if night:
        ball((.55, .1, .55), (3.5, 15.7, 6.1), mat("#fff3cf", 1, glow=2.4))
        r = random.Random(2)
        for _ in range(60):
            ball(.022, (r.uniform(-7, 9), 15.8, r.uniform(2.5, 10)), mat("#ffffff", 1, glow=5), seg=8)
    for x, c in ((-3.1, "#b9566a"), (.2, "#d99a55"), (3.4, "#5d7fb8")):
        house((x, 9, -.35), c, night)


def house(at, color, night):
    x, y, z = at
    box((2.2, 2, 2.1), (x, y, z + 1.05), mat(color, .9), bevel=.03)
    roof = tube(1.75, 1.1, (x, y, z + 2.62), mat("#4b3550", .8), rot=(0, 0, math.pi / 4), r2=.05, seg=4, bevel=.03)
    roof.scale[1] = 1
    for dx in (-.55, .55):
        box((.46, .05, .56), (x + dx, y - 1.0, z + 1.35), mat("#ffd98a" if night else "#cfe8f5", .4, glow=2.0 if night else 0), bevel=.01)
        box((.05, .07, .56), (x + dx, y - 1.02, z + 1.35), mat("#f4efe4", .7), bevel=0)


SETS = {"living_room": living_room}


# ------------------------------------------------------------------------------------------ camera
def camera(spec, people, n, W, H):
    c = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", c)
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o
    on = spec.get("on")
    if isinstance(on, (list, tuple)):
        base, h = Vector(on), 0
    else:
        p = people.get(on) or next(iter(people.values()), None)
        base = Vector((p.root.location[0], p.root.location[1], 0)) if p else Vector((0, 0, 0))
        h = p.c["height"] if p else 1
    dist, height, aim, lens = {"wide": (4.0, 1.5, .85, 30), "medium": (2.45, 1.2, .98, 36), "close": (1.75, 1.42, 1.33, 42),
                               "low": (2.2, .35, 1.0, 28), "high": (3.0, 2.7, .6, 30), "thing": (1.35, .75, 0, 42)}[spec.get("shot", "medium")]
    a = math.radians(spec.get("angle", 0))
    target = base + Vector((0, 0, aim * (h or 1)))
    pos = base + Vector((math.sin(a) * dist, -math.cos(a) * dist, height if h else height))
    c.lens, c.sensor_fit, c.sensor_height = lens, "VERTICAL", 36
    c.dof.use_dof, c.dof.focus_distance, c.dof.aperture_fstop = True, (target - pos).length, spec.get("fstop", 2.2)
    move = spec.get("move", "push")
    end, t2 = pos.copy(), target.copy()
    if move == "push":
        end = pos.lerp(target, .13)
    elif move == "crash":
        end = pos.lerp(target, .27)
    elif move == "pull":
        pos = pos.lerp(target, .2)
    elif move == "slide":
        end = pos + Vector((.35, 0, 0))
    steps = max(2, int(n * 6))
    for i in range(steps + 1):
        u = i / steps
        e = (1 - (1 - u) ** 3) if move == "crash" else u
        q, tt = pos.lerp(end, e), target.lerp(t2, e)
        if move == "shake" or spec.get("shake"):
            r = random.Random(i)
            q += Vector((r.uniform(-.03, .03), 0, r.uniform(-.03, .03)))
        key(o, "location", u * n, q)
        key(o, "rotation_euler", u * n, (tt - q).to_track_quat("-Z", "Y").to_euler())


# ------------------------------------------------------------------------------------------ one shot
def build(shot, job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    s = bpy.context.scene
    s.render.fps = int(job.get("fps", 30))
    n = float(shot["seconds"])
    s.frame_start, s.frame_end = 1, max(1, round(n * s.render.fps))
    SETS[shot["set"]](shot)
    people = {}
    for c in shot.get("cast") or []:
        p = people[c["who"]] = Person(c)
        p.mood(c.get("mood", "neutral"))
        if c.get("then"):
            p.mood(c["then"][0], c["then"][1])
        p.blink(n, len(people))
        act(p, c.get("does", "stand"), n)
        if c.get("talks"):
            p.talk(0, n, 7)
        for item, side in (c.get("holds") or {}).items():
            {"bottle": bottle, "glass": glass, "slipper": slipper}[item]((0, -.05, -.1) if item != "slipper" else (0, -.02, -.17), p.hand[side],
                                                                          (math.pi * .5, 0, 0) if item != "slipper" else (math.pi * .5, 0, math.pi))
        if c.get("mess"):
            r, m = random.Random(9), mat(shot.get("tint", "#8c1026"), .4, coat=.4)
            for _ in range(int(16 * c["mess"])):
                a, z = r.uniform(-1.1, 1.1), r.uniform(.05, .45)
                k = .25 - z * .11
                ball((r.uniform(.015, .05), .008, r.uniform(.015, .055)), (math.sin(a) * k, -math.cos(a) * k, z), m, p.spine, (0, 0, a))
    wine = mat(shot.get("tint", "#8c1026"), .25, coat=.6)
    for x in shot.get("props") or []:
        k = x["kind"]
        if k == "bottle":
            bottle(x["at"], rot=tuple(x.get("rot", (0, 0, 0))))
        elif k == "glass":
            glass(x["at"], rot=tuple(x.get("rot", (0, 0, 0))))
        elif k == "stain":
            stain(x["at"], x.get("r", .2), wine, start=x.get("start", 0), rot=tuple(x.get("rot", (0, 0, 0))))
        elif k == "splash":
            splash(x["at"], x["to"], wine, start=x.get("start", 0), last=x.get("last", .5), n=x.get("n", 26))
        elif k == "fire":
            fire(x["at"], x.get("size", 1), n, x.get("seed", 1), x.get("start", 0))
        elif k == "mosquito":
            on = people.get(x.get("on"))
            mosquito(x["at"], on.head if on else None, tuple(x.get("rot", (0, 0, 0))), x.get("size", 1), n, x.get("fly", False), x.get("to"))
        elif k == "tag":
            e = empty(x["at"], rot=tuple(x.get("rot", (0, 0, 0))))
            box((.26, .012, .16), (0, 0, 0), mat("#d8322c", .6), e, bevel=.005), box((.235, .014, .135), (0, 0, 0), mat("#fff8e8", .7), e, bevel=.004)
            text(x["text"], .04, (0, -.01, 0), mat("#d8322c", .6), e, depth=.002)
    camera(shot.get("camera") or {}, people, n, job["W"], job["H"])


def render(shot, job):
    s = bpy.context.scene
    r = s.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = job["W"], job["H"], 100
    r.image_settings.file_format = "JPEG"
    r.image_settings.quality = 95
    if job.get("engine") == "cycles":
        bpy.ops.preferences.addon_enable(module="cycles")
        r.engine = "CYCLES"
        s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces = job.get("samples", 24), True, job.get("bounces", 4)
        s.cycles.use_adaptive_sampling, r.use_persistent_data = True, True
        s.cycles.caustics_reflective = s.cycles.caustics_refractive = False
    else:
        r.engine = "BLENDER_EEVEE"
        s.eevee.taa_render_samples = job.get("samples", 32)
        s.eevee.use_raytracing = True
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = shot.get("exposure", .35)
    out = Path(shot["out"])
    out.mkdir(parents=True, exist_ok=True)
    if job.get("only") is not None:
        s.frame_set(1 + round(min(job["only"], shot["seconds"]) * r.fps))
        r.filepath = str(out / "still.jpg")
        bpy.ops.render.render(write_still=True)
    else:
        r.use_overwrite = False                        # a stopped render goes on where it was
        r.filepath = str(out / "f####")
        bpy.ops.render.render(animation=True)


def main():
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    clips = []
    for shot in job["shots"]:
        t = time.time()
        try:
            build(shot, job)
            render(shot, job)
            clips.append({"out": shot["out"], "ok": True, "seconds": round(time.time() - t, 1)})
        except Exception as e:
            clips.append({"out": shot["out"], "ok": False, "error": f"{type(e).__name__}: {e}"[:300]})
    Path(sys.argv[2]).write_text(json.dumps({"clips": clips}), encoding="utf-8")


if __name__ == "__main__":
    main()
