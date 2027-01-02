"""Draws the cartoon in Blender (runs inside the blender environment, never inside Jarvis).

In: {"shots": [...], "W", "H", "fps", "engine": "eevee"|"cycles", "samples", "only": seconds or null}
Out: {"clips": [{"out", "ok", "error"?, "seconds"}]}
A shot: {"set", "seconds", "out": folder for the frames, "camera": {"shot","move","on"}, "cast": [{"who","at":[x,y],"turn",
"mood","does","mess":0-1}], "props": [{"kind","at":[x,y,z],...}], "mess": 0-1, "tint": "#hex", "night": bool, "seed"}.

Everything is built from simple shapes by this file: no downloaded models, so nothing here belongs to anyone else."""
import json
import math
import random
import struct
import sys
import time
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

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


SHAPES = {}                      # the plain shapes of this scene, made once and copied (see _shape)


def _f32(x):
    """A number the way Blender keeps it (single precision), so a copied shape is the very shape its "add" command made."""
    return struct.unpack("f", struct.pack("f", x))[0]


def _shape(name, key, make, smooth=False, sharp=None):
    """A new object with its own copy of a plain shape. Blender's own "add" commands make the same shapes, but each one goes through the whole scene, so
    a room with hundreds of things in it took far longer to build than to draw. make(bm) builds the shape the first time it's asked for; smooth and
    sharp (edges over this angle stay sharp) are what "shade smooth" and "shade smooth by angle" do."""
    src = SHAPES.get((key, smooth, sharp))
    if src is None:
        import bmesh
        bm = bmesh.new()
        bm.loops.layers.uv.new("UVMap")
        make(bm)
        src = bpy.data.meshes.new(name)
        bm.to_mesh(src)
        bm.free()
        if smooth:
            src.shade_smooth()
        if sharp:
            src.set_sharp_from_angle(angle=sharp)
        SHAPES[key, smooth, sharp] = src
    o = bpy.data.objects.new(name, src.copy())
    bpy.context.collection.objects.link(o)
    return o


def _torus(major, minor, across=48, around=12, smooth=False):
    """A ring, the way Blender's own "add torus" makes it."""
    key = ("torus", _f32(major), _f32(minor), across, around, smooth)
    src = SHAPES.get(key)
    if src is None:
        from bl_operators.add_mesh_torus import add_torus, add_uvs
        verts, faces = add_torus(key[1], key[2], across, around)
        src = bpy.data.meshes.new("Torus")
        src.vertices.add(len(verts) // 3)
        src.loops.add(len(faces))
        src.polygons.add(len(faces) // 4)
        src.vertices.foreach_set("co", verts)
        src.polygons.foreach_set("loop_start", range(0, len(faces), 4))
        src.loops.foreach_set("vertex_index", faces)
        src.shade_flat()
        add_uvs(src, around, across)
        src.update()
        if smooth:
            src.polygons.foreach_set("use_smooth", [True] * len(src.polygons))
        SHAPES[key] = src
    o = bpy.data.objects.new("Torus", src.copy())
    bpy.context.collection.objects.link(o)
    return o


def _sized(o, size):
    o.data.transform(Matrix.Diagonal((*size, 1.0)))
    return o


def box(size, at=(0, 0, 0), m=None, parent=None, rot=(0, 0, 0), bevel=0.03, seg=3):
    import bmesh
    o = _sized(_shape("Cube", "cube", lambda bm: bmesh.ops.create_cube(bm, size=1.0, calc_uvs=True), smooth=bool(bevel)), size)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments = min(bevel, min(size) * 0.49), seg
    return _place(o, at, m, parent, rot)


def ball(size, at=(0, 0, 0), m=None, parent=None, rot=(0, 0, 0), seg=40):
    import bmesh
    o = _shape("Sphere", ("sphere", seg), lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1.0, calc_uvs=True), smooth=True)
    return _place(_sized(o, size if isinstance(size, (tuple, list)) else (size,) * 3), at, m, parent, rot)


def tube(r, h, at=(0, 0, 0), m=None, parent=None, rot=(0, 0, 0), r2=None, bevel=0.02, seg=40):
    import bmesh
    r2 = r if r2 is None else r2
    o = _shape("Cone", ("cone", seg, _f32(r), _f32(r2), _f32(h)), lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r2, depth=h, calc_uvs=True),
               smooth=True, sharp=math.radians(50))
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 3, "ANGLE"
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


TAKE = None                      # while somebody acts: {(joint, what, axis): [(t, value)]}, turned into frames by perform()


def key(o, what, t, value, axis=None):
    if TAKE is not None and o.name in TAKE["joints"]:
        for i, v in ([(axis, value)] if axis is not None else enumerate(value)):
            TAKE["keys"].setdefault((o.name, what, i), []).append((t, v))
        return
    t += TAKE["from"] if TAKE is not None else 0                    # tears and Zzz start with their own action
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
    # Gus, the star (Connor picked this look 2026-12-22): messy blond hair, teal hoodie, jeans, red sneakers
    "gus": {"skin": "#f3bd96", "top": "#2fa7a0", "legs": "#3b4f86", "shoes": "#e8503a", "hair": "#e9b93f", "brows": "#9a6320", "brow_out": .055,
            "style": "mop", "hood": True, "head": (1.08, 1.05, .93), "height": .98, "belly": .86},
    "wife": {"skin": "#8d5a3b", "top": "#7a5bd0", "legs": "#33304f", "shoes": "#f3c64b", "hair": "#2a1b18", "style": "bun",
             "height": 0.97, "belly": 0.88},
    "neighbor": {"skin": "#f6cfae", "top": "#f08aa5", "legs": "#f08aa5", "shoes": "#ffffff", "hair": "#d8d6dc", "style": "curlers",
                 "height": 0.86, "belly": 1.08},
    "cop": {"skin": "#c98d63", "top": "#27407f", "legs": "#1d2c58", "shoes": "#15151c", "hair": "#1b1b22", "style": "cap",
            "height": 1.03, "belly": 1.05},
    "worker": {"skin": "#a86f48", "top": "#ef7a2d", "legs": "#3e4a59", "shoes": "#5a3b25", "hair": "#ffd23c", "style": "helmet",
               "height": 1.0, "belly": 1.05},
    "mailman": {"skin": "#f1c5a0", "top": "#8fbbe8", "legs": "#2f4a7a", "shoes": "#1d1d24", "hair": "#6b3f22", "style": "cap",
                "height": .97, "belly": .92},
    "boss": {"skin": "#eab999", "top": "#3b3f4c", "legs": "#2b2e39", "shoes": "#111116", "hair": "#6f6f78", "style": "side",
             "height": 1.05, "belly": 1.2},
    "brother": {"skin": "#f0b48c", "top": "#b8352e", "legs": "#5b6470", "shoes": "#6b4327", "hair": "#8a3f1c", "style": "beard",
                "height": 1.1, "belly": 1.25},
    "astronaut": {"skin": "#d9a07a", "top": "#f2f4f8", "legs": "#f2f4f8", "shoes": "#c9ced8", "hair": "#3a2a22", "style": "space helmet",
                  "height": 1.0, "belly": 1.15},
}
MOODS = {   # brow lift, brow tilt, eye open, mouth width, mouth open, mouth curve
    "neutral": (0, 0, 1, .10, .012, 0), "happy": (.02, -.12, 1, .15, .07, 1), "smug": (.02, .25, .6, .13, .012, 1),
    "worried": (.03, -.45, 1.08, .09, .03, -1), "shocked": (.045, -.2, 1.35, .085, .15, 0), "angry": (-.035, .5, .8, .13, .05, -1),
    "dead inside": (-.005, 0, .45, .11, .01, 0), "scream": (.045, -.35, 1.35, .15, .2, 0),
    "confused": (.015, -.1, 1.02, .08, .02, -.5), "sad": (.01, -.55, .82, .1, .02, -1.3), "scared": (.04, -.5, 1.3, .12, .07, -1.2),
    "excited": (.045, -.1, 1.22, .16, .13, 1), "disbelief": (.03, .05, 1.2, .07, .05, 0), "frustrated": (-.03, .38, .7, .14, .03, -1.4),
    "crying": (.02, -.6, .3, .15, .15, -1.1),                          # whoever cries has it: the eyes squeezed shut, the mouth wide open
    "yawning": (.03, -.2, .0001, .11, .2, 0),
    "laughing": (.03, -.3, .0001, .19, .19, 1.2)}                      # not one of the planner's: whoever laughs has it (LAUGHS)
FACES = {"cry": "crying", "yawn": "yawning", "scream": "scream"}      # what the face does goes with the body: he yawned with his mouth shut (scoreboard 8, cartoon 37, shot 13)


def _face(does, mood):
    return FACES[does] if does in FACES and mood not in ("happy", "excited", "angry") else mood


LAUGHS = ("laugh", "belly laugh", "roll laughing")
UNEVEN = {"confused": .05, "smug": .02, "disbelief": .045}         # one eyebrow this much higher than the other
SOOT_AT = ((-.16, .1, .03), (.15, .07, .035), (0, .33, .045), (-.1, .36, .03), (.12, .34, .028), (.04, .02, .03))      # smudges on cheeks, forehead and chin: x, height on the head, width
PUPILS = {"shocked": .72, "scream": .7, "scared": .68, "disbelief": .75, "happy": 1.08, "excited": 1.15, "sad": 1.12}      # small with fright, big with joy


BROW_Y = -.168
SMILE = .042                     # how far the corners of the mouth go up (happy, smug) or down (worried, angry)


def ring(at, radius, thick, m, parent=None, rot=(math.pi / 2, 0, 0)):
    o = _torus(radius, thick, 40, 12, smooth=True)
    o.data.materials.append(m)
    o.parent, o.location, o.rotation_euler = parent, at, rot
    return o


class Person:
    """Joints are empties; actions turn them. Facing -Y (toward the camera)."""

    def __init__(self, spec):
        c = dict(CAST.get(spec["who"], CAST["gus"]), **(spec.get("look") or {}))
        c["height"] *= spec.get("scale", 1)                          # tiny, or a giant
        self.spec, self.c = spec, c
        skin, top, legs = mat(c["skin"], .5), mat(c["top"], .75), mat(c["legs"], .8)
        self.ground = spec.get("z", 0)                               # the floor under this one: a ladder's step, or a lawn far below the roof
        self.root = empty((*spec.get("at", (0, 0)), self.ground), rot=(0, 0, math.radians(spec.get("turn", 0))))
        s = c["height"]
        self.root.scale = (s, s, s)
        self.hips = empty((0, 0, .62), self.root)
        b = c["belly"]
        if spec.get("outfit") == "wedding dress":
            top = legs = mat("#fffdf8", .6)
        lathe([(.02, -.10), (.17 * b, -.09), (.235 * b, .0), (.245 * b, .10), (.238 * b, .16)], (0, 0, 0), legs, self.hips)
        self.spine = empty((0, 0, .10), self.hips)
        lathe([(.2 * b, .0), (.252 * b, .03), (.25 * b, .16), (.225 * b, .34), (.19, .5), (.13, .585), (.02, .6)], (0, 0, 0), top, self.spine)
        if c.get("hood"):
            m = mat(c["top"], .8)
            ring((0, .035, .545), .135, .05, m, self.spine, (0, 0, 0))
            box((.24, .03, .12), (0, -.252 * b, .13), m, self.spine, bevel=.012)
            for x in (-1, 1):
                tube(.0085, .15, (x * .05, -.205, .43), mat("#ffffff", .7), self.spine, (.3, 0, 0))
        if spec.get("outfit") == "wedding dress":
            white, lace = mat("#fffdf8", .6), mat("#f1ebdf", .7)
            lathe([(.2 * b, .2), (.27 * b, .1), (.33 * b, -.12), (.43 * b, -.38), (.47 * b, -.53), (.45 * b, -.535), (.3 * b, -.1), (.18 * b, .18)], (0, 0, 0), white, self.hips)
            ring((0, 0, -.52), .465 * b, .022, lace, self.hips, (0, 0, 0)), ring((0, 0, .13), .25 * b, .02, lace, self.hips, (0, 0, 0))
        if spec.get("bump"):
            self._bump(spec["bump"], b, top)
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
        if spec.get("outfit") == "wedding dress":                    # the veil hangs down behind her, a band of flowers on top
            veil = mat("#f7f4ee", .85)
            ball((.25, .07, .36), (0, .2, .14), veil, self.head), ball((.2, .16, .06), (0, .05, .49), veil, self.head)
            for i in range(7):
                a = math.radians(-75 + i * 25)
                ball(.034, (math.sin(a) * .17, -math.cos(a) * .15, .455), mat("#ffffff" if i % 2 else "#f7b6c8", .6), self.head, seg=14)
        for part, joint in (("head", self.head), ("body", self.spine)):      # what a learned person wears
            cook(spec.get("wears") or {}, joint, only=part)
        for x in spec.get("wraps") or []:
            wrap(self, x, b)
        for s in "LR" if spec.get("legs_up") else ():               # they lie on the floor above: no shoes through the ceiling
            self.leg[s].scale = (.001,) * 3
        self.rest()
        self.joints = [self.root, self.hips, self.spine, self.neck, self.head] + [d[s] for d in (self.arm, self.fore, self.hand, self.leg, self.shin) for s in "LR"]

    def _bump(self, x, b, cloth):
        """A big round belly under the clothes: something is up the hoodie. {"r", "t": when it goes in, "until", "alive": it moves}"""
        r, r0 = x["r"], random.Random(3)
        o = ball((r * 1.02, r, r * 1.04), (0, -.21 * b, .16 - max(0, r - .24) * .5), cloth, self.spine)
        full, t0, end = tuple(o.scale), x.get("t"), x.get("until")
        k0 = x.get("from", 0) / r
        at = [(0, k0), (t0, k0), (t0 + .16, 1.1), (t0 + .3, .96), (t0 + .42, 1.0)] if x.get("full") and t0 else [(0, 1.0)] if not t0 else [(0, .0001), (max(.01, t0 - .02), .0001), (t0 + .1, 1.12), (t0 + .22, 1.0)]
        if x.get("alive"):                                          # it kicks
            u = (t0 or 0) + .5
            while u < (end or 12) - .3:
                at += [(u, 1.0), (u + .07, 1.0 + r0.uniform(.05, .1)), (u + .16, .97), (u + .24, 1.0)]
                u += r0.uniform(.5, .9)
        if end is not None:
            at = [q for q in at if q[0] < end - .02] + [(end - .01, 1.0), (end + .1, .0001)]
        for t, k in at:
            key(o, "scale", t, tuple(k * v for v in full))

    def _head(self, c, skin):
        h = self.head = empty((0, 0, .0), self.neck)
        h.scale = c.get("head", (1, 1, 1))                         # rounder, taller or wider than the usual egg
        # a long egg, wider at the jaw
        lathe([(.02, -.03), (.13, -.02), (.205, .07), (.21, .17), (.185, .29), (.15, .38), (.08, .44), (.01, .455)], (0, 0, 0), skin, h)
        for x in (-1, 1):
            ball((.03, .045, .06), (x * .205, .01, .17), skin, h)
        ball((.05, .062, .05), (0, -.215, .165), mat(_warm(c["skin"]), .45), h)
        self.lid, self.eye, self.brow, self.joy = {}, {}, {}, {}
        self.brow_y = BROW_Y - c.get("brow_out", 0)                  # in front of a fringe
        for side, x in (("L", 1), ("R", -1)):
            e = self.eye[side] = empty((x * .075, -.158, .262), h)
            ball((.062, .042, .072), (0, 0, 0), mat("#ffffff", .25, coat=.6), e)
            self.lid[side] = empty((0, -.012, 0), e)
            ball((.026, .016, .034), (-x * .008, -.032, 0), mat("#17130f", .2, coat=1), self.lid[side])
            ball((.008, .006, .009), (-x * .008 + .009, -.047, .013), mat("#ffffff", .2, glow=1), self.lid[side])
            j = self.joy[side] = empty((x * .075, -.206, .255), h)      # the eye squeezed shut with laughter, an arch; only there while they laugh
            ribbon([(math.cos(a) * .052, -.012 * math.sin(a), math.sin(a) * .042 - .012) for a in [math.pi * k / 8 for k in range(9)]], .0105, mat("#17130f", .4), j)
            j.scale = (.0001,) * 3
            self.brow[side] = empty((x * .078, self.brow_y, .356), h, (0, 0, x * .3))
            box((.095, .026, .024), (0, 0, 0), mat(c.get("brows") or (c["hair"] if c["style"] not in ("curlers", "helmet") else "#4a3a30"), .8), self.brow[side], bevel=.011)
        self.mouth = empty((0, -.192, .062), h, (.12, 0, 0))
        self.inner = ball((1, .035, 1), (0, 0, 0), mat("#4a1218", .6), self.mouth)
        self.inner.shape_key_add(name="Basis")
        self.smile = self.inner.shape_key_add(name="smile")              # the corners go up; below zero they go down
        self.smile.slider_min, self.smile.slider_max = -10, 10
        for v in self.smile.data:
            v.co.z += v.co.x ** 2
        self.teeth = box((1, .02, .2), (0, -.028, .62), mat("#ffffff", .3), self.inner, bevel=0)
        hair = mat(c["hair"], .8)
        st = c["style"]
        if st == "mop":                                            # a big messy fringe
            r = random.Random(5)
            ball((.222, .215, .17), (0, .035, .335), hair, h)
            for i in range(17):
                a = math.radians(-125 + i * 15.6)
                ball((.05, .042, .088), (math.sin(a) * .185, -math.cos(a) * .165, .375 + r.uniform(-.02, .025)), hair, h, (.35 * math.cos(a), r.uniform(-.45, .45), a), seg=16)
            for x, z, t in ((-.07, .5, -.5), (.02, .525, .15), (.1, .49, .6)):
                ball((.04, .04, .085), (x, .02, z), hair, h, (0, t, 0), seg=16)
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
        elif st == "space helmet":                                 # open at the front, so the face still acts
            white = mat("#f7f8fb", .35, coat=.5)
            ball((.2, .19, .15), (0, .04, .35), hair, h)
            ring((0, -.1, .22), .285, .042, white, h), ball((.3, .24, .31), (0, .17, .22), white, h)
            for x in (-1, 1):
                tube(.07, .06, (x * .3, .04, .2), mat("#e8703a", .5), h, (0, math.pi / 2, 0))
            box((.36, .2, .46), (0, .3, .3), mat("#d5dae3", .5), self.spine, bevel=.04)
            box((.2, .05, .12), (0, -.27, .27), mat("#3b5a9a", .5), self.spine, bevel=.02), ball(.018, (.05, -.3, .28), mat("#ff5040", .4, glow=2), self.spine)
        elif st == "beard":
            lathe([(.02, .47), (.10, .455), (.175, .385), (.213, .29), (.21, .22)][::-1], (0, .03, .0), hair, h)
            for i in range(9):                                     # from ear to ear, under the mouth
                a = math.radians(-100 + i * 25)
                ball((.062, .055, .085), (math.sin(a) * .185, -math.cos(a) * .165, -.005 + .05 * abs(math.sin(a))), hair, h, seg=16)
            for x in (-1, 1):
                ball((.055, .03, .024), (x * .045, -.215, .108), hair, h, (0, x * .35, 0), seg=16)
        elif st == "side":
            for x in (-1, 1):
                ball((.045, .13, .09), (x * .18, .05, .27), hair, h)

    def rest(self):
        for side, x in (("L", 1), ("R", -1)):
            self.arm[side].rotation_euler = (0, -x * .22, 0)
            self.fore[side].rotation_euler = (-.25, 0, 0)

    def mood(self, name, t=0.0, over=.12):
        lift, tilt, eye, w, o, curve = MOODS.get(name, MOODS["neutral"])
        self.now, self.curve = (w, o), curve
        for tt in ((t,) if t == 0 else (t, t + over)):
            last = tt != t or t == 0
            for side, x in (("L", 1), ("R", -1)):
                if last:
                    lift = MOODS.get(name, MOODS["neutral"])[0] + (UNEVEN.get(name, 0) if side == "L" else -.3 * UNEVEN.get(name, 0))
                    key(self.lid[side], "scale", tt, (PUPILS.get(name, 1),) * 3)
                    key(self.brow[side], "location", tt, .356 + lift, 2)
                    key(self.brow[side], "location", tt, self.brow_y + lift * .8, 1)          # the head slopes back up there
                    key(self.brow[side], "rotation_euler", tt, -x * tilt, 1)
                    key(self.eye[side], "scale", tt, eye, 2)
                else:
                    self.brow[side].keyframe_insert("location", frame=1 + tt * fps())
                    self.brow[side].keyframe_insert("rotation_euler", index=1, frame=1 + tt * fps())
                    self.eye[side].keyframe_insert("scale", index=2, frame=1 + tt * fps())
                    self.lid[side].keyframe_insert("scale", frame=1 + tt * fps())
            if last:
                self.lips(tt, w * .55, max(.012, o * .55))

    def laugh(self, a, b, n):
        """From a to b the eyes are two arches, the mouth is wide open and goes with every ha, and tears fly. In story 50 four big moments were somebody laughing with wide open eyes: it looked like talking."""
        was, open_ = (self.now, self.curve), {side: self.eye[side].scale.copy() for side in "LR"}
        self.mood("laughing", a, .08)
        for side in "LR":
            for o, there, full in ((self.joy[side], True, (1, 1, 1)), (self.eye[side], False, open_[side])):
                rows = [(0, not there), (max(0, a - .01), not there), (a + .02, there)] + ([(b - .01, there), (b + .02, not there)] if b < n - .05 else [])
                for t, on in rows:
                    key(o, "scale", t, tuple(full) if on else (.0001,) * 3)
        t, k = a + .1, 0
        while t < b - .02:
            self.lips(t, .19 * .55 * (1.0 if k % 2 else .9), .19 * (.62 if k % 2 else .4))
            t, k = t + .11, k + 1
        water = mat("#8fd0ff", .1, coat=1)
        for i in range(max(2, int((b - a) / .3))):
            t0, x = a + .25 + i * .3, -1 if i % 2 else 1
            o = ball((.016, .014, .026), (0, 0, 0), water, self.head, seg=12)
            key(o, "scale", 0, (.0001,) * 3), key(o, "scale", max(.01, t0 - .01), (.0001,) * 3)
            for u in (0, .4, .8, 1):
                key(o, "location", t0 + u * .4, (x * (.13 + .2 * u), -.19 - .05 * u, .25 + .22 * u - .5 * u * u))
                key(o, "scale", t0 + u * .4, (1, 1, 1) if u < 1 else (.0001,) * 3)
        self.now, self.curve = was

    def lips(self, t, w, o):
        """The mouth at one moment. Its height is a scale, so the curve is set against it to stay the same smile."""
        key(self.inner, "scale", t, (w, 1, o))
        key(self.smile, "value", t, min(10, max(-10, self.curve * SMILE / o)))

    def talk(self, a, b, seed=1):
        r, t, (w, o) = random.Random(seed), a, self.now
        while t < b:
            k = r.choice((.03, .055, .085, .015, .07))
            self.lips(t, w * .55 * r.uniform(.8, 1.1), k)
            t += r.uniform(.07, .12)
        self.lips(b, w * .55, max(.012, o * .55))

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


def _reach(p, side, at, t):
    """One arm at one moment, with the hand at a point of the upper body (from the bottom of the spine)."""
    _to(p, side, Vector(at), Matrix.Identity(4))
    for o in (p.arm[side], p.fore[side]):
        turn = tuple(o.rotation_euler)
        for i, v in enumerate(turn):
            key(o, "rotation_euler", t, v, i)


def tears(H, n):
    """Fountains from both eyes."""
    x = {"L": 1, "R": -1}
    water, drops = mat("#6fc3f5", .15, coat=1), 7
    for s in "LR":
        for i in range(drops):
            o, every = ball((.028, .028, .04), (0, 0, 0), water, H, seg=12), .5
            for k in range(-1, int(n / every) + 1):
                t0 = k * every + i * every / drops
                for u in (0, .3, .6, 1):
                    key(o, "location", max(0, t0 + u * .46), (x[s] * (.085 + .16 * u), -.21 - .13 * u, .235 + .16 * u - .62 * u * u))
                    key(o, "scale", max(0, t0 + u * .46), (.3 + u * 1.1,) * 3 if u < 1 else (.01,) * 3)


def act(p, does, n, room=1.0, stops=False):
    """One action over n seconds. Everything also breathes a little so nobody stands frozen. room: how many metres somebody can walk
    here; stops: they end up in their spot (something else follows) instead of passing through it."""
    A, F, S, H = p.arm, p.fore, p.spine, p.head
    t = 0.0
    while t <= n + .6:
        key(S, "scale", t, 1.0, 2)
        key(S, "scale", t + .3, 1.018, 2)
        t += .6
    x = {"L": 1, "R": -1}
    if does in OWN_MOVES:
        return lifelike(p, OWN_MOVES[does], n, room, stops) if "recorded" in OWN_MOVES[does] else moves(p, mirrored(OWN_MOVES[does]) if getattr(p, "mirror", False) else OWN_MOVES[does], n)
    if does == "wave":
        swing(A["R"], 1, [(0, .22), (.2, 2.6)])
        swing(F["R"], 1, [(k * .16, (.5 if k % 2 else -.3)) for k in range(int(n / .16) + 1)])
    elif does == "arms up":     # who cheers while sitting (action.sit); no plan asks for it by this name
        for s in "LR":
            swing(A[s], 1, [(0, -x[s] * .3), (.16, -x[s] * 2.5)] + [(.16 + k * .16, -x[s] * (2.5 + (.2 if k % 2 else -.2))) for k in range(1, int(n / .16))])
            swing(F[s], 1, [(0, 0), (.16, -x[s] * .3)])
        swing(H, 0, [(0, 0), (.16, -.14), (n, -.1)])
    elif does == "panic":       # both hands on top of the head, the whole upper body from side to side. Arms in the air was cheering, screaming and yawning as well (scoreboard 8, cartoon 38, shot 18)
        for s, k in (("R", -1), ("L", 1)):
            for i in range(int(n / .14) + 2):
                _reach(p, s, (k * (.2 + (.015 if i % 2 else -.015)), -.13, .93 + (.02 if i % 2 else -.02)) if i else (k * .3, -.25, .45), i * .14)
        swing(S, 1, [(k * .28, (.13 if k % 2 else -.13) if k else 0) for k in range(int(n / .28) + 2)]), swing(S, 0, [(0, 0), (.14, .1), (n, .08)])
        swing(H, 2, [(k * .28, (.3 if k % 2 else -.3) if k else 0) for k in range(int(n / .28) + 2)]), swing(H, 0, [(0, 0), (.14, -.12), (n, -.1)])
    elif does == "scream":      # breath in, then the head thrown forward and up with stiff arms and fists behind the body
        for s in "LR":
            swing(A[s], 1, [(0, -x[s] * .3), (.12, -x[s] * .55), (.26, -x[s] * .72), (n, -x[s] * .68)])
            swing(A[s], 0, [(0, -.1), (.12, -.35), (.26, .62)] + [(.26 + k * .08, .62 + (.05 if k % 2 else -.05)) for k in range(1, int(n / .08))])
            swing(F[s], 0, [(0, -.3), (.12, -.9), (.26, -.12), (n, -.12)])
        swing(S, 0, [(0, 0), (.12, -.16), (.26, .26), (n, .2)])
        swing(H, 0, [(0, 0), (.12, -.1), (.26, -.4), (n, -.34)]), swing(H, 2, [(k * .09, (.05 if k % 2 else -.05) if k > 2 else 0) for k in range(int(n / .09) + 1)])
    elif does == "pour":        # tips something held in the right hand forward
        swing(A["R"], 0, [(0, -.4), (.25, -1.75), (n, -1.7)])
        swing(F["R"], 0, [(0, -.3), (.25, -.15), (n, -.1)])
        swing(S, 0, [(0, 0), (.25, .12), (n, .16)])
    elif does == "hips":
        for s in "LR":
            A[s].rotation_euler = (.35, -x[s] * .95, 0)
            F[s].rotation_euler = (0, x[s] * 1.75, 0)
        swing(S, 0, [(0, 0), (.2, -.12), (n, -.1)])
    elif does == "shiver":      # both fists tight under the chin, the elbows in, hunched, all of it shaking. Hugging itself the forearms stuck out in front (scoreboard 8, cartoon 33, shot 12)
        for s, k in (("R", -1), ("L", 1)):
            for i in range(int(n / .07) + 2):
                _reach(p, s, (k * .075 + (.014 if i % 2 else -.014), -.3, .44 + (.012 if i % 3 else -.012)), i * .07)
        swing(S, 0, [(0, .05), (.2, .24), (n, .22)]), swing(S, 1, [(k * .07, .03 if k % 2 else -.03) for k in range(int(n / .07) + 2)])
        swing(H, 0, [(0, 0), (.2, -.08), (n, -.06)]), swing(H, 2, [(k * .07, .05 if k % 2 else -.05) for k in range(int(n / .07) + 2)])
    elif does == "wipe sweat":  # the back of the hand along the forehead, and off
        for i in range(int(n / 1.1) + 1):
            for t, at in ((.0, (-.26, -.3, .5)), (.3, (-.2, -.3, .9)), (.42, (-.17, -.3, .92)), (.72, (.1, -.31, .92)), (.88, (-.34, -.34, .74))):
                _reach(p, "R", at, i * 1.1 + t)
        swing(H, 0, [(0, 0), (.35, -.14), (n, -.1)])
    elif does == "fan":         # a flat hand in front of the face, for air
        for i in range(int(n / .13) + 2):
            _reach(p, "R", ((-.03 if i % 2 else -.3), (-.42 if i % 2 else -.38), (.56 if i % 2 else .66)), .12 + i * .13)      # before the chin and the cheek: out at the side it was a wave (scoreboard 9 and 10, cartoon 33)
        swing(H, 0, [(0, 0), (.2, -.16), (n, -.13)]), swing(H, 1, [(0, 0), (.2, .12), (n, .1)])
    elif does == "hold":
        A["R"].rotation_euler = (-.45, .5, 0)
        F["R"].rotation_euler = (-1.25, 0, -.25)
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
        swing(A["R"], 0, [(0, -.3), (.2, -2.6), (n, -2.55)])
        swing(A["R"], 1, [(0, .2), (.2, -.3), (n, -.27)])
        swing(F["R"], 0, [(0, -.6), (.2, -.35), (n, -.3)])
        A["L"].rotation_euler, F["L"].rotation_euler = (.35, -.95, 0), (0, 1.75, 0)
    elif does == "facepalm":
        swing(A["R"], 0, [(0, -.2), (.25, -1.55), (n, -1.52)])
        swing(A["R"], 2, [(0, 0), (.25, .1), (n, .1)])
        swing(F["R"], 0, [(0, -.2), (.25, -1.4), (n, -1.44)])
        swing(F["R"], 1, [(0, 0), (.25, -.6), (n, -.6)])
        swing(H, 0, [(0, 0), (.25, .22), (n, .28)])
    elif does == "shrug":
        for s in "LR":
            swing(A[s], 1, [(0, -x[s] * .2), (.18, -x[s] * .75), (n, -x[s] * .7)])
            swing(F[s], 1, [(0, 0), (.18, -x[s] * 1.15), (n, -x[s] * 1.1)])
        swing(H, 1, [(0, 0), (.2, .2), (n, .16)])
    elif does == "dance":
        for k in range(int(n / .22) + 2):
            v = 1 if k % 2 else -1
            swing(S, 1, [(k * .22, .2 * v)]), swing(p.hips, 1, [(k * .22, -.12 * v)])
            for s in "LR":
                swing(A[s], 1, [(k * .22, -x[s] * (2.3 if v * x[s] > 0 else 1.0))])
                swing(p.leg[s], 0, [(k * .22, -.5 if v * x[s] > 0 else .05)]), swing(p.shin[s], 0, [(k * .22, .8 if v * x[s] > 0 else 0)])
    elif does == "fall":
        # sideways across the picture with the face to the camera; `down` = lying there since the last shot, `late` = after somebody else
        x0, y0, z0 = p.root.location
        t0, tall, up = p.spec.get("late", 0) - (9 if p.spec.get("down") else 0), .8 * p.root.scale[2], .27 + p.spec.get("lift", 0)
        for t, u, z, r in ((0, 0, 0, 0), (.12, .02, 0, .1), (.3, .45, .4, -.8), (.45, .95, 0, -1.55), (.53, 1, .09, -1.42), (.62, 1, 0, -1.5), (n + 9.7, 1, 0, -1.5)):
            t = max(0, t + t0) if t + t0 >= 0 or t == 0 else None
            if t is not None:
                key(p.root, "location", t, (x0 + tall * u, y0, z0 + up * min(1, u * 1.2) + z)), swing(p.root, 1, [(t, r)])
        if t0 < 0:
            key(p.root, "location", 0, (x0 + tall, y0, z0 + up)), swing(p.root, 1, [(0, -1.5)])
        p.home, p.low = (x0, y0), .55 - p.spec.get("lift", 0)
        t0 = max(0, t0)
        for s in "LR":
            if p.spec.get("limp"):
                swing(A[s], 1, [(0, -x[s] * .2), (t0 + .2, -x[s] * .5), (t0 + .5, -x[s] * (.9 if s == "R" else .1)), (n + 9.7, -x[s] * (.9 if s == "R" else .1))])
                swing(p.leg[s], 0, [(0, 0), (t0 + .3, -.15 * x[s]), (n + 9.7, -.2 * x[s])])
                continue
            swing(A[s], 1, [(0, -x[s] * .3), (t0 + .2, -x[s] * 2.3), (t0 + .7, -x[s] * (1.9 if s == "R" else 1.2)), (n + 9.7, -x[s] * (1.9 if s == "R" else 1.2))])
            swing(p.leg[s], 0, [(0, 0), (t0 + .3, -.7 * x[s]), (t0 + .7, -.25 * x[s]), (t0 + 1.0, -.4 * x[s]), (n + 9.7, -.3 * x[s])])
        if p.spec.get("rests") and not p.spec.get("limp"):                                     # the arm comes down too: it stayed up in the air like a hello (cartoon 74, shots 8 and 22)
            swing(A["L"], 1, [(t0 + .6, -x["L"] * 1.2), (t0 + .8, -x["L"] * .12), (n + 9.7, -x["L"] * .12)])
        swing(H, 1, [(0, 0), (t0 + .45, .3), (t0 + .7, -.12), (n + 9.7, 0)])
        if p.spec.get("laughs"):                                    # rolling on the floor: both hands on the belly, the legs kick
            a = t0 + .75
            rows = [a + k * .13 for k in range(max(2, int((n - a) / .13) + 2))]
            for s in "LR":
                swing(A[s], 1, [(a, -x[s] * .12)]), swing(A[s], 0, [(a - .2, 0), (a, -.5)]), swing(F[s], 0, [(a - .2, -.25), (a, -1.5)]), swing(F[s], 2, [(a - .2, 0), (a, -x[s] * .75)])
                swing(p.leg[s], 0, [(t, -1.25 if (k // 2 + (s == "L")) % 2 else -.35) for k, t in enumerate(rows)])
                swing(p.shin[s], 0, [(a - .1, 0), (a, .8)])
            swing(S, 0, [(t, -.22 if k % 2 else -.02) for k, t in enumerate(rows)]), swing(H, 0, [(t, -.3 if k % 2 else -.12) for k, t in enumerate(rows)])
    elif does == "carry":
        for s in "LR":
            A[s].rotation_euler, F[s].rotation_euler = (-.75, x[s] * .12, 0), (-.85, 0, x[s] * -.25)
        swing(S, 0, [(0, -.1), (n / 2, -.06), (n, -.1)])
    elif does == "call":
        ear, k = ("L", -1) if p.spec.get("calls") == "L" else ("R", 1)      # the one we see
        A[ear].rotation_euler, F[ear].rotation_euler = (-.25, k * 1.0, 0), (0, k * 2.5, 0)
        swing(H, 1, [(0, -.1), (n / 2, -.16), (n, -.1)])
    elif does == "announce":    # the hand up at the mouth, for a megaphone
        A["R"].rotation_euler, F["R"].rotation_euler = (-1.25, .1, 0), (-1.15, 0, -.35)
        A["L"].rotation_euler, F["L"].rotation_euler = (.35, -.95, 0), (0, 1.75, 0)
        swing(H, 0, [(k * .15, -.1 if k % 2 else -.03) for k in range(int(n / .15) + 2)])
    elif does in ("sleep", "carried"):      # on their side, face to the camera: asleep on the floor, or limp in somebody's arms
        x0, y0, z0 = p.root.location
        tall, up = .8 * p.root.scale[2], .27 + p.spec.get("lift", 0) if does == "sleep" else .98
        if does == "sleep" and p.spec.get("bed"):
            up += BED if p.spec["bed"] is True else p.spec["bed"]      # a couch is higher
            p.spec["bed"] = up
        p.root.rotation_euler[1], p.root.location = -1.5, (x0 + tall, y0, z0 + up)
        p.home, p.low = (x0, y0), (.55 if not p.spec.get("bed") else .2) if does == "sleep" else 0
        A["L"].rotation_euler, F["L"].rotation_euler = (-.5, .3, 0), (-1.0, 0, 0)
        if does == "sleep":
            A["R"].rotation_euler, F["R"].rotation_euler = (-.9, 1.6, 0), (-1.2, 0, 0)
            p.leg["L"].rotation_euler, p.shin["L"].rotation_euler = (-.7, 0, 0), (1.1, 0, 0)
            for k in range(0 if p.spec.get("awake") else int(n / .9) + 2):      # Zzz, floating up one after the other
                z = text("Z", .11 + .05 * (k % 3), (x0 - tall * .75, y0 - .3, .75), mat("#ffffff", .6, glow=.6))
                t = (k - 1) * .9
                key(z, "scale", max(0, t - .01), (.01,) * 3), key(z, "scale", max(0, t + .3), (1,) * 3), key(z, "scale", max(.01, t + 1.7), (.01,) * 3)
                key(z, "location", max(0, t), (x0 - tall * .75, y0 - .3, .62)), key(z, "location", max(.01, t + 1.8), (x0 - tall * .75 + .35, y0 - .3, 1.45))
        else:
            A["R"].rotation_euler = (.2, 2.4, 0)                    # hangs down, and swings
            swing(F["R"], 1, [(k * .4, .35 if k % 2 else -.1) for k in range(int(n / .4) + 2)])
            swing(p.leg["R"], 1, [(k * .4, -.5 if k % 2 else -.35) for k in range(int(n / .4) + 2)])
            swing(p.leg["L"], 1, [(k * .4, -.35 if k % 2 else -.2) for k in range(int(n / .4) + 2)])
    elif does == "fly":         # launched across the picture, face to the camera
        x0, y0, z0 = p.root.location
        p.home = (x0, y0)
        for k in range(9):
            u = k / 8
            key(p.root, "location", u * n, (x0 - 1.9 + 2.6 * u, y0 - .1, z0 + .35 + 2.6 * u * (1 - u)))
            key(p.root, "rotation_euler", u * n, .75 + 1.35 * u, 1)
        for s in "LR":
            swing(A[s], 1, [(k * .1, -x[s] * (2.6 + (.25 if k % 2 else -.25))) for k in range(int(n / .1) + 2)])
            swing(p.leg[s], 0, [(k * .13, (.6 if (k + (s == "L")) % 2 else -.6)) for k in range(int(n / .13) + 2)])
    elif does == "sit":         # drops onto the floor, legs out in front
        x0, y0, z0 = p.root.location
        low = z0 - (p.hips.location[2] - .13) * p.root.scale[2]
        sat = p.spec.get("sat")                                     # since an earlier shot
        for t, z in ((0, low), (n + .7, low)) if sat else ((0, z0), (.1, z0 + .03), (.32, low), (.4, low + .03), (.48, low), (n + .7, low)):
            key(p.root, "location", t, (x0, y0, z))
        for s in "LR":
            swing(p.leg[s], 0, [(0, -1.5 if sat else 0), (.32, -1.5), (n, -1.5)])
            p.leg[s].rotation_euler[2] = x[s] * .22
        A["R"].rotation_euler, F["R"].rotation_euler = (-.55, .35, 0), (-1.55, 0, -.35)
        A["L"].rotation_euler, F["L"].rotation_euler = (.1, -.3, 0), (-.6, 0, 0)
        swing(H, 1, [(0, 0), (.5, .08), (n, .05)])
    elif does == "point":
        swing(A["R"], 0, [(0, 0), (.15, -1.6), (n, -1.55)])
        F["R"].rotation_euler = (0, 0, 0)
        if abs(math.sin(p.root.rotation_euler[2])) < .35:           # facing us, the arm came straight at the camera and was a stump on the chest: out to the side
            swing(A["R"], 0, [(0, 0), (.15, -.7), (n, -.66)]), swing(A["R"], 1, [(0, .2), (.15, 1.5), (n, 1.46)])
    elif does in ("walk", "run", "sneak"):
        speed, beat, least = {"walk": (1.2, .29, .24), "run": (3.2, .17, .62), "sneak": (.6, .42, .3)}[does]
        if p.spec.get("exit"):                                      # out of the picture before the shot ends
            speed, room = max(speed, min(3.0, 2.6 / max(n, .3))), 4.0
        go = min(room, speed * n)                                   # never through a wall
        # steps as long as the way they really cover, so the feet don't slide
        reach = max(least, math.asin(min(.9, go / max(n, .1) * beat / 1.16)))
        for s in "LR":
            pairs = [(k * beat, (reach if (k + (s == "L")) % 2 else -reach)) for k in range(int(n / beat) + 2)]
            swing(p.leg[s], 0, pairs)
            swing(p.shin[s], 0, [q for t, v in pairs for q in ((t, .08 if v < 0 else .3), (t + beat / 2, .2 if v < 0 else {"walk": .75, "run": 1.7, "sneak": 1.2}[does]))])
            swing(A[s], 0, [(t, -v * (.85 if does != "sneak" else .2) - (.7 if does == "sneak" else 0)) for t, v in pairs])
            F[s].rotation_euler = {"walk": (-.4, 0, 0), "run": (-1.6, 0, 0), "sneak": (-1.5, 0, 0)}[does]
        steps = range(int(2 * n / beat) + 3)
        z0 = p.root.location[2]
        for k in steps:                                             # up between two steps, down on each
            key(p.root, "location", k * beat / 2, z0 + ({"walk": .025, "run": .075, "sneak": .015}[does] if k % 2 else 0), 2)
        swing(p.hips, 2, [(k * beat, .1 if k % 2 else -.1) for k in range(int(n / beat) + 2)])
        swing(S, 2, [(k * beat, -.16 if k % 2 else .16) for k in range(int(n / beat) + 2)])
        S.rotation_euler[0] = {"walk": .05, "run": .3, "sneak": .38}[does]
        H.rotation_euler[0] = {"walk": 0, "run": -.2, "sneak": -.28}[does]
        d, x0, y0 = p.root.rotation_euler[2], *p.root.location[:2]
        p.home = (x0, y0)
        for t, u in ((0, 0 if p.spec.get("exit") else -1 if stops else -.5), (n, 1 if p.spec.get("exit") else 0 if stops else .5)):
            key(p.root, "location", t, x0 + math.sin(d) * go * u, 0), key(p.root, "location", t, y0 - math.cos(d) * go * u, 1)
    elif does == "kick":        # winds up, kicks, and the whole body goes with it
        for t0 in ([0, 1.05] if n > 2.0 else [0]):
            swing(p.leg["R"], 0, [(t0, 0), (t0 + .22, .75), (t0 + .36, -1.45), (t0 + .5, -1.3), (t0 + .85, 0)])
            swing(p.shin["R"], 0, [(t0, 0), (t0 + .22, 1.5), (t0 + .36, .05), (t0 + .5, .2), (t0 + .85, 0)])
            swing(p.leg["L"], 0, [(t0, 0), (t0 + .22, -.15), (t0 + .36, .22), (t0 + .85, 0)])
            swing(S, 0, [(t0, 0), (t0 + .22, .25), (t0 + .36, -.42), (t0 + .5, -.35), (t0 + .85, .05)])
            swing(A["L"], 0, [(t0, 0), (t0 + .22, .7), (t0 + .36, -1.3), (t0 + .85, -.2)]), swing(A["R"], 0, [(t0, 0), (t0 + .22, -.9), (t0 + .36, .9), (t0 + .85, 0)])
            swing(A["L"], 1, [(t0, -.3), (t0 + .36, -1.0), (t0 + .85, -.4)]), swing(A["R"], 1, [(t0, .3), (t0 + .36, 1.0), (t0 + .85, .4)])
    elif does == "stomp":       # a tantrum: feet up and down, fists shaking
        z0 = p.root.location[2]
        for k in range(int(n / .27) + 2):
            for s in "LR":
                up = (k + (s == "L")) % 2
                swing(p.leg[s], 0, [(k * .27, -1.3 if up else 0)]), swing(p.shin[s], 0, [(k * .27, 1.6 if up else 0)])
                swing(A[s], 0, [(k * .27, -.55 if up else .15)])
            swing(S, 1, [(k * .27, .1 if k % 2 else -.1)]), key(p.root, "location", (k + .5) * .27, z0 + .045, 2), key(p.root, "location", k * .27, z0, 2)
        for s in "LR":
            A[s].rotation_euler[1], F[s].rotation_euler = -x[s] * .45, (-1.35, 0, 0)
        S.rotation_euler[0] = .16
    elif does in ("jump", "cheer"):
        z0, cycle, high = p.root.location[2], (.62, .42) if does == "jump" else (.44, .13), .1
        cycle, up = cycle
        for k in range(int(n / cycle) + 1):
            t0 = k * cycle
            for f, z, a, arm in ((0, 0, 0, .6), (.24, -high, .62, .15), (.42, up * .6, .05, 2.5), (.6, up, .45, 2.75), (.8, up * .45, .1, 2.4), (.92, -high * .7, .5, 1.6)):
                t = t0 + f * cycle
                key(p.root, "location", t, z0 + z, 2)
                for s in "LR":
                    swing(p.leg[s], 0, [(t, -a)]), swing(p.shin[s], 0, [(t, 2 * a)])
                    swing(A[s], 1, [(t, -x[s] * (arm if does == "jump" or not k and f < .4 else 2.55 + (.2 if f in (.24, .6) else -.15)))])
                swing(S, 0, [(t, a * .4)])
    elif does == "gasp":        # jumps back a little, hands fly to the cheeks
        x0, y0, z0 = p.root.location
        d = p.root.rotation_euler[2]
        for t, u, z in ((0, 0, 0), (.1, .3, .09), (.22, 1, 0), (n + .5, 1.15, 0)):
            key(p.root, "location", t, (x0 - math.sin(d) * .2 * u, y0 + math.cos(d) * .2 * u, z0 + z))
        swing(S, 0, [(0, .05), (.16, -.24), (n, -.14)]), swing(H, 0, [(0, 0), (.16, -.12), (n, .02)])
        for s in "LR":
            swing(A[s], 0, [(0, -.1), (.2, -.98), (n, -.94)]), swing(A[s], 1, [(0, -x[s] * .22), (.2, -x[s] * .5), (n, -x[s] * .46)])
            swing(F[s], 0, [(0, -.25), (.2, -2.0)] + [(.2 + k * .09, -2.0 + (.05 if k % 2 else -.05)) for k in range(1, int(n / .09) + 1)])
            swing(F[s], 2, [(0, 0), (.2, x[s] * .35)])
    elif does == "look around":
        t0 = 0
        while t0 < n + .4:
            swing(H, 2, [(t0, 0), (t0 + .2, .75), (t0 + .55, .8), (t0 + .8, -.75), (t0 + 1.2, -.8), (t0 + 1.45, 0)])
            swing(S, 2, [(t0 + .05, 0), (t0 + .28, .3), (t0 + .6, .32), (t0 + .9, -.3), (t0 + 1.25, -.32), (t0 + 1.5, 0)])
            t0 += 1.6
        swing(S, 0, [(0, .02), (.25, .14), (n, .1)])
        for s in "LR":
            A[s].rotation_euler, F[s].rotation_euler = (-.25, -x[s] * .45, 0), (-.9, 0, 0)
    elif does == "turn":        # had their back to us and whips round
        d, z0 = p.root.rotation_euler[2], p.root.location[2]
        way = -1 if d > .1 else 1
        t0 = min(.35, n * .25)
        swing(p.root, 2, [(0, d + way * 2.9), (t0, d + way * 2.95), (t0 + .32, d - way * .12), (t0 + .45, d), (n + .5, d)])
        swing(H, 2, [(0, 0), (t0 - .08, 0), (t0 + .08, -way * .6), (t0 + .4, 0)])
        key(p.root, "location", t0, z0, 2), key(p.root, "location", t0 + .15, z0 + .06, 2), key(p.root, "location", t0 + .32, z0, 2)
        for s in "LR":
            swing(A[s], 1, [(0, -x[s] * .22), (t0, -x[s] * .25), (t0 + .22, -x[s] * 1.0), (t0 + .5, -x[s] * .4)])
    elif does == "pick up":     # all the way down to the floor and up again
        g = min(.55, n * .4)
        p.grab, z0 = g, p.root.location[2]
        for t, a, lean, arm in ((0, 0, 0, 0), (g, .95, 1.1, -.55), (g + .1, .95, 1.1, -.55), (g + .5, 0, -.05, -.45), (n + .5, 0, 0, -.45)):
            key(p.root, "location", t, z0 - .54 * (1 - math.cos(a)) * p.root.scale[2], 2)
            for s in "LR":
                swing(p.leg[s], 0, [(t, -a)]), swing(p.shin[s], 0, [(t, 2 * a)])
            swing(S, 0, [(t, lean)]), swing(A["R"], 0, [(t, arm)])
        swing(F["R"], 0, [(0, -.2), (g, -.1), (g + .5, -1.3), (n, -1.3)]), swing(A["R"], 1, [(0, .2), (g, 0), (g + .5, .45), (n, .45)])
        swing(A["L"], 0, [(0, 0), (g, .5), (g + .5, 0)]), swing(H, 0, [(0, 0), (g, -.35), (g + .5, .1), (n, 0)])
    elif does == "drop":        # it slips out of the hand, and they stare after it
        p.lets_go = min(.4, n * .3)
        t0 = p.lets_go
        swing(A["R"], 0, [(0, -.5), (t0, -.55), (t0 + .12, -.8), (n, -.65)]), swing(A["R"], 1, [(0, .45), (t0 + .12, .75), (n, .65)])
        swing(F["R"], 0, [(0, -1.25), (t0, -1.25), (t0 + .12, -.75), (n, -.8)])
        swing(A["L"], 1, [(0, -.22), (t0, -.25), (t0 + .15, -.8), (n, -.6)]), swing(F["L"], 0, [(0, -.25), (t0 + .15, -.9), (n, -.8)])
        swing(H, 0, [(0, .05), (t0, .05), (t0 + .2, .42), (n, .38)]), swing(S, 0, [(0, 0), (t0, 0), (t0 + .2, .14), (n, .1)])
    elif does == "throw":
        p.lets_go = .42
        swing(A["R"], 0, [(0, -.4), (.3, -3.3), (.42, -1.9), (.52, -.7), (n, -.5)]), swing(A["R"], 1, [(0, .3), (.3, .35), (n, .2)])
        swing(F["R"], 0, [(0, -.5), (.3, -1.5), (.42, -.2), (n, -.2)])
        swing(S, 0, [(0, 0), (.3, -.32), (.46, .42), (n, .2)]), swing(S, 2, [(0, 0), (.3, -.5), (.46, .4), (n, .15)])
        swing(A["L"], 0, [(0, 0), (.3, -1.5), (.46, .5), (n, .2)])
        swing(p.leg["L"], 0, [(0, 0), (.25, -.7), (.42, -.25), (n, -.2)]), swing(p.shin["L"], 0, [(0, 0), (.25, .8), (.42, .2), (n, .15)])
    elif does == "reach":
        swing(A["R"], 0, [(0, -.2), (.3, -1.75), (n, -1.6)]), swing(F["R"], 0, [(0, -.7), (.3, -.08), (n, -.12)])
        swing(S, 0, [(0, 0), (.3, .36), (n, .4)]), swing(S, 2, [(0, 0), (.3, .4), (n, .42)])
        swing(A["L"], 0, [(0, 0), (.3, .65), (n, .6)]), swing(H, 0, [(0, 0), (.3, -.25), (n, -.25)])
        swing(p.leg["L"], 0, [(0, 0), (.3, .35), (n, .4)]), swing(p.leg["R"], 0, [(0, 0), (.3, -.35), (n, -.38)])
    elif does == "shove":       # both hands, with a run-up of one step
        x0, y0, z0 = p.root.location
        d = p.root.rotation_euler[2]
        for t, u in ((0, 0), (.24, -.07), (.38, .2), (n, .17)):
            key(p.root, "location", t, (x0 + math.sin(d) * u, y0 - math.cos(d) * u, z0))
        for s in "LR":
            swing(A[s], 0, [(0, -.2), (.24, .35), (.38, -1.55), (n, -1.4)]), swing(F[s], 0, [(0, -.4), (.24, -2.1), (.38, -.05), (n, -.15)])
        swing(S, 0, [(0, 0), (.24, -.2), (.38, .38), (n, .28)])
        swing(p.leg["L"], 0, [(0, 0), (.24, -.3), (.38, -.6), (n, -.5)]), swing(p.shin["L"], 0, [(0, 0), (.24, .6), (.38, .5), (n, .4)]), swing(p.leg["R"], 0, [(0, 0), (.38, .5), (n, .45)])
    elif does == "hug":
        for s in "LR":
            swing(A[s], 0, [(0, -.3), (.2, -1.35), (n, -1.35)]), swing(A[s], 1, [(0, -x[s] * .3), (.2, -x[s] * 1.0), (.42, x[s] * .1), (n, x[s] * .14)])
            swing(F[s], 0, [(0, -.3), (.2, -.2), (.42, -.75), (n, -.85)]), swing(F[s], 2, [(0, 0), (.2, 0), (.42, -x[s] * .8), (n, -x[s] * .85)])
        swing(S, 0, [(0, 0), (.42, .24), (n, .26)]), swing(S, 1, [(.45 + k * .3, .09 if k % 2 else -.09) for k in range(int(n / .3) + 1)])
        swing(H, 1, [(0, 0), (.42, .3), (n, .32)])
    elif does == "pull":        # leans back with all their weight, and nothing gives
        for s in "LR":
            A[s].rotation_euler = (-1.15, x[s] * .12, 0)
            swing(F[s], 0, [(k * .3, -.1 if k % 2 else -.5) for k in range(int(n / .3) + 2)])
            swing(p.leg[s], 0, [(0, 0), (.25, -.55), (n, -.6)]), swing(p.shin[s], 0, [(0, 0), (.25, .35), (n, .4)])
        swing(S, 0, [(0, .1)] + [(.25 + k * .3, -.42 if k % 2 else -.2) for k in range(int(n / .3) + 2)])
        swing(H, 0, [(k * .3, -.15 if k % 2 else .15) for k in range(int(n / .3) + 2)])
    elif does == "cry":         # shoulders shaking, head thrown back, fountains
        for s in "LR":
            for k in range(int(n / .26) + 2):                       # fists under the chin, up and down with every sob: with hanging arms it was only a wet face (scoreboard 8, cartoon 38, shot 34)
                _reach(p, s, (x[s] * .085, -.33, .47 + (.05 if k % 2 else 0)), k * .26)
        swing(S, 0, [(k * .26, .2 if k % 2 else .06) for k in range(int(n / .26) + 2)])
        swing(H, 0, [(0, 0), (.25, -.3), (n, -.26)]), swing(H, 1, [(k * .5, .12 if k % 2 else -.12) for k in range(int(n / .5) + 2)])
        tears(H, n)
    elif does == "laugh":
        swing(S, 0, [(k * .12, -.2 if k % 2 else -.04) for k in range(int(n / .12) + 2)]), swing(H, 0, [(0, 0), (.2, -.3), (n, -.26)])
        A["R"].rotation_euler, F["R"].rotation_euler = (-.5, -.12, 0), (-1.5, 0, .75)
        A["L"].rotation_euler = (0, -.35, 0)
        swing(F["L"], 0, [(k * .24, -.3 if k % 2 else -.9) for k in range(int(n / .24) + 2)])
        swing(p.leg["L"], 0, [(k * .24, 0 if k % 2 else -.18) for k in range(int(n / .24) + 2)])
    elif does == "think":       # hand on the chin
        swing(A["R"], 0, [(0, -.2), (.3, -.85), (n, -.85)]), swing(A["R"], 1, [(0, .2), (.3, -.12), (n, -.12)])
        swing(F["R"], 0, [(0, -.3), (.3, -2.05), (n, -2.0)]), swing(F["R"], 2, [(0, 0), (.3, .3), (n, .3)])
        A["L"].rotation_euler, F["L"].rotation_euler = (-.42, .1, 0), (-1.45, 0, -.75)
        swing(H, 1, [(0, 0), (.35, .2), (n * .6, .2), (n, -.12)]), swing(H, 0, [(0, 0), (.35, -.08), (n, -.04)])
    elif does in ("nod", "shake head"):
        k = range(int(n / .17) + 2)
        if does == "nod":                                           # big and slow enough to be seen: the head goes right down and the chest goes with it (cartoon 63: a story about nodding, and nobody saw one)
            deep = range(int(n / .26) + 2)
            swing(H, 0, [(i * .26, .52 if i % 2 else -.12) for i in deep]), swing(S, 0, [(i * .26, .13 if i % 2 else -.02) for i in deep])
        else:
            wide = .6 if p.spec.get("hands_down") else .42
            swing(H, 2, [(i * .17, wide if i % 2 else -wide) for i in k])
        for s in "LR":
            A[s].rotation_euler = (-.05, -x[s] * .28, 0)
        if does == "shake head" and not p.spec.get("hands_down"):   # and waves it off
            for s in "LR":
                A[s].rotation_euler = (-.75, -x[s] * .1, 0)
                swing(F[s], 2, [(i * .17, x[s] * (.45 if i % 2 else -.4)) for i in k])
                F[s].rotation_euler[0] = -.95
    elif does == "type":        # both hands on a phone or keyboard, thumbs going
        for s in "LR":
            A[s].rotation_euler = (-.55, x[s] * .1, 0)
            F[s].rotation_euler = (-1.3, 0, -x[s] * .42)
            swing(F[s], 0, [(k * .08, -1.3 + (.07 if (k + (s == "L")) % 2 else -.03)) for k in range(int(n / .08) + 2)])
        swing(H, 0, [(0, .1), (.2, .3), (n, .32)]), swing(S, 0, [(0, 0), (n, .1)])
    elif does == "kneel":       # on their knees, hands together, begging
        z0 = p.root.location[2]
        low = .42 if any(w.get("kind") == "blankets" for w in p.spec.get("wraps") or []) else .21      # a long blanket hides the legs: right down on the heels, or it looks like standing (cartoon 37, shots 30 to 42)
        late = p.spec.get("kneels_at") or 0                         # on the feet first, and then down: in the first quarter of a second nobody saw it happen
        for t, u in ((0, 0), (late, 0), (late + .28, 1), (late + .36, .93), (late + .44, 1), (n + late + .5, 1)) if not p.spec.get("knelt") else ((0, 1), (n + .5, 1)):
            key(p.root, "location", t, z0 - low * u * p.root.scale[2], 2)
            for s in "LR":
                swing(p.shin[s], 0, [(t, 1.5 * u)]), swing(p.leg[s], 0, [(t, .06 * u)])
        for s in "LR":
            swing(A[s], 0, [(0, -.2), (.35, -1.0)] + [(.35 + k * .14, -1.0 + (.1 if k % 2 else -.06)) for k in range(1, int(n / .14) + 1)])
            swing(A[s], 1, [(0, -x[s] * .22), (.35, x[s] * .14), (n, x[s] * .14)])
            swing(F[s], 0, [(0, -.3), (.35, -1.15), (n, -1.15)]), swing(F[s], 2, [(0, 0), (.35, -x[s] * .5), (n, -x[s] * .5)])
        swing(S, 0, [(0, 0), (.35, .16), (n, .1)]), swing(H, 0, [(0, 0), (.35, -.28), (n, -.24)])
    elif does == "duck down":   # folds up small, arms over the head
        z0, a = p.root.location[2], 1.05
        for t, u in ((0, 0), (.18, 1), (n + .5, 1)):
            key(p.root, "location", t, z0 - .54 * (1 - math.cos(a * u)) * p.root.scale[2], 2), swing(S, 0, [(t, .62 * u)])
            for s in "LR":
                swing(p.leg[s], 0, [(t, -a * u)]), swing(p.shin[s], 0, [(t, 2 * a * u)])
                swing(A[s], 0, [(t, -2.35 * u)]), swing(F[s], 0, [(t, -.3 - 1.6 * u)]), swing(A[s], 1, [(t, -x[s] * (.22 + .1 * u))])
        swing(H, 0, [(0, 0), (.18, -.2), (n * .6, -.2), (n * .75, -.5), (n, -.45)])
    elif does == "trip":        # one step too many, then flat on the face
        x0, y0, z0 = p.root.location
        d, late = p.root.rotation_euler[2], 9 if p.spec.get("down") else 0      # lies there since an earlier shot
        for t, u, z, r in ((0, -1.3, 0, 0), (.22, -.95, 0, .1), (.4, -.75, .22, .75), (.56, -.6, .17, 1.52), (.66, -.55, .22, 1.42), (.76, -.53, .17, 1.52), (n + .7, -.53, .17, 1.52)):
            key(p.root, "location", t - (late if t < n else 0), (x0 + math.sin(d) * u, y0 - math.cos(d) * u, z0 + z)), swing(p.root, 0, [(t - (late if t < n else 0), r)])
        for s in "LR":
            swing(A[s], 0, [(-late, -.3 * x[s]), (.22 - late, .4 * x[s]), (.45 - late, -2.6), (n, -2.7)])
            swing(p.leg[s], 0, [(-late, .4 * x[s]), (.2 - late, -.5 * x[s]), (.45 - late, .5), (.6 - late, .1), (n, .05)]), swing(p.shin[s], 0, [(-late, .3), (.45 - late, 1.0), (.7 - late, .9 if s == "L" else .1), (1.1 - late, .05), (n, .05)])
        swing(H, 0, [(-late, 0), (.4 - late, -.5), (.56 - late, -.45), (.62 - late, -.2), (n, -.35)])
    elif does == "knock":
        A["R"].rotation_euler = (-1.75, .1, 0)
        swing(F["R"], 0, [(k * .13, -.35 if k % 2 else -1.0) for k in range(int(n / .13) + 2)]), swing(S, 0, [(k * .13, .12 if k % 2 else .05) for k in range(int(n / .13) + 2)])
    elif does == "stand up":
        z0 = p.root.location[2]
        low = z0 - (p.hips.location[2] - .13) * p.root.scale[2]
        for t, z, a, b, lean in ((0, low, -1.5, 0, 0), (.12, low, -1.5, .5, .3), (.34, z0 - .12, -.7, 1.3, .6), (.55, z0, 0, 0, -.06), (n + .5, z0, 0, 0, 0)):
            key(p.root, "location", t, z, 2), swing(S, 0, [(t, lean)])
            for s in "LR":
                swing(p.leg[s], 0, [(t, a)]), swing(p.shin[s], 0, [(t, b)])
                swing(A[s], 1, [(t, -x[s] * (.3 + .6 * lean))])
    elif does == "cut":
        A["R"].rotation_euler, A["L"].rotation_euler, F["L"].rotation_euler = (-.75, .05, 0), (-.7, 0, 0), (-.8, 0, -.4)
        swing(F["R"], 0, [(k * .16, -.45 if k % 2 else -.95) for k in range(int(n / .16) + 2)]), swing(H, 0, [(0, .1), (.2, .32), (n, .32)])
        S.rotation_euler[0] = .22
    elif does == "eat":
        swing(A["R"], 0, [(k * .3, -.95 if k % 2 else -.6) for k in range(int(n / .3) + 2)]), swing(F["R"], 0, [(k * .3, -2.05 if k % 2 else -1.45) for k in range(int(n / .3) + 2)])
        swing(A["R"], 1, [(0, .1), (.2, -.12), (n, -.12)]), swing(F["R"], 2, [(0, 0), (.2, .3), (n, .3)])
        swing(H, 0, [(k * .15, .12 if k % 2 else .0) for k in range(int(n / .15) + 2)])
    elif does == "crawl":       # on hands and knees, across the picture
        x0, y0, z0 = p.root.location
        d, go, k = p.root.rotation_euler[2], min(room, .55 * n), p.root.scale[2]
        p.root.rotation_euler[0] = 1.32
        p.home, p.low = (x0, y0), .75
        for i in range(int(n / .1) + 3):
            t = i * .1
            u, w = t / max(.1, n) - .5, math.sin(t * 7.5)
            back = .55 * k                                          # the hips are where they stood
            key(p.root, "location", t, (x0 + math.sin(d) * (go * u - back), y0 - math.cos(d) * (go * u - back), z0 + .3 * k + .015 * abs(w)))
            for s, q in (("L", w), ("R", -w)):
                swing(p.leg[s], 0, [(t, -1.35 - .28 * q)]), swing(p.shin[s], 0, [(t, 1.5)])
                swing(A[s], 0, [(t, -1.35 + .3 * q)]), swing(F[s], 0, [(t, -.12)]), swing(A[s], 1, [(t, -x[s] * .08)])
        swing(H, 0, [(0, -.75), (n, -.75)])
    elif does in ("climb", "hang"):
        pass                                                       # aloft() does it
    else:
        swing(S, 1, [(0, -.02), (n / 2, .03), (n, -.02)])
        swing(H, 1, [(0, .03), (n / 2, -.04), (n, .03)])


UPPER = ("wave", "arms up", "panic", "scream", "pour", "hold", "raise", "point", "facepalm", "shrug", "call", "announce", "cry", "laugh", "think", "nod",
         "shake head", "type", "cut", "eat", "swat", "throw", "drop", "look around", "reach", "stand", "hips", "knock",
         "shiver", "wipe sweat", "fan")                             # leave the legs alone (bodies.UPPER is the same list)
SEATED = ("sit", "kneel")
LYING = ("sleep", "carried", "fall", "fly", "trip", "crawl")
GOES = ("walk", "run", "sneak")


LEAN = .2                        # how much the ladder in rooftop() leans, in metres a metre
FREE = ("wave", "scream", "point", "raise", "call", "announce", "facepalm", "hold", "swat", "throw", "drop", "cry", "think", "knock", "reach", "eat", "gasp", "pick up", "shrug", "laugh")


def aloft(p, where, does, n, moving, seed=0):
    """Somebody on the ladder or hanging from the roof's edge: whatever else they do, the feet keep a step and the hands keep hold. foot = on the lawn, holding
    the ladder for somebody, as long as they do nothing else."""
    if where == "foot" and does not in ("stand", "hold", "reach", "climb", "look around", "laugh", "nod"):
        return
    A, F, x = p.arm, p.fore, {"L": 1, "R": -1}
    keys = TAKE["keys"]
    grip = {o.name for o in ([p.root, p.hips] + [d[s] for d in (p.leg, p.shin) for s in "LR"])}
    if where == "foot":
        grip = {d[s].name for d in (A, F) for s in "LR"}
    elif where == "edge":
        grip |= {d[s].name for d in (A, F) for s in "LR"} | {p.spine.name}
    elif does not in FREE:
        grip |= {d[s].name for d in (A, F) for s in "LR"}
    elif does != "scream":
        grip |= {A["L"].name, F["L"].name}                          # one hand is enough
    else:
        grip |= {A["L"].name, F["L"].name}
    for k in [k for k in keys if k[0] in grip]:
        del keys[k]
    x0, y0, z0 = p.root.location
    s0 = p.root.scale[2]
    if where == "foot":
        for i in range(int(n / .3) + 3):
            for s in "LR":
                swing(A[s], 0, [(i * .3, -1.5 + .05 * math.sin(i * 1.9 + x[s]))]), swing(A[s], 1, [(i * .3, -x[s] * .05)]), swing(F[s], 0, [(i * .3, -.25)])
        return
    if where == "edge":
        reach, z0 = 1.76 * s0, -1.76 * s0 - .04
        wild = 1.0 if does in ("panic", "scream", "hang", "gasp") else .55
        for i in range(int(n / .2) + 3):
            t = i * .2
            r = .07 * wild * math.sin(t * 3.4 + seed)
            key(p.root, "location", t, (x0 - math.sin(r) * reach, y0, z0 + (1 - math.cos(r)) * reach)), swing(p.root, 1, [(t, r)])
            for s in "LR":
                k = math.sin(t * 6.5 + (0 if s == "L" else math.pi) + seed)
                swing(p.leg[s], 0, [(t, -.3 * wild - .55 * wild * k)]), swing(p.shin[s], 0, [(t, .45 * wild + .45 * wild * k)])
                swing(A[s], 1, [(t, -x[s] * 2.86)]), swing(F[s], 1, [(t, -x[s] * .02)]), swing(F[s], 0, [(t, -.05)]), swing(A[s], 0, [(t, .0)])
        return
    up = .75 if moving else 0.0                                      # one step is .27 m
    speed = up / max(.5, n)
    for i in range(int(n / .1) + 3):
        t = i * .1
        z = (min(t, n) - n) * speed
        w = math.sin(math.pi * (min(t, n) - n) * speed / .27) if moving else (.85 if seed % 2 else -.85)
        key(p.root, "location", t, (x0 + z * LEAN, y0, z0 + z))
        for s in "LR":
            v = .5 + .5 * w * x[s]                                   # 1 = this knee is up, and the other hand reaches
            swing(p.leg[s], 0, [(t, -.35 - .95 * v)]), swing(p.shin[s], 0, [(t, .55 + 1.0 * v)])
            if A[s].name in grip:
                swing(A[s], 0, [(t, -1.95 + .55 * v)]), swing(A[s], 1, [(t, -x[s] * .08)]), swing(F[s], 0, [(t, -.75 - .35 * v)])
    if p.spine.name not in {k[0] for k in keys if k[1] == "rotation_euler"}:
        swing(p.spine, 0, [(0, .06), (n, .06)])


def _curve(keys):
    """t -> value, smoothly through the keys and never past them (monotone cubic, much like Blender's own)."""
    pts = {}
    for t, v in keys:
        pts[round(max(0.0, t), 4)] = v
    ts = sorted(pts)
    vs = [pts[t] for t in ts]
    if len(ts) == 1:
        return lambda t: vs[0]
    d = [(b - a) / (q - p) for a, b, p, q in zip(vs, vs[1:], ts, ts[1:])]
    m = [0.0] + [0.0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])] + [0.0]

    def at(t):
        if t <= ts[0]:
            return vs[0]
        if t >= ts[-1]:
            return vs[-1]
        i = next(k for k in range(len(ts) - 1) if t <= ts[k + 1])
        h = ts[i + 1] - ts[i]
        u = (t - ts[i]) / h
        return ((1 + 2 * u) * (1 - u) ** 2 * vs[i] + u * (1 - u) ** 2 * h * m[i] + u * u * (3 - 2 * u) * vs[i + 1] + u * u * (u - 1) * h * m[i + 1])
    return at


def _smooth(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def shaken(p, body, ph):
    """{(joint, axis): t -> how much further it turns}: shivering, trembling and sobbing, while they do anything else. Small and fast: a shiver is felt, it isn't a dance."""
    out = {}

    def more(o, axis, fn):
        old = out.get((o, axis))
        out[(o, axis)] = (lambda t: old(t) + fn(t)) if old else fn
    cold, fear, sob = body.get("shiver", 0), body.get("tremble", 0), body.get("sob", 0)
    k = max(cold, .7 * fear)
    if k:
        fits = lambda t: k * (.72 + .28 * math.sin(t * 2.6 + ph[4]))      # noqa: E731    it comes in waves
        more(p.hips, 1, lambda t: .028 * fits(t) * math.sin(t * 36)), more(p.hips, 2, lambda t: .03 * fits(t) * math.sin(t * 41 + 1))
        more(p.head, 1, lambda t: .11 * fits(t) * math.sin(t * 39 + 2)), more(p.head, 2, lambda t: .07 * fits(t) * math.sin(t * 34))
        for s in "LR":
            more(p.fore[s], 0, lambda t, q=1 if s == "L" else 2: .12 * fits(t) * math.sin(t * 37 + q))
            more(p.leg[s], 0, lambda t, q=1 if s == "L" else -1: .03 * fits(t) * math.sin(t * 38) * q)
    if cold:
        more(p.spine, 0, lambda t: .1 * cold), more(p.neck, 0, lambda t: .07 * cold)
    if sob:
        jerk = lambda t: sob * max(0.0, math.sin(t * 8.5)) ** 3      # noqa: E731
        more(p.spine, 0, lambda t: .1 * sob - .13 * jerk(t)), more(p.head, 0, lambda t: .16 * sob - .14 * jerk(t))
        for s, q in (("L", -1), ("R", 1)):
            more(p.arm[s], 1, lambda t, q=q: q * .16 * jerk(t))
    return out


def chews(p, when, n):
    """A mouth full of food: both cheeks bulge out, one after the other."""
    skin, a = mat(_warm(p.c["skin"]), .5), when[0]
    for k, x in enumerate((1, -1)):
        o = ball((.075, .07, .07), (x * .13, -.125, .085), skin, p.head, seg=20)
        full, t, i = tuple(o.scale), a, 0
        key(o, "scale", 0, (.0001,) * 3), key(o, "scale", max(.001, a - .01), (.0001,) * 3)
        while t < min(when[1], n) + .2:
            s = 1.0 if (i + k) % 2 else .72
            key(o, "scale", t + .06, tuple(v * s for v in full))
            t, i = t + .2, i + 1


def fumes(p, n, how, seed=0):
    """Boiling with rage: red cheeks and forehead, and a plume of smoke that stands on the top of the head and goes along with it. Jarvis couldn't learn it as a drawing of its own (cartoon 82)."""
    red, r = mat("#d9432f", .6), random.Random(seed + 5)
    for s in (1, -1):
        ball((.056, .014, .04), (s * .125, -.161, .135), red, p.head, (0, 0, s * .6))
    grey = [mat(c, 1) for c in ("#6d6a70", "#85828a", "#a09da5")]
    for i in range(30):
        o, off = ball(.1 * (.75 + .25 * how), (0, 0, .42), grey[i % 3], p.head, seg=12), (i + r.uniform(-.3, .3)) / 30
        way, out, fat = r.uniform(0, 6.283), r.uniform(.2, 1), r.uniform(.85, 1.2)
        for k in range(int((n + .3) / .3) + 1):
            t = k * .3
            u = (off + t / 1.9) % 1
            if u < .3 / 1.9 and k:                                  # back down at the source, too small to be seen on the way
                key(o, "scale", max(0, t - .02), (0, 0, 0))
            w = (.05 + .2 * u) * out
            key(o, "scale", t, (fat * (.35 + .95 * u),) * 3)
            key(o, "location", t, (math.cos(way) * w + math.sin(u * 4 + seed) * .06 * u, math.sin(way) * w * .6 + .03, .42 + u * (.55 + .3 * how)))


def bodily(p, c, n, seed=0):
    """What can be seen on a body: blue lips and frosty breath, drops down a red face, water that drips off."""
    body, r = c.get("body") or {}, random.Random(seed + 11)
    x = {"L": 1, "R": -1}
    cold, hot, wet = body.get("shiver", 0), body.get("sweat", 0), body.get("wet", 0)

    def drop(joint, a, z0, z1, r0, size, first, every):
        """One that runs down a round body from z0 to z1, again and again."""
        o, t = ball((size, size * .75, size * 1.35), (0, 0, z0), mat("#8fd0f7", .05, coat=1), joint, seg=12), first
        while t < n + .1:
            for dt, z in ((0, z0), (every * .72, z1)):
                key(o, "location", max(0, t + dt), (math.sin(a) * r0, -math.cos(a) * r0, z))
            for dt, k in ((-.02, .001), (.06, 1), (every * .7, 1), (every * .74, .001)):
                key(o, "scale", max(0, t + dt), (k,) * 3)
            t += every
    def later(o, at):
        """Not there before that moment."""
        if at > 0 and since:
            for t, k in ((0, .0001), (max(.01, at - .03), .0001), (at + .1, 1)):
                key(o, "scale", t, (k,) * 3)
    since = 0
    if cold:
        blue, pale = mat("#5f86d6", .5), mat("#a9c4ee", .6)
        ball((.07, .02, .034), (0, -.176, .062), blue, p.head, (.12, 0, 0))
        ball((1.3, .03, 1.3), (0, .012, 0), blue, p.inner)          # and round the open mouth: wide open it covered them (scoreboard 13, cartoon 33, shot 26)
        ball((.0515, .0635, .0515), (0, -.2165, .167), mat("#86a4e2", .45), p.head)
        for s in "LR":
            ball((.045, .012, .032), (x[s] * .125, -.163, .135), pale, p.head, (0, 0, x[s] * .6))
        if cold > .9 and c.get("does") not in ("sleep", "fall", "carried"):
            t = .15 + r.uniform(0, .3)
            while t < n:                                            # breath in the cold air
                for i in range(3):
                    o, side = ball(.05, (0, -.3, .08), mat("#f3f8ff", .9), p.head, seg=12), (i - 1) * .05
                    for dt, u, y, z, k in ((-.02, .12, 0, 0, .001), (.05, .17, .02, .03, .3), (.35, .3, .08, .12, .6), (.7, .42, .1, .26, .001)):      # out of the corner of the mouth and away to the side: straight ahead it lay on the mouth like cotton wool (scoreboard 7, cartoon 33, shots 1, 6, 12 and 14)
                        key(o, "location", max(0, t + dt + i * .05), (u + side, -.27 - y, .03 + z)), key(o, "scale", max(0, t + dt + i * .05), (k,) * 3)
                t += 1.25
    if body.get("sob") and "cry" not in (c.get("does"), (c.get("next") or [None])[0]):      # on their knees, or with something in the hands: it's still seen that they cry (scoreboard 8, cartoon 33, shot 28)
        tears(p.head, n)
    if body.get("fume"):
        fumes(p, n, body["fume"], seed)
    if hot:
        red = mat("#ef7d62", .6)
        for s in "LR":
            ball((.05, .014, .036), (x[s] * .125, -.161, .135), red, p.head, (0, 0, x[s] * .6))
        for i, a in enumerate((-1.0, .95, -.72, 1.25, .62)[:3 + round(2 * hot)]):
            drop(p.head, a, .36, .06, .212, .021, -i * .37, 1.15 + .13 * i)
    if wet:
        since = body.get("wet_from", 0)                              # from when the water has hit them
        shine = mat("#bfe6ff", .05, coat=1)
        for i in range(round(16 * wet)):                            # beads on the clothes and the face
            a, z = r.uniform(-1.3, 1.3), r.uniform(.04, .46)
            k = .262 - max(0, z - .2) * .16
            later(ball((.012, .008, .02), (math.sin(a) * k * p.c["belly"], -math.cos(a) * k * p.c["belly"], z), shine, p.spine, seg=10), since + r.uniform(0, .3))
        for i, a in enumerate((-1.1, -.5, .45, 1.05, 0)):
            drop(p.head, a, .4 if i != 4 else -.03, .02 if i != 4 else -.4, .214 if i != 4 else .2, .019, (since or -.01) - i * .21 * (not since) + i * .07 * bool(since), .8 + .09 * i)
        if c.get("does") not in ("sleep", "fall", "carried", "fly") and not (c.get("beats") or {}).get("seat") and not c.get("on"):
            later(ball((.42, .32, .006), (p.root.location[0], p.root.location[1] - .05, p.ground + .008), mat("#7cc4e8", .05, coat=1), None), since + .4 * bool(since))


def _look(p, at):
    """(left-right, up-down) to turn the eyes from straight ahead to a point; "camera" = straight at us."""
    x, y = p.root.location[:2]
    d = p.root.rotation_euler[2]
    dx, dy = (at[0] - x, at[1] - y) if at != "camera" else (0, -2.5)
    yaw = (math.atan2(dx, -dy) - d + math.pi) % (2 * math.pi) - math.pi
    up = 0 if at == "camera" else math.atan2(at[2] - p.ground - 1.4 * p.root.scale[2], max(.35, math.hypot(dx, dy)))
    return max(-1.35, min(1.35, yaw)), max(-.7, min(.5, up))


def perform(p, c, n, seed=0, space=False, room=1.0):
    """What somebody does in a shot, written into every frame: one action, or two that run into each other ("next": [action, from
    when]). On top of both comes what makes a body look alive: weight, follow-through, a wandering look and small shifts."""
    global TAKE
    does, nxt = c.get("does", "stand"), c.get("next")
    p.mirror = bool(c.get("mirror"))
    names = {o.name: o for o in p.joints}
    base = {(o.name, w, i): getattr(o, w)[i] for o in p.joints for w in ("location", "rotation_euler", "scale") for i in range(3)}
    z0, takes, home = p.root.location[2], [], None
    p.grab = p.lets_go = None

    def record(what, length, first, since=0.0):
        global TAKE
        for (o, w, i), v in base.items():
            getattr(names[o], w)[i] = v
        for i, v in enumerate(first):
            p.root.location[i] = v
        TAKE = {"joints": names, "keys": {}, "from": since}
        try:
            act(p, what, length, room, bool(nxt or p.spec.get("arrives")))
            if c.get("phone"):                                      # in the middle of a call: whatever else they do, that hand stays at the ear
                ear, k = ("L", -1) if c.get("calls") == "L" else ("R", 1)
                own = {p.arm[ear].name, p.fore[ear].name}
                for k in [k for k in TAKE["keys"] if k[0] in own]:
                    del TAKE["keys"][k]
                p.arm[ear].rotation_euler, p.fore[ear].rotation_euler = (-.25, k * 1.0, 0), (0, k * 2.5, 0)
            if c.get("on"):
                aloft(p, c["on"], what, length, what in ("climb", "walk", "run", "sneak"), seed)
            elif space:
                TAKE["keys"].pop((p.root.name, "location", 2), None), TAKE["keys"].pop((p.root.name, "rotation_euler", 1), None)
                afloat(p, length, seed)
            keys = TAKE["keys"]
        finally:
            TAKE = None
        still = {k: getattr(names[k[0]], k[1])[k[2]] for k in base}
        return {k: _curve(keys[k]) if k in keys else (lambda t, v=still[k]: v) for k in base}, set(keys)

    start = tuple(p.root.location[:2])
    at = min(max(.25, nxt[1]), max(.3, n - .35)) if nxt else None
    first, moving = record(does, at if nxt and (does in GOES or OWN_MOVES.get(does, {}).get("goes")) else n, start)
    home = getattr(p, "home", None)
    grab, go = p.grab, p.lets_go
    takes.append(first)
    if nxt:
        here = tuple(first[(p.root.name, "location", i)](at) for i in (0, 1))
        then, more = record(nxt[0], n - at, here if does not in LYING else start, at)
        if does in SEATED and nxt[0] in UPPER:                      # still on the floor, with new arms
            low = {o.name for o in [p.root, p.hips] + [d[s] for d in (p.leg, p.shin) for s in "LR"]}
            then.update({k: (lambda t, f=first[k]: f(t + at)) for k in base if k[0] in low})
        takes.append(then)
        moving = {k for k in base if k in moving or k in more or abs(first[k](at) - then[k](0)) > 1e-4}
        grab, go = (grab if grab is not None else p.grab + at if p.grab is not None else None), (go if go is not None else p.lets_go + at if p.lets_go is not None else None)
    p.grab, p.lets_go = grab, go
    p.home = home or start                                          # where the camera expects them
    down = does if does in SEATED and (not nxt or nxt[0] in UPPER) else nxt[0] if nxt else ""
    if down in SEATED:                                              # the camera sits down with them
        p.low = {"sit": .46, "kneel": .25}[down]
    last = nxt[0] if nxt else does
    # a hand that holds something up keeps it up while the legs walk
    if does in GOES and c.get("holds") and not c.get("phone"):
        r = p.arm["R"].name, p.fore["R"].name
        for k, v in {(r[0], 0): -.5, (r[0], 1): .3, (r[1], 0): -1.35}.items():
            takes[0][(k[0], "rotation_euler", k[1])] = lambda t, v=v: v + .05 * math.sin(t * 11)

    def pose(k, t):
        if not nxt:
            return takes[0][k](t)
        a, b, w = takes[0][k](t), takes[1][k](max(0, t - at)), _smooth((t - at) / .26)
        return a + (b - a) * w

    f, frames = fps(), max(2, round(n * fps()) + 1)
    lying = does in LYING or last in LYING or any(OWN_MOVES.get(d, {}).get("flat") for d in (does, last))
    real = any("recorded" in OWN_MOVES.get(d, {}) for d in (does, last))      # moves by itself: no weight to shift, no late muscles
    calm = c.get("on") in (None, "foot") and not lying and not real and does not in GOES and does not in ("jump", "cheer", "dance", "stomp", "kick")
    rnd = random.Random(seed * 31 + 7)
    ph = [rnd.uniform(0, 6.3) for _ in range(6)]
    looks = [] if lying or does == "turn" else [(t, _look(p, q)) for t, q in c.get("looks") or [[0, "camera"]]]
    springy = {o.name for o in [p.spine, p.neck, p.head] + [d[s] for d in (p.arm, p.fore) for s in "LR"]}
    extra = {}                                                      # (joint, axis) -> t -> added turn

    def add(o, axis, fn):
        extra[(o.name, axis)] = fn
    loose = .35 if last == "stand" and does == "stand" else .2
    add(p.head, 1, lambda t: loose * (.09 * math.sin(t * 2.1 + ph[0]) + .05 * math.sin(t * 5.3 + ph[1])))
    add(p.spine, 2, lambda t: loose * .12 * math.sin(t * 1.7 + ph[2]))
    if calm and does not in SEATED and last not in SEATED and not space:      # weight from one leg to the other
        lean = lambda t: .028 * math.sin(t * 2.3 + ph[3])           # noqa: E731
        base_x = p.hips.location[0]
        first_x = takes[0][(p.hips.name, "location", 0)]
        takes[0][(p.hips.name, "location", 0)] = lambda t: first_x(t) + lean(t)
        if nxt:
            takes[1][(p.hips.name, "location", 0)] = lambda t: base_x + lean(t + at)
        moving.add((p.hips.name, "location", 0))
        for s in "LR":
            add(p.leg[s], 1, lambda t: lean(t) / .55)
        add(p.spine, 1, lambda t: -lean(t) * 1.6)

    for (o, axis), fn in shaken(p, c.get("body") or {}, ph).items():      # what their body goes through, on top of all that
        old = extra.get((o.name, axis))
        add(o, axis, (lambda t, a=old, b=fn: a(t) + b(t)) if old else fn)

    def gaze(t, i):
        v = looks[0][1][i]
        for t1, q in looks[1:]:
            v += (q[i] - v) * _smooth((t - t1) / .16)
        return v
    if looks:
        add(p.neck, 2, lambda t: max(-.55, min(.55, .5 * gaze(t, 0)))), add(p.neck, 0, lambda t: -.45 * gaze(t, 1))
        for i in range(frames):
            t = i / f
            for s, x in (("L", 1), ("R", -1)):
                rest = gaze(t, 0) - max(-.55, min(.55, .5 * gaze(t, 0)))
                p.lid[s].location = (max(-.022, min(.022, rest * .05 + gaze(t, 0) * .012)), -.012, max(-.022, min(.022, gaze(t, 1) * .045)))
                p.lid[s].keyframe_insert("location", frame=1 + i)

    p.path = [tuple(pose((p.root.name, "location", a), i / f) for a in range(3)) for i in range(frames)]
    held = bool(c.get("holds"))
    for k in base:
        name, what, axis = k
        plus = extra.get((name, axis)) if what == "rotation_euler" else None
        if k not in moving and not plus:
            getattr(names[name], what)[axis] = takes[0][k](0)
            continue
        want = [pose(k, i / f / 8) + (plus(i / f / 8) if plus else 0) for i in range(frames * 8)]
        if what == "rotation_euler" and name in springy and not real:            # muscles, not motors: a little late, and past the mark before it settles
            v, speed, w, h = want[0], 0.0, 2 * math.pi * 5.5, 1 / f / 8
            for i, q in enumerate(want):
                speed += (w * w * (q - v) - 2 * .55 * w * speed) * h
                v += speed * h
                want[i] = v
        o = names[name]
        for i in range(frames):
            getattr(o, what)[axis] = want[i * 8]
            o.keyframe_insert(what, index=axis, frame=1 + i)
        for s in "LR":                                              # loose wrists drag behind the forearm
            if name == p.fore[s].name and what == "rotation_euler" and axis == 0 and not (held and s == "R"):
                for i in range(frames):
                    v = (want[min(len(want) - 1, i * 8 + 4)] - want[max(0, i * 8 - 4)]) * f
                    p.hand[s].rotation_euler[0] = max(-.6, min(.6, -.045 * v))
                    p.hand[s].keyframe_insert("rotation_euler", index=0, frame=1 + i)
    return [t for t, _ in looks[1:]]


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


def splash(at, to, m, n=26, start=.0, last=.5, seed=3, size=(.012, .04), up=.38):
    r = random.Random(seed)
    for i in range(n):
        o = ball(r.uniform(*size), at, m, seg=14)
        t0 = start + last * i / n
        end = Vector(to) + Vector((r.uniform(-.13, .13), r.uniform(-.12, .12), 0))
        key(o, "scale", 0, (0, 0, 0)), key(o, "scale", max(0.001, t0), (0, 0, 0)), key(o, "scale", t0 + .04, (1, 1, 1))
        for k in range(7):
            u = k / 6
            p = Vector(at).lerp(end, u)
            p.z += up * math.sin(math.pi * u) * r.uniform(.8, 1.1)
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


def fridge(at, parent=None, rot=(0, 0, 0), color="#e2574c"):
    e, m, chrome = empty(at, parent, rot), mat(color, .3, coat=.7), mat("#d5d8de", .15, 1.0)
    white = mat("#eef4f8", .4, glow=.45)
    box((.78, .72, .62), (0, 0, 1.59), m, e, bevel=.07, seg=5), box((.035, .05, .24), (-.3, -.385, 1.5), chrome, e, bevel=.012)
    for s, at in (((.78, .05, 1.25), (0, .33, .64)), ((.05, .64, 1.25), (-.365, .02, .64)), ((.05, .64, 1.25), (.365, .02, .64)), ((.76, .64, .06), (0, .02, .05)), ((.76, .64, .06), (0, .02, 1.23))):
        box(s, at, m, e, bevel=.015)
    box((.68, .02, 1.12), (0, .295, .64), white, e, bevel=0)
    for z in (.36, .7):                                             # two shelves with something on the lower one
        box((.68, .56, .02), (0, .01, z), white, e, bevel=.004).name = "fridge shelf"
    for x, h, c in ((-.2, .2, "#7cc47e"), (-.02, .14, "#f5a742"), (.17, .22, "#5aa7e0")):
        tube(.055, h, (x, .05, .37 + h / 2), mat(c, .5), e).name = "fridge food"
    leaf = empty((.38, -.3, 0), e)                                  # the big door, on its hinge
    leaf.name = "fridge door"
    box((.78, .1, 1.25), (-.38, -.02, .64), m, leaf, bevel=.05, seg=5), box((.035, .05, .34), (-.68, -.085, 1.02), chrome, leaf, bevel=.012)
    box((.6, .02, 1.05), (-.38, .035, .64), white, leaf, bevel=.01)
    return e


def curtain(at, parent=None, rot=(0, 0, 0), color="#d9503f"):
    """A closed curtain on its rail, down to a hand's breadth above the floor: whoever stands behind it shows only their shoes."""
    e, m = empty(at, parent, rot), mat(color, .9)
    for i in range(15):
        tube(.07, 1.98, (-.7 + i * .1, .02 * (i % 2), 1.21), m, e, bevel=0, seg=16)
    tube(.022, 1.75, (0, 0, 2.24), mat("#c79a4a", .3, .9), e, (0, math.pi / 2, 0), bevel=0)
    for x in (-.87, .87):
        ball(.045, (x, 0, 2.24), mat("#c79a4a", .3, .9), e), tube(.012, .8, (x * .97, .4, 2.24), mat("#c79a4a", .3, .9), e, (math.pi / 2, 0, 0), bevel=0)
    return e


def loose_couch(at, parent=None, rot=(0, 0, 0), color="#f7f1e3"):
    """The couch as a thing that can fly, fall and be carried."""
    e = couch((0, 0, 0), 0, color)
    e.parent, e.location, e.rotation_euler = parent, at, rot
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


def bucket(at, parent=None, rot=(0, 0, 0), color="#4aa3df"):
    e = empty(at, parent, rot)
    lathe([(.001, 0), (.085, 0), (.09, .01), (.12, .2), (.126, .205), (.115, .2), (.084, .02), (.001, .02)], (0, 0, 0), mat(color, .35), e, smooth=0)
    _place(_torus(.118, .005), (0, 0, .2), mat("#c9ced6", .3, .8), e, (1.15, 0, 0))
    return e


def phone(at, parent=None, rot=(0, 0, 0), color="#22242c", words=""):
    """words = a message on it: then it's a big phone, for a close look."""
    e = empty(at, parent, rot)
    if words:
        box((.42, .03, .74), (0, 0, .4), mat(color, .3), e, bevel=.05), box((.38, .01, .66), (0, -.014, .4), mat("#dff0ff", .4, glow=.45), e, bevel=.004)
        lines = words.split()[:3]
        box((.33, .012, .1 + .085 * len(lines)), (0, -.02, .43), mat("#3478f6", .4, glow=.35), e, bevel=.005)
        for i, w in enumerate(lines):
            text(w, min(.085, .42 / max(4, len(w))), (0, -.03, .43 + ((len(lines) - 1) / 2 - i) * .085), mat("#ffffff", .5, glow=.8), e, depth=.001)
        return e
    box((.075, .014, .15), (0, 0, 0), mat(color, .3), e, bevel=.012), box((.065, .004, .13), (0, -.007, 0), mat("#8fd3ff", .3, glow=.9), e, bevel=0)
    return e


def desk_phone(at, parent=None, rot=(0, 0, 0), color="#d8443a", words=""):
    """A telephone that rings on a little table, big enough to be the point of the picture."""
    e = empty(at, parent, rot)
    tube(.3, .04, (0, 0, .62), mat("#8a5a34", .6), e), tube(.03, .62, (0, 0, .31), mat("#6b4427", .6), e), tube(.17, .03, (0, 0, .015), mat("#6b4427", .6), e)
    red, dark, b = mat(color, .3, coat=.8), mat("#2b2f3a", .4), empty((0, 0, .64), e)
    box((.36, .28, .12), (0, 0, .07), red, b, bevel=.04), box((.24, .18, .09), (0, .02, .16), red, b, bevel=.03)
    tube(.085, .03, (0, -.09, .16), mat("#fffaf0", .5), b, (.9, 0, 0)), tube(.03, .036, (0, -.095, .164), dark, b, (.9, 0, 0))
    top = empty((0, .02, .26), b)
    box((.4, .07, .05), (0, 0, .02), red, top, bevel=.02)
    for x in (-1, 1):
        ball((.065, .06, .05), (x * .19, 0, -.01), red, top)
    n = bpy.context.scene.frame_end / fps()
    for i in range(int(n / .06) + 2):                               # it rings
        on = (i * .06) % 1.0 < .6
        key(top, "rotation_euler", i * .06, (.1 if i % 2 else -.1) * on, 1), key(top, "location", i * .06, .26 + (.03 if i % 2 and on else 0), 2)
    return e


def pan(at, parent=None, rot=(0, 0, 0), color="#2c2c33"):
    e = empty(at, parent, rot)
    lathe([(.001, 0), (.11, 0), (.135, .045), (.128, .045), (.105, .01), (.001, .01)], (0, 0, 0), mat(color, .35, .5), e, smooth=0)
    box((.03, .19, .016), (0, .22, .04), mat("#8a4b2c", .6), e, bevel=.008)
    return e


def hammer(at, parent=None, rot=(0, 0, 0), color="#d8382c"):
    e = empty(at, parent, rot)
    steel = mat(color, .3)                                          # as big as a cartoon hammer is: a real one can't be seen on a phone
    tube(.021, .42, (0, 0, .01), mat("#b98044", .7), e), tube(.062, .27, (0, 0, .2), steel, e, (0, math.pi / 2, 0))
    for x in (-.12, .12):
        tube(.074, .05, (x, 0, .2), steel, e, (0, math.pi / 2, 0))
    return e


def pizza(at, parent=None, rot=(0, 0, 0), color="#f3c14b"):
    e, burnt = empty(at, parent, rot), max(rgb(color)[:3]) < .05
    lathe([(.001, 0), (.19, 0), (.2, .015), (.18, .03), (.165, .018), (.001, .018)], (0, 0, 0), mat("#2b1d16" if burnt else "#d08a3f", .8), e, smooth=1)
    tube(.166, .008, (0, 0, .021), mat(color, .5), e)
    for k in range(8):
        a, d = k * 2.4, .05 + .012 * k
        tube(.026, .008, (d * math.cos(a), d * math.sin(a), .027), mat("#3b1512" if burnt else "#b8322a", .5), e, seg=20)
    return e


def pizza_slice(at, parent=None, rot=(0, 0, 0), color="#f3c14b"):
    """One slice, held up by its crust: the topping to the camera, the tip to the right."""
    e = empty(at, parent, rot)
    for y, k, m in ((.0, 1.0, mat("#d9a257", .8)), (-.014, .93, mat(color, .5))):
        a, b = [(0, y + d, z * k) for d in (0, -.016) for z in (.15, -.15)], [(.36 * k, y + d, 0) for d in (0, -.016)]
        me = bpy.data.meshes.new("slice")
        me.from_pydata([a[0], a[1], b[0], a[2], a[3], b[1]], [], [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
        me.update()
        o = bpy.data.objects.new("slice", me)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(m)
        o.parent = e
    tube(.027, .31, (0, -.012, 0), mat("#c07a35", .8), e, bevel=.02)
    for x, z in ((.075, .06), (.08, -.055), (.165, .012), (.25, -.006)):
        tube(.031 if x < .2 else .024, .01, (x, -.034, z), mat("#b8322a", .5), e, (math.pi / 2, 0, 0), seg=20)
    return e


def money(at, parent=None, rot=(0, 0, 0), color="#5fae62"):
    e, r = empty(at, parent, rot), random.Random(3)
    for k in range(7):
        box((.17, .075, .004), (r.uniform(-.02, .02), r.uniform(-.012, .012), k * .006), mat(color if k % 2 else "#7cc47e", .8), e, (0, 0, r.uniform(-.3, .3)), 0)
    return e


def fingers(at, parent=None, rot=(0, 0, 0), color="#f0c3a0", words="3"):
    """So many fingers on top of a round hand: "a second try's three dollars" (cartoon 59, shot 9)."""
    e, many = empty(at, parent, rot), max(1, min(5, int(words) if str(words).isdigit() else 3))
    for k in range(many):
        a = (k - (many - 1) / 2) * (.42 if many < 5 else .36)
        tube(.026, .13, (math.sin(a) * .1, 0, math.cos(a) * .1), mat(color, .5), e, (0, a, 0)), ball(.026, (math.sin(a) * .165, 0, math.cos(a) * .165), mat(color, .5), e)
    return e


def hand(at, parent=None, rot=(0, 0, 0), color="#f0c3a0", words="palm"):
    """A hand that says something, over the round one: "palm" lies open and waits for money, "stop" stands flat against somebody, "thumb" goes up, "finger" is one raised finger."""
    e, skin = empty(at, parent, rot), mat(color, .5)
    rod = lambda a, b, r: (tube(r, (Vector(b) - Vector(a)).length, tuple((Vector(a) + Vector(b)) / 2), skin, e, (Vector(b) - Vector(a)).to_track_quat("Z", "Y").to_euler()), ball(r, b, skin, e))      # noqa: E731
    if words == "thumb":
        ball((.085, .075, .075), (0, 0, .01), skin, e), rod((0, -.01, .03), (0, .01, .15), .045), [rod((-.07, -.05, .045 - .035 * k), (.05, -.07, .045 - .035 * k), .02) for k in range(4)]
    elif words == "finger":
        ball((.078, .07, .075), (0, 0, .01), skin, e), rod((0, 0, .05), (0, 0, .23), .027)
    else:                                                           # forward is -y: flat on its back, or upright
        up = words == "stop"
        at3 = (lambda x, f, h: (x, -.05 - h, f)) if up else (lambda x, f, h: (x, -f, h))
        ball((.09, .03, .1) if up else (.09, .1, .03), at3(0, .05, 0), skin, e)
        for k in range(4):
            x = (k - 1.5) * .046
            rod(at3(x, .1, 0), at3(x * 1.35, .21 - .02 * abs(k - 1.5), 0 if up else .025), .021)
        for x in (-1, 1):                                           # a thumb on the side we see
            rod(at3(x * .07, .03, 0), at3(x * .135, .1, .01 if up else .05), .021) if x == -1 else None
    return e


def cake(at, parent=None, rot=(0, 0, 0), color="#f59ab5"):
    e = empty(at, parent, rot)
    tube(.17, .13, (0, 0, .07), mat(color, .6), e, bevel=.03), tube(.115, .1, (0, 0, .18), mat("#fff3e2", .6), e, bevel=.025)
    for k in range(5):
        a = k * 2 * math.pi / 5
        tube(.007, .07, (.07 * math.cos(a), .07 * math.sin(a), .26), mat("#6cc5e8", .5), e, bevel=0)
        ball((.009, .009, .016), (.07 * math.cos(a), .07 * math.sin(a), .305), mat("#ffb400", 1, glow=2), e, seg=12)
    return e


def sign(at, parent=None, rot=(0, 0, 0), color="#fff6df", words="SORRY"):
    e = empty(at, parent, rot)
    tube(.014, .6, (0, 0, .3), mat("#9a6a3c", .7), e), box((.56, .02, .3), (0, -.02, .68), mat(color, .8), e, bevel=.012)
    text(words, min(.15, .8 / max(4, len(words))), (0, -.034, .68), mat("#2b2330", .7), e, depth=.002)
    return e


def paper(at, parent=None, rot=(0, 0, 0), color="#fdfcf6", words=""):
    """A printed page, held up so people can read it."""
    e = empty(at, parent, rot)
    if words:                                                  # big letters, a word on each line: a phone screen is small
        lines = words.split()[:3]
        size = min(.13, .6 / max(4, *map(len, lines)))
        box((.46, .008, .5), (0, 0, .2), mat(color, .85), e, bevel=.002)
        for i, w in enumerate(lines):
            text(w, size, (0, -.008, .21 + ((len(lines) - 1) / 2 - i) * size * 1.15), mat("#c8202c", .7), e, depth=.001)
        return e
    box((.34, .008, .42), (0, 0, .16), mat(color, .85), e, bevel=.002)
    for i in range(8):
        box((.24 - .05 * (i % 3 == 2), .002, .012), (0, -.006, .29 - i * .034), mat("#8a90a0", .8), e, bevel=0)
    return e


def screen(at, parent=None, rot=(0, 0, 0), color="#ffffff", words="OOPS"):
    """What's on an office computer, big enough to read: an email to everyone."""
    e = empty((at[0], at[1] + .185, 1.05), parent, rot)
    light = sum(int(color[i:i + 2], 16) * k for i, k in ((1, .3), (3, .59), (5, .11))) > 165      # dark words on a light screen, white ones on the rest
    box((.56, .008, .32), (0, 0, 0), mat(color, .5, glow=.5), e, bevel=0)
    box((.56, .008, .06), (0, -.003, .13), mat("#3568d4", .5, glow=.3), e, bevel=0), text("TO: EVERYONE", .036, (0, -.009, .13), mat("#ffffff", .5, glow=.5), e, depth=.001)
    text(words, min(.13, .78 / max(4, len(words))), (0, -.008, .01), mat("#c8202c", .6) if light else mat("#ffffff", .5, glow=.8), e, depth=.001)
    box((.13, .006, .045), (.18, -.003, -.12), mat("#3568d4", .5, glow=.3), e, bevel=0), text("SENT", .028, (.18, -.008, -.12), mat("#ffffff", .5, glow=.5), e, depth=.001)
    return e


def printer(at, parent=None, rot=(0, 0, 0), color="#eef0f4", words="", toss=1):
    """An office printer that's lost its mind: it rattles and throws pages out, to one side (`toss`) so none flies at the camera or
    into somebody's face. `words` = what its big button says."""
    e, n = empty(at, parent, rot), bpy.context.scene.frame_end / fps()
    dark = mat("#2b2f3a", .5)
    body = empty((0, 0, 0), e)
    box((.78, .6, .5), (0, 0, .27), mat("#c9ced8", .6), body, bevel=.03), box((.84, .64, .34), (0, 0, .7), mat(color, .5), body, bevel=.04)
    box((.6, .03, .1), (0, -.32, .72), dark, body, bevel=.01), box((.56, .3, .02), (0, -.44, .62), mat("#c9ced8", .6), body, (-.2, 0, 0), .006)
    box((.6, .4, .05), (0, .05, .9), dark, body, bevel=.015), box((.2, .02, .08), (.26, -.325, .82), mat("#c8202c", .4, glow=1.6), body, bevel=.006)
    if words:
        box((.66, .06, .24), (0, -.2, 1.05), mat("#2b2f3a", .5), body, bevel=.02), box((.6, .06, .18), (0, -.23, 1.05), mat("#e02020", .4, glow=.9), body, bevel=.03)
        text(words, min(.15, .85 / max(4, len(words))), (0, -.265, 1.05), mat("#ffffff", .5, glow=1), body, depth=.002)
    for k in range(int(n / .07) + 2):
        key(body, "location", k * .07, ((.022, -.018)[k % 2], 0, .03 * (k % 3 == 0)))
        key(body, "rotation_euler", k * .07, (0, (.03, -.03)[k % 2], 0))
    r, page = random.Random(3), mat("#fbfaf4", .9)
    for i in range(int(n / .13) + 1):
        o, t, x = box((.24, .33, .004), (0, -.4, .72), page, e, bevel=0), i * .13, toss * r.uniform(.35, 1.2)
        for dt, at2, turn in ((0, (0, -.3, .72), (0, 0, 0)), (.2, (x * .5, -.5, 1.2 + r.uniform(0, .5)), (r.uniform(-1, 1), .5, x)),
                              (.6, (x, -.45, .05), (r.uniform(-2, 2), 1, x * 2))):
            key(o, "location", t + dt, at2), key(o, "rotation_euler", t + dt, turn)
        for tt, v in ((0, .001), (max(0, t - .01), .001), (t + .02, 1)):
            key(o, "scale", tt, (v, v, v))
    return e


def megaphone(at, parent=None, rot=(0, 0, 0), color="#e8402f"):
    """Its small end is at `at`; it points away from the face."""
    e = empty(at, parent, rot)
    tube(.045, .2, (0, -.1, 0), mat("#f4f4f0", .5), e, (math.pi / 2, 0, 0)), tube(.05, .24, (0, -.3, 0), mat(color, .4), e, (math.pi / 2, 0, 0), r2=.17)
    ball((.13, .02, .13), (0, -.415, 0), mat("#2b2f3a", .6), e), box((.035, .05, .13), (0, -.12, -.09), mat("#2b2f3a", .5), e, bevel=.01)
    return e


def box_wall(at, parent=None, rot=(0, 0, 0), color="#c89355"):
    """Boxes or presents piled up right in front of a shut door, nearly as high as the door (blocked.py)."""
    wide, deep, high, gifts, e, r = 1.3, .45, 1.75, color == "#d8382c", empty(at, parent, rot), random.Random(4)
    paint = ("#d8382c", "#2f6fd0", "#f2b632", "#3fa866", "#8a4fc0") if gifts else ("#c89355", "#b98044", "#d3a468")
    rows, z, k = 5, 0, 0
    for row in range(rows):
        many, h = 3 if row % 2 == 0 else 2, high / rows
        for i in range(many):
            w = wide / many
            at, c = ((i - (many - 1) / 2) * w + r.uniform(-.015, .015), r.uniform(-.03, .03), z + h / 2), paint[k % len(paint)]
            box((w - .015, deep - r.uniform(0, .06), h - .01), at, mat(c, .7), e, (0, 0, r.uniform(-.05, .05)), .014)
            tape = mat("#fff3dc" if gifts else "#e8cf9f", .5)
            for size, off in (((.06, deep + .01, h - .004), 0), *((((w - .01, deep + .01, .05), 0),) if gifts else ())):
                box(size, (at[0] + off, at[1], at[2]), tape, e, bevel=.003)
            if gifts:
                for s in (-1, 1):
                    ball((.055, .03, .035), (at[0] + s * .05, at[1] - deep / 2 - .02, at[2] + .02), tape, e, (0, s * .5, 0), seg=16)
            k += 1
        z += h
    return e


def boxes(at, parent=None, rot=(0, 0, 0), color="#c89355"):
    e = empty(at, parent, rot)
    for x, y, z, a in ((-.22, 0, .19, .1), (.2, .05, .19, -.15), (0, 0, .55, .25)):
        o = box((.38, .36, .36), (x, y, z), mat(color, .85), e, (0, 0, a), .012)
        box((.06, .365, .365), (0, 0, 0), mat("#e8cf9f", .6), o, bevel=0)
    return e


def parcel(at, parent=None, rot=(0, 0, 0), color="#c89355", words=""):
    e = empty(at, parent, rot)
    box((.42, .3, .28), (0, 0, .14), mat(color, .9), e, bevel=.012), box((.07, .304, .284), (0, 0, .14), mat("#e9dcb8", .5), e, bevel=.004)
    if words:
        box((.36, .012, .13), (0, -.152, .14), mat("#fff8e8", .7), e, bevel=.003), text(words, min(.075, .5 / max(1, len(words))), (0, -.162, .115), mat("#2b2f3a", .7), e, depth=.002)
    return e


def pizza_boxes(at, parent=None, rot=(0, 0, 0), color="#f4ead6", size=1.0):
    """Stacks of flat pizza boxes, leaning a little. A bigger size is more boxes, not bigger ones."""
    e, r, red = empty(at, parent, rot), random.Random(8), mat("#d8372b", .7)
    across, verts, faces, red_ones = max(1, round(size * 1.7)), [], [], []

    def slab(x, y, z, w, h, a):
        k, c, s = len(verts), math.cos(a) * w / 2, math.sin(a) * w / 2
        verts.extend((x + u * c - v * s, y + u * s + v * c, z + t * h / 2) for t in (-1, 1) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
        faces.extend(tuple(k + i for i in f) for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)))

    for row in range(2 if size >= 1.5 else 1):
        for i in range(across):
            x, high = (i - (across - 1) / 2) * .47, max(3, round(size * .74 / .07 * r.uniform(.72, 1.05)))
            for k in range(high):
                x, y, a = x + r.uniform(-.012, .012), row * .47 + r.uniform(-.015, .015), r.uniform(-.07, .07)
                slab(x, y, .034 + k * .07, .43, .062, a), slab(x, y, .046 + k * .07, .434, .012, a)
                red_ones += [False] * 6 + [True] * 6
                if not row and k == high - 2:
                    text("PIZZA", .05, (x, y - .222, .024 + k * .07), red, e, depth=.001)
    me = bpy.data.meshes.new("pizza boxes")                    # one mesh: hundreds of separate boxes take minutes
    me.from_pydata(verts, [], faces)
    me.materials.append(mat(color, .85)), me.materials.append(red)
    for f, is_red in zip(me.polygons, red_ones):
        f.material_index = int(is_red)
    o = bpy.data.objects.new("pizza boxes", me)
    bpy.context.collection.objects.link(o)
    o.parent = e
    return e


def ladder(at, parent=None, rot=(0, 0, 0), color="#e9b23a"):
    e = empty(at, parent, (rot[0] - .14, rot[1], rot[2]))
    for x in (-.2, .2):
        box((.045, .045, 2.0), (x, 0, 1.0), mat(color, .5), e, bevel=.012)
    for k in range(7):
        tube(.018, .4, (0, 0, .2 + k * .27), mat(color, .5), e, (0, math.pi / 2, 0))
    return e


def cat(at, parent=None, rot=(0, 0, 0), color="#8d8a93"):
    e, m = empty(at, parent, rot), mat(color, .85)
    lathe([(.02, .0), (.13, .01), (.14, .09), (.1, .24), (.05, .31), (.01, .32)], (0, 0, 0), m, e, smooth=1)
    h = empty((0, -.03, .38), e)
    ball((.115, .1, .098), (0, 0, 0), m, h), ball((.045, .035, .032), (0, -.09, -.03), mat("#f4efe8", .8), h), ball((.013, .01, .01), (0, -.125, -.015), mat("#e2707f", .5), h)
    for x in (-1, 1):
        tube(.04, .085, (x * .07, 0, .1), m, h, (0, x * .25, 0), r2=.004)
        ball((.034, .02, .04), (x * .045, -.083, .022), mat("#e9d85a", .2, coat=1), h), ball((.009, .008, .03), (x * .045, -.104, .022), mat("#15120f", .2), h)
        ball((.035, .05, .03), (x * .06, -.12, .025), mat("#f4efe8", .8), e)
    ribbon([(0, .1, .04), (.16, .16, .04), (.24, .08, .14), (.22, .04, .3)], .026, m, e)
    return e


def duck(at, parent=None, rot=(0, 0, 0), color="#ffd22e"):
    e, m = empty(at, parent, rot), mat(color, .4, coat=.5)
    ball((.09, .13, .075), (0, 0, .07), m, e), ball(.066, (0, -.07, .18), m, e), ball((.035, .04, .014), (0, -.14, .17), mat("#ef7a1c", .5), e), ball((.03, .05, .04), (0, .12, .11), m, e, (.6, 0, 0))
    for x in (-1, 1):
        ball(.011, (x * .03, -.127, .2), mat("#15120f", .2), e)
    return e


def dog(at, parent=None, rot=(0, 0, 0), color="#fbf7ee", words=""):
    """A small fluffy white dog with cream ears and patches: wags, breathes, tilts his head. words: "hoodie" or "tie" dresses him, "cookie" is one in his mouth."""
    e, n, r = empty(at, parent, rot), bpy.context.scene.frame_end / fps(), random.Random(7)
    white, cream, tip = mat(color, .95), mat("#efd2a6", .95), mat("#75685c", .95)
    black, body = mat("#17130f", .25, coat=1), empty((0, 0, 0), e)

    def curls(at2, size, count, m, parent2, k=.03):
        ball(size, at2, m, parent2)
        for _ in range(count):                                     # little tufts all over, so he isn't a snowman
            a, z = r.uniform(0, 2 * math.pi), r.uniform(-.85, .95)
            q = math.sqrt(1 - z * z)
            ball((k * r.uniform(.7, 1.2), k * r.uniform(.7, 1.1), k * r.uniform(.8, 1.3)), (at2[0] + size[0] * q * math.cos(a) * .95, at2[1] + size[1] * q * math.sin(a) * .95, at2[2] + size[2] * z * .95), m, parent2, seg=10)
    curls((0, .12, .27), (.155, .24, .15), 190, white, body), curls((0, -.06, .3), (.15, .13, .17), 130, white, body)
    for x, y in ((-.085, -.1), (.085, -.1), (-.09, .27), (.09, .27)):
        tube(.05, .2, (x, y, .11), white, body, r2=.045), ball((.062, .08, .04), (x, y - .025, .035), white, body)
        for dx in (-.025, .025):
            ball((.022, .03, .02), (x + dx, y - .085, .03), white, body, seg=10)
    tail = empty((0, .34, .36), body, (-.5, 0, 0))
    curls((0, .03, .1), (.045, .045, .12), 45, white, tail, .024)
    ball((.128, .12, .13), (0, -.07, .43), white, body), ring((0, -.07, .43), .132, .018, mat("#2c3038", .5), body, (.35, 0, 0))
    bone = empty((.02, -.222, .37), body, (.15, .25, 0))           # his tag
    box((.05, .012, .02), (0, 0, 0), mat("#2f8f94", .25, .6), bone, bevel=.004)
    for x in (-1, 1):
        for z in (-1, 1):
            ball((.015, .008, .013), (x * .026, 0, z * .009), mat("#2f8f94", .25, .6), bone, seg=12)
    if "hoodie" in words:                                          # Gus's own, cut down to size
        teal = mat("#1fa391", .85)
        ball((.185, .25, .172), (0, .09, .285), teal, body), ball((.182, .155, .185), (0, -.06, .3), teal, body)
        ring((0, -.03, .435), .15, .04, teal, body, (.35, 0, 0))
        for x in (-1, 1):
            tube(.066, .14, (x * .085, -.1, .16), teal, body, r2=.06), tube(.008, .1, (x * .04, -.225, .3), mat("#ffffff", .7), body, (-.2, 0, 0))
    elif "tie" in words:
        red = mat("#c9302c", .6)
        box((.05, .03, .045), (0, -.225, .385), red, body, (.2, 0, 0), bevel=.012)
        tube(.022, .17, (0, -.232, .275), red, body, (-.05, 0, 0), r2=.042, seg=4)
    h = empty((0, -.1, .5), body)
    curls((0, 0, .1), (.17, .15, .15), 70, white, h, .028)
    for x in (-1, 1):
        ball((.075, .05, .075), (x * .082, -.105, .15), cream, h), ball((.07, .09, .06), (x * .1, -.01, .215), cream, h)
        ear = empty((x * .15, -.005, .2), h, (0, -x * .22, 0))
        ball((.05, .075, .085), (x * .02, 0, -.05), cream, ear), ball((.044, .068, .08), (x * .032, -.005, -.13), tip, ear)
        for _ in range(7):
            ball((.018, .022, .04), (x * .04 + r.uniform(-.02, .02), r.uniform(-.06, .05), -.17 + r.uniform(-.025, .03)), tip, ear, seg=10)
        swing(ear, 1, [(k * .5, -x * (.22 + .1 * (k % 2))) for k in range(int(n / .5) + 2)])
        ball((.046, .03, .048), (x * .07, -.15, .13), mat("#5d4a3c", .8), h), ball((.038, .028, .041), (x * .07, -.162, .13), black, h)
        ball((.01, .007, .011), (x * .07 + .012, -.188, .147), mat("#ffffff", .2, glow=1), h, seg=12)
    ball((.082, .075, .062), (0, -.145, .055), white, h)
    for x in (-1, 1):
        ball((.045, .04, .038), (x * .034, -.195, .04), mat("#ebe4da", .95), h), ball((.03, .025, .02), (x * .03, -.19, .008), mat("#a79c90", .95), h)
    ball((.031, .022, .024), (0, -.232, .075), black, h), ball((.034, .015, .01), (0, -.205, .003), mat("#3a2723", .6), h)
    if "cookie" in words:
        cookie((0, -.245, -.035), h, (math.pi * .5, 0, 0)).scale = (.75, .75, .75)
    for x, z, t in ((-.05, .27, -.35), (0, .285, .05), (.05, .27, .4), (-.02, .275, -.1), (.025, .28, .2)):
        ball((.02, .024, .06), (x, -.03, z), white if x else cream, h, (.25, t, 0), seg=12)
    for k in range(int(n / .12) + 2):
        key(tail, "rotation_euler", k * .12, .55 if k % 2 else -.55, 1)
    t = 0.0
    while t <= n + .5:
        key(body, "scale", t, 1.0, 2), key(body, "scale", t + .25, 1.02, 2)
        t += .5
    swing(h, 1, [(0, 0), (min(.35, n / 3), .3), (max(.7, n * .7), .3), (max(1.0, n), -.05)])
    return e


def cookie(at, parent=None, rot=(0, 0, 0), color="#d49a55"):
    e = empty(at, parent, rot)
    lathe([(.001, 0), (.1, 0), (.115, .012), (.1, .028), (.001, .032)], (0, 0, 0), mat(color, .85), e, smooth=1)
    for k in range(9):
        a, d = k * 2.4, .02 + .009 * k
        ball((.016, .016, .009), (d * math.cos(a), d * math.sin(a), .029), mat("#4a2a18", .5), e, seg=12)
    return e


def chair(at, parent=None, rot=(0, 0, 0), color="#2b2f3a"):
    """The boss's big swivel chair, facing the camera. The seat is .5 high."""
    e, m, steel = empty(at, parent, rot), mat(color, .45, coat=.5), mat("#b9bec8", .25, 1.0)
    for k in range(5):
        a = k * 2 * math.pi / 5 + .3
        tube(.026, .34, (.16 * math.cos(a), .16 * math.sin(a), .07), steel, e, (0, math.pi / 2, a)), ball((.035, .035, .035), (.32 * math.cos(a), .32 * math.sin(a), .035), mat("#1b1b22", .5), e, seg=16)
    tube(.035, .34, (0, 0, .23), steel, e)
    box((.66, .6, .14), (0, 0, .43), m, e, bevel=.06), box((.66, .15, .95), (0, .3, .95), m, e, (-.08, 0, 0), bevel=.07)
    for x in (-1, 1):
        box((.09, .46, .07), (x * .37, -.02, .72), m, e, bevel=.03), tube(.022, .24, (x * .37, .05, .58), steel, e)
        ball((.013, .01, .013), (x * .15, .215, 1.1), steel, e, seg=10), ball((.013, .01, .013), (x * .15, .225, .85), steel, e, seg=10)
    return e


def ducks(at, size, n, wide, seed=4, before=0):
    """Rubber ducks everywhere, all looking the same way, hopping. size = how many; no duck stands inside another."""
    r, first = random.Random(seed), duck((0, 0, -9))
    parts = [(o, o.matrix_world.copy()) for o in first.children]
    bpy.context.view_layer.update()
    w, d, cx, cy = wide
    step = .33 / math.sqrt(max(.3, size))
    spots = [(cx - w / 2 + i * step, cy - d / 2 + j * step) for i in range(int(w / step)) for j in range(int(d / step))]
    r.shuffle(spots)
    for x, y in spots[:int(150 * size)]:
        e = empty((x + r.uniform(-.06, .06), y + r.uniform(-.06, .06), at[2]), rot=(0, 0, r.uniform(-.5, .5)))
        k = r.uniform(.95, 1.35)
        e.scale = (k, k, k)
        for o, _ in parts:                                          # the same mesh for all of them: hundreds cost nothing
            c = o.copy()
            bpy.context.collection.objects.link(c)
            c.parent = e
        ph, z = r.uniform(0, .3), at[2]
        for i in range(int(n / .16) + 3):
            key(e, "location", ph + (i - 1) * .16, z + (.07 if i % 2 else 0), 2)


def beam(at, parent=None, rot=(0, 0, 0), color="#7a4e2c", words="DUCK"):
    """A low wooden beam right across the room, with a sign on it. Its underside is at eyebrow height."""
    e = empty((0, at[1] + .45, 1.52), parent, rot)                  # behind the people, in front of whoever stands at the back
    box((7, .2, .24), (0, 0, .12), mat(color, .8), e, bevel=.02)
    for x in (-2.4, 2.9):
        box((.2, .2, 1.6), (x, 0, -.75), mat(color, .8), e, bevel=.02)
    box((.62, .03, .2), (at[0], -.115, .12), mat("#ffd23c", .6), e, bevel=.012)
    text(words, min(.15, .75 / max(4, len(words))), (at[0], -.134, .12), mat("#1b1b22", .7), e, depth=.002)
    return e


def wall_crack(x, t=None):
    """A black jagged crack from the floor to the ceiling, with branches and a light edge of broken plaster. t = when it starts to run up; None = it's there already."""
    r, dark, edge = random.Random(11), mat("#17131a", 1), mat("#efe4d2", 1)
    def line(p, top, wide, lean, first, many):
        for j in range(many):
            q = (p[0] + (1 if j % 2 else -1) * r.uniform(.07, .16) + lean, p[1] + (top - p[1]) / (many - j))
            long, turn = math.dist(p, q), math.atan2(q[0] - p[0], q[1] - p[1])
            w = wide * (1 - .55 * j / many)
            for m, grow, y in ((edge, .05, .004), (dark, 0, .012)):
                o = box((w + grow, .012, long + .03 + grow * .4), ((p[0] + q[0]) / 2, WALL_Y - y, (p[1] + q[1]) / 2), m, rot=(0, turn, 0), bevel=0)
                if t is not None:
                    at = t + first + j * .07
                    key(o, "scale", max(0, at - .02), (.0001,) * 3), key(o, "scale", at, (1, 1, 1))
            if top > 2.9 and j in (2, 4, 6):
                line(q, q[1] + .42, wide * .5, .17 if j == 4 else -.17, first + j * .07, 3)
            p = q
    line((x, 0), 3.0, .15, 0, 0, 9)
    for i in range(7):                                              # chips of plaster at the foot of it
        box((r.uniform(.05, .1), r.uniform(.04, .08), .03), (x + r.uniform(-.4, .4), WALL_Y - r.uniform(.12, .4), .02), edge, rot=(0, 0, r.uniform(0, 3)), bevel=.005)


def sagging(n, spec):
    """The ceiling hangs down in a big cracked belly over their heads, and crumbs fall out of it."""
    x, y, now = *spec["at"], spec.get("now")
    e, dark, r = empty((x, y, 3.0)), mat("#3a332c", .9), random.Random(4)
    ball((1.45, 1.05, .72), (0, 0, 0), mat("#f2e8d6", .95), e, seg=32)
    for i in range(7):                                              # cracks that run out from the lowest point
        a, p = i * 2 * math.pi / 7 + .2, Vector((0, 0, -.725))
        for j in range(1, 6):
            b, d = a + r.uniform(-.3, .3), .17 * j
            q = Vector((math.cos(b) * 1.45 * d, math.sin(b) * 1.05 * d, 0))
            q.z = -.725 * math.sqrt(max(0, 1 - d * d))
            box((.032 - .004 * j, .02, (q - p).length), (p + q) / 2, dark, e, rot=(q - p).to_track_quat("Z", "Y").to_euler(), bevel=0)
            p = q
    for t, v in (((0, .15), (min(.35, n * .25), .8), (n, 1)) if now else ((0, 1), (n, 1.04))):
        key(e, "scale", t, (1, 1, v))
    for i in range(12 if now else 6):
        t, q = r.uniform(.1, max(.2, n - .4)), (x + r.uniform(-.7, .7), y + r.uniform(-.6, .2))
        c = box((r.uniform(.03, .08),) * 3, (*q, 2.5), mat("#f2e8d6", .95), None, bevel=.005)
        for dt, z in ((0, 2.5), (.45, .03)):
            key(c, "location", t + dt, (*q, z))
        key(c, "scale", max(0, t - .02), (.0001,) * 3), key(c, "scale", t, (1, 1, 1))


def hole(at, parent=None, rot=(0, 0, 0), color="#17131a"):
    """A smashed hole in the wall behind a spot."""
    e, r = empty(at, parent, rot), random.Random(8)
    pts = [(math.cos(k * math.pi / 8) * r.uniform(.2, .36), math.sin(k * math.pi / 8) * r.uniform(.2, .36)) for k in range(16)]
    for grow, y, c in ((1.22, -.004, "#efe4d2"), (1.0, -.012, color)):
        me = bpy.data.meshes.new("h")
        me.from_pydata([(a * grow, y, b * grow) for a, b in pts], [], [tuple(range(16))])
        o = bpy.data.objects.new("h", me)
        bpy.context.collection.objects.link(o)
        _place(o, (0, 0, 0), mat(c, 1), e, (0, 0, 0))
    return e


def car(at, parent=None, rot=(0, 0, 0), color="#d8443a", lights=False):
    e, m, dark = empty(at, parent, rot), mat(color, .25, coat=1), mat("#1c1c24", .5)
    box((2.3, 1.05, .42), (0, 0, .42), m, e, bevel=.13, seg=5), box((1.25, .92, .42), (.05, 0, .8), mat("#22303f", .1, coat=1), e, bevel=.13, seg=5)
    box((1.05, .94, .1), (.05, 0, .98), m, e, bevel=.045)
    for x in (-.72, .72):
        for y in (-.5, .5):
            tube(.23, .16, (x, y, .23), dark, e, (math.pi / 2, 0, 0)), tube(.12, .17, (x, y, .23), mat("#d5d8de", .3, .7), e, (math.pi / 2, 0, 0))
    for y in (-.34, .34):
        ball((.03, .09, .06), (-1.14, y, .47), mat("#fff2c4", .3, glow=1.6), e), ball((.03, .08, .05), (1.14, y, .47), mat("#ff3a2a", .3, glow=.8), e)
    if lights:
        for y, c in ((-.2, "#ff2a2a"), (.2, "#2f6bff")):
            b = ball((.07, .13, .06), (.05, y, 1.07), mat(c, .3, glow=2.5), e)
            for k in range(20):
                key(b, "scale", k * .15, (1, 1, 1) if (k + (y > 0)) % 2 else (.6, .6, .6))
    return e


def police_car(at, parent=None, rot=(0, 0, 0), color="#f2f4f8"):
    return car(at, parent, rot, color, True)


def truck(at, parent=None, rot=(0, 0, 0), color="#3f7fbf", words=""):
    e = empty(at, parent, rot)
    box((2.6, 1.3, 1.45), (.55, 0, 1.12), mat("#f4f1ea", .5), e, bevel=.06), box((.95, 1.2, 1.15), (-1.3, 0, .92), mat(color, .3, coat=1), e, bevel=.12, seg=5)
    box((.5, 1.21, .4), (-1.42, 0, 1.15), mat("#22303f", .1, coat=1), e, bevel=.06), box((3.6, 1.0, .16), (0, 0, .36), mat("#1c1c24", .6), e)
    box((.04, .98, .42), (-1.77, 0, 1.17), mat("#22303f", .1, coat=1), e, bevel=.04), box((.04, .62, .16), (-1.775, 0, .68), mat("#20242c", .5), e, bevel=.02), box((.1, 1.24, .13), (-1.8, 0, .42), mat("#d5d8de", .3, .7), e, bevel=.03)      # its face: from the front it was a blue box (cartoon 66, shot 22)
    for y in (-.45, .45):
        ball((.05, .1, .1), (-1.77, y, .68), mat("#fff3c4", .3, glow=1.2), e)
    for x in (-1.25, .4, 1.4):
        for y in (-.56, .56):
            tube(.29, .2, (x, y, .29), mat("#1c1c24", .6), e, (math.pi / 2, 0, 0)), tube(.14, .21, (x, y, .29), mat("#d5d8de", .3, .7), e, (math.pi / 2, 0, 0))
    if words:
        text(words, min(.5, 3.4 / max(5, len(words))), (.55, -.66, 1.15), mat(color, .5), e, depth=.004)
    return e


def smoke(at, size, n, seed=1, color="#8b8892"):
    """A thick plume that goes up from one spot and gets wider. Twelve balls with air between them hung in the sky like balloons (scoreboard 3, cartoon 37, shots 1 and 30)."""
    r, many = random.Random(seed), 44
    dark, m = rgb(color), []
    for k in (0, .1, .22):
        m.append(mat("#" + "".join(f"{round(255 * min(1, (max(0, v) ** (1 / 2.2)) * (1 - k) + .75 * k)):02x}" for v in dark[:3]), 1))
    for i in range(many):
        o, off = ball(.1 * size, at, m[i % 3], seg=14), (i + r.uniform(-.3, .3)) / many
        way, out, fat = r.uniform(0, 6.283), r.uniform(.2, 1), r.uniform(.85, 1.2)
        for k in range(int((n + .4) / .4) + 1):
            t = k * .4
            u = (off + t / 2.6) % 1
            if u < .4 / 2.6 and k:                                  # back down at the source, too small to be seen on the way
                key(o, "scale", max(0, t - .02), (0, 0, 0))
            w = (.03 + .2 * u) * size * out
            key(o, "scale", t, (fat * (.3 + 1.15 * u),) * 3)
            key(o, "location", t, (at[0] + math.cos(way) * w + math.sin(u * 4 + seed) * .07 * size * u, at[1] + math.sin(way) * w * .6, at[2] + u * 1.6 * size))


def jet(at, color, n, size=1.0, seed=5):
    """Liquid bursting out of a wall, all shot long."""
    r, m = random.Random(seed), mat(color, .1, coat=1)
    for i in range(70):
        o, t0, far, side = ball(r.uniform(.025, .07) * size, at, m, seg=12), r.uniform(-.5, 0), r.uniform(.9, 1.5), r.uniform(-.25, .25)
        for k in range(int((n + .6) / .1) + 1):
            u = ((k * .1 - t0) % .55) / .55
            z = at[2] + .25 * size * u - (at[2] + .1) * u * u
            if u < .19 and k:
                key(o, "scale", max(0, k * .1 - .02), (0, 0, 0))
            key(o, "location", k * .1, (at[0] + side * u, at[1] - far * u, z)), key(o, "scale", k * .1, (1, 1.3, 1))


def gush(at, to, color, n, size=1.0, seed=5):
    """Water shooting out of a hole in an arc down to the floor: one thick glossy stream that bulges as it flows, white foam where it comes out and where it lands. As loose balls it was a bunch of blue balloons (cartoon 83)."""
    r, m, foam = random.Random(seed), mat(color, .08, coat=1), mat("#eaf6ff", .25, coat=1)
    fat, many = min(.2, .1 + .035 * size), 46
    def way(u):
        return (at[0] + (to[0] - at[0]) * u, at[1] + (to[1] - at[1]) * u, at[2] + (to[2] - at[2]) * u * u + .22 * u * (1 - u) * 4 * .5)
    steps = int((n + .3) / .1) + 1
    for i in range(many):                                           # beads so close together that they melt into one stream, running along it
        o, off, big = ball(fat, at, m, seg=16), i / many, r.uniform(.85, 1.2)
        for k in range(steps):
            u = (off + k * .1 / .7) % 1
            if k and u < .1 / .7:
                key(o, "scale", max(0, k * .1 - .01), (0, 0, 0)), key(o, "location", max(0, k * .1 - .01), way(1))
                key(o, "location", k * .1 - .005, way(0))
            key(o, "location", k * .1, way(u)), key(o, "scale", k * .1, (big * (.8 + .5 * u),) * 3)
    for i in range(22):
        a, far = r.uniform(0, 6.283), r.uniform(.1, .42)
        o, t0 = ball(r.uniform(.035, .09), to, foam, seg=12), r.uniform(0, .5)
        for k in range(steps):
            u = ((k * .1 + t0) % .5) / .5
            key(o, "location", k * .1, (to[0] + math.cos(a) * far * (.3 + u), to[1] + math.sin(a) * far * (.3 + u), to[2] + .5 * u * (1 - u) * 4 * .6)), key(o, "scale", k * .1, (1 - .7 * u,) * 3)


def shower(at, n):
    """Water coming down on whoever stands there, out of a shower head on a bent pipe."""
    x, y = at
    r, steel, m = random.Random(8), mat("#c9ced6", .2, 1.0), mat("#8fd0f2", .1, coat=1)
    tube(.022, 1.0, (x + .55, y + .3, 1.95), steel), tube(.022, .55, (x + .28, y + .15, 2.42), steel, rot=(0, math.pi / 2, .5))
    tube(.17, .05, (x, y, 2.37), steel)
    low, high, fall = .55, 2.33, .42
    for i in range(150):
        a, far, off = r.uniform(0, 6.283), .17 * math.sqrt(r.random()), r.random()
        o = ball((.014, .014, .09), (x, y, high), m, seg=8)
        for k in range(int((n + .2) / fall) + 2):                   # down, and up there again in no time
            t = (k - off) * fall
            out = far * 2.3
            for dt, u in ((0, 0), (fall - .012, 1)):
                if t + dt >= 0:
                    key(o, "location", t + dt, (x + math.cos(a) * (far + (out - far) * u), y + math.sin(a) * (far + (out - far) * u), high + (low - high) * u))
                elif u == 0 and t + fall > 0:
                    w = -t / fall
                    key(o, "location", 0, (x + math.cos(a) * (far + (out - far) * w), y + math.sin(a) * (far + (out - far) * w), high + (low - high) * w))


def flood(level, color, n, before=0.0, z=0.0, wide=(14, 18)):
    """Liquid rising over the whole floor, from `before` to `level` metres deep."""
    before = max(before, .03)                                       # never level with the floor: the two would flicker black
    y = 3.9 - wide[1] / 2 if wide[1] < 20 else -.6                  # stops at the back wall indoors, runs past the camera in front
    o = box((*wide, 1), (0, y, z - .5 + before), mat(color, .08, coat=1) if min(rgb(color)[:3]) < .75 else mat(color, .95), bevel=0)      # white = snow
    key(o, "location", 0, (0, y, z - .5 + before)), key(o, "location", n, (0, y, z - .5 + level))
    r = random.Random(4)
    for i in range(26):
        b = ball(r.uniform(.02, .06), (r.uniform(-2.2, 2.4), r.uniform(-1.6, 1.4), z + before), mat("#ffffff", .1, coat=1), seg=14)
        key(b, "location", 0, b.location[:]), key(b, "location", n, (b.location[0] + r.uniform(-.2, .2), b.location[1], z + level + .005))


def papers(level, n, before=0.0, seconds_seed=6, wide=(6.0, 5.4, .2, -.7), count=2600, color=""):
    """Loose sheets (banknotes when `color` is a green) piling up over the whole floor, from `before` to `level` metres deep, with a few still in the air."""
    r, w, d, cx, cy = random.Random(seconds_seed), wide[0], wide[1], wide[2], wide[3]
    red, green, blue = (int((color or "#ffffff")[i:i + 2], 16) for i in (1, 3, 5))
    cash = green > red + 25 and green > blue + 25
    white, grey = (mat("#6fbf73", .85), mat("#4f9d5b", .85)) if cash else (mat("#fbfaf4", .9), mat("#dfe3ea", .9))
    half = (.12, .055) if cash else (.105, .148)                     # a banknote is long and thin
    slab = box((w, d, 1), (cx, cy, -.56 + max(before, .02)), grey, bevel=0)
    verts, faces = [], []

    def sheet(x, y, z, tilt):
        a, b, c = r.uniform(0, 6.3), r.uniform(-tilt, tilt), r.uniform(-tilt, tilt)
        turn = Euler((b, c, a)).to_matrix()
        k = len(verts)
        verts.extend((turn @ Vector((sx * half[0], sy * half[1], 0))) + Vector((x, y, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
        faces.append((k, k + 1, k + 2, k + 3))
    for _ in range(count):
        sheet(cx + r.uniform(-w / 2, w / 2), cy + r.uniform(-d / 2, d / 2), r.uniform(-.07, .03), .45)
    me = bpy.data.meshes.new("papers")
    me.from_pydata(verts, [], faces)
    me.materials.append(white), me.materials.append(grey)
    for i, p in enumerate(me.polygons):
        p.material_index = 1 if i % 4 == 0 else 0
    heap = bpy.data.objects.new("papers", me)
    bpy.context.collection.objects.link(heap)
    for o, dz in ((heap, 0), (slab, -.56)):
        x, y = o.location[:2]
        key(o, "location", 0, (x, y, dz + max(before, .02))), key(o, "location", n, (x, y, dz + level))
    for _ in range(26):                                                # still fluttering down
        x, y, z = cx + r.uniform(-1.6, 1.6), r.uniform(.45, 1.6), level + r.uniform(.5, 2.3)      # behind the people: in front they'd fill the picture
        o = box((half[0] * 2, half[1] * 2, .003), (x, y, z), white, bevel=0)
        key(o, "location", 0, (x, y, z)), key(o, "location", n, (x + r.uniform(-.3, .3), y, max(level, z - .55 * n)))
        a = [r.uniform(-1, 1) for _ in range(3)]
        key(o, "rotation_euler", 0, a), key(o, "rotation_euler", n, [q + r.uniform(-1.5, 1.5) for q in a])


PARTY = []                       # filled while the crowd of this shot are guests at a party


def crowd(at, looks, rows=4, seed=2, n=2.0, line=False, quiet=False, ring=None, press=0, comes=0, cold=False, open=False, out=None, seen=0, far=.75):
    """People far enough away to be simple, bouncing. A dozen are built and the rest are copies: building them all takes minutes.
    seen: from which side the camera looks, so the gap in the ring is on that side (cartoon 37, shot 31: somebody's back stood before him).
    line: no crowd that cheers but people who wait, one behind the other: a row from the side that turns round at the end and comes back behind itself, hopping from one leg to the other."""
    r = random.Random(seed)

    def one(e):
        c = random.Random(len(looks))
        top = mat(("#e05a4a", "#4a90d0", "#f0b93a", "#62b06a", "#8a62c8", "#f2f0ea")[len(looks) % 6], .8)
        skin, hair = mat(c.choice(("#f0b48c", "#8d5a3b", "#c98d63", "#f6cfae")), .6), mat(c.choice(("#2a1b18", "#7a4a2a", "#d8b25a", "#1b1b22")), .9)
        legs, shoes, eyes = mat(c.choice(("#2f3d63", "#3a3a44", "#5b4a3a")), .8), mat("#2a2a30", .6), mat("#15120f", .3)
        lathe([(.02, .34), (.16, .35), (.175, .48), (.15, .8), (.05, .92), (.01, .93)], (0, 0, 0), top, e, smooth=1, seg=14)
        ball((.12, .11, .15), (0, 0, 1.05), skin, e, seg=16), ball((.124, .115, .1), (0, .02, 1.12), hair, e, seg=16)
        if PARTY and len(looks) % 3 != 2:                          # guests of a party: a paper hat on most of them
            lathe([(.075, 0), (.045, .11), (.004, .22)], (0, .01, 1.19), mat(("#f0b93a", "#e0559a", "#4ab3d0", "#8a62c8")[len(looks) % 4], .7), e, smooth=0, seg=14)
            ball((.028, .028, .028), (0, .01, 1.41), mat("#fff6e0", .8), e, seg=8)
        for sx in (-1, 1):
            tube(.065, .38, (sx * .08, 0, .2), legs, e, bevel=0), ball((.07, .1, .045), (sx * .085, -.03, .035), shoes, e, seg=10)
            if line or cold:                                        # hands pressed together in front
                ball((.035, .035, .17), (sx * .13, -.13, .62), skin, e, (.75, sx * -.75, 0), seg=10)
            elif quiet:                                             # arms down
                ball((.035, .035, .2), (sx * .19, 0, .62), skin, e, (0, sx * -.12, 0), seg=10)
            else:
                ball((.035, .035, .2), (sx * .2, 0, .95), skin, e, (0, sx * .35, 0), seg=10)
            ball((.015, .01, .02), (sx * .045, -.105, 1.07), eyes, e, seg=8)

    if out:                                                          # one after another through a door, and onto the lawn on both sides of it: (x of the door, y of the wall, when the first one goes)
        dx, wall, go = out
        lawn = [(1.0, .1), (-.55, .45), (1.55, .45), (.85, .62), (1.5, -.15), (-1.15, .6), (2.05, .1), (.35, .5), (2.0, .6), (-1.65, .35)]
        gap = min(.3, max(.1, (n - go - 1.0) / len(lawn)))
        for i, (ax, ay) in enumerate(lawn):
            e = empty((dx, wall + .7, at[2]))
            one(e)
            looks.append(e)
            e.scale = (1.2, 1.2, 1.25 * r.uniform(.94, 1.06))
            t0 = go + i * gap
            stops = [(0, dx + r.uniform(-.12, .12), wall + .75 + .22 * i), (max(.05, t0 - .1), dx + r.uniform(-.1, .1), wall + .5), (t0 + .2, dx, wall - .15), (t0 + .85, dx + ax, ay)]
            for (ta, xa, ya), (tb, xb, yb) in zip(stops, stops[1:]):
                for k in range(max(1, round((tb - ta) / .13)) + 1):
                    u = min(1.0, k * .13 / max(.05, tb - ta))
                    key(e, "location", ta + u * (tb - ta), (xa + (xb - xa) * u, ya + (yb - ya) * u, at[2] + (.07 if k % 2 and u < 1 else 0)))
            e.rotation_euler[2] = 0
            key(e, "rotation_euler", t0 + .2, math.atan2(ax, wall - ay) * .8, 2), key(e, "rotation_euler", t0 + .9, -.35 if ax > 0 else .2, 2)
        return
    if ring or comes:                                                # pressed in around one spot, or a bunch that comes up from the side
        spots = [(math.sin(a) * d * 1.12, -math.cos(a) * d, a) for d, count, gap in ((ring, 8, .75), (ring + .5, 9, 1.35), (ring + 1.0, 10, 1.6)) for gap in [gap + (.75 if open else 0)] for a in [seen + gap + (math.tau - 2 * gap) * i / (count - 1) for i in range(count)]] if ring else \
                [(-.5 * (i // 3) + r.uniform(-.06, .06), .42 * (i % 3) - .3 + r.uniform(-.08, .08), None) for i in range(9)]
        for i, (dx, dy, a) in enumerate(spots):
            e = empty((at[0] + dx, at[1] + dy, at[2]))
            one(e)
            looks.append(e)
            low = 1.02 if a is not None and dy < -.1 else 1.3       # in front of him they come up to his chest: his face is what we look at
            e.scale = (1.2, 1.2, low * r.uniform(.94, 1.06))
            turn = math.atan2(-dx, dy) if a is not None else math.pi / 2 * .75
            off = far if a is not None else 0
            for k in range(int(n / .15) + 2):
                t = r.uniform(0, .02) + k * .15
                u = _smooth(t / press) if press else _smooth(t / comes) if comes else 1.0
                away = off * (1 - u)
                x, y = (at[0] + dx * (1 + away), at[1] + dy * (1 + away)) if a is not None else (at[0] + dx - 1.5 * (1 - u), at[1] + dy)
                key(e, "location", t, (x, y, at[2] + (.09 if (k + i) % 2 and (not quiet or u < .98) else 0)))
            e.rotation_euler[2] = turn
        return
    if line:
        for i in range(12):
            back = i >= 6
            x, y = (at[0] + .47 * i, at[1]) if not back else (at[0] + .47 * (11 - i) + .2, at[1] + .62)
            e = empty((x, y, at[2]), rot=(0, 0, (1 if back else -1) * math.pi / 2 + (.35 if back else .45) * (-1 if back else 1)))
            one(e)
            looks.append(e)
            e.scale = (1.3, 1.3, 1.3 * r.uniform(.9, 1.08))
            ph = r.uniform(0, .3)
            for k in range(int(n / .17) + 2):
                key(e, "location", ph + k * .17, at[2] + (.07 if k % 2 else 0), 2), key(e, "rotation_euler", ph + k * .17, .07 if k % 4 < 2 else -.07, 1)
        return
    for j in range(rows):
        for i in range(11):
            e = empty((at[0] - 2.5 + i * .5 + r.uniform(-.1, .1), at[1] + j * .55 + r.uniform(-.08, .08), at[2]))
            if len(looks) < 12:
                one(e)
                looks.append(e)
            else:
                for part in r.choice(looks).children:
                    o = part.copy()                                 # the same mesh, not a new one
                    bpy.context.collection.objects.link(o)
                    o.parent = e
            e.scale = (1.3, 1.3, 1.3 * r.uniform(.88, 1.1))           # as tall as the people in front of them: they looked like children
            ph = r.uniform(0, .3)
            for k in range(int(n / .08) + 2 if cold else 0):        # trembling, each in their own time
                key(e, "location", ph * .2 + k * .08, e.location[0] + (.012 if k % 2 else -.012), 0)
            for k in range(0 if quiet else int(n / .15) + 2):
                key(e, "location", ph + k * .15, at[2] + (.12 if k % 2 else 0), 2)


def toast(at, parent=None, rot=(0, 0, 0), color="#5a3420"):
    e = empty(at, parent, rot)
    for y in (-.035, .035):
        box((.15, .025, .15), (0, y, .06), mat(color, .9), e, bevel=.012), box((.125, .027, .12), (0, y, .06), mat("#2f1c14", .95), e, bevel=.01)
    return e


def clock(at, parent=None, rot=(0, 0, 0), color="#e2574c", words=""):
    """An alarm clock with two bells, ringing itself off the table. words = what its face says instead of hands."""
    e, n, dark = empty(at, parent, rot), bpy.context.scene.frame_end / fps(), mat("#2b2f3a", .4)
    b = empty((0, 0, .15), e)
    tube(.13, .09, (0, 0, 0), mat(color, .3, coat=.8), b, (math.pi / 2, 0, 0)), tube(.112, .095, (0, -.001, 0), mat("#fffaf0", .5), b, (math.pi / 2, 0, 0))
    if words:
        text(words, min(.085, .3 / max(4, len(words))), (0, -.052, 0), mat("#c8202c", .5), b, depth=.002)
    else:
        box((.012, .01, .075), (0, -.053, .03), dark, b, bevel=0), box((.055, .01, .012), (.025, -.053, 0), dark, b, bevel=0)
    for x in (-1, 1):
        ball((.055, .05, .04), (x * .075, 0, .145), mat("#e8c15a", .25, .8), b, (0, x * .5, 0)), tube(.014, .08, (x * .07, 0, -.13), dark, b, (0, -x * .35, 0))
    box((.02, .02, .07), (0, 0, .16), dark, b, bevel=.004)
    for k in range(int(n / .067) + 2):
        key(b, "rotation_euler", k * .067, .13 if k % 2 else -.13, 1), key(b, "location", k * .067, .15 + (.02 if k % 2 else 0), 2)
    return e


def bed(at, parent=None, rot=(0, 0, 0), color="#5a7fd0", flat=False, two=False):
    """A bed seen from its long side, pillow on the left. Its mattress is BED high. flat: nobody lies in it, so the blanket lies flat; the hump of somebody under it hid whoever sat or stood there."""
    e = empty(at, parent, rot)
    wood, sheet = mat("#9a6a3c", .6), mat("#fbf6ea", .9)
    box((2.05, 1.0, .18), (0, 0, .2), wood, e, bevel=.03), box((1.95, .94, .2), (0, 0, BED - .1), sheet, e, bevel=.07, seg=5)
    box((.09, 1.06, .95), (-1.03, 0, .48), wood, e, bevel=.03), box((.09, 1.06, .55), (1.03, 0, .28), wood, e, bevel=.03)
    ball((.24, .36, .1), (-.74, 0, BED + .05), mat("#ffffff", .95), e)
    if flat:
        box((1.3, 1.03, .14), (.36, 0, BED), mat(color, .9), e, bevel=.06, seg=4)
    else:
        box((1.12, 1.03, .92 if two else .58), (.45, .02 if two else 0, BED + (.38 if two else .21)), mat(color, .9), e, bevel=.24, seg=6)
    return e


BED = .42


def knife(at, parent=None, rot=(0, 0, 0), color="#d5d8de"):
    e = empty(at, parent, rot)
    box((.012, .035, .2), (0, 0, .13), mat(color, .2, .9), e, bevel=.004), box((.026, .036, .12), (0, 0, -.02), mat("#2b2f3a", .5), e, bevel=.01)
    return e


def thermostat(at, parent=None, rot=(0, 0, 0), color="#f7f2e6", words="72"):
    """A round dial on the wall with the number big enough to read, red when it's hot and blue when it's cold. Its middle is its origin."""
    e, n = empty(at, parent, rot), "".join(ch for ch in str(words) if ch.isdigit() or ch == "-")[:3]
    tube(.21, .035, (0, .012, 0), mat(color, .4, coat=.6), e, (math.pi / 2, 0, 0)), tube(.18, .05, (0, 0, 0), mat("#2b2f3a", .4), e, (math.pi / 2, 0, 0)), tube(.15, .056, (0, -.002, 0), mat("#f4fbff", .5), e, (math.pi / 2, 0, 0))
    v = int(n) if n.lstrip("-").isdigit() else 72
    shade = "#1f6fd0" if v < 66 else "#d8342b" if v > 71 else "#2b2f3a"
    text(n + "\u00b0" if n else "?", .15 if len(n) < 3 else .12, (0, -.034, 0), mat(shade, .5), e, depth=.003)
    tube(.03, .07, (0, -.012, -.2), mat("#e2574c", .4, coat=.6), e, (math.pi / 2, 0, 0))
    return e


def notice(at, parent=None, rot=(0, 0, 0), color="#fff6df", words=""):
    """A hand-written sheet of card, without a stick: what gets taped to doors, walls and people. Its middle is its origin."""
    e = empty(at, parent, rot)
    box((.54, .014, .36), (0, 0, 0), mat(color, .85), e, bevel=.004)
    lines = words.split()[:3] or [""]
    if len(lines) == 3 and len(lines[0]) + len(lines[1]) < 9:
        lines = [" ".join(lines[:2]), lines[2]]
    size = min(.15, .66 / max(4, *map(len, lines)), .3 / len(lines))
    for i, w in enumerate(lines):
        text(w, size, (0, -.012, ((len(lines) - 1) / 2 - i) * size * 1.08), mat("#c8202c", .7), e, depth=.002)
    return e


def remote(at, parent=None, rot=(0, 0, 0), color="#2b2f3a"):
    e = empty(at, parent, rot)
    box((.062, .03, .2), (0, 0, .03), mat(color, .4), e, bevel=.012), tube(.013, .012, (0, -.016, .1), mat("#ff4a3d", .4, glow=1.2), e, (math.pi / 2, 0, 0), bevel=0)
    for i in range(6):
        box((.014, .008, .014), (-.011 + .022 * (i % 2), -.016, .06 - .025 * (i // 2)), mat("#dfe4ec", .5), e, bevel=.003)
    return e


def vase(at, parent=None, rot=(0, 0, 0), color="#4a78c8"):
    e = empty(at, parent, rot)
    lathe([(.001, 0), (.07, 0), (.12, .1), (.125, .18), (.07, .29), (.055, .33), (.075, .37), (.06, .37), (.04, .33), (.001, .3)], (0, 0, 0), mat(color, .2, coat=.8), e, smooth=1)
    tube(.126, .03, (0, 0, .16), mat("#f6f1e8", .4), e, bevel=.005)
    return e


def pillow(at, parent=None, rot=(0, 0, 0), color="#f7f4ee"):
    """A bed pillow standing on its long side: plump, its corners pulled out, stripes on it."""
    e, m = empty(at, parent, rot), mat(color, .95)
    ball((.25, .095, .165), (0, 0, .18), m, e), box((.47, .07, .3), (0, 0, .18), m, e, bevel=.035)
    for x in (-1, 1):
        for z in (-1, 1):
            ball((.035, .02, .035), (x * .222, 0, .18 + z * .138), m, e, seg=16)
    for k in (-.13, 0, .13):
        ball((.012, .097, .15), (k, 0, .18), mat("#7fa6d6", .95), e, seg=20)
    return e


ROAD_CONE = []                   # filled while a story's cones are traffic cones (aimed.py)


def cone(at, parent=None, rot=(0, 0, 0), color="#eaf3fb"):
    """The plastic cone from the vet, open to the top; its origin is where the neck goes through."""
    e = empty(at, parent, rot)
    if ROAD_CONE:                                                   # the orange one from the street; it stands on its square foot
        orange, white = mat("#ff6f1a", .55), mat("#ffffff", .5)
        box((.4, .4, .035), (0, 0, .018), orange, e, bevel=.012)
        lathe([(.155, .03), (.03, .52), (.0, .525)], (0, 0, 0), orange, e, smooth=0)
        for a, b in ((.17, .26), (.34, .41)):
            r = lambda z: .155 - (z - .03) * .125 / .49 + .004      # noqa: E731
            lathe([(r(a), a), (r(b), b)], (0, 0, 0), white, e, smooth=0)
        return e
    lathe([(.17, 0), (.355, .26), (.345, .265), (.16, .01)], (0, 0, 0), mat(color, .3, coat=.5), e, smooth=0)
    ring((0, 0, .263), .35, .012, mat("#4a90d9", .5), e, (0, 0, 0)), ring((0, 0, .004), .17, .016, mat("#4a90d9", .5), e, (0, 0, 0))
    return e


def stool(at, parent=None, rot=(0, 0, 0), color="#b98044"):
    """A small round table, for things to be picked up from."""
    e = empty(at, parent, rot)
    tube(.21, .045, (0, 0, .53), mat(color, .5), e), tube(.03, .5, (0, 0, .26), mat("#6e4224", .5), e), tube(.15, .03, (0, 0, .015), mat("#6e4224", .5), e)
    return e


def tv(at, parent=None, rot=(0, 0, 0), color="#7cc8ff"):
    """A television on its low cupboard, picture on."""
    e = empty(at, parent, rot)
    box((1.15, .4, .42), (0, .02, .21), mat("#8f5a33", .5), e, bevel=.03), box((.5, .012, .28), (-.27, -.185, .21), mat("#a86f42", .5), e, bevel=.01), box((.5, .012, .28), (.27, -.185, .21), mat("#a86f42", .5), e, bevel=.01)
    box((.3, .16, .05), (0, 0, .45), mat("#1b1d24", .3), e, bevel=.015), box((1.1, .07, .68), (0, 0, .82), mat("#1b1d24", .3), e, bevel=.02)
    box((1.02, .01, .6), (0, -.034, .82), mat(color, .3, glow=.7), e, bevel=0)
    ball((.12, .008, .12), (-.2, -.038, .86), mat("#ffd54a", .5, glow=1.0), e), box((1.02, .008, .16), (0, -.038, .6), mat("#5fae62", .5, glow=.5), e, bevel=0)
    return e


def toilet(at, parent=None, rot=(0, 0, 0), color="#ffffff"):
    e, white = empty(at, parent, rot), mat(color, .15, coat=1)
    lathe([(.02, 0), (.17, 0), (.14, .15), (.2, .34), (.24, .4), (.23, .44), (.02, .44)], (0, -.12, 0), white, e, smooth=1), box((.5, .22, .45), (0, .25, .62), white, e, bevel=.06, seg=5)
    ball((.24, .29, .03), (0, -.12, .45), mat("#f3f0e8", .3), e)
    return e


def water_cooler(at, parent=None, rot=(0, 0, 0), color="#eef1f4"):
    e = empty(at, parent, rot)
    box((.34, .34, 1.05), (0, 0, .53), mat(color, .5), e), tube(.16, .36, (0, 0, 1.25), mat("#7fc6ec", .1, coat=1), e)
    box((.2, .02, .16), (0, -.175, .8), mat("#3b3f4c", .4), e, bevel=.01)
    for x, c in ((-.05, "#e2574c"), (.05, "#4a90d9")):
        box((.04, .05, .03), (x, -.2, .86), mat(c, .4), e, bevel=.008)
    return e


def bathtub(at, parent=None, rot=(0, 0, 0), color="#ffffff"):
    """An open tub with water in it: whoever lies in it is seen from the chest up."""
    e, white = empty(at, parent, rot), mat(color, .15, coat=1)
    for y in (-.42, .42):
        box((1.9, .1, .52), (0, y, .32), white, e, bevel=.045, seg=5)
    for x in (-.9, .9):
        box((.1, .9, .52), (x, 0, .32), white, e, bevel=.045, seg=5)
    box((1.8, .8, .1), (0, 0, .11), white, e, bevel=.03), box((1.76, .8, .02), (0, 0, .52), mat("#5cbfe8", .05, coat=1), e, bevel=0)
    for x in (-.75, .75):
        for y in (-.32, .32):
            ball(.06, (x, y, .05), mat("#d5d8de", .15, 1.0), e, seg=16)
    for i in range(9):
        ball(.07 + .02 * (i % 3), (-.2 + i * .11, -.2 + .13 * (i % 4), .53), mat("#fbfdff", .6), e, seg=14)
    return e


WALLS = {"living_room": ("#6fb7ac", "#c98f56", "wood"), "kitchen": ("#f2c879", "#efe6d6", "tiles"), "bathroom": ("#9fd3e0", "#f2f2ee", "tiles"), "basement": ("#8b909c", "#6f727c", None), "office": ("#a9b8d6", "#6e7486", None),
         "store": ("#f4f0e4", "#dcd8cc", "tiles"), "street": ("#8fc0d9", "", None)}
WALL_Y = .95                     # where the wall with the door or window in it stands: right behind the people
SILL, WINDOW = .95, (.98, .82)   # how high the window begins, and its size
DOOR = (.94, 2.06)
DOOR_COLOR = ("#d8443a", "#bf372f")      # the front door is the same one from the street, up close and from inside


ASKEW = -.2                      # how crooked it lies there: straight in front of the doorway it was a red carpet (cartoon 57)
LOOSE = (.62, .28, -.95)         # as in gestures.py


def off_hinges(x):
    """What says that a door was torn out here: bent hinges and splinters on the frame, and bits of wood on the floor."""
    iron, wood, r = mat("#8d9196", .35, .8), mat("#e9b98a", .85), random.Random(5)
    for z in (.45, 1.65):
        box((.1, .02, .16), (x - DOOR[0] / 2 + .04, WALL_Y - .07, z), iron, bevel=.004, rot=(0, .5, .7))
        for i in range(4):
            box((.022, .02, .16 + .05 * (i % 3)), (x - DOOR[0] / 2 + .01 + .03 * i, WALL_Y - .06, z + .16 * (i % 2 * 2 - 1)), wood, bevel=0, rot=(0, r.uniform(-.7, .7), 0))
    for i in range(9):
        box((.03, .1 + .03 * (i % 4), .02), (x + r.uniform(-.75, .75), WALL_Y - r.uniform(.2, 1.7), .02), wood, bevel=0, rot=(0, 0, r.uniform(0, 3)))


def front_wall(kind, x, color, trim="#f4efe4", behind="#3a3348", inner=False, room=False):
    """A wall right behind the people with a door or a window in it, or plain. Returns the part that swings open."""
    w, t, y, leaf = mat(color, .9), mat(trim, .7), WALL_Y + .05, None
    hole = {"door": (DOOR[0], 0, DOOR[1]), "window": (WINDOW[0], SILL, SILL + WINDOW[1])}.get(kind)
    if not hole:
        box((9, .1, 3.1), (0, y, 1.55), w, bevel=0)
    else:
        wide, low, high = hole
        for a, b in ((-4.5, x - wide / 2), (x + wide / 2, 4.5)):
            box((b - a, .1, 3.1), ((a + b) / 2, y, 1.55), w, bevel=0)
        box((wide, .1, 3.1 - high), (x, y, (3.1 + high) / 2), w, bevel=0)
        if low:
            box((wide, .1, low), (x, y, low / 2), w, bevel=0)
        for k in (-1, 1):
            box((.09, .16, high - low + .09), (x + k * (wide / 2 + .03), y - .01, (high + low) / 2 + .02), t, bevel=.012)
        box((wide + .2, .17, .09), (x, y - .01, high + .04), t, bevel=.012)
        if low:
            box((wide + .24, .24, .06), (x, y - .04, low - .02), t, bevel=.012)
            leaf = empty((x - wide / 2, y + .06, (low + high) / 2))                # the sash, open to the inside
            for z in (-1, 1):
                box((wide, .03, .05), (wide / 2, 0, z * (high - low) / 2), t, leaf, bevel=.008)
            for k in (0, .5, 1):
                box((.045, .03, high - low), (wide * k, 0, 0), t, leaf, bevel=.008)
        else:
            paint = ("#7fa9c9", "#6b95b6", "#587f9e") if inner else (*DOOR_COLOR, "#8f2620")
            leaf, d = empty((x - wide / 2, y, 0)), mat(paint[0], .5)
            box((wide, .06, high), (wide / 2, 0, high / 2), d, leaf, bevel=.012)
            for z, h in ((.55, .7), (1.48, .85)):
                box((wide - .24, .01, h + .06), (wide / 2, -.03, z), mat(paint[2], .6), leaf, bevel=.004), box((wide - .3, .02, h), (wide / 2, -.034, z), mat(paint[1], .5), leaf, bevel=.01)
                box((wide - .24, .01, h + .06), (wide / 2, .03, z), mat(paint[2], .6), leaf, bevel=.004), box((wide - .3, .02, h), (wide / 2, .034, z), mat(paint[1], .5), leaf, bevel=.01)      # and on its other side, which is up when it lies there
            ball(.042, (wide - .1, .085, 1.0), mat("#e8c15a", .25, .8), leaf), tube(.03, .03, (wide - .1, .045, 1.0), mat("#e8c15a", .25, .8), leaf, (math.pi / 2, 0, 0))
            ball(.042, (wide - .1, -.085, 1.0), mat("#e8c15a", .25, .8), leaf), tube(.03, .03, (wide - .1, -.045, 1.0), mat("#e8c15a", .25, .8), leaf, (math.pi / 2, 0, 0))
        if room:                                                    # a lit room with something in it (acted._room_behind)
            box((3, .04, 3.1), (x, y + .92, 1.55), mat("#e9c9a0", .9, glow=.3), bevel=0)
            light("AREA", (x + .1, y + .35, 2.7), 22, "#fff0d8", .6, (x + .1, y + .6, .4))
        else:
            box((wide + 1.6, .05, 3), (x, y + (1.3 if behind == "#3a3348" else .87), 1.5), mat(behind, .9, glow=.0 if behind == "#3a3348" else .5), bevel=0)      # the dark room behind, or the sky
    if not hole or not hole[1]:
        box((9, .05, .13), (0, y - .06, .065), t, bevel=.01) if not hole else [box((b - a, .05, .13), ((a + b) / 2, y - .06, .065), t, bevel=.01) for a, b in ((-4.5, x - hole[0] / 2 - .07), (x + hole[0] / 2 + .07, 4.5))]
    return leaf


def outdoors(spec, color):
    """What makes that wall the front of a house: boards, a roof, shutters and flowers at the window, a porch when somebody is thrown off it."""
    x, y, trim = spec.get("x", 0), WALL_Y, mat("#fbf6ea", .7)
    wide, low, high = {"door": (DOOR[0], 0, DOOR[1]), "window": (WINDOW[0], SILL, SILL + WINDOW[1])}.get(spec["kind"], (0, 0, 0))
    seam = mat("#5f8ea6", .9)
    for i in range(1, 15):
        z = i * .2
        for a, b in ((-4.5, x - wide / 2 - .08), (x + wide / 2 + .08, 4.5)) if wide and low - .05 < z < high + .06 else ((-4.5, 4.5),):
            box((b - a, .012, .014), ((a + b) / 2, y - .003, z), seam, bevel=0)
    box((9.4, .5, .16), (0, y - .16, 3.05), trim, bevel=.02), box((9.6, 1.0, .1), (0, y - .1, 3.3), mat("#5d3d52", .8), rot=(.5, 0, 0), bevel=.02)
    if spec["kind"] == "window":
        for k in (-1, 1):
            box((.3, .05, high - low + .06), (x + k * (wide / 2 + .26), y - .03, (low + high) / 2), mat("#2f6f73", .7), bevel=.012)
            for i in range(6):
                box((.22, .02, .02), (x + k * (wide / 2 + .26), y - .062, low + .1 + i * .13), mat("#275c60", .7), bevel=0)
        if not spec.get("legs"):                                    # nothing in front of the legs that hang there
            box((wide + .1, .2, .15), (x, y - .14, low - .16), mat("#8a5a34", .7), bevel=.02)
        for i in range(9) if not spec.get("legs") else ():
            u = x - wide / 2 + .05 + i * (wide - .1) / 8
            ball(.055, (u, y - .15, low - .06), mat("#4f9a4e", .85), seg=14), ball(.04, (u + .02, y - .18, low + .0), mat(("#e8402f", "#ffd22e", "#ffffff")[i % 3], .6), seg=12)
        for k in (-1, 1):                                           # the windows beside it
            u = x + k * 2.35
            box((1.0, .1, .98), (u, y, (low + high) / 2), trim, bevel=.02), box((.84, .11, .82), (u, y - .01, (low + high) / 2), mat("#a8d8ef", .15, coat=1), bevel=.01), box((.045, .12, .82), (u, y - .015, (low + high) / 2), trim, bevel=0)
    elif spec["kind"] == "door":
        for k in (-1, 1):
            u = x + k * 1.75
            box((1.0, .1, .98), (u, y, 1.5), trim, bevel=.02), box((.84, .11, .82), (u, y - .01, 1.5), mat("#a8d8ef", .15, coat=1), bevel=.01), box((.045, .12, .82), (u, y - .015, 1.5), trim, bevel=0)
        ball((.06, .06, .1), (x + wide / 2 + .22, y - .1, 1.8), mat("#fff0c0", .4, glow=3))
    if spec.get("bell"):                                           # beside the door, where a finger can find it
        box((.13, .04, .2), (x + wide / 2 + .24, y - .02, 1.22), mat("#fbf6ea", .4), bevel=.015), ball((.042, .03, .042), (x + wide / 2 + .24, y - .05, 1.22), mat("#f2b01e", .3, coat=.6, glow=.6))
    if spec.get("porch"):                                          # boards to the edge, a step, posts and a railing at the back
        wood, edge = mat("#b98a5a", .7), .72
        for i in range(9):
            box((3.0, .15, .02), (x - .5 - 3.0 / 2 + 3.0 / 2, y - .1 - i * .16, .022), wood, bevel=.004)
        for k, u in ((-1, x - 2.0), (1, x + 1.0)):
            box((.09, .09, 2.9), (u, y - 1.4, 1.45), trim, bevel=.012)
            box((.05, 1.3, .06), (u, y - .7, .82), trim, bevel=.008) if k < 0 else None
        box((3.1, .14, .16), (x - .5, y - 1.4, 2.82), trim, bevel=.02)


def drapes(x, opens, n):
    """Curtains on both sides of the window. Open, the wind blows them far into the room: that is what an open window looks like from in front (cartoon 33, shot 11: nobody saw it open)."""
    wide, high, cloth = WINDOW[0], SILL + WINDOW[1] + .2, mat("#ecd0bf", .9)
    tube(.018, wide + 1.4, (x + .15, WALL_Y - .1, high), mat("#c79a3f", .35, .8), None, (0, math.pi / 2, 0))
    for k in (-1, 1):
        for i in range(5):                                          # five folds, each swinging from the rail
            e = empty((x + k * (wide / 2 + (.1 if k < 0 else .42) + .075 * i), WALL_Y - .1, high))
            lathe([(.02, 0), (.045, -.02), (.052, -.7), (.06, -1.42), (.001, -1.43)], (0, 0, 0), cloth, e, smooth=1, seg=10)
            if opens is None:
                continue
            t = 0.0
            while t < n + .2:
                u = (_smooth((t - opens) / .4) if opens else 1.0) * (1 if k < 0 else .25)      # whoever opens it stands on the right
                key(e, "rotation_euler", t, -u * (.62 + .16 * math.sin(t * 7 + i * .8) + .07 * (4 - i)), 0), key(e, "rotation_euler", t, k * u * .12 * math.sin(t * 5 + i), 1)
                t += .12


def beyond(x, inner, night):
    """What is behind a door that isn't there any more: the next room, or the street. A flat blue or black board was all there was (Connor on cartoon 88, shot 7)."""
    y = WALL_Y + .1
    if inner:
        box((4, .04, 3.1), (x, y + .72, 1.55), mat("#e9c9a0", .9, glow=.3), bevel=0), box((4, .05, .13), (x, y + .69, .065), mat("#f4efe4", .7), bevel=.01)
        box((.42, .03, .34), (x - .18, y + .69, 1.62), mat("#2c2a2a", .5), bevel=.01), box((.34, .035, .26), (x - .18, y + .687, 1.62), mat("#5fa3a3", .8), bevel=0)
        box((.5, .26, .62), (x + .2, y + .55, .31), mat("#8a5a34", .6), bevel=.02), ball(.14, (x + .2, y + .55, .8), mat("#4f8f4a", .8))
        light("AREA", (x + .1, y + .35, 2.7), 22, "#fff0d8", .6, (x + .1, y + .6, .4))
        return
    sky, grass = mat("#1d2a55" if night else "#9fd4ef", .9, glow=.25 if night else .6), mat("#3f6b3c" if night else "#7cba55", .9)
    box((5, .04, 3.4), (x, y + .74, 1.7), sky, bevel=0), box((5, .72, .02), (x, y + .37, .012), grass, bevel=0), box((.62, .72, .012), (x, y + .37, .024), mat("#c9c2b4", .8), bevel=0)
    for k, wall, roof in ((-.42, "#d9705c", "#6d4a80"), (.44, "#e8b65a", "#4f6d8f")):
        box((.52, .03, .62), (x + k, y + .7, .62), mat(wall, .8), bevel=.01), box((.4, .03, .4), (x + k, y + .705, .93), mat(roof, .8), rot=(0, math.pi / 4, 0), bevel=.01)
        box((.13, .02, .15), (x + k, y + .68, .62), mat("#ffe9a8", .5, glow=1 if night else .3), bevel=.004)
    for k in (-.5, .5):
        ball(.15, (x + k, y + .5, .12), mat("#4f8f4a", .8))


def hallway(shot, spec):
    """The place seen straight at one of its walls: the floor and light it always has, without its furniture. Returns the part that opens."""
    place, recipe = shot["set"], ((shot.get("learned") or {}).get("place") or {}).get(shot["set"])
    color, floor, boards = (recipe["wall"], recipe["floor"], recipe.get("boards")) if recipe and recipe.get("inside") else WALLS.get(place, WALLS["street"])
    if floor:
        shell(shot, color, floor, boards, window=False)
        light("AREA", (.3, -2.6, 2.7), 60, "#fff0d8", 1.6, (0, .9, 1.1))
    else:
        (OWN_PLACES.get(place) or SETS[place])(shot)
        light("AREA", (.4, -3.2, 2.9), 120 if shot.get("night", True) else 40, "#fff0d8", 1.8, (0, .9, 1.1))
    leaf = front_wall(spec["kind"], spec.get("x", 0), color, inner=spec.get("inner"), room=spec.get("room"), behind=("#31467f" if shot.get("night") else "#9fd4ef") if spec.get("bright") else "#3a3348" if spec["kind"] != "window" or not floor else "#1d2a55" if shot.get("night") else "#a9d8f2")
    if spec["kind"] != "wall" and floor:                            # a picture, so it isn't a bare wall
        side = -1 if spec.get("x", 0) > .2 else 1
        box((.4, .03, .5), (spec.get("x", 0) + side * 1.02, WALL_Y - .02, 1.75), mat("#2c2a2a", .5), bevel=.01), box((.32, .035, .42), (spec.get("x", 0) + side * 1.02, WALL_Y - .022, 1.75), mat("#ef7f5a", .8), bevel=0)
    if spec["kind"] == "door" and floor and not spec.get("room") and (spec.get("down") or any(e["do"] in ("down", "break", "off") for o in shot.get("objects") or [] if o["kind"] == "door" for e in o.get("events") or [])):
        beyond(spec.get("x", 0), spec.get("inner"), shot.get("night"))
    if spec["kind"] == "window" and floor:
        drapes(spec.get("x", 0), next((e["t"] for o in shot.get("objects") or [] if o["kind"] == "window" for e in o.get("events") or [] if e["do"] == "open" and e["deg"] > e["was"]), 0 if spec.get("open") else None) if not spec.get("held") else None, shot.get("seconds", 2))
    if not floor:
        outdoors(spec, color)
    if leaf:
        leaf.rotation_euler[2] = math.radians(spec.get("open", 0))
        if spec.get("down"):                                        # broken in an earlier shot
            leaf.rotation_euler, leaf.location.z = (1.57, 0, ASKEW), .035
            off_hinges(spec.get("x", 0))
        elif spec.get("loose"):                                     # out of its frame, and somebody has it in the hand
            leaf.rotation_euler, leaf.location = (0, 0, LOOSE[2]), (spec.get("x", 0) + LOOSE[0], LOOSE[1], .02)
    return leaf


# what stands or lies somewhere: (maker, natural colour)
THINGS = {"desk phone": desk_phone, "bottle": bottle, "glass": glass, "slipper": slipper, "bucket": bucket, "phone": phone, "pan": pan, "hammer": hammer, "pizza": pizza, "pizza slice": pizza_slice,
          "money": money, "cake": cake, "sign": sign, "boxes": boxes, "box wall": box_wall, "parcel": parcel, "pizza boxes": pizza_boxes, "ladder": ladder, "cat": cat, "duck": duck, "hole": hole, "car": car,
          "police car": police_car, "truck": truck, "toast": toast, "paper": paper, "screen": screen, "printer": printer,
          "megaphone": megaphone, "dog": dog, "beam": beam, "cookie": cookie, "chair": chair, "clock": clock, "thermostat": thermostat, "bed": bed, "knife": knife,
          "curtain": curtain, "notice": notice, "remote": remote, "vase": vase, "fingers": fingers, "hand": hand, "cone": cone, "stool": stool, "tv": tv, "toilet": toilet, "bathtub": bathtub, "couch": loose_couch, "table": lambda *a, **k: coffee_table(*a, **k), "fridge": fridge, "water cooler": water_cooler, "pillow": pillow}
# how each is held: where it sits in the hand, and how it's turned
HOLDS = {"parcel": ((0, -.12, -.1), (math.pi * .5, 0, 0)), "bottle": ((0, -.05, -.1), (math.pi * .5, 0, 0)), "glass": ((0, -.05, -.1), (math.pi * .5, 0, 0)),
         "slipper": ((0, -.02, -.17), (math.pi * .5, 0, math.pi)), "phone": ((0, -.055, -.05), (math.pi * .5, 0, 0)),
         "bucket": ((0, 0, -.33), (0, 0, 0)), "pan": ((0, .0, -.3), (math.pi * .5, 0, 0)), "hammer": ((0, -.07, -.04), (math.pi * .5, 0, 0)),
         "money": ((0, -.08, -.05), (.4, 0, 0)), "pizza": ((0, -.2, -.05), (math.pi * .5, 0, 0)), "pizza slice": ((0, 0, -.08), (math.pi * .5, 0, 0)), "cookie": ((0, -.12, -.07), (math.pi * .5, 0, 0)), "cake": ((0, -.2, -.07), (math.pi * .5, 0, 0)),
         "sign": ((0, .0, -.05), (math.pi * .5, 0, 0)), "paper": ((0, .2, -.13), (math.pi * .5, 0, 0)), "duck": ((0, -.1, -.05), (math.pi * .5, 0, 0)), "cat": ((0, -.18, -.1), (math.pi * .5, 0, 0)), "dog": ((0, -.22, -.1), (math.pi * .5, 0, 0)), "megaphone": ((0, -.27, .06), (0, 0, 0)),
         "clock": ((0, -.12, -.1), (math.pi * .5, 0, 0)), "knife": ((0, -.02, -.05), (math.pi * .75, 0, 0)),
         "notice": ((0, .1, -.16), (math.pi * .5, 0, 0)), "remote": ((0, -.06, -.05), (math.pi * .5, 0, 0)), "vase": ((0, -.12, -.1), (math.pi * .5, 0, 0)), "cone": ((0, -.2, -.1), (math.pi * .5, 0, 0)), "pillow": ((0, -.17, -.06), (math.pi * .5, 0, 0))}


# ------------------------------------------------------------------------------------------ places
def shell(shot, wall, floor, boards=None, window=True):
    """Floor, ceiling, three walls and (maybe) a big window in the back wall. The front is open, for the camera."""
    w, trim = mat(wall, .9), mat("#f4efe4", .7)
    _is(box((7, 11, .1), (0, -2, -.05), mat(floor, .5), bevel=0), "floor"), _named(box((7, 7, .1), (0, 0, 3.05), mat("#f7efe0", .9), bevel=0), "ceiling")
    if (shot.get("camera") or {}).get("back", 0) > 4.2 and not shot.get("overhead"):      # from that far back you look over the edge of the ceiling: that isn't the sky (cartoon 63, shot 25)
        _named(box((16, .1, 6), (0, -3.4, 6.1), mat("#f7efe0", .9, glow=.6), bevel=0), "ceiling above")
    if boards == "wood":
        for i in range(18):
            _is(box((.012, 11, .004), (-3.5 + i * .4, -2, .001), mat("#9d6a3b", .7), bevel=0), "floor")
    elif boards == "tiles":
        for i in range(13):                                          # further towards the camera than the walls, for when it stands far back
            _is(box((.014, 11, .004), (-3.3 + i * .6, -2, .001), mat("#c9c2b4", .7), bevel=0), "floor"), _is(box((7, .014, .004), (0, -5.7 + i * .6, .001), mat("#c9c2b4", .7), bevel=0), "floor")
    if window:
        box((2.4, .1, 3), (-2.35, 2, 1.5), w, bevel=0), box((1.6, .1, 3), (3.0, 2, 1.5), w, bevel=0)
        box((3.35, .1, .95), (.525, 2, .475), w, bevel=0), box((3.35, .1, .62), (.525, 2, 2.69), w, bevel=0)
        for x in (-1.15, .5, 2.15):
            box((.08, .16, 1.5), (x, 1.97, 1.68), trim, bevel=.012)
        for z in (.95, 2.4):
            box((3.4, .2, .09), (.5, 1.95, z), trim, bevel=.012)
        outside(shot)
    else:
        box((7, .1, 3), (0, 2, 1.5), w, bevel=0)
    box((.1, 7, 3), (-2.6, 0, 1.5), w, bevel=0), box((.1, 7, 3), (3.2, 0, 1.5), w, bevel=0)
    box((7, .06, .14), (0, 1.93, .07), trim, bevel=.01), box((.06, 7, .14), (-2.53, 0, .07), trim, bevel=.01)
    night = shot.get("night", True)
    world("#24346b" if night else "#ffc9b8" if shot.get("dawn") else "#bfe3ff", .35 if night else .7 if shot.get("dawn") else .9)
    light("AREA", (-1.9, -2.4, 2.85), 125, "#ffe3c2" if night else "#fff2e0", 1.8, (0, .4, .8)), light("AREA", (2.6, -1.4, 2.5), 45, "#ffd0a0", 1.4, (0, .5, .9))
    if window:
        light("AREA", (.5, 1.8, 2.3), 26 if night else 90, "#7fa2ff" if night else "#ff9d7a" if shot.get("dawn") else "#ffffff", 1.6, (0, -.5, .8))


def coffee_table(at, parent=None, rot=(0, 0, 0), color="#8f5a33"):
    e = empty(at, parent, rot)
    tube(.46, .05, (0, 0, .36), mat(color, .35), e)
    for a in range(3):
        tube(.022, .34, (.3 * math.cos(a * 2.1), .3 * math.sin(a * 2.1), .17), mat("#6e4224", .5), e, r2=.03)
    return e


def living_room(shot):
    shell(shot, "#6fb7ac", "#c98f56", "wood")
    for x in (-1.45, 2.45):                                          # curtains
        for i in range(6):
            tube(.052, 2.25, (x - .22 + i * .088, 1.83, 1.45), mat("#f6d9c0", .9), bevel=0, seg=20)
    tube(.02, 4.7, (.5, 1.83, 2.6), mat("#c79a4a", .3, .9), rot=(0, math.pi / 2, 0), bevel=0)
    if "couch" not in (shot.get("without") or []):
        couch((-.15, 1.1, 0))["solid"] = "couch"
    gone = shot.get("without") or []
    if "rug" not in gone:
        lathe([(.001, 0), (1.45, 0), (1.5, .012), (1.45, .024), (.001, .024)], (0, -.35, 0), mat("#f3dcc4", .95), smooth=0, seg=64)
    if "table" not in (shot.get("without") or []):
        coffee_table((1.02, -.07, 0))["solid"] = "table"
    if "lamp" not in gone:
        lamp((-1.55, 1.0, 0), falls=shot.get("lamp_falls"))
    if "plant" not in gone:
        plant((1.45, 1.45))
    box((.03, .55, .7), (-2.53, .4, 1.75), mat("#2c2a2a", .5)), box((.035, .45, .6), (-2.52, .4, 1.75), mat("#fbf3e2", .8), bevel=0)
    ball((.012, .15, .15), (-2.5, .4, 1.83), mat("#ef7f5a", .7)), box((.04, .32, .05), (-2.5, .4, 1.58), mat("#2f6f73", .8), bevel=0)


def basement(shot):
    """Concrete, no window, one bulb."""
    shell(shot, "#8b909c", "#6f727c", None, window=False)
    seam, wood, pipe = mat("#767b88", .95), mat("#8a5f3c", .8), mat("#b5673c", .35, .8)
    for i in range(1, 8):                                            # blocks
        box((7, .012, .018), (0, 1.944, i * .38), seam, bevel=0)
        for k in range(8):
            box((.018, .012, .38), (-3.2 + k * .85 + (.42 if i % 2 else 0), 1.944, i * .38 - .19), seam, bevel=0)
    for z in (.5, 1.15, 1.8):                                        # shelves with old boxes
        box((1.25, .42, .05), (-1.75, 1.68, z), wood, bevel=.008)
    for x in (-2.34, -1.16):
        box((.06, .4, 2.0), (x, 1.68, 1.0), wood, bevel=.008)
    for i, (x, z) in enumerate(((-2.05, .5), (-1.5, .5), (-1.95, 1.15), (-1.45, 1.15), (-1.75, 1.8))):
        box((.42, .34, .34 + .06 * (i % 3)), (x, 1.66, z + .2 + .03 * (i % 3)), mat(("#c49a63", "#b0854f", "#a9733f")[i % 3], .9), bevel=.015)
    tube(.3, 1.35, (1.05, 1.55, .78), mat("#d9dde2", .35, .3)), tube(.31, .06, (1.05, 1.55, .2), mat("#8b8f98", .4, .6))      # the boiler
    for x, z, high in ((.95, 2.25, 1.6), (1.18, 2.25, 1.6)):
        tube(.035, high, (x, 1.6, z), pipe)
    tube(.035, 5.4, (0, 1.75, 2.72), pipe, rot=(0, math.pi / 2, 0))
    for i in range(7):                                               # stairs up to the right
        box((.75, .3, .06), (2.6, 1.75 - i * .32, 2.5 - i * .36), wood, bevel=.01)
    light("AREA", (0, -.6, 2.8), 60, "#ffe2b0", .8, (0, .2, .6))


def overhead(shot, x):
    """The hole in the basement's ceiling that somebody came down through, with the bright room above it."""
    r, s = random.Random(11), bpy.context.scene
    (cx, cy), radius, z = x["at"], x["r"], 3.0
    for o in [o for o in s.objects if o.name.startswith("ceiling")]:
        bpy.data.objects.remove(o, do_unlink=True)
    n = 28
    rim = [(cx + math.cos(k * math.tau / n) * radius * r.uniform(.88, 1.1) * 1.25, cy + math.sin(k * math.tau / n) * radius * r.uniform(.88, 1.1)) for k in range(n)]
    out = []
    for a, b in rim:
        d = max(abs(a - cx), abs(b - cy)) / 5.0
        out.append((cx + (a - cx) / d, cy + (b - cy) / d))

    def sheet(verts, faces, m):
        me = bpy.data.meshes.new("above")
        me.from_pydata(verts, [], faces)
        o = bpy.data.objects.new("above", me)
        s.collection.objects.link(o)
        o.data.materials.append(m)
    look = mat(x.get("color") or "#b9b4ac", .95)
    sheet([(a, b, z) for a, b in rim] + [(a, b, z) for a, b in out], [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)], look)
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        a, b = cx + sx * 5, cy + sy * 5
        near = sorted(range(n), key=lambda k: math.hypot(out[k][0] - a, out[k][1] - b))[:2]
        sheet([(a, b, z), (*out[near[0]], z), (*out[near[1]], z)], [(0, 1, 2)], look)
    sheet([(a, b, z) for a, b in rim] + [(a, b, z + .16) for a, b in rim], [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], mat("#c98f56", .8))
    for k in range(0, n, 3):                                         # broken boards round the edge
        a, b = rim[k]
        box((.05, .3, .04), (a, b, z - .02), mat("#a8713f", .8), rot=(r.uniform(-.3, .3), r.uniform(-.2, .2), k * math.tau / n + math.pi / 2), bevel=.005)
    box((9, .1, 5), (0, 4.6, z + 2.4), mat("#f3d9a6", .9, glow=.9), bevel=0)      # the lit room up there
    light("AREA", (cx, cy, z + .9), 150, "#ffe9c4", 1.3, (cx, cy - .5, 0))
    if x.get("t"):                                                  # it was whole until then: it cracks open and comes down in pieces
        whole = tube(radius * 1.45, .01, (cx, cy, z - .1), look)
        key(whole, "scale", x["t"] - .03, (1, 1, 1)), key(whole, "scale", x["t"], (.001,) * 3)
        for k in range(11):
            a, far, low = k * 2.4, radius * r.uniform(.3, 1.0), x["t"] + r.uniform(.28, .5)
            o = box((r.uniform(.16, .4), r.uniform(.12, .3), .05), (cx + math.cos(a) * far, cy + math.sin(a) * far, z), look, bevel=.01)
            px, py = o.location.x, o.location.y
            key(o, "scale", x["t"] - .03, (.001,) * 3), key(o, "scale", x["t"], (1, 1, 1))
            key(o, "location", x["t"], (px, py, z)), key(o, "location", low, (px * 1.3, py - .1, .04))
            key(o, "rotation_euler", x["t"], (0, 0, a)), key(o, "rotation_euler", low, (r.uniform(-.1, .1), r.uniform(-3, 3) // 3 * math.pi, a + 1))


def kitchen(shot):
    shell(shot, "#f2c879", "#efe6d6", "tiles")
    front, top, knob = mat("#3f8f9a", .5), mat("#f6f1e8", .3, coat=.4), mat("#e8c15a", .3, .8)
    for x in (-1.75, -1.15, .05, .65, 1.25):                         # cupboards under the counter, with a gap for the stove
        box((.58, .6, .86), (x, 1.55, .43), front, bevel=.02), box((.46, .02, .6), (x, 1.24, .45), mat("#4fa3ae", .5), bevel=.012)
        ball(.02, (x + .16, 1.215, .66), knob)
    box((1.24, .66, .06), (-1.45, 1.53, .89), top, bevel=.015), box((1.84, .66, .06), (.65, 1.53, .89), top, bevel=.015)
    stove = mat("#e9edf0", .25, .2)
    box((.6, .62, .92), (-.55, 1.54, .46), stove, bevel=.03), box((.46, .02, .4), (-.55, 1.22, .42), mat("#1d2028", .15, coat=1), bevel=.02)
    box((.44, .03, .03), (-.55, 1.2, .67), mat("#b8bec6", .3, .8), bevel=.012)
    for x in (-.68, -.42):
        for y in (1.42, 1.68):
            tube(.09, .015, (x, y, .925), mat("#23232a", .5))
    if "fridge" not in (shot.get("without") or []):
        fridge((2.35, 1.5, 0))
    for z in (.95, 1.5):
        box((.035, .05, .3), (2.05, 1.12, z), mat("#d5d8de", .25, .9), bevel=.012)
    for i, c in enumerate(("#7cc47e", "#f5a742", "#5aa7e0")):
        tube(.06, .14, (1.0 + i * .17, 1.62, .99), mat(c, .5)), tube(.063, .02, (1.0 + i * .17, 1.62, 1.07), mat("#8a5a34", .6))
    e = empty((-1.45, 1.55, .92))                                    # toaster
    box((.3, .2, .2), (0, 0, .11), mat("#d5d8de", .2, .9), e, bevel=.05, seg=5), box((.2, .03, .06), (0, 0, .22), mat("#c98a4b", .8), e)
    tube(.17, .12, (0, .3, 2.55), mat("#f6f1e8", .6), r2=.06), tube(.008, .5, (0, .3, 2.8), mat("#2a2a30", .4), bevel=0)
    light("POINT", (0, .3, 2.4), 28, "#ffd9a0", .15)


def bathroom(shot):
    shell(shot, "#9fd3e0", "#f2f2ee", "tiles", window=False)
    for i in range(9):
        box((7, .012, .012), (0, 1.946, .3 + i * .3), mat("#dff1f5", .5), bevel=0)
    white, chrome = mat("#ffffff", .15, coat=1), mat("#d5d8de", .15, 1.0)
    gone = shot.get("without") or []                                 # it's one of the things that do something in this shot
    if "bathtub" not in gone:
        bathtub((-1.0, 1.25, 0))
        tube(.02, .4, (-1.75, 1.72, .8), chrome), tube(.018, .2, (-1.75, 1.63, .98), chrome, rot=(math.pi / 2, 0, 0))
    if "toilet" not in gone:
        toilet((1.75, 1.35, 0))
    box((.62, .42, .12), (.55, 1.65, .84), white, bevel=.05, seg=5), tube(.06, .8, (.55, 1.7, .4), white)
    tube(.015, .16, (.55, 1.78, .97), chrome), box((.62, .03, .8), (.55, 1.93, 1.62), mat("#b98044", .5)), box((.54, .035, .72), (.55, 1.925, 1.62), mat("#dfeef5", .03, 1.0), bevel=0)
    lathe([(.001, 0), (.6, 0), (.62, .015), (.001, .02)], (.1, .1, 0), mat("#f6b0b8", .95), smooth=0, seg=48)
    light("POINT", (.55, 1.4, 2.4), 25, "#fff0d8", .2)


def office(shot):
    shell(shot, "#a9b8d6", "#6e7486", None)
    for x, y in ((-1.35, 1.15), (1.45, 1.15)):
        box((1.35, .68, .05), (x, y, .74), mat("#d8a86a", .5), bevel=.015)
        for dx in (-.6, .6):
            box((.05, .6, .72), (x + dx, y, .36), mat("#3b3f4c", .5), bevel=.01)
        box((.62, .04, .38), (x, y + .12, 1.05), mat("#1d2028", .3), bevel=.02), box((.56, .01, .32), (x, y + .097, 1.05), mat("#7cc8ff", .3, glow=.8), bevel=0)
        box((.06, .05, .14), (x, y + .13, .83), mat("#1d2028", .3)), box((.42, .15, .02), (x, y - .15, .775), mat("#ecebe6", .5), bevel=.008)
        tube(.04, .09, (x + .42, y - .1, .81), mat("#e2574c", .4))
        box((.44, .42, .08), (x, y - .62, .46), mat("#e28a3a", .8), bevel=.035), box((.44, .07, .46), (x, y - .84, .8), mat("#e28a3a", .8), bevel=.035)
        tube(.03, .4, (x, y - .62, .24), mat("#2a2a30", .4)), tube(.22, .04, (x, y - .62, .04), mat("#2a2a30", .4), r2=.05)
    plant((2.6, 1.5))
    if "water cooler" not in (shot.get("without") or []):
        water_cooler((-2.25, 1.6, 0))
    for x in (-1.2, 1.2):
        box((1.2, .3, .04), (x, -.2, 3.0), mat("#ffffff", 1, glow=2.2), bevel=0)


def store(shot):
    shell(shot, "#f4f0e4", "#dcd8cc", "tiles", window=False)
    r = random.Random(12)
    goods = ("#e2574c", "#f5a742", "#5aa7e0", "#7cc47e", "#b476d6", "#f3d34a", "#ff8fb0")
    for x in (-1.65, 0, 1.65):
        box((1.5, .4, 2.2), (x, 1.72, 1.1), mat("#c7ccd4", .5), bevel=.01)
        for z in (.25, .75, 1.25, 1.75):
            box((1.44, .32, .04), (x, 1.4, z), mat("#eceff2", .4), bevel=0)
            k, c = -.62, r.choice(goods)
            while k < .62:
                c = r.choice(goods) if r.random() < .35 else c
                if r.random() < .5:
                    tube(.055, .22, (x + k, 1.36, z + .13), mat(c, .4), seg=18)
                else:
                    box((.11, .1, .26), (x + k, 1.36, z + .15), mat(c, .6), bevel=.008)
                k += .145
    box((1.7, .6, .9), (1.75, -.1, .45), mat("#2f6f73", .5), bevel=.03), box((1.76, .66, .05), (1.75, -.1, .92), mat("#f6f1e8", .3), bevel=.015)
    box((.34, .3, .2), (1.95, -.05, 1.04), mat("#3b3f4c", .4), bevel=.03), box((.28, .02, .14), (1.95, -.21, 1.18), mat("#8fffb0", .4, glow=.7), rot=(-.3, 0, 0))
    e = box((2.6, .06, .42), (0, 1.48, 2.55), mat("#e2574c", .5), bevel=.03)
    text("SUPER STORE", .26, (0, -.035, 0), mat("#ffffff", .5, glow=.6), e, depth=.004)
    for x in (-1.2, 1.2):
        box((1.5, .16, .04), (x, .1, 3.0), mat("#ffffff", 1, glow=3), bevel=0)


def tree(at, s=1.0):
    out = [tube(.09 * s, .9 * s, (at[0], at[1], at[2] + .45 * s), mat("#7a4e30", .8), r2=.06 * s)]
    for dx, dz, k in ((0, 1.35, .52), (-.28, 1.1, .38), (.3, 1.15, .36)):
        out.append(ball(k * s, (at[0] + dx * s, at[1] - .05, at[2] + dz * s), mat("#4f9a4e" if dx else "#5cab55", .85), seg=24))
    return out


def home(x, y, color, night, door="#c8483c", ajar=False):
    """A house front up close: door, windows, roof."""
    m, trim = mat(color, .9), mat("#fbf6ea", .7)
    box((3.4, 2.4, 3.3), (x, y + 1.2, 1.65), m, bevel=.03), box((3.8, 2.8, .14), (x, y + 1.1, 3.35), trim, bevel=.02)
    roof = tube(2.75, 1.5, (x, y + 1.2, 4.15), mat("#5d3d52", .8), rot=(0, 0, math.pi / 4), r2=.4, seg=4, bevel=.03)
    roof.name = "roof"
    box((.95, .1, 1.85), (x - .6, y, .98), trim, bevel=.02)
    if ajar:                                                        # somebody left it open: a dark hallway, and the door on its hinge beside it
        box((.8, .12, 1.72), (x - .6, y - .01, .9), mat("#232a3d", .95), bevel=.01)
        leaf = empty((x - 1.0, y - .08, .9), None, (0, 0, -1.9))
        box((.8, .07, 1.72), (.4, 0, 0), mat(door, .5), leaf, bevel=.03), ball(.035, (.7, -.06, -.02), mat("#e8c15a", .3, .8), leaf), ball(.035, (.7, .06, -.02), mat("#e8c15a", .3, .8), leaf)
    else:
        box((.8, .12, 1.72), (x - .6, y - .01, .9), mat(door, .5), bevel=.03), ball(.035, (x - .32, y - .09, .88), mat("#e8c15a", .3, .8))
    box((1.2, .6, .12), (x - .6, y - .28, .06), mat("#cfcac0", .8), bevel=.02)
    for wx, wz, ww in ((.85, 1.35, .95), (-.6, 2.65, .8), (.85, 2.65, .8)):
        box((ww + .16, .09, .95), (x + wx, y, wz), trim, bevel=.02), box((ww, .1, .8), (x + wx, y - .01, wz), mat("#ffd98a" if night else "#a8d8ef", .15, glow=1.4 if night else 0, coat=0 if night else 1), bevel=.01)
        box((.05, .12, .8), (x + wx, y - .015, wz), trim, bevel=0)


def street(shot):
    night = shot.get("night", True)
    box((40, 40, .1), (0, 0, -.06), mat("#3e7a4c" if night else "#7cba5c", .95), bevel=0)
    if shot.get("lawn"):                                            # the front yard: grass right up to the kerb, with a few tufts in it
        r, blades = random.Random(3), mat("#4a8a57" if night else "#8fce6b", .95)
        box((40, .16, .1), (0, -.98, -.03), mat("#cfcac0", .85), bevel=0)
        for _ in range(70):
            x, y = r.uniform(-4, 4), r.uniform(-.8, 1.6)
            for k in range(3):
                tube(.012, r.uniform(.05, .1), (x + .02 * (k - 1), y, .02), blades, None, (r.uniform(-.3, .3), .35 * (k - 1), 0), r2=.002, seg=5)
    else:
        box((40, 2.6, .1), (0, .35, -.035), mat("#cfcac0", .85), bevel=0)
        for i in range(26):
            box((.02, 2.6, .004), (-13 + i, .35, .017), mat("#aaa598", .9), bevel=0)
    box((40, 4.4, .1), (0, -3.2, -.05), mat("#3b3d48", .9), bevel=0)
    for i in range(12):
        box((.9, .12, .006), (-11 + i * 2, -3.2, .002), mat("#f4f0e4", .8), bevel=0)
    for x, c, d in ((-5.2, "#e9a15b", "#2f6f73"), (.3, "#8fc0d9", "#d8443a"), (5.8, "#e58a8a", "#3b5a9a")):
        home(x, 3.0, c, night, d, bool(shot.get("door_open")) and x == .3)
    tree((-2.35, 2.2, 0), 1.2), tree((3.1, 2.3, 0), 1.35), tree((8.6, 2.2, 0), 1.2)
    e = empty((1.75, 1.5, 0))                                        # mailbox and streetlight
    tube(.03, .95, (0, 0, .47), mat("#8a5a34", .7), e), box((.2, .38, .2), (0, 0, 1.0), mat("#4a78c8", .4), e, bevel=.07)
    tube(.045, 3.2, (-1.75, 1.45, 1.6), mat("#2f3440", .5)), ball((.16, .16, .13), (-1.75, 1.45, 3.25), mat("#fff0c0", .4, glow=6 if night else 0))
    sky(night)
    if night:
        light("POINT", (-1.75, 1.2, 3.1), 160, "#ffd28a", .2), light("AREA", (2.5, -4, 5), 330, "#9db4ff", 4, (0, .5, .8)), light("AREA", (-3, -3.5, 3), 160, "#ffd9b0", 2.5, (0, .5, .8))
    else:
        light("SUN", (4, -5, 8), 4.2, "#fff1d6", .06, (0, .5, 0))


def rooftop(shot):
    """The house from the front at the height of its roof (z = 0): a roof to walk on, a gutter to hang from, a tall ladder on the left, the lawn 3.3 m down."""
    night, down, r = shot.get("night", True), -3.3, random.Random(4)
    wall, trim, tiles = mat("#8fc0d9", .9), mat("#fbf6ea", .7), [mat(c, .85) for c in ("#6d4a61", "#75506a", "#654358")]
    box((40, 40, .1), (0, 0, down - .05), mat("#3e7a4c" if night else "#7cba5c", .95), bevel=0)
    box((40, 1.5, .1), (0, -3.6, down - .035), mat("#cfcac0", .85), bevel=0), box((40, 4.4, .1), (0, -6.6, down - .04), mat("#3b3d48", .9), bevel=0)
    box((4.1, 4.4, 3.2), (.75, 1.45, down + 1.6), wall, bevel=.03)
    box((4.4, 4.9, .16), (.75, 1.45, -.13), trim, bevel=.02)
    for j in range(9):                                              # rows of shingles
        for i in range(-1, 9):
            a, b = max(-1.42, -1.42 + (i + .5 * (j % 2)) * .5), min(2.92, -1.42 + (i + 1 + .5 * (j % 2)) * .5)
            if b - a > .06:
                box((b - a - .015, .5, .05), ((a + b) / 2, -.78 + j * .5, -.028), tiles[r.randrange(3)], rot=(.03, 0, 0), bevel=.012)
    top = tube(2.1, 1.25, (.75, 3.2, .6), tiles[0], rot=(0, 0, math.pi / 4), r2=.4, seg=4, bevel=.03)
    top.scale[0] = 1.0
    box((.5, .5, 1.3), (1.75, 1.75, .6), mat("#b5654a", .9), bevel=.02), box((.6, .6, .12), (1.75, 1.75, 1.27), trim, bevel=.02)
    tube(.06, 4.4, (.75, -1.08, -.06), trim, None, (0, math.pi / 2, 0))
    for wx, wz, ww in ((-.55, -1.15, .8), (1.85, -1.15, .8), (1.75, -2.35, .95)):
        box((ww + .16, .09, .95), (wx, -.76, wz), trim, bevel=.02), box((ww, .1, .8), (wx, -.77, wz), mat("#ffd98a" if night else "#a8d8ef", .15, glow=1.4 if night else 0, coat=0 if night else 1), bevel=.01)
        box((.05, .12, .8), (wx, -.775, wz), trim, bevel=0)
    box((.95, .1, 1.85), (.2, -.76, down + .98), trim, bevel=.02), box((.8, .12, 1.72), (.2, -.77, down + .9), mat("#d8443a", .5), bevel=.03), ball(.035, (.48, -.85, down + .88), mat("#e8c15a", .3, .8))
    box((1.2, .6, .12), (.2, -1.04, down + .06), mat("#cfcac0", .8), bevel=.02)
    lad, wood, tall = empty((-2.12, -.3, down), None, (0, math.atan(LEAN), 0)), mat("#e9b23a", .5), 4.2      # its top leans on the roof's left side
    for y in (-.2, .2):
        box((.045, .045, tall), (0, y, tall / 2), wood, lad, bevel=.012)
    for k in range(15):
        tube(.018, .4, (0, 0, .2 + k * .27), wood, lad, (math.pi / 2, 0, 0))
    for x, y, c in ((-6.4, 5.5, "#e9a15b"), (6.6, 5.0, "#e58a8a"), (-2.6, 12, "#5d7fb8"), (3.8, 12.5, "#d99a55")):
        house((x, y, down), c, night)
    tree((-4.6, 2.4, down), 1.7), tree((4.3, 1.4, down), 1.5), tree((-9.5, 5, down), 1.9), tree((9.6, 4, down), 1.8)
    sky(night)
    if night:
        light("AREA", (2.5, -4, 4), 330, "#9db4ff", 4, (0, .3, 0)), light("AREA", (-3, -4, 2), 220, "#ffd9b0", 2.5, (0, 0, -.5)), light("AREA", (0, -6, -.5), 160, "#ffd9b0", 3, (-.8, 0, -2.5))
    else:
        light("SUN", (4, -6, 7), 4.2, "#fff1d6", .06, (0, .5, 0))


def sky(night):
    world("#24346b" if night else "#a8dcff", .55 if night else 1.0)
    box((90, .1, 40), (0, 32, 14), mat("#17265f" if night else "#8fd0f5", 1, glow=.6 if night else 1), bevel=0)
    if night:
        ball((1.5, .1, 1.5), (6.5, 31.6, 13.5), mat("#fff3cf", 1, glow=2.4))
        r = random.Random(2)
        for _ in range(70):
            ball(.055, (r.uniform(-18, 18), 31.7, r.uniform(6, 26)), mat("#ffffff", 1, glow=5), seg=8)
    else:
        for x, z in ((-8, 13), (5, 16), (12, 12)):
            for dx, k in ((-1.3, 1.0), (0, 1.5), (1.4, 1.1)):
                ball((k * 1.25, .3, k * .8), (x + dx, 31, z), mat("#ffffff", 1, glow=1), seg=24)


def town(shot):
    """The whole town from above, for when it all gets out of hand."""
    night, r = shot.get("night", True), random.Random(6)
    paint = next((x for x in shot.get("props") or [] if x["kind"] == "paint" and x.get("text")), None)
    box((60, 60, .1), (0, 10, -.05), mat("#3e7a4c" if night else "#7cba5c", .95), bevel=0)
    for k in range(-3, 4):
        box((60, .5, .02), (0, k * 2.6 + 3.7, .0), mat("#3b3d48", .9), bevel=0), box((.5, 60, .02), (k * 3.6 + 1.8, 10, .001), mat("#3b3d48", .9), bevel=0)
    for j in range(-2, 6):
        for i in range(-3, 4):
            if paint:                                               # one big roof a block, turned to the camera, with the word on it
                painted((i * 3.6, j * 2.6 + 2.4), r, night, paint, .1 + .07 * ((i + 3) * 3 % 7 + (j + 2) % 3) if paint.get("start") else 0)
                continue
            for d in (-.72, .72):
                if (i, j) == (0, 0):
                    continue
                x, y, h = i * 3.6 + d, j * 2.6 + 2.4, r.uniform(.55, .8)
                box((.95, .95, h), (x, y, h / 2), mat(r.choice(("#e9a15b", "#8fc0d9", "#e58a8a", "#f2dc9a", "#a9cf9b")), .9), bevel=.02)
                tube(.8, .5, (x, y, h + .24), mat(r.choice(("#5d3d52", "#8a4038", "#43506e")), .8), rot=(0, 0, math.pi / 4), r2=.05, seg=4, bevel=.01)
                box((.2, .02, .2), (x + .2, y - .48, h * .6), mat("#ffd98a" if night else "#a8d8ef", .3, glow=2 if night else 0), bevel=0)
    for _ in range(26):
        x, y = r.uniform(-10, 10), r.uniform(-4, 16)
        ball(.2, (round(x / 3.6) * 3.6, y, .35), mat("#4f9a4e", .85), seg=16)
    sky(night)
    if night:
        light("AREA", (4, -8, 12), 2400, "#9db4ff", 8, (0, 3, 0))
    else:
        light("SUN", (4, -5, 8), 4.2, "#fff1d6", .06, (0, .5, 0))


def painted(at, r, night, paint, t):
    """A big house with a word painted across its whole roof, from t seconds on."""
    x, y, h, a = at[0], at[1], r.uniform(.6, .85), .75
    box((2.7, 1.3, h), (x, y, h / 2), mat(r.choice(("#e9a15b", "#8fc0d9", "#e58a8a", "#f2dc9a", "#a9cf9b")), .9), bevel=.02)
    for k in (-.9, .9):
        box((.4, .02, .3), (x + k, y - .66, h * .5), mat("#ffd98a" if night else "#a8d8ef", .3, glow=2 if night else 0), bevel=0)
    e = empty((x, y - .05, h + .42), rot=(a, 0, 0))
    box((2.95, 1.45, .08), (0, 0, 0), mat(r.choice(("#4d3550", "#3d4664", "#5a3238")), .8), e, bevel=.02)
    word = text(paint["text"], min(1.0, 3.9 / max(4, len(paint["text"]))), (0, 0, .045), mat(paint.get("color") or "#fff3d0", .6, glow=.35 if night else 0), e, (0, 0, 0), .006)
    if t:
        key(word, "scale", 0, (.001,) * 3), key(word, "scale", t, (.001,) * 3), key(word, "scale", t + .1, (1, 1, 1))


def space(shot):
    """High above the Earth. A word painted down there can be read from here."""
    world("#0b1030", .5)
    box((120, .1, 90), (0, 40, 5), mat("#070b22", 1, glow=.6), bevel=0)
    r = random.Random(4)
    for _ in range(170):
        ball(r.uniform(.04, .11), (r.uniform(-16, 16), 39.5, r.uniform(-18, 28)), mat("#ffffff", 1, glow=5), seg=8)
    R, e = 3.5, empty((0, 12, 3.9))
    ball(R, (0, 0, 0), mat("#2f7fd0", .5, coat=.3), e, seg=96)
    ball(R + .16, (0, .5, 0), mat("#8fd0ff", 1, glow=1.2), e, seg=64)

    def on(lon, lat, size, m, thick=.05):                           # something lying flat on the globe
        p = Vector((math.sin(lon) * math.cos(lat), -math.cos(lon) * math.cos(lat), math.sin(lat)))
        ball((size[0], size[1], thick), p * R, m, e, p.to_track_quat("Z", "Y").to_euler(), seg=24)
    for lon, lat, k in ((-.75, .55, 1.1), (.55, .7, .9), (.95, -.1, .8), (-.35, -.65, .9), (-1.1, -.1, .7), (.35, -.8, .6), (0, .1, 1.3)):
        for _ in range(7):
            on(lon + r.uniform(-.24, .24) * k, lat + r.uniform(-.16, .16) * k, (r.uniform(.3, .6) * k, r.uniform(.22, .45) * k), mat("#58a552", .9))
    for _ in range(9):
        on(r.uniform(-1.1, 1.1), r.choice((-1, 1)) * r.uniform(.45, 1.0), (r.uniform(.4, .8), .13), mat("#ffffff", .9), .09)
    paint = next((x for x in shot.get("props") or [] if x["kind"] == "paint" and x.get("text")), None)
    if paint:
        ws, step = paint["text"], min(.3, 1.75 / len(paint["text"]))
        for i, c in enumerate(ws):
            lon = (i - (len(ws) - 1) / 2) * step
            p = Vector((math.sin(lon), -math.cos(lon), .0)) * (R + .12)
            text(c, 4.4 * step, p, mat(paint.get("color") or "#fff3d0", .6, glow=.9), e, (math.pi / 2, 0, lon), .02)
    light("AREA", (-3, -4, 4), 330, "#fff4e0", 2.5, (0, 0, .9)), light("AREA", (3.5, -2, 1), 90, "#7fb0ff", 2.5, (0, 0, .9))
    light("SUN", (-6, -6, 7), 2.6, "#fff6e6", .05, (0, 12, 3.9))


def afloat(p, n, seed):
    """Nobody stands in space: they drift and slowly tip."""
    z, k = p.root.location[2] + .12, 1 if seed % 2 else -1
    for i in range(int(n / .5) + 2):
        key(p.root, "location", i * .5, z + .07 * math.sin(i * .9 + seed), 2)
        key(p.root, "rotation_euler", i * .5, k * (.1 + .05 * math.sin(i * .7)), 1)
    for s in "LR":
        p.leg[s].rotation_euler, p.shin[s].rotation_euler = (-.35 if s == "L" else .1, 0, 0), (.7 if s == "L" else .45, 0, 0)


def outside(shot):
    night = shot.get("night", True)
    dawn = shot.get("dawn") and not night
    box((30, .1, 16), (0, 16, 5), mat("#16245a" if night else "#f79ab0" if dawn else "#8fd0f5", 1, glow=.55 if night else 1), bevel=0)
    if dawn:                                                        # pink, orange low down, and half a sun over the roofs
        box((30, .1, 3.4), (0, 15.9, 1.2), mat("#ffb36b", 1, glow=1), bevel=0)
        ball((1.5, .1, 1.5), (1.9, 15.7, 3.3), mat("#ffe27a", 1, glow=2.6))
    box((40, 16, .1), (0, 9.8, -.4), mat("#2c5a43" if night else "#77b255", .9), bevel=0)
    if night:
        ball((.55, .1, .55), (3.5, 15.7, 6.1), mat("#fff3cf", 1, glow=2.4))
        r = random.Random(2)
        for _ in range(60):
            ball(.022, (r.uniform(-7, 9), 15.8, r.uniform(2.5, 10)), mat("#ffffff", 1, glow=5), seg=8)
    if not night:
        light("AREA", (0, 3.4, 7), 1500, "#fff4e0", 5, (0, 9, 1))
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


SETS = {"living_room": living_room, "kitchen": kitchen, "bathroom": bathroom, "basement": basement, "office": office, "store": store, "street": street, "rooftop": rooftop, "town": town, "space": space}


# ------------------------------------------------------------------------------------------ learned drawings
# Things, places, people and moves that Jarvis worked out himself (builder/artist.py) come in as recipes: plain numbers and names, checked before they get
# here, never program code. A shot brings the ones it uses in shot["learned"]: {"thing": {name: recipe}, "place", "person", "action"}.
FINISH = {"matte": dict(rough=.85), "plastic": dict(rough=.4, coat=.3), "metal": dict(rough=.22, metal=.9), "glass": dict(rough=.05, coat=1), "glow": dict(rough=.4, glow=2.5)}
OWN_THINGS, OWN_HOLDS, OWN_PLACES, OWN_MOVES = {}, {}, {}, {}
MOTIONS = Path(__file__).parent / "motions"


def turned(v):
    return tuple(math.radians(a) for a in v)


def piece(x, at, parent, color, words):
    """One shape of a recipe."""
    kind, rot = x["shape"], turned(x.get("rot") or (0, 0, 0))
    m = mat(color if color and x.get("tint") else x.get("color") or "#cccccc", **FINISH[x.get("finish") or "matte"])
    if kind == "box":
        return box(x["size"], at, m, parent, rot, bevel=x.get("round", .02))
    if kind == "ball":
        return ball(tuple(x["size"]), at, m, parent, rot, seg=28)
    if kind == "tube":
        return tube(x["r"], x["h"], at, m, parent, rot, r2=x.get("r2"), bevel=min(.012, x["r"] * .3), seg=32)
    if kind == "turned":
        return lathe([tuple(q) for q in x["profile"]], at, m, parent, rot, seg=32, smooth=1)
    if kind == "hose":
        o = ribbon([tuple(q) for q in x["points"]], x["r"], m, parent)
        o.location, o.rotation_euler = at, rot
        return o
    if kind == "text":
        said = words or "" if x["words"] == "*" else x["words"]
        return text(said, x["size"], at, m, parent, (math.pi / 2 + rot[0], rot[1], rot[2]), depth=.004)
    return (THINGS[x["name"]] if x["name"] != "tree" else tree_at)(at, parent, rot)      # one of the drawings that were there already


def tree_at(at, parent=None, rot=(0, 0, 0)):
    e = empty(at, parent, rot)
    for o in tree((0, 0, 0)):
        o.parent = e
    return e


def moving_part(e, move, n):
    """Something that keeps going: blades that spin, a sign that swings, a boat that bobs."""
    axis, by, every, what = "xyz".index(move["axis"]), move["by"], move["every"], move["what"]
    base = e.rotation_euler[axis] if what in ("spin", "swing") else e.location[axis]
    steps = min(600, int((n + .5) / every * 8) + 2)
    for i in range(steps):
        t = i * every / 8
        if what == "spin":
            key(e, "rotation_euler", t, base + math.radians(by) * t / every, axis)
        elif what == "swing":
            key(e, "rotation_euler", t, base + math.radians(by) * math.sin(2 * math.pi * t / every), axis)
        else:
            key(e, "location", t, base + by * math.sin(2 * math.pi * t / every), axis)


def cook(recipe, parent, color="", words="", only=None):
    """Puts a recipe's shapes under one joint. only: "head" or "body", for what a person wears."""
    n, groups = bpy.context.scene.frame_end / fps(), {}
    for name, g in (recipe.get("groups") or {}).items():
        groups[name] = empty(tuple(g["at"]), parent)
        moving_part(groups[name], g["move"], n)
    for x in recipe.get("parts") or []:
        if only and x.get("on", "head") != only:
            continue
        g, at = groups.get(x.get("in")), Vector(x.get("at") or (0, 0, 0))
        home = Vector(recipe["groups"][x["in"]]["at"]) if g else Vector((0, 0, 0))
        again = x.get("repeat") or {"n": 1, "step": (0, 0, 0)}
        for i in range(again["n"]):
            piece(x, tuple(at - home + Vector(again["step"]) * i), g or parent, color, words)


def learned_thing(recipe):
    def make(at, parent=None, rot=(0, 0, 0), color="", words=""):
        e = empty(at, parent, rot)
        inner = empty(tuple(-v for v in recipe["grip"]) if parent and recipe.get("grip") else (0, 0, 0), e)      # held where a hand would take it
        cook(recipe, inner, color, words)
        return e
    return make


def learned_place(recipe):
    def make(shot):
        night = shot.get("night", True)
        if recipe["inside"]:
            shell(shot, recipe["wall"], recipe["floor"], recipe.get("boards"), recipe.get("window", False))
            if not recipe.get("window"):
                light("POINT", (.2, .3, 2.6), 26, "#fff0d8", .25)
        else:
            _is(box((90, 90, .1), (0, 0, -.05), mat(recipe["floor"], .95), bevel=0), "floor")
            sky(night)
            if night:
                light("AREA", (2.5, -4, 5), 330, "#9db4ff", 4, (0, .5, .8)), light("AREA", (-3, -3.5, 3), 230, "#ffd9b0", 2.5, (0, .5, .8))
            else:
                light("SUN", (4, -5, 8), 4.2, "#fff1d6", .06, (0, .5, 0))
        cook(after_dark(recipe) if night and recipe["inside"] else recipe, empty())
    return make


def after_dark(recipe):
    """A room he learned has the bright sky painted in its window: at night it's dark out there, and so is what stands or floats before it. He lay in bed at midnight with the sun outside (cartoon 92, shots 8 to 17)."""
    def rgb(x):
        c = str(x.get("color") or "#cccccc").lstrip("#")
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) if len(c) == 6 else (204, 204, 204)
    parts = recipe.get("parts") or []
    sky_ = [x for x in parts if x["shape"] == "box" and min(x["size"][1], x["size"][0]) < .12 and x["size"][2] > .4 and x["at"][2] > 1 and (lambda c: c[2] > 170 and c[2] >= c[0] + 25 and sum(c) > 420)(rgb(x))]
    if not sky_:
        return recipe
    out = []
    for x in parts:
        c = rgb(x)
        if x in sky_:
            x = dict(x, color="#1b2a63", finish="matte")
        elif any(abs(x["at"][0] - w["at"][0]) <= w["size"][0] / 2 and abs(x["at"][2] - w["at"][2]) <= w["size"][2] / 2 and abs(x["at"][1] - w["at"][1]) < .1 for w in sky_) and (x["shape"] == "ball" or c[1] > max(c[0], c[2]) + 15):
            x = dict(x, color="#%02x%02x%02x" % (int(c[0] * .28), int(c[1] * .34), int(c[2] * .5)), finish="matte")
        out.append(x)
    return dict(recipe, parts=out)


def mirrored(recipe):
    """The same poses with left and right the other way round: an arm that goes out to the left of the picture goes out to the right."""
    other = {"left_arm": "right_arm", "right_arm": "left_arm", "left_leg": "right_leg", "right_leg": "left_leg"}
    turned_round = ("tilt", "twist", "turn", "side", "spin")
    return dict(recipe, poses=[{other.get(k, k): {w: -v if w in turned_round and k not in other else v for w, v in q.items()} if isinstance(q, dict) else q for k, q in pose.items()} for pose in recipe["poses"]])


def moves(p, recipe, n):
    """A learned action: poses in seconds, over and over when it loops. What a pose leaves out stays as it was. The feet stay on the floor by themselves."""
    x, s = {"L": 1, "R": -1}, p.root.scale[2]
    x0, y0, z0 = p.root.location
    turn0, now = p.root.rotation_euler[2], {}
    loop, poses, t0 = recipe.get("loop") or 0, recipe["poses"], 0.0
    todo = [(q["at"], q) for q in poses]
    while loop and t0 < n:
        t0 += loop
        todo += [(t0 + q["at"], q) for q in poses]
    for t, q in todo:
        for k, v in q.items():
            if isinstance(v, dict):
                now[k] = dict(now.get(k) or {}, **v)
        g = lambda part, what, rest=0.0: math.radians((now.get(part) or {}).get(what, rest))      # noqa: E731
        lowest = .1                                                 # sitting on the floor
        for side, a, b in (("L", "left_arm", "left_leg"), ("R", "right_arm", "right_leg")):
            swing(p.arm[side], 0, [(t, -g(a, "forward"))]), swing(p.arm[side], 1, [(t, -x[side] * g(a, "out", 12))])
            swing(p.fore[side], 0, [(t, -g(a, "bend", 14))]), swing(p.fore[side], 1, [(t, x[side] * g(a, "fold"))])
            up, bend = g(b, "forward"), g(b, "bend")
            swing(p.leg[side], 0, [(t, -up)]), swing(p.leg[side], 1, [(t, -x[side] * g(b, "out"))]), swing(p.shin[side], 0, [(t, bend)])
            knee = .27 * math.cos(up)
            lowest = max(lowest, (knee + .06), (knee + .31 * math.cos(up - bend)) * math.cos(g(b, "out")))
        swing(p.spine, 0, [(t, g("body", "lean"))]), swing(p.spine, 1, [(t, g("body", "tilt"))]), swing(p.spine, 2, [(t, g("body", "twist"))])
        swing(p.head, 0, [(t, g("head", "nod"))]), swing(p.head, 1, [(t, g("head", "tilt"))]), swing(p.head, 2, [(t, g("head", "turn"))])
        whole = now.get("whole") or {}
        key(p.root, "location", t, (x0 + whole.get("side", 0), y0, z0 + whole.get("jump", 0) - (.58 - min(.58, lowest)) * s))
        swing(p.root, 2, [(t, turn0 + math.radians(whole.get("spin", 0)))])


def lifelike(p, recipe, n, room, stops):
    """A movement of a real body (builder/motions, made with Kimodo and fitted to these bodies): the joints in every fifteenth of a second. One that loops goes on as long as
    the shot; any other is a little faster in a short shot, and stays as it ended in a long one."""
    d = json.loads((MOTIONS / f"{recipe['recorded']}.json").read_text(encoding="utf-8"))
    rows, loop, size = len(d["way"]), d.get("loop"), p.root.scale[2]
    f = d["fps"] * (1.0 if loop else min(1.4, max(1.0, (rows - 1) / d["fps"] / max(.3, n))))
    a, b, k = (*sorted(d["up"], key=lambda q: abs(float(q) - p.c["belly"]))[:2], p.c["belly"])
    w = min(1.0, max(0.0, (k - float(a)) / (float(b) - float(a))))      # how high he lies depends on the belly under him
    joints = {"root": p.root, "hips": p.hips, "spine": p.spine, "neck": p.neck, "head": p.head, **{f"{q} {s}": getattr(p, q)[s] for q in ("arm", "fore", "leg", "shin") for s in "LR"}}
    (x0, y0, z0), turn, way = p.root.location, p.root.rotation_euler[2], Matrix.Rotation(p.root.rotation_euler[2], 2)
    steps = []
    for i in range(int((n + .7) * d["fps"]) + 2):
        t, rounds, q = i / d["fps"], 0, i * f / d["fps"]
        if loop and q > loop[1]:
            rounds, q = divmod(q - loop[0], loop[1] - loop[0])
            q += loop[0]
        q = min(q, rows - 1)
        steps.append((t, int(q), min(int(q) + 1, rows - 1), q - int(q), rounds))
    at = lambda row, i, j, u: [(v + (v2 - v) * u) / 1000 for v, v2 in zip(row[i], row[j])]      # noqa: E731
    far = [Vector(at(d["way"], i, j, u)) + r * (Vector(d["way"][loop[1]]) - Vector(d["way"][loop[0]])) / 1000 if r else Vector(at(d["way"], i, j, u)) for t, i, j, u, r in steps]
    last = far[min(len(far) - 1, round(n * d["fps"]))]
    less = min(1.0, room / max(.01, last.length * size))            # never through a wall
    start = last * (-1.0 if stops else -.5) if recipe.get("goes") else Vector((0, 0))
    p.home = (x0, y0)
    if recipe.get("flat"):                                          # the camera looks at where the whole of them lies in the end
        mid = way @ (Vector(d["ends"]) / 1000 * less * size)
        p.home, p.low = (x0 + .75 * mid.x, y0 + .75 * mid.y), .5
    was = Euler((0, 0, turn))
    for (t, i, j, u, r), v in zip(steps, far):
        v = way @ ((v + start) * less * size)
        up = [d["up"][q][i] + (d["up"][q][j] - d["up"][q][i]) * u for q in (a, b)]
        key(p.root, "location", t, (x0 + v.x, y0 + v.y, z0 + (up[0] + (up[1] - up[0]) * w) / 1000 * size))
        for name, rows_ in d["turns"].items():
            row = at(rows_, i, j, u)
            if name == "root":
                was = (Matrix.Rotation(turn, 3, "Z") @ Euler(row).to_matrix()).to_euler("XYZ", was)
                row = was
            for axis, x in enumerate(row):
                key(joints[name], "rotation_euler", t, x, axis)


def learn(shot):
    """Makes the learned drawings of this shot available under their own names."""
    got = shot.get("learned") or {}
    for d in (OWN_THINGS, OWN_HOLDS, OWN_PLACES, OWN_MOVES):
        d.clear()
    for name, r in (got.get("thing") or {}).items():
        OWN_THINGS[name] = learned_thing(r)
        OWN_HOLDS[name] = ((0, -.05, -.08), (math.pi * .5, 0, 0))
    OWN_PLACES.update({name: learned_place(r) for name, r in (got.get("place") or {}).items()})
    OWN_MOVES.update(got.get("action") or {})
    return got.get("person") or {}


# ------------------------------------------------------------------------------------------ choreography
# What really happens between people and things (planned in action.py): somebody walks to a thing, the hand lands on it, it goes with the hand, it's stuck to
# the door, it flies and breaks. A person brings "beats", a thing its "events"; both are written into every frame, on top of what perform() made.
UPPER_ARM, FOREARM = .28, .30    # shoulder to elbow, elbow to the middle of the hand
REACH = .555


def _span(keys, t):
    """(the key before t, the one after, how far between them 0-1, softly)."""
    if t <= keys[0][0]:
        return keys[0], keys[0], 0.0
    for a, b in zip(keys, keys[1:]):
        if t < b[0]:
            return a, b, _smooth((t - a[0]) / max(1e-4, b[0] - a[0]))
    return keys[-1], keys[-1], 0.0


def _between(keys, t):
    a, b, u = _span(keys, t)
    return [p + (q - p) * u for p, q in zip(a[1:], b[1:])]


def _walked(c, n):
    """Where somebody is in every frame: [(x, y, turn in radians)], from their "root" keys, or None when perform() decides."""
    keys = (c.get("beats") or {}).get("root")
    if not keys:
        return None
    return [(x, y, math.radians(a)) for x, y, a in (_between(keys, i / fps()) for i in range(max(2, round(n * fps()) + 1)))]


def _world(p):
    return p.root.matrix_basis @ p.hips.matrix_basis @ p.spine.matrix_basis


def _palm(p, side, body=None):
    return (body or _world(p)) @ (p.arm[side].matrix_basis @ (p.fore[side].matrix_basis @ Vector((0, 0, -FOREARM))))


def _to(p, side, goal, body, w=1.0):
    """Bends one arm so the hand is at `goal`: shoulder and elbow worked out like a real arm, the elbow pointing down and out. w = how much of it."""
    x = 1 if side == "L" else -1
    shoulder = p.arm[side].location
    v = body.inverted() @ goal - shoulder
    d = min(UPPER_ARM + FOREARM - .012, max(.09, v.length))
    u = v.normalized() if v.length > 1e-5 else Vector((0, -1, 0))
    hint = Vector((x * .55, .5, -.75))
    out = hint - u * hint.dot(u)
    out = out.normalized() if out.length > 1e-4 else Vector((x, 0, 0))
    cos = lambda a, b, c: max(-1.0, min(1.0, (a * a + b * b - c * c) / (2 * a * b)))      # noqa: E731
    lift = math.acos(cos(UPPER_ARM, d, FOREARM))
    along = u * math.cos(lift) + out * math.sin(lift)
    back = (out - along * out.dot(along)).normalized()
    m = Matrix((back.cross(-along), back, -along)).transposed()      # the arm hangs along its own -Z, and the elbow bends to -Y
    bend = math.acos(cos(UPPER_ARM, FOREARM, d)) - math.pi
    q, f = m.to_quaternion(), Euler((bend, 0, 0)).to_quaternion()
    if w < 1:
        q, f = p.arm[side].rotation_euler.to_quaternion().slerp(q, w), p.fore[side].rotation_euler.to_quaternion().slerp(f, w)
    p.arm[side].rotation_euler, p.fore[side].rotation_euler = q.to_euler("XYZ"), f.to_euler("XYZ")


def choreograph(p, c, n, paths):
    """Writes a person's beats over what perform() made: the way they go, how they bend, where the hands are, what they look at."""
    s, b, f = bpy.context.scene, c["beats"], fps()
    path, frames, size = paths[c["who"]], max(2, round(n * fps()) + 1), p.root.scale[2]
    rooted, seat, steps = bool(b.get("root")), b.get("seat"), [0.0]
    for q, r in zip(path, path[1:]):
        steps.append(steps[-1] + math.hypot(r[0] - q[0], r[1] - q[1]))
    base, want = [], []
    joints, ride, hold = p.joints, b.get("ride"), getattr(p, "hold", None)
    here = lambda v, i: hold[min(i, len(hold) - 1)] @ v if hold else v      # noqa: E731    a point of the room as whoever is carried sees it

    def pose(i, down=0.0, arms=True):
        """Everything for one frame except keys. down = how far they bend to get at something low."""
        for o, (loc, rot) in zip(joints, base[i]):
            o.location, o.rotation_euler = loc, rot
        t = i / f
        x, y, turn = path[i]
        if rooted:
            p.root.location, p.root.rotation_euler = (x, y, p.root.location[2] if c.get("does") == "kneel" else p.ground), (0, 0, turn)      # on their knees they floated as soon as a hand did something (cartoon 45, shots 41 and 43)
            fast = (steps[min(i + 1, frames - 1)] - steps[max(0, i - 1)]) * f / 2 / size
            if b.get("hops") and fast > .12:                        # both feet at once, the knees together
                up = abs(math.sin(math.pi * steps[i] / (.34 * size)))
                for side, k in (("L", 1), ("R", -1)):
                    p.leg[side].rotation_euler, p.shin[side].rotation_euler = (-.45 * (1 - .5 * up), .1 * k, 0), (.75 * (1 - .6 * up), 0, 0)
                p.root.location[2] += .17 * up
                p.spine.rotation_euler[0] += .16
            elif fast > .12:
                stride, phase = .62 * min(1, fast / .9), math.pi * steps[i] / (.46 * size)
                for side, k in (("L", 0), ("R", math.pi)):
                    p.leg[side].rotation_euler = (-stride * math.sin(phase + k), 0, 0)
                    p.shin[side].rotation_euler = (.12 + stride * 1.2 * max(0, math.cos(phase + k)), 0, 0)
                p.root.location[2] += .02 * abs(math.sin(phase)) * min(1, fast)
                p.spine.rotation_euler[0] += min(.22, fast * .07)
        lean = _between(b["lean"], t)[0] if b.get("lean") else 0.0
        low = 0.0
        if ride:
            lean += carried(p, ride, t, size, y)
        elif seat:
            u = _smooth((t - seat["t"]) / seat.get("quick", .45)) if seat["t"] > 0 else 1.0
            if seat.get("until"):                                   # and out of it again
                u *= 1 - _smooth((t - seat["until"][0]) / max(.05, seat["until"][1] - seat["until"][0]))
            (sx, sy, sz), kind = seat["at"], seat["kind"]
            if seat.get("with"):                                    # dragged along by whoever they hold on to
                q = paths[seat["with"]]
                q, first = q[min(i, len(q) - 1)], q[0]
                sx, sy = sx + q[0] - first[0], sy + q[1] - first[1]
            if kind == "stuck":
                a = seat["tip"] * u
                hip = Vector((sx, sy, sz)) * u + Vector((x, y, p.ground + .62 * size)) * (1 - u)
                p.root.rotation_euler = (a, 0, turn)
                up = Euler((a, 0, turn)).to_matrix() @ Vector((0, 0, .62 * size))
                p.root.location = hip - up
                if seat.get("drop"):                                # down from the ceiling, flat as they are
                    v = min(1.0, max(0.0, (t - seat["drop"][0]) / max(.05, seat["drop"][1] - seat["drop"][0])))
                    p.root.location.z += seat["drop"][2] * (1 - v * v)
                up = -.5 if seat.get("kicks") else .35 if seat.get("calm") else 1.5 if "quick" in seat else 1.0      # the face to us, however far they lean
                p.head.rotation_euler[0] = p.head.rotation_euler[0] * (1 - u) - .55 * u * up
                p.neck.rotation_euler[0] = -.35 * u * up
                for side, k in (("L", 0), ("R", math.pi)):
                    w = 0 if seat.get("calm") or "quick" in seat else u      # nothing kicks under a couch, or behind a wall
                    p.leg[side].rotation_euler = (-.45 * w * math.sin(t * 13 + k) - .1 * w, 0, 0)
                    p.shin[side].rotation_euler = (.5 * w + .45 * w * math.sin(t * 13 + k + 1), 0, 0)
                    if seat.get("kicks"):                           # on the back, both legs in the air and kicking
                        p.leg[side].rotation_euler = ((-1.15 - .5 * math.sin(t * 13 + k)) * u, 0, 0)
                        p.shin[side].rotation_euler = ((.7 + .5 * math.sin(t * 13 + k + 1)) * u, 0, 0)
                    if seat.get("sag"):                             # hanging down outside, seen from behind
                        p.leg[side].rotation_euler[0] -= seat["sag"] * u
                    if seat.get("clamp"):                           # both knees pressed together, and all of it trembles
                        p.leg[side].rotation_euler = (-(seat.get("sag") or 0) * u - .12 * u, (.17 if side == "L" else -.17) * u + .05 * u * math.sin(t * 24), 0)
                        p.shin[side].rotation_euler = ((.35 + .12 * math.sin(t * 9)) * u, 0, 0)
            else:
                z = sz - .49 * size
                if seat.get("drop"):                                # let down into it by somebody else
                    z += seat["drop"][2] * (1 - _smooth(max(0, min(1, (t - seat["drop"][0]) / max(.05, seat["drop"][1] - seat["drop"][0])))))
                p.root.location = Vector((x, y, p.ground)).lerp(Vector((sx, sy, z)), u) + Vector((0, 0, .06 * math.sin(math.pi * u) if u < 1 else 0))
                for side, k in (("L", 1), ("R", -1)):
                    p.leg[side].rotation_euler = (-1.5 * u, 0, k * (.12 if kind == "tub" else .18) * u)
                    p.shin[side].rotation_euler = ((1.45 if kind == "sit" and sz > .3 else .15) * u, 0, 0)
                lean += (-1.28 if seat.get("flat") else -.42 if kind == "tub" else 0) * u
                if seat.get("flat"):                                # stretched out on a couch, the head propped up on its end: half upright he hung over it (scoreboard 4, cartoon 38, shots 46 and 47)
                    p.neck.rotation_euler[0] += .55 * u
                if seat.get("bent") is not None and t >= seat["bent"]:      # the head against the ceiling
                    v = min(1.0, (t - seat["bent"]) / .2) if seat["bent"] else 1.0
                    p.neck.rotation_euler[1], p.head.rotation_euler[1] = .42 * v, .25 * v
                if seat.get("off") is not None and t > seat["off"]:         # blown off it, once around, down on the floor
                    v = min(1.0, (t - seat["off"]) / .55)
                    end = Vector((*seat["to"], .03 - .49 * size))
                    p.root.location = Vector((sx, sy, z)).lerp(end, v) + Vector((0, 0, 1.1 * math.sin(math.pi * v)))
                    p.root.rotation_euler[0] = -2 * math.pi * v
                    for side in "LR":
                        p.shin[side].rotation_euler[0] *= 1 - v
        elif down > 0:
            low = min(1.32, max(0.0, down - .25) * 1.02)
            lean += min(1.35, .85 * down)
        if low:
            p.root.location[2] -= .54 * (1 - math.cos(low)) * size
            for side in "LR":
                p.leg[side].rotation_euler[0] -= low
                p.shin[side].rotation_euler[0] += 2 * low
        if b.get("dive"):                                           # head first through the air: [t, how far over, how high]
            tip, up = _between(b["dive"], t)
            p.root.rotation_euler, p.root.location[2] = (tip, 0, turn), p.ground + up
            if tip > .3:
                for side, k in (("L", .1), ("R", -.1)):
                    p.leg[side].rotation_euler, p.shin[side].rotation_euler = (k, 0, 0), (.15, 0, 0)
        foot = b.get("foot")                                        # one leg back, where the wheel comes
        if foot and t >= foot["from"]:
            k = min(1, (t - foot["from"]) / .15) if foot["from"] else 1
            if foot.get("out"):                                     # stretched out to the side, the other knee bent
                s, o = foot["side"], "R" if foot["side"] == "L" else "L"
                p.leg[s].rotation_euler[1], p.shin[s].rotation_euler[0] = -k * foot["out"] * (1 if s == "L" else -1), 0
                p.leg[o].rotation_euler[0], p.shin[o].rotation_euler[0] = -.55 * k, .95 * k
                p.root.location[2] -= .8 * (1 - math.cos(foot["out"])) * k * size
            else:
                p.leg[foot["side"]].rotation_euler[0], p.shin[foot["side"]].rotation_euler[0] = foot["back"], .1
                p.root.location[2] -= .05 * size
        p.spine.rotation_euler[0] += lean
        if lean > .3 and not (seat and seat["kind"] == "stuck"):
            p.head.rotation_euler[0] -= .4 * (lean - .3)
        body = _world(p)
        if arms:
            for side in "LR":
                keys = b.get(side)
                if keys:
                    goal, w = hand(side, keys, t, body)
                    if w > 0:
                        _to(p, side, goal, body, w)
        if b.get("cock"):                                           # the head to one side: an ear on the box
            p.neck.rotation_euler[1] += _between(b["cock"], t)[0]
        look = b.get("look")
        if look:
            a, z, u = _span(look, t)
            q, r = (gaze(k[1], body, i) for k in (a, z))
            yaw, nod = q[0] + (r[0] - q[0]) * u, q[1] + (r[1] - q[1]) * u
            p.neck.rotation_euler[2] = .8 * yaw
            p.neck.rotation_euler[0] = (0 if not seat or seat["kind"] != "stuck" else p.neck.rotation_euler[0]) - .5 * nod
            for side in "LR":
                p.lid[side].location = (max(-.022, min(.022, yaw * .02)), -.012, max(-.022, min(.022, nod * .04)))

    def gaze(at, body, i):
        eye = p.root.matrix_basis @ Vector((0, 0, 1.4))
        if at == "camera":
            to = Vector((0, -4.0, 1.3))
        elif isinstance(at, str):
            q = paths.get(at)
            to = Vector((*q[min(i, len(q) - 1)][:2], 1.3)) if q else Vector((0, -4.0, 1.3))
        else:
            to = Vector(at)
        v = here(to, i) - eye
        yaw = (math.atan2(v.x, -v.y) - p.root.rotation_euler[2] + math.pi) % (2 * math.pi) - math.pi
        return max(-1.25, min(1.25, yaw)), max(-.8, min(.5, math.atan2(v.z, max(.3, math.hypot(v.x, v.y)))))

    def spot(k, side, body, i):
        """Where one hand key is in the world, or None for a hand that's free. {"w"} = a point, {"b"} = in front of the body, {"p"} = on somebody."""
        if k is None:
            return None
        if "w" in k:
            return here(Vector(k["w"]), i)
        if "b" in k:
            return p.root.matrix_basis @ Vector(k["b"])
        if "j" in k:                                                # a hand, ankle or shoulder of somebody who moves
            rows = (paths.get("joints") or {}).get(k["j"])
            if rows:
                return here(rows[min(i, len(rows) - 1)][k["part"]] + Vector(k.get("at") or (0, 0, 0)), i)
            q = paths[k["j"]][i]
            return here(Vector((q[0], q[1], .3)), i)
        q = paths[k["p"]][i]
        a = Vector(k["at"])
        return here(Vector((q[0], q[1], 0)) + (Euler((0, 0, q[2])).to_matrix() @ a if k.get("turns") else a), i)

    def hand(side, keys, t, body):
        a, z, u = _span(keys, t)
        i = min(frames - 1, round(t * f))
        q, r = spot(a[1], side, body, i), spot(z[1], side, body, i)
        if q is None and r is None:
            return None, 0
        free = _palm(p, side, body)
        w = 1.0 if q is not None and r is not None else min(1.0, 2.5 * (u if q is None else 1 - u))
        q, r = q if q is not None else free, r if r is not None else free
        goal = q.lerp(r, u)
        if a[1] is not None and z[1] is not None and a is not z and (r - q).length > .5 and "swing" not in (z[1] or {}):
            goal.z += .1 * math.sin(math.pi * u)                    # hands travel in an arc
        return goal, w

    for i in range(frames):
        s.frame_set(1 + i)
        base.append([(tuple(o.location), tuple(o.rotation_euler)) for o in joints])
    for i in range(frames):                                         # how far down must they go to get at it?
        need = 0.0
        if not seat and not ride and (b.get("L") or b.get("R")):
            for k in range(33):
                need = k * .05
                pose(i, need, arms=False)
                body, far = _world(p), 0.0
                for side in "LR":
                    if b.get(side):
                        goal, w = hand(side, b[side], i / f, body)
                        a, z, _ = _span(b[side], i / f)
                        if w >= 1 and any(q and "b" not in q for q in (a[1], z[1])):
                            far = max(far, (goal - body @ p.arm[side].location).length / size)
                if far <= REACH:
                    break
            else:
                need = min(range(33), key=lambda k: abs(k * .05 - .35)) * .05      # it can't be reached: a little is better than folding up
        want.append(need)
    wide = [max(want[max(0, i - 3):i + 4]) for i in range(frames)]
    for i in range(frames):
        pose(i, sum(wide[max(0, i - 3):i + 4]) / len(wide[max(0, i - 3):i + 4]))
        for o in joints:
            o.keyframe_insert("location", frame=1 + i), o.keyframe_insert("rotation_euler", frame=1 + i)
        for side in "LR":
            p.lid[side].keyframe_insert("location", frame=1 + i)
    if rooted and not ride:
        p.path = [(x, y, p.ground) for x, y, _ in path]
        p.home = path[-1][:2]


# ------------------------------------------------------------------------------------------ who carries, wears or holds on to whom
# Planned in relations.py. Somebody who is carried hangs on a joint of whoever carries them, so the two can't come apart whatever they do; a chair that
# rises, a couch on its way up or a floor that falls takes everybody and everything on it along ("decks").
# how: where the hips are on the other one's back (from the bottom of the spine), how the body is turned, the legs (forward, apart), the knees, how far they lean
RIDES = {"shoulders": ((0, .13, .69), (0, 0, 0), (-1.22, .5), 1.2, .06), "stand": ((0, .1, 1.1), (0, 0, 0), (0, .16), .0, .0),
         "back": ((0, .33, .24), (.12, 0, 0), (-1.15, .55), 1.0, .22), "over": ((-.15, -.02, .64), (2.1, 0, math.pi), (-1.2, .06), .35, .0),
         "arms": ((.02, -.42, .26), (-1.24, 0, math.pi / 2), (-.9, .05), .9, .3)}       # lying across the arms: half sitting up, the head of a grown man was above that of the old lady who carried him (cartoon 64, shot 29)


def carried(p, ride, t, size, side=0.0):
    """One moment of being carried: puts the body on the other one and bends the legs. Returns how far they lean."""
    at, turn, (fwd, apart), knee, lean = RIDES[ride["how"]]
    u = _smooth((t - ride["t"] + .4) / .4) if ride.get("t", 0) > 0 else 1.0
    r = Euler(turn).to_matrix()
    off = Vector(at) - r @ Vector((0, 0, .62 * size))
    if u < 1:                                                       # up they go, from beside whoever carries them
        off = Vector((.72 * ride.get("side", 1), -.05, -.72)).lerp(off, u) + Vector((0, 0, .5 * math.sin(math.pi * u)))
    p.root.location, p.root.rotation_euler = off, Matrix.Identity(3).to_quaternion().slerp(r.to_quaternion(), u).to_euler()
    for s, k in (("L", 1), ("R", -1)):
        kick = .16 * math.sin(t * 9 + (0 if k > 0 else 2.4)) if ride.get("kicks") else 0
        if ride["how"] == "stand":
            p.leg[s].rotation_euler = (0, -k * apart * u, 0)
        else:
            p.leg[s].rotation_euler = (fwd * u + kick, 0, k * apart * u)
        p.shin[s].rotation_euler = (knee * u - kick, 0, 0)
    if ride["how"] in ("over", "arms"):
        p.neck.rotation_euler[0] = -.5 * u
    sway = .05 * math.sin(t * 5.2 + len(ride["by"])) if ride.get("wobbles") else 0
    p.root.rotation_euler[1] += sway
    return lean * u


JOINTS = {"ankle L": ("shin", "L", (0, 0, -.2)), "ankle R": ("shin", "R", (0, 0, -.2)), "shoulder L": ("arm", "L", (0, 0, .07)), "shoulder R": ("arm", "R", (0, 0, .07)),
          "hand L": ("hand", "L", (0, 0, -.03)), "hand R": ("hand", "R", (0, 0, -.03))}


def _part(p, name):
    part, side, at = JOINTS[name]
    return getattr(p, part)[side].matrix_world @ Vector(at)


def bound(cast):
    """The cast in the order in which it can be worked out: first whoever is ridden, held or followed."""
    left, out = list(cast), []
    while left:
        names = {c["who"] for c in left}

        def waits(c):
            b = c.get("beats") or {}
            on = [(b.get("ride") or {}).get("by"), (b.get("seat") or {}).get("with"), *[k[1]["j"] for s in "LR" for k in b.get(s) or [] if isinstance(k[1], dict) and "j" in k[1]]]
            return any(w in names and w != c["who"] for w in on)
        c = next((c for c in left if not waits(c)), left[0])
        out.append(c)
        left.remove(c)
    return out


def mounted(p, ride, people, n):
    """Hangs somebody on whoever carries them, before their own beats are worked out."""
    by, s = people[ride["by"]], bpy.context.scene
    p.root.parent = by.spine
    grown = by.root.matrix_world.to_scale()[2]
    p.root.scale = (p.c["height"] / grown,) * 3
    p.hold = []
    for i in range(max(2, round(n * fps()) + 1)):
        s.frame_set(1 + i)
        p.hold.append(by.spine.matrix_world.inverted())


def recorded(p, n):
    """Where somebody's hands, shoulders and ankles are in every frame."""
    rows = []
    for i in range(max(2, round(n * fps()) + 1)):
        bpy.context.scene.frame_set(1 + i)
        rows.append({k: _part(p, k).copy() for k in JOINTS})
    return rows


def plaid(color, shade):
    """A woollen blanket's checks: broad stripes round it and down it, darker where they cross. In one plain colour it was a pink dress (scoreboard 3, cartoon 37, shots 5 and 31)."""
    key_ = ("plaid", color, shade)
    if key_ in MATS:
        return MATS[key_]
    m = bpy.data.materials.new("plaid")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = .95
    where, parts, turn = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeSeparateXYZ"), nodes.new("ShaderNodeMath")
    links.new(where.outputs["Object"], parts.inputs[0])
    turn.operation = "ARCTAN2"
    links.new(parts.outputs["Y"], turn.inputs[0]), links.new(parts.outputs["X"], turn.inputs[1])

    def stripes(value, times, wide):
        """1 on the stripe, 0 beside it."""
        many, rest, on = (nodes.new("ShaderNodeMath") for _ in range(3))
        many.operation, rest.operation, on.operation = "MULTIPLY", "WRAP", "LESS_THAN"
        links.new(value, many.inputs[0]), links.new(many.outputs[0], rest.inputs[0]), links.new(rest.outputs[0], on.inputs[0])
        many.inputs[1].default_value, rest.inputs[1].default_value, rest.inputs[2].default_value, on.inputs[1].default_value = times, 1, 0, wide
        return on.outputs[0]
    both, thin, mix, line = nodes.new("ShaderNodeMath"), nodes.new("ShaderNodeMath"), nodes.new("ShaderNodeMix"), nodes.new("ShaderNodeMix")
    both.operation, thin.operation = "ADD", "MAXIMUM"
    links.new(stripes(turn.outputs[0], 9 / 6.2832, .45), both.inputs[0]), links.new(stripes(parts.outputs["Z"], 5.5, .45), both.inputs[1])
    half = nodes.new("ShaderNodeMath")
    half.operation = "MULTIPLY"
    half.inputs[1].default_value = .5
    links.new(both.outputs[0], half.inputs[0])
    links.new(stripes(turn.outputs[0], 9 / 6.2832, .06), thin.inputs[0]), links.new(stripes(parts.outputs["Z"], 5.5, .06), thin.inputs[1])
    mix.data_type = line.data_type = "RGBA"
    dark = tuple(v * .3 for v in rgb(color)[:3]) + (1,)
    mix.inputs[6].default_value, mix.inputs[7].default_value = rgb(color), dark
    links.new(half.outputs[0], mix.inputs[0]), links.new(thin.outputs[0], line.inputs[0]), links.new(mix.outputs[2], line.inputs[6])
    line.inputs[7].default_value = rgb(shade)
    links.new(line.outputs[2], b.inputs["Base Color"])
    MATS[key_] = m
    return m


def drape(p, m, edge, belly, tight=False):
    """A blanket around somebody: over the shoulders, held shut in front, down to the shins, in folds, with a light border. Wound in bands it looked like a coil of rope (cartoon 37)."""
    out, seg, k0 = [], 48, belly
    front = -math.pi / 2

    def cloth(rows, joint, stuff, fold, phase=0.0):
        """rows = [(radius, height, how far the folds stand out)] from the top down."""
        o = lathe([(r, z) for r, z, _ in rows], (0, 0, 0), stuff, joint, seg=seg, smooth=0)
        me = o.data
        for v in me.vertices:
            r = math.hypot(v.co.x, v.co.y)
            if r < 1e-4:
                continue
            deep = _between([(-z, f) for _, z, f in rows], -v.co.z)[0]
            a = math.atan2(v.co.y, v.co.x)
            near = math.exp(-((a - front) / .22) ** 2)              # one edge lies over the other
            u = 1 + deep * math.sin(fold * a + phase) + .05 * near
            v.co.x, v.co.y = v.co.x * u, v.co.y * u * .96
        return o
    if tight:                                                       # rolled up in it like a baby, from the neck to the feet: with the arms out and a wide hem it was a dress (cartoon 54, shots 40 and 41)
        out.append((1.0, cloth([(.1, .52, 0), (.19, .51, 0), (.27, .45, .0), (.315 * k0, .34, .004), (.33 * k0, .2, .006), (.33 * k0, .04, .006), (.3 * k0, -.05, .006)], p.spine, m, 5)))
        out.append((.5, cloth([(.3 * k0, .1, .006), (.325 * k0, -.05, .008), (.3 * k0, -.2, .012), (.275 * k0, -.36, .014), (.25 * k0, -.5, .014), (.2, -.56, .014), (.03, -.57, 0)], p.hips, m, 5)))
        out.append((1.1, ring((0, -.01, .485), .19, .05, edge, p.spine)))
        for z, r, tip in ((.28, .325 * k0, .3), (.1, .335 * k0, -.28)):      # the end of it goes round him slantwise
            o = ring((0, 0, z), 1, .5, edge, p.spine, (0, tip, 0))
            for v in o.data.vertices:
                a, d = math.atan2(v.co.y, v.co.x), math.hypot(v.co.x, v.co.y) - 1
                v.co.x, v.co.y, v.co.z = math.cos(a) * (r + .012 + d * .02), math.sin(a) * (r * .96 + .012 + d * .02), v.co.z * .05
            out.append((.9, o))
        return out
    top = [(.1, .5, 0), (.2, .49, 0), (.265, .44, .01), (.3 * k0, .36, .015), (.325 * k0, .22, .02), (.33 * k0, .06, .025), (.31 * k0, -.02, .02)]
    low = [(.31 * k0, .1, .02), (.345 * k0, -.05, .035), (.365 * k0, -.2, .05), (.385 * k0, -.36, .065), (.36 * k0, -.37, .06)]
    out.append((1.0, cloth(top, p.spine, m, 9))), out.append((.5, cloth(low, p.hips, m, 9)))
    for (z, r), f in (((-.27, .381), .057), ((-.31, .387), .06)):
        out.append((.35, cloth([(r * k0, z + .017, f), (r * k0 + .006, z, f), (r * k0, z - .017, f)], p.hips, edge, 9)))
    for side in "LR":                                               # and over the upper arms like a cape, the forearms come out from under it: with the sleeves of the hoodie showing it was an apron (scoreboards 1 and 2, cartoon 37)
        out.append((.9, cloth([(.02, .115, 0), (.1, .1, 0), (.142, .04, .01), (.152, -.06, .03), (.17, -.2, .05), (.188, -.31, .07), (.17, -.315, .06)], p.arm[side], m, 7)))
        out.append((.4, cloth([(.186, -.285, .06), (.194, -.3, .065), (.188, -.318, .06)], p.arm[side], edge, 7)))
    out.append((1.1, ring((0, -.01, .47), .19, .035, m, p.spine)))  # bunched up round the neck
    return out


def wrap(p, x, belly):
    """Wound up from head to foot, on the person's own body: every band hangs on the joint under it, so it bends and walks along. {"kind", "color", "t", "secs", "parts"}"""
    r, m = random.Random(4), mat(x.get("color") or "#fbfaf4", .85)
    shade = mat(x.get("shade") or "#e4e0d4", .9)
    parts = x.get("parts") or ("head", "body", "arms", "legs")
    made = drape(p, plaid(x.get("color") or "#c8463c", x.get("shade") or "#f0c9a8"), shade, belly, x.get("tight")) if x.get("kind") == "blankets" else []
    if made and x.get("tight"):                                     # the arms are in it
        t = x.get("t", 0) + x.get("secs", 0) * .8
        for s in "LR":
            for at, v in ((0, 1), (max(.01, t - .02), 1), (t + .05, .001)) if t else ((0, .001),):
                key(p.arm[s], "scale", at, (v, v, v))
    if made:
        parts = ()

    fat = {p.spine: 1.75, p.hips: 1.7, p.head: 1.0} if x.get("fat") else {}      # padded until he's as wide as a fridge

    def band(joint, z, rx, ry, thick, y=0.0, i=0):
        k = fat.get(joint, 1.45 if fat else 1)
        rx, ry, thick = rx * k, ry * (1 + (k - 1) * .75), thick * (1 + (k - 1) * .5)
        o = ring((0, y, z), 1, .5, shade if i % 3 == 2 else m, joint, (r.uniform(-.16, .16), r.uniform(-.16, .16), r.uniform(0, 3)))
        for v in o.data.vertices:                                   # a flat, wide strip, not a tyre
            a, d = math.atan2(v.co.y, v.co.x), math.hypot(v.co.x, v.co.y) - 1
            v.co.x, v.co.y, v.co.z = math.cos(a) * (rx + d * .034), math.sin(a) * (ry + d * .034), v.co.z * thick
        made.append((z + {p.head: 1.28, p.spine: .72, p.hips: .62}.get(joint, .4), o))
    if fat and "body" in parts:                                     # what the bands lie on
        made += [(.7, ball((.29 * belly * 1.72, .29 * belly * 1.5, .36), (0, 0, .25), m, p.spine)), (.6, ball((.25 * belly * 1.68, .25 * belly * 1.48, .2), (0, 0, .02), m, p.hips))]
    if "legs" in parts:
        for s in "LR":
            for i in range(4):
                band(p.leg[s], -.03 - i * .065, .104 - i * .005, .104 - i * .005, .078, 0, i)
            for i in range(4):
                band(p.shin[s], -.02 - i * .06, .086 - i * .003, .086 - i * .003, .072, 0, i)
    if "body" in parts:
        for i in range(3):
            band(p.hips, -.06 + i * .075, (.232, .252, .254)[i] * belly, (.232, .252, .254)[i] * belly, .09, 0, i)
        for i in range(7):
            k = (.29 * belly, .295 * belly, .285 * belly, .268 * belly, .262 * belly, .25, .2)[i]
            band(p.spine, .05 + i * .073, k, k, .09, 0, i)
    if "arms" in parts:
        for s in "LR":
            for i in range(4):
                band(p.arm[s], -.03 - i * .065, .088 - i * .006, .088 - i * .006, .078, 0, i)
            for i in range(4):
                band(p.fore[s], -.02 - i * .062, .06 - i * .003, .06 - i * .003, .074, 0, i)
    if "head" in parts:                                             # round the forehead, over the top and under the chin: the face stays free
        for i, (z, k) in enumerate(((.415, .25), (.485, .2), (.005, .165))):      # thick enough in front for the eyebrows: one lay on it like a stick (cartoon 87, shot 7)
            band(p.head, z, k, k * (1.14 if i == 0 else .98), .1, .02, i)
        for i, (y, k) in enumerate(((.0, .272), (.075, .27), (.15, .235))):
            o = ring((0, y, .215), 1, .5, shade if i == 1 else m, p.head, (math.pi / 2, 0, 0))
            for v in o.data.vertices:
                a, d = math.atan2(v.co.y, v.co.x), math.hypot(v.co.x, v.co.y) - 1
                v.co.x, v.co.y, v.co.z = math.cos(a) * (k + d * .034), math.sin(a) * (k * 1.12 + d * .034), v.co.z * .1
            made.append((1.5 + .05 * i, o))
        o = ball((.24, .15, .27), (0, .12, .23), m, p.head)
        made.append((1.6, o))
    if parts:
        tail = ribbon([(.2 * belly, .06, .1), (.3 * belly, .1, .02), (.32 * belly, .16, -.14), (.27 * belly, .2, -.32), (.35 * belly, .24, -.46)], .022, m, p.spine)      # a loose end
        made.append((.8, tail))
    t0, secs = x.get("t", 0), x.get("secs", 0)
    for _, o in made:
        o["wound"] = 1
    if t0 or secs:                                                  # wound on from the feet up while we watch
        low, high = min(z for z, _ in made), max(z for z, _ in made)
        for z, o in made:
            t, full = t0 + secs * (z - low) / max(.01, high - low), tuple(o.scale)
            for at, v in ((0, .0001), (max(.01, t - .02), .0001), (t + .05, 1)):
                key(o, "scale", at, tuple(v * q for q in full))
    if x.get("until") is not None:
        for _, o in made:
            full = tuple(o.scale) if not (t0 or secs) else (1, 1, 1)
            z = next(z for z, q in made if q is o)
            off = x["until"] + x.get("falls", 0) * max(0, min(1, (1.66 - z) / 1.5))      # from the head down
            for at, v in ((max(0, off - .02), 1), (off, .0001)):
                key(o, "scale", at, tuple(v * q for q in full))
        if x.get("falls"):                                          # and there it lies, round the feet
            for i in range(7):
                k, a = .2 + .05 * (i % 4), i * 1.9
                o = ring((math.cos(a) * .07, math.sin(a) * .06 - .06, .035 + .03 * i), k, .03, shade if i % 3 == 2 else m, p.root, (r.uniform(-.14, .14), r.uniform(-.14, .14), a))
                t = x["until"] + x["falls"] * (.2 + .13 * i)
                for at, v in ((0, .0001), (max(.01, t - .02), .0001), (t + .06, 1)):
                    key(o, "scale", at, (v, v, v * 1.6))


def screw(top, parent, thick=.13):
    """The thick thread a chair rises on, going down through the floor."""
    metal, dark = mat("#aeb3bd", .3, 1.0), mat("#6e7480", .35, 1.0)
    tube(thick, 4.0, (top[0], top[1], top[2] - 2.0), metal, parent)
    for i in range(26):
        ring((top[0], top[1], top[2] - .12 - i * .15), thick * 1.12, .034, dark, parent, (.16, 0, 0))
    tube(thick * 2.1, .07, (top[0], top[1], top[2] - .03), dark, parent)


def pit(shot, x):
    """A ragged hole in the floor with the dark cellar under it. Returns what falls: the slab."""
    s, r = bpy.context.scene, random.Random(11)
    (cx, cy), radius = x["at"], x["r"]
    rim = [(cx + math.cos(k * math.pi / 14) * radius * r.uniform(.9, 1.08), cy + math.sin(k * math.pi / 14) * radius * r.uniform(.9, 1.08)) for k in range(28)]
    floors = [o for o in s.objects if o.get("jv") == "floor"]
    look = floors[0].data.materials[0] if floors and floors[0].data.materials else mat("#b98a5a", .6)
    for o in floors:
        bpy.data.objects.remove(o, do_unlink=True)

    def sheet(verts, faces, m):
        me = bpy.data.meshes.new("pit")
        me.from_pydata(verts, [], faces)
        o = bpy.data.objects.new("pit", me)
        s.collection.objects.link(o)
        o.data.materials.append(m)
        return o
    out = []
    for a, b in rim:                                                # straight out to a square around it
        d = max(abs(a - cx), abs(b - cy)) / 5.0
        out.append((cx + (a - cx) / d, cy + (b - cy) / d))
    n = len(rim)
    sheet([(a, b, 0) for a, b in rim] + [(a, b, 0) for a, b in out], [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)], look)
    corner = [(cx + sx * 5, cy + sy * 5) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for a, b in corner:
        near = sorted(range(n), key=lambda k: math.hypot(out[k][0] - a, out[k][1] - b))[:2]
        sheet([(a, b, 0), (*out[near[0]], 0), (*out[near[1]], 0)], [(0, 1, 2)], look)
    earth = mat("#6b4a35", .95)
    sheet([(a, b, 0) for a, b in rim] + [(a, b, -.22) for a, b in rim], [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], earth)
    sheet([(a, b, -.22) for a, b in rim] + [(a, b, -4) for a, b in rim], [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], mat("#2b2230", 1))
    top = [(cx + (a - cx) * .97, cy + (b - cy) * .97) for a, b in rim]
    slab = sheet([(a, b, .004) for a, b in top] + [(a, b, -.2) for a, b in top], [tuple(range(n)), *[(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)]], look)
    slab.data.materials.append(earth)
    for f in list(slab.data.polygons)[1:]:
        f.material_index = 1
    return slab


def deck(x, people, things, rest, n):
    """Something that takes people and things along: [[t, dx, dy, dz, tilt]...] added to where they are."""
    e = empty((0, 0, 0))
    turn, sharp = x.get("round") or (0, 0, 0), x.get("sharp")
    pole = empty(tuple(turn), e)                                    # it tilts around this point
    s = bpy.context.scene
    for i in range(max(2, round(n * fps()) + 1)):
        t = i / fps()
        a, b, u = _span(x["path"], t)
        if sharp and b[0] > a[0]:
            u = min(1.0, max(0.0, (t - a[0]) / (b[0] - a[0]))) ** 2
        q = [v + (w - v) * u for v, w in zip(a[1:], b[1:])]
        e.location = q[:3]
        e.keyframe_insert("location", frame=1 + i)
        if len(q) > 3:
            pole.rotation_euler = (0, q[3], 0)
            pole.keyframe_insert("rotation_euler", frame=1 + i)
    s.frame_set(1)
    inner = empty(tuple(-v for v in turn), pole)
    for o in [people[w].root for w in x.get("who") or [] if w in people and people[w].root.parent is None] + [things[k] for k in x.get("things") or [] if things.get(k) is not None] + list(rest):
        o.parent = inner
    if x.get("screw"):
        screw(x["screw"], inner, x.get("thick", .13))
    return inner


def loose_in(x, before):
    """The furniture of a room that stands where the floor gives way."""
    out, (cx, cy) = [], x["at"]
    for o in before:
        if o.type not in ("MESH", "CURVE", "FONT", "EMPTY") or o.get("jv") == "floor":
            continue
        if o.type == "EMPTY":
            if o.parent is None and not any(c.type == "EMPTY" or c.children for c in o.children) and len(o.children) > 60:
                continue                                            # a whole learned room: its parts are looked at one by one
            pts = [c.matrix_world @ Vector(q) for c in o.children_recursive if c.type in ("MESH", "FONT", "CURVE") for q in c.bound_box]
        else:
            pts = [o.matrix_world @ Vector(q) for q in o.bound_box]
        if not pts or o.parent is not None and o.parent in out:
            continue
        lo, hi = [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]
        if max(hi[0] - lo[0], hi[1] - lo[1]) > 2 * x["r"] + .6 or lo[2] > 1.6 or hi[2] < .001:
            continue
        if math.hypot((lo[0] + hi[0]) / 2 - cx, (lo[1] + hi[1]) / 2 - cy) < x["r"] * .92:
            out.append(o)
    return out


def nudge(p, shift, n, reel=None):
    """Somebody who was pushed or hit goes with it: [[t, dx, dy]...] or [[t, dx, dy, dz]...] added to where they are. reel = [[t, radians]...]: how far
    the whole body leans over to the right (+) or left (-) of the picture."""
    s, rows, turns = bpy.context.scene, [], []
    for i in range(max(2, round(n * fps()) + 1) if reel else 0):
        s.frame_set(1 + i)
        turns.append(p.root.rotation_euler.copy())
    for i, was in enumerate(turns):
        a = _between(reel, i / fps())[0]
        p.root.rotation_euler = (Matrix.Rotation(a, 3, "Y") @ was.to_matrix()).to_euler("XYZ", was)
        p.root.keyframe_insert("rotation_euler", frame=1 + i)
    for i in range(max(2, round(n * fps()) + 1)):
        s.frame_set(1 + i)
        rows.append([v + d for v, d in zip(p.root.location, _between(shift, i / fps()))])
    for i, at in enumerate(rows):
        for k, v in enumerate(at):
            p.root.location[k] = v
            p.root.keyframe_insert("location", index=k, frame=1 + i)



FRAGILE = ("glass", "bottle", "vase", "cake", "phone", "remote", "table")                       # only pieces are left; everything else stays there, smashed


def _bounds(e):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(q) for o in e.children_recursive if o.type in ("MESH", "FONT", "CURVE") for q in o.bound_box]
    return (Vector([min(q[i] for q in pts) for i in range(3)]), Vector([max(q[i] for q in pts) for i in range(3)])) if pts else (Vector((-.1,) * 3), Vector((.1,) * 3))


def wreck(at, rot, size, t, n):
    """A swivel chair that gave way: the back flat on the floor, the seat in two halves, the foot tipped over, an arm and stuffing around it. Nobody took a star on a whole chair for a broken one (cartoon 81, shots 1 to 4)."""
    e, m, steel, soft = empty(at, None, (0, 0, rot[2])), mat("#2b2f3a", .45, coat=.5), mat("#b9bec8", .25, 1.0), mat("#f3ead8", 1)
    e.scale = (size,) * 3
    parts = []
    def part(o, was, now):
        parts.append((o, was, now))
    part(box((.66, .15, .95), (0, 0, 0), m, e, bevel=.07), ((0, .3, .95), (-.08, 0, 0)), ((-.2, .62, .2), (-1.32, 0, .35)))
    part(box((.34, .6, .14), (0, 0, 0), m, e, bevel=.05), ((-.17, 0, .43), (0, 0, 0)), ((-.62, .02, .13), (.1, .5, .3)))
    part(box((.34, .6, .14), (0, 0, 0), m, e, bevel=.05), ((.17, 0, .43), (0, 0, 0)), ((.6, .06, .15), (.05, -.62, -.25)))
    foot = empty((0, 0, 0), e)
    for k in range(5):
        a = k * 2 * math.pi / 5 + .3
        tube(.028, .34, (.16 * math.cos(a), .16 * math.sin(a), 0), steel, foot, (0, math.pi / 2, a)), ball((.04, .04, .04), (.32 * math.cos(a), .32 * math.sin(a), 0), mat("#1b1b22", .5), foot, seg=16)
    tube(.035, .34, (0, 0, .16), steel, foot)
    part(foot, ((0, 0, .07), (0, 0, 0)), ((.98, .34, .3), (.25, 1.35, .4)))
    part(box((.09, .46, .07), (0, 0, 0), m, e, bevel=.03), ((-.37, -.02, .72), (0, 0, 0)), ((-.72, -.46, .04), (0, .1, 1.1)))
    part(box((.09, .46, .07), (0, 0, 0), m, e, bevel=.03), ((.37, -.02, .72), (0, 0, 0)), ((.66, -.5, .04), (0, 0, -.7)))
    r = random.Random(5)
    for i in range(8):
        part(ball((r.uniform(.03, .06),) * 3, (0, 0, 0), soft, e, seg=12), ((r.uniform(-.2, .2), 0, .43), (0, 0, 0)), ((r.uniform(-.8, .8), r.uniform(-.55, .1), .03), (0, 0, 0)))
    for o, (p, a), (q, b) in parts:
        if t <= 0:
            o.location, o.rotation_euler = q, b
            continue
        big = tuple(o.scale)
        key(o, "scale", 0, (.0001,) * 3), key(o, "scale", max(.001, t - .01), (.0001,) * 3), key(o, "scale", t + .01, big)
        for j in range(7):
            u = j / 6
            z = p[2] + (q[2] - p[2]) * u * u + .25 * math.sin(math.pi * u) * (abs(q[0]) > .3)
            key(o, "location", t + .26 * u, (p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, z)), key(o, "rotation_euler", t + .26 * u, tuple(v + (w - v) * u for v, w in zip(a, b)))
    return e


CRACKS = ("tv", "screen", "clock", "thermostat", "car", "police car", "truck", "door", "window", "couch", "bed", "fridge", "hole", "box wall", "crowd")      # a cracked face suits them, or somebody is in or on them


def shatter(made, rows, t, n, seed):
    """A thing breaks: it bursts into six or eight real pieces of itself, and those lie on the floor from then on. A black star with white lines on a bucket was the cracked screen of a TV (Connor on cartoon 88,
    shot 19). t < 0: the pieces lie there already."""
    import bmesh
    f, r = fps(), random.Random(seed)
    at = rows[min(len(rows) - 1, max(0, round(t * f)))]
    made.matrix_basis = at
    bpy.context.view_layer.update()
    lo, hi = _bounds(made)
    mid, size = (lo + hi) / 2, hi - lo
    floor = lo.z if .05 < lo.z < .9 and t < 0 else 0.0
    planes = [(mid + Vector([r.uniform(-.1, .1) * size[k] for k in range(3)]), v.normalized()) for v in (Vector((1, r.uniform(-.3, .3), r.uniform(-.5, .5))), Vector((r.uniform(-.4, .4), r.uniform(-.3, .3), 1)), Vector((r.uniform(-.5, .5), 1, r.uniform(-.3, .3))))]
    graph, parts = bpy.context.evaluated_depsgraph_get(), []
    for o in made.children_recursive:
        if o.type in ("MESH", "FONT", "CURVE"):
            me = bpy.data.meshes.new_from_object(o.evaluated_get(graph))
            me.transform(o.matrix_world)
            parts.append(me)
    shards = []
    for c in range(8):
        root, pts = empty((0, 0, 0)), []
        for me in parts:
            b = bmesh.new()
            b.from_mesh(me)
            for j, (co, no) in enumerate(planes):
                if not b.verts:
                    break
                near = bool(c >> j & 1)
                cut = bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=co, plane_no=no, clear_outer=near, clear_inner=not near)
                edges = [g for g in cut["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]
                if edges and len(b.faces) > 12:                     # a solid gets a cut face; a thin shell stays open
                    bmesh.ops.holes_fill(b, edges=edges)
            if b.verts:
                new = me.copy()
                b.to_mesh(new)
                pts += [v.co.copy() for v in new.vertices]
                q = bpy.data.objects.new("shard", new)
                bpy.context.collection.objects.link(q)
                q.parent = root
            b.free()
        if pts:
            shards.append((root, pts))
    for root, pts in shards:
        a, b = [Vector([g(p[k] for p in pts) for k in range(3)]) for g in (min, max)]
        c = (a + b) / 2
        out = Vector((c.x - mid.x, min(-.01, c.y - mid.y), 0))
        out = (out.normalized() if out.length > .001 else Vector((1, 0, 0))) * r.uniform(.5, .95) * max(.28, min(.8, max(size.x, size.z)))
        some = pts[::max(1, len(pts) // 60)]
        turn = min((Euler((r.uniform(-1.9, 1.9), r.uniform(-1.6, 1.6), r.uniform(-2, 2))).to_matrix() for _ in range(14)), key=lambda q: max((q @ (p - c)).z for p in some) - min((q @ (p - c)).z for p in some))      # it comes to lie flat, it doesn't stand on its edge
        low = min((turn @ (p - c)).z for p in pts)
        end, last = Vector((c.x + out.x, c.y + out.y, floor - low + .004)), r.uniform(.38, .62)
        if t < 0 and made.get("jv") and pts is min((q for _, q in shards if len(q) * 4 >= max(len(z) for _, z in shards)), key=lambda q: abs(sum(p.x for p in q) / len(q))):      # this is the thing now, for what looks whether it's in the picture
            root["jv"] = made["jv"]
            del made["jv"]
        for i in range(len(rows)):
            s = (i / f - t) / last if t >= 0 else 1.0
            u = max(0.0, min(1.0, s))
            p = c.lerp(end, u)
            p.z = c.z + (end.z - c.z) * u * u + .7 * u * (1 - u)
            m = Matrix.Translation(p) @ Euler().to_matrix().lerp(turn, u).to_quaternion().to_matrix().to_4x4() @ Matrix.Translation(-c)
            root.location, root.rotation_euler, root.scale = m.translation, m.to_euler("XYZ", root.rotation_euler), (1 if s >= 0 else .0001,) * 3
            for w in ("location", "rotation_euler", "scale"):
                root.keyframe_insert(w, frame=1 + i)
    return shards[0][0] if shards else made


def _damage(e, kind, seed):
    """A hole with cracks on the front of a thing, hidden until it breaks."""
    lo, hi = _bounds(e)
    inv, r = e.matrix_world.inverted(), random.Random(seed)
    if kind == "tv":                                                # the screen, not its cupboard
        lo = Vector((lo.x + .05, lo.y, lo.z + .5 * (hi.z - lo.z)))
        lo.y = e.matrix_world.translation.y - .04 * e.scale[0]
    mid, wide, high = (lo + hi) / 2, hi.x - lo.x, hi.z - lo.z
    big = min(wide, high) * .42
    d = empty(inv @ Vector((mid.x, lo.y - .012, mid.z)), e)
    k = 1 / max(.01, e.scale[0])
    pts, m = [], 15
    for i in range(m):
        a, q = 2 * math.pi * i / m, big * (r.uniform(.75, 1.05) if i % 2 else r.uniform(.38, .6))
        pts.append((k * math.cos(a) * q * min(1.5, wide / max(.01, high)), 0, k * math.sin(a) * q))
    me = bpy.data.meshes.new("hole")
    me.from_pydata([(0, 0, 0)] + pts, [], [(0, i + 1, (i + 1) % m + 1) for i in range(m)])
    o = bpy.data.objects.new("hole", me)
    bpy.context.collection.objects.link(o)
    _place(o, (0, 0, 0), mat("#0b0a10", 1), d, (0, 0, 0))
    for i in range(9):
        a, q = 2 * math.pi * i / 9 + r.uniform(-.2, .2), big * r.uniform(1.0, 1.45)
        box((k * q * .9, .004 * k, .011 * k), (k * math.cos(a) * q * .75, -.004 * k, k * math.sin(a) * q * .62), mat("#ffffff", .3, glow=.5), d, (0, -a, 0), bevel=0)
    return d


def _colors(e):
    """The materials a thing is made of, for its pieces."""
    out = []
    for o in e.children_recursive:
        out += [m.material for m in o.material_slots if m.material and m.material not in out]
    return out or [mat("#cfc8ba", .6)]


def _pieces(e, kind, t, n, way, seed):
    """Bits that burst off a thing at t and stay on the floor. t < 0: they lie there already."""
    lo, hi = _bounds(e)
    mid, r, ms, size = (lo + hi) / 2, random.Random(seed), _colors(e), max(hi - lo)
    if kind == "tv":
        mid.z = lo.z + .72 * (hi.z - lo.z)
    if kind == "vase":
        ms = ms * 2
    for i in range(22 if size > .5 else 15):
        k = min(.13, max(.028, size * r.uniform(.07, .17) * (1.7 if kind in ("phone", "remote") else 1)))
        me = bpy.data.meshes.new("bit")
        me.from_pydata([(-k, 0, -k * .6), (k * .9, 0, -k * .5), (k * r.uniform(-.4, .4), 0, k), (0, k * .35, 0)], [], [(0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)])
        o = bpy.data.objects.new("bit", me)
        bpy.context.collection.objects.link(o)
        _place(o, (0, 0, 0), mat("#0b0a10", .4) if kind == "tv" and i % 3 == 0 else mat("#bfe0ff", .15, coat=1) if kind == "tv" else ms[i % len(ms)], None, (0, 0, 0))
        a, far = r.uniform(0, 6.283), r.uniform(.25, .62 + .4 * size)
        at = Vector((mid.x + r.uniform(-.3, .3) * (hi.x - lo.x), lo.y - .02, mid.z + r.uniform(-.25, .25) * (hi.z - lo.z)))
        if kind in ("phone", "remote") and lo.z > .2:               # the bits stay on the table
            far *= .45
            end = Vector((mid.x + math.cos(a) * far, mid.y + math.sin(a) * far * .6 - .06, lo.z + .02))
        else:
            end = Vector((mid.x + math.cos(a) * far + way * .2, min(lo.y - .06, mid.y - abs(math.sin(a)) * far * .9), .02))
        spin = Vector((r.uniform(5, 12), r.uniform(-9, 9), r.uniform(-9, 9)))
        flat = Vector((1.57, 0, r.uniform(0, 6)))
        if t < 0:
            o.location, o.rotation_euler = end, flat
            continue
        last = r.uniform(.42, .7)
        key(o, "scale", 0, (.0001,) * 3), key(o, "scale", max(.001, t - .01), (.0001,) * 3), key(o, "scale", t + .02, (1, 1, 1))
        for j in range(9):
            u = j / 8
            q = at.lerp(end, u)
            q.z = at.z + (end.z - at.z) * u * u + .55 * u * (1 - u)
            key(o, "location", t + u * last, q), key(o, "rotation_euler", t + u * last, flat + spin * (1 - u))


def burst(at, t, n, seed=3):
    """Something full of water explodes: it flies out to all sides and comes down."""
    r, wet = random.Random(seed), mat("#5ab4ee", .08, coat=1)
    for i in range(70):
        a, u, v, z = r.uniform(0, 6.28), r.uniform(.5, 2.3), r.uniform(1.2, 4.6), r.uniform(-.3, .3)
        k = r.uniform(.04, .13)
        o, start = ball(k, at, wet, seg=12), Vector(at) + Vector((0, 0, z))
        key(o, "scale", 0, (.0001,) * 3), key(o, "scale", max(.001, t - .01), (.0001,) * 3), key(o, "scale", t + .05, (1.0,) * 3)
        fall = (v + math.sqrt(v * v + 19.6 * max(.05, start.z - .05))) / 9.8
        for j in range(7):
            d = fall * j / 6
            key(o, "location", t + d, start + Vector((math.cos(a) * u * d * 1.3, -abs(math.sin(a)) * u * d, v * d - 4.9 * d * d)))
        key(o, "scale", t + fall, (1.0,) * 3), key(o, "scale", t + fall + .12, (1.7, 1.7, .15))


def blast(at, t, n, seed=3):
    """An explosion: a flash, a ball of fire that opens, smoke and sparks."""
    r = random.Random(seed)
    for i in range(16):
        a, z = r.uniform(0, 6.28), r.uniform(-.2, 1)
        o, c = ball(r.uniform(.1, .2), at, mat(("#fff2b0", "#ffb52e", "#f2662a")[i % 3], 1, glow=(5, 3.4, 2.4)[i % 3]), seg=16), r.uniform(.3, .85)
        to = Vector(at) + Vector((math.cos(a) * c, -abs(math.sin(a)) * c * .5, .1 + z * c))
        key(o, "scale", 0, (.0001,) * 3), key(o, "scale", max(.001, t - .01), (.0001,) * 3), key(o, "scale", t + .09, (2.0,) * 3), key(o, "scale", t + .32, (1.5,) * 3), key(o, "scale", t + .55, (.0001,) * 3)
        key(o, "location", t, at), key(o, "location", t + .13, Vector(at).lerp(to, .8)), key(o, "location", t + .55, to + Vector((0, 0, .25)))
    for i in range(14):
        a, c = r.uniform(0, 6.28), r.uniform(.2, .8)
        o = ball(r.uniform(.14, .26), at, mat(("#5d5a63", "#77737d", "#48454d")[i % 3], 1), seg=16)
        to = Vector(at) + Vector((math.cos(a) * c, math.sin(a) * .3 * c, .5 + r.uniform(0, .9)))
        key(o, "scale", 0, (.0001,) * 3), key(o, "scale", max(.001, t + .12), (.0001,) * 3), key(o, "scale", t + .5, (1.2,) * 3), key(o, "scale", t + 2.2, (.9,) * 3)
        key(o, "location", t + .12, at), key(o, "location", t + .5, Vector(at).lerp(to, .7)), key(o, "location", t + 2.2, to + Vector((0, 0, .5)))


def dust(at, radius, t, seed=5):
    """Puffs of plaster dust round a hole that opens. Low and pale, so whoever falls through it is still seen."""
    r = random.Random(seed)
    for i in range(18):
        a = i * math.tau / 18 + r.uniform(-.1, .1)
        start = Vector((at[0] + math.cos(a) * radius, at[1] + math.sin(a) * radius, .03))
        o = ball(r.uniform(.07, .13), start, mat(("#d8c8b0", "#c4b196", "#e6dac6")[i % 3], 1), seg=14)
        to = start + Vector((math.cos(a) * r.uniform(.12, .35), math.sin(a) * .15, r.uniform(.08, .3)))
        key(o, "scale", 0, (.0001,) * 3), key(o, "scale", max(.001, t - .01), (.0001,) * 3), key(o, "scale", t + .15, (1.2,) * 3), key(o, "scale", t + .9, (.0001,) * 3)
        key(o, "location", t, start), key(o, "location", t + .3, start.lerp(to, .7)), key(o, "location", t + .9, to)


def stream(rows, color, n):
    """Liquid that falls from where a vessel is tipped: rows = [(t, from, to)] while it pours."""
    r, m = random.Random(8), mat(color, .1, coat=1)
    for i, (t, a, z) in enumerate(rows):
        for _ in range(5):
            o = ball(r.uniform(.03, .065), a, m, seg=10)
            end = Vector(z) + Vector((r.uniform(-.2, .2), r.uniform(-.06, .06), 0))
            key(o, "scale", 0, (.0001,) * 3), key(o, "scale", max(.001, t - .01), (.0001,) * 3), key(o, "scale", t + .02, (1, 1, 1.5))
            for u in (0, .35, .7, 1):
                q = Vector(a).lerp(end, u)
                q.z = a[2] + (end.z - a[2]) * u * u
                key(o, "location", t + .3 * u, q)
            out = end + Vector((r.uniform(-.3, .3), r.uniform(-.25, -.02), .1))
            key(o, "location", t + .4, out), key(o, "location", t + .62, (out.x, out.y, .02)), key(o, "scale", t + .62, (1, 1, .4)), key(o, "scale", t + .9, (.0001,) * 3)


ALONG = {"x": Matrix.Identity(3), "y": Euler((0, 0, -math.pi / 2)).to_matrix(), "z": Euler((0, math.pi / 2, 0)).to_matrix()}      # a thing's long side turned from left to right
SNAPS = {"hammer": "z", "knife": "z", "pan": "y", "remote": "y", "notice": "x", "paper": "x", "cookie": "x", "sign": "z"}         # as in action.SNAPS


def _half(e, axis, at, keep):
    """One half of a thing, cut across its long side: a new thing in the same place."""
    import bmesh
    graph, inv = bpy.context.evaluated_depsgraph_get(), e.matrix_world.inverted()
    out, normal = empty((0, 0, 0)), Vector([1.0 if k == axis else 0.0 for k in "xyz"])
    for o in e.children_recursive:
        if o.type not in ("MESH", "FONT", "CURVE"):
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(graph))
        me.transform(inv @ o.matrix_world)
        b = bmesh.new()
        b.from_mesh(me)
        cut = bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=normal * at, plane_no=normal, clear_outer=keep < 0, clear_inner=keep > 0)
        edges = [g for g in cut["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]
        if edges:
            bmesh.ops.holes_fill(b, edges=edges)
        if b.verts:
            for v in b.verts:                                       # a ragged edge
                if abs(v.co.dot(normal) - at) < 1e-4:
                    v.co += normal * .018 * math.sin(v.co.x * 190 + v.co.y * 260 + v.co.z * 230)
            b.to_mesh(me)
            q = bpy.data.objects.new("half", me)
            bpy.context.collection.objects.link(q)
            q.parent = out
        b.free()
    return out


def snapped(made, kind, core, rows, split, size, lies, n):
    """A thing that breaks in two in somebody's hands: whole until then, a half in each hand after it. lies = where the halves are when nobody has them."""
    axis, s = SNAPS[kind], bpy.context.scene
    s.frame_set(1)
    bpy.context.view_layer.update()
    at = core["xyz".index(axis)]
    halves = [_half(made, axis, at, -1), _half(made, axis, at, 1)]
    grip = {"hammer": .1, "knife": .09, "pan": .16, "remote": .06, "cookie": .05, "sign": .2}.get(kind, .13)
    first = split[0][0] if split else 0 if lies else len(rows)
    held = {i: (hands, turn) for i, hands, turn in split}
    for i, m in enumerate(rows):
        gone = i >= first
        made.location, made.rotation_euler, made.scale = m.translation, m.to_euler("XYZ", made.rotation_euler), (.0001,) * 3 if gone else m.to_scale()
        for w in ("location", "rotation_euler", "scale"):
            made.keyframe_insert(w, frame=1 + i)
        for k, h in zip((-1, 1), halves):
            if i in held:
                hands, turn = held[i]
                u = _smooth((i - first) / fps() / .25) if first else 1.0
                spin = turn @ Euler((0, -k * -.5 * u, 0)).to_matrix().to_4x4()
                q = Matrix.Translation(hands[0 if k < 0 else 1]) @ spin @ ALONG[axis].to_4x4() @ Matrix.Diagonal((size, size, size, 1)) @ Matrix.Translation(-core - Vector([k * grip if a == axis else 0 for a in "xyz"]))
            elif lies is not None:
                a = Vector(lies.translation)
                q = Matrix.Translation((a.x + k * .16, a.y - .05 * k, .05)) @ Euler((1.5, 0, k * .5)).to_matrix().to_4x4() @ ALONG[axis].to_4x4() @ Matrix.Diagonal((size, size, size, 1)) @ Matrix.Translation(-core)
            else:
                q = m
            h.location, h.rotation_euler, h.scale = q.translation, q.to_euler("XYZ", h.rotation_euler), q.to_scale() if gone else (.0001,) * 3
            for w in ("location", "rotation_euler", "scale"):
                h.keyframe_insert(w, frame=1 + i)


def in_two(made, core, rows, t, n, seed, kind):
    """A big thing cracks in half as it comes down: whole until t, then its two halves fall apart to both sides, and whoever it hit is seen between them."""
    s, f = bpy.context.scene, fps()
    s.frame_set(1)
    bpy.context.view_layer.update()
    halves = [_half(made, "x", core.x, -1), _half(made, "x", core.x, 1)]
    if t > 0:
        made.matrix_basis = rows[min(len(rows) - 1, round(t * f))]
        _pieces(made, kind, t, n, 1, seed)
    for i, m in enumerate(rows):
        after = i / f >= t
        u = _smooth((i / f - t) / .28) if t > 0 else 1.0
        made.location, made.rotation_euler, made.scale = m.translation, m.to_euler("XYZ", made.rotation_euler), (.0001,) * 3 if after else m.to_scale()
        for k, h in zip((-1, 1), halves):
            q = Matrix.Translation((k * .5 * u, 0, .05 * math.sin(min(1, u) * math.pi))) @ m @ Euler((0, k * .3 * u, k * -.18 * u)).to_matrix().to_4x4()
            h.location, h.rotation_euler, h.scale = q.translation, q.to_euler("XYZ", h.rotation_euler), q.to_scale() if after else (.0001,) * 3
        for o in (made, *halves):
            for w in ("location", "rotation_euler", "scale"):
                o.keyframe_insert(w, frame=1 + i)


def stars(p, t, n):
    """Stars that circle a head that was just hit."""
    ring, m = empty((0, 0, .47), p.head, (.16, 0, 0)), mat("#ffd22e", .35, glow=1.3)
    for i in range(5):
        a = 2 * math.pi * i / 5
        e = empty((math.cos(a) * .34, math.sin(a) * .34, .03 * (i % 2)), ring)
        for k in range(3):
            box((.115, .03, .034), (0, 0, 0), m, e, (0, k * math.pi / 3, 0), .008)
        key(e, "scale", 0, (.0001,) * 3), key(e, "scale", max(.001, t - .01), (.0001,) * 3), key(e, "scale", t + .1, (1.3,) * 3), key(e, "scale", t + .2, (1,) * 3), key(e, "scale", t + 1.5, (1,) * 3), key(e, "scale", t + 1.7, (.0001,) * 3)
    for k in range(int(n / .2) + 2):
        key(ring, "rotation_euler", k * .2, k * .9, 2)


def hearts(at, t, n):
    """Three little hearts that float up from a kiss."""
    for i in range(3):
        e, t0 = empty(at), t + i * .28
        m = mat("#ff4d6d", .4, glow=.5)
        for k in (-1, 1):
            ball((.05, .025, .05), (k * .034, 0, .03), m, e, seg=16)
        box((.075, .04, .075), (0, 0, -.005), m, e, (0, math.pi / 4, 0), .012)
        size = 1.0 + .35 * (i % 2)
        key(e, "scale", 0, (.0001,) * 3), key(e, "scale", max(.001, t0), (.0001,) * 3), key(e, "scale", t0 + .14, (size,) * 3), key(e, "scale", t0 + 1.0, (size * .9,) * 3), key(e, "scale", t0 + 1.3, (.0001,) * 3)
        key(e, "location", max(0, t0), at), key(e, "location", t0 + 1.3, (at[0] + (.18, -.05, .3)[i], at[1], at[2] + .55 + .12 * i))


def _in_mouth(q, kind, size, t, roll=0):
    """Where food is that hangs out of somebody's mouth; it bobs a little while they stare at us."""
    if kind == "pizza slice":                                       # its tip is at x = .36: that end goes up
        turn, tip = Euler((0, -math.pi / 2, 0)).to_matrix().to_4x4(), Vector((-.33 * size, 0, 0))
    else:
        turn, tip = Euler((math.pi / 2, 0, 0)).to_matrix().to_4x4(), Vector((0, -.07 * size, 0))
    return q.head.matrix_world.normalized() @ Matrix.Translation((0, -.235, .05)) @ Euler((-.16 + .05 * math.sin(t * 7), roll, .05 * math.sin(t * 5))).to_matrix().to_4x4() @ turn @ Matrix.Translation(tip) @ Matrix.Diagonal((size, size, size, 1))


def _bitten(kind, kw, left, toward):
    """A new one of a thing with a bite out of it on the side of the mouth: round tooth marks, and nothing beyond them once more than a bite is gone."""
    whole = _maker(kind)((0, 0, 0), None, (0, 0, 0), **kw)
    bpy.context.view_layer.update()
    graph, parts = bpy.context.evaluated_depsgraph_get(), [o for o in whole.children_recursive if o.type in ("MESH", "CURVE", "FONT")]
    made, solid = empty((0, 0, 0)), []
    for o in parts:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(graph))
        me.transform(whole.matrix_world.inverted() @ o.matrix_world)
        solid.append(me)
    points = [v.co for me in solid for v in me.vertices]
    lo, hi = Vector([min(p[i] for p in points) for i in range(3)]), Vector([max(p[i] for p in points) for i in range(3)])
    side = hi - lo
    thin = 1 if kind in ("pizza slice", "cake") else min(range(3), key=lambda i: side[i])      # the way we look at it: the bite goes right through
    axis = Vector([1.0 if i == thin else 0.0 for i in range(3)])
    d = Vector((1, 0, 0)) if kind == "pizza slice" else Vector((.9, 0, .8) if left > .7 else (.3, 0, 1)) if kind == "cake" else Vector(toward or (0, 1, 0)) - (lo + hi) / 2
    d -= axis * d.dot(axis)
    d = d.normalized() if d.length > 1e-4 else Vector([1.0 if i == (thin + 1) % 3 else 0.0 for i in range(3)])
    e, mid = axis.cross(d), (lo + hi) / 2
    along = [p.dot(d) for p in points]
    a, b = min(along), max(along)
    edge, r, wide = a + (b - a) * left, (b - a) * .15, max(abs((p - mid).dot(e)) for p in points)
    one = left > .7 and kind != "pizza slice"
    if one:
        edge = b - (b - a) * (.42 if kind == "cake" else .3)
    cutters, deep = [], side[thin] * 3 + .1
    frame = lambda at: Matrix.Translation(at) @ Matrix((d, e, axis)).transposed().to_4x4()      # noqa: E731
    spot = lambda s, w: mid + e * w + d * (s - mid.dot(d))          # noqa: E731
    many = 3 if one else max(3, math.ceil(2 * wide / (r * 1.5)) + 1)
    for i in range(many):
        w = (i - (many - 1) / 2) * r * 1.5
        o = tube(r, deep, (0, 0, 0), mat("#e9c48a", .8), None)
        o.matrix_world = frame(spot(edge + r * (.9 + .12 * (i % 2)) + (abs(w) * .45 if one else 0), w)) @ Matrix.Diagonal((*o.scale, 1))
        cutters.append(o)
    o = box((b - a, 2 * (r * 1.6 if one else wide + r), deep), (0, 0, 0), mat("#e9c48a", .8), None, bevel=0)
    o.matrix_world = frame(spot(edge + r + (b - a) / 2, 0)) @ Matrix.Diagonal((*o.scale, 1))
    cutters.append(o)
    built = []
    for me in solid:
        q = bpy.data.objects.new("bitten", me)
        bpy.context.collection.objects.link(q)
        for c in cutters:
            m = q.modifiers.new("bite", "BOOLEAN")
            m.operation, m.object, m.solver = "DIFFERENCE", c, "EXACT"
        built.append(q)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    for q in built:
        me = bpy.data.meshes.new_from_object(q.evaluated_get(graph))
        if me.vertices:
            n = bpy.data.objects.new("bitten", me)
            bpy.context.collection.objects.link(n)
            n.parent = made
    for o in [*built, *cutters, *parts, whole]:
        bpy.data.objects.remove(o, do_unlink=True)
    return made


def eaten(made, kind, kw, rows, bites, toward):
    """What is eaten gets smaller by bites: the whole one until the first, then one with a bite out of it, and so on. bites = [(when, how much is left)]."""
    f = fps()
    now = [next(left for t, left in reversed(bites) if t <= i / f + 1e-6) for i in range(len(rows))]
    for left in sorted(set(now)):
        if left <= .02:
            continue
        o = made if left >= 1 else _bitten(kind, kw, left, toward)
        o["jv"] = f"thing {kind}"
        for i, m in enumerate(rows):
            o.location, o.rotation_euler, o.scale = m.translation, m.to_euler("XYZ", o.rotation_euler), m.to_scale() if now[i] == left else (.0001,) * 3
            for w in ("location", "rotation_euler", "scale"):
                o.keyframe_insert(w, frame=1 + i)
    if 1 not in now:
        for i in range(len(rows)):
            made.scale = (.0001,) * 3
            made.keyframe_insert("scale", frame=1 + i)


def act_out(x, people, paths, n, leaf):
    """One thing with a story of its own in this shot: where it is and what holds it in every frame, and when it breaks."""
    s, f, frames = bpy.context.scene, fps(), max(2, round(n * fps()) + 1)
    kind, events, size = x["kind"], sorted(x.get("events") or [], key=lambda e: e["t"]), x.get("size", 1)
    seed = 3 + len(kind)
    if kind in ("door", "window", "wall"):
        if leaf:
            for e in events:
                if e["do"] == "open":
                    key(leaf, "rotation_euler", e["t"], math.radians(e["was"]), 2), key(leaf, "rotation_euler", e["t"] + e["secs"], math.radians(e["deg"]), 2)
                    if e.get("slam"):
                        key(leaf, "rotation_euler", e["t"] + e["secs"] + .07, math.radians(e["deg"] + 4), 2), key(leaf, "rotation_euler", e["t"] + e["secs"] + .14, math.radians(e["deg"]), 2)
                elif e["do"] in ("down", "break") and kind == "door":        # out of its frame, flat on the floor: to our side, or into the room behind
                    side = 1 if e["do"] == "down" else -1
                    key(leaf, "rotation_euler", max(0, e["t"] - .02), 0, 2), key(leaf, "rotation_euler", e["t"], 0, 2)
                    for dt, v in ((0, 0), (.12, .5), (.24, 1.57), (.32, 1.46), (.4, 1.57)) if side < 0 else ((0, 0), (.14, .3), (.24, .8), (.36, 1.57), (.44, 1.46), (.52, 1.57)):      # slow enough to be seen coming down
                        key(leaf, "rotation_euler", e["t"] + dt, side * v, 0)
                    key(leaf, "location", e["t"], leaf.location.z, 2), key(leaf, "location", e["t"] + .24, .035, 2)
                    if side > 0:
                        key(leaf, "rotation_euler", e["t"] + .1, 0, 2), key(leaf, "rotation_euler", e["t"] + .3, ASKEW, 2)
                    for k in (-.3, .3):
                        splash((x["at"][0] + k, x["at"][1] - .05, 1.1), (x["at"][0] + k * 3, x["at"][1] - 1.5, .1), mat("#c8693f", .7), 14, e["t"], .5, 5 + int(k * 10), (.02, .06))
                elif e["do"] == "off":                              # it comes out of its frame with whoever pulls at it
                    a, b = e["t"], e["t"] + e["secs"]
                    for i, v in enumerate((x["at"][0] + e["to"][0], e["to"][1], .02)):
                        key(leaf, "location", a, leaf.location[i], i), key(leaf, "location", b, v, i)
                    key(leaf, "rotation_euler", a, 0, 2), key(leaf, "rotation_euler", b, e["to"][2], 2)
                elif e["do"] == "break" and kind == "window":       # the glass flies
                    for k in (-.3, 0, .3):
                        splash((x["at"][0] + k, x["at"][1] - .08, 1.5), (x["at"][0] + k * 3.4, x["at"][1] - 1.1, .1), mat("#dff1fb", .1, coat=1), 14, e["t"], .5, 7 + int(k * 10), (.02, .07))
                elif e["do"] == "hit":
                    if any(o["do"] in ("open", "down", "break", "off") and -.05 <= o["t"] - e["t"] < .3 for o in events):
                        continue                                    # it gives way: the shudder of a door that stays shut closed it again, so no kicked door ever stood open (cartoon 33, shot 3, in every scoring)
                    a = math.radians(next((o["deg"] for o in reversed(events) if o["do"] == "open" and o["t"] < e["t"]), math.degrees(leaf.rotation_euler[2])))
                    for dt, v in ((0, 0), (.04, .05), (.1, -.02), (.18, 0)):
                        key(leaf, "rotation_euler", e["t"] + dt, a + v, 2)
        return None
    kw = {**({"color": x["color"]} if x.get("color") else {}), **({"words": x["text"]} if x.get("text") and (kind in ("notice", "sign", "paper", "parcel", "phone", "clock", "truck", "printer", "thermostat", "fingers", "hand") or kind in OWN_THINGS) else {}), **({k: True for k in ("flat", "two") if x.get(k)} if kind == "bed" else {})}
    if x.get("of") in people:
        kw["color"] = people[x["of"]].c["skin"]
    made = _maker(kind)((0, 0, 0), None, (0, 0, 0), **({} if kind == "glass" and not x.get("color") else {"wine": x["color"]} if kind == "glass" else kw))
    if kind == "tv" and x.get("bare"):                              # the set itself goes, its cupboard stays where it stands
        for o in [o for o in made.children_recursive if o.parent is made and (o.location.z < .43) == (x["bare"] == "set")]:
            bpy.data.objects.remove(o)
    if kind == "fridge" and x.get("bare") == "all":                 # somebody sits where the shelves were
        for o in [o for o in made.children_recursive if o.name.startswith(("fridge shelf", "fridge food"))]:
            bpy.data.objects.remove(o)
    if x.get("fill") == "ice":
        r = random.Random(3)
        for i in range(11):
            a = i * 2.4
            box((.062, .058, .056), (math.cos(a) * .024 * (i % 4), math.sin(a) * .024 * (i % 4), .185 + .012 * (i % 5)), mat("#dff4ff", .08, coat=1), made, (r.uniform(0, 1), r.uniform(0, 1), a), .01)
    for e in events:
        if e["do"] == "swing":                                      # its own door
            leaf = next((o for o in made.children_recursive if o.name.startswith("fridge door")), None)
            if leaf:
                key(leaf, "rotation_euler", e["t"], math.radians(e["was"]), 2), key(leaf, "rotation_euler", e["t"] + e["secs"], math.radians(e["deg"]), 2)
    made.scale = (size,) * 3
    tape = _tape(made) if kind == "notice" else []
    rest = Matrix.LocRotScale(Vector(x["at"]), Euler(x.get("rot") or (0, 0, 0)), Vector((size,) * 3))
    made.matrix_basis = rest
    break_t = next((e["t"] for e in events if e["do"] == "break"), None)
    if x.get("broken"):
        break_t = -1.0
    way = next((e.get("way", 1) for e in events if e["do"] == "break"), 1)
    lo, hi = _bounds(made)
    core, split = (rest.inverted() @ ((lo + hi) / 2)), []
    core = Vector((0, 0, core.z)) if kind != "pan" else core
    bite, taken = None, x.get("left", 1)
    rows, now, pouring, taped = [], {"do": "rest", "at": x["at"], "rot": x.get("rot") or (0, 0, 0), "t": -1, "tape": x.get("taped")}, [], []
    for i in range(frames):
        s.frame_set(1 + i)
        t = i / f
        for e in events:
            if e["do"] in ("held", "rest", "worn", "fly", "with", "drive", "snap") and now["t"] < e["t"] <= t + 1e-6:
                now = dict(e, was=rows[-1] if rows else rest, off=None)
        do = now["do"]
        if do == "rest":
            m = Matrix.LocRotScale(Vector(now["at"]), Euler(now.get("rot") or (0, 0, 0)), Vector((size,) * 3))
            if kind == "pizza slice":                               # lies flat, the topping up
                m = m @ Matrix.Translation((0, 0, .015)) @ Euler((-math.pi / 2, 0, 0)).to_matrix().to_4x4()
        elif do == "worn" and "big" in now:                         # something learned that is worn: as big as whoever has it on
            q = people[now["by"]]
            on = q.head if now["on"] == "head" else q.spine
            m = on.matrix_world @ Matrix.LocRotScale(Vector((0, now["y"] * (q.c["belly"] if on is q.spine else 1), now["z"])), Euler((0, 0, 0)), Vector((now["big"],) * 3))
        elif do == "worn" and now.get("at") == "face":              # a sheet flat on it
            m = people[now["by"]].head.matrix_world @ Matrix.LocRotScale(Vector((0, -.3, .02)), Euler((-.06, 0, .12)), Vector((size * .85,) * 3))
        elif do == "worn" and now.get("at") == "mouth":             # a slice hangs out of it: the tip between the teeth, the crust down (cartoon 69, shot 3)
            m = _in_mouth(people[now["by"]], kind, size, t, now.get("roll", 0))
        elif do == "worn" and now.get("at") == "head":              # on the head, and it goes wherever that goes
            q = people[now["by"]]
            z, flip, big, tip = (.4, 0, 1.0, .1) if kind == "cone" and ROAD_CONE else ON_HEAD.get(kind, (.47, 0, 1.0, 0))
            down, wider = _between(now["slide"], t) if now.get("slide") else (0, 1)      # pulled down over the face
            m = q.head.matrix_world @ Matrix.LocRotScale(Vector((0, .02 - down * .1, z - down)), Euler((flip - tip * (1 - down * 2), 0, 0)), Vector((size * big * wider, size * big * wider, size * big * (1 + (wider - 1) * 1.5))))
        elif do == "worn":
            q = people[now["by"]]
            out, r = 0, (q.spec.get("bump") or {}).get("r", 0) if (q.spec.get("bump") or {}).get("full") else 0
            if r:                                                   # on top of the round belly, not inside it
                out = max(0, .21 * q.c["belly"] + math.sqrt(max(0, r * r - .2 ** 2)) - .262 * q.c["belly"] + .02)
            m = q.spine.matrix_world @ Matrix.LocRotScale(Vector((0, -.262 * q.c["belly"] - .02 - out, .3 + (.04 if r else 0))), Euler((.12 - (.35 if r else 0), 0, 0)), Vector((size * .78,) * 3))
        elif do == "drive":                                         # goes its own way: [t, x, y, z, tilt]...
            a, b, u = _span(now["path"], t)
            if now.get("sharp") and b[0] > a[0]:                    # falling: ever faster, and a hard stop
                u = min(1.0, max(0.0, (t - a[0]) / (b[0] - a[0])))
                u = u * u if b[3] < a[3] else 1 - (1 - u) ** 2
            q = [v + (w - v) * u for v, w in zip(a[1:], b[1:])]
            k = _between(now["sizes"], t)[0] if now.get("sizes") else 1.0
            m = Matrix.LocRotScale(Vector(q[:3]), Euler((now.get("lean", 0), q[3], now.get("yaw", 0))), Vector((size * k,) * 3))
        elif now.get("mode") in ("across", "halves"):               # held out in both hands, its long side from one to the other
            q = people[now["by"]]
            turn = Euler((0, 0, q.root.rotation_euler[2])).to_matrix().to_4x4()
            m = Matrix.Translation(_mid(q) + Vector(now.get("off_by") or (0, 0, 0))) @ turn @ ALONG[now["long"]].to_4x4() @ Matrix.Diagonal((size, size, size, 1)) @ Matrix.Translation(-core)
            if now["mode"] == "halves":
                split.append((i, [q.hand[k].matrix_world.translation.copy() for k in "RL"], turn))
        elif do == "with":                                          # dragged or pushed along
            q = paths[now["by"]]
            if now["off"] is None:
                j = min(i, len(q) - 1)
                now["off"] = Vector((now["was"].translation.x - q[j][0], now["was"].translation.y - q[j][1], now["was"].translation.z))
            j = min(i, len(q) - 1)
            m = Matrix.LocRotScale(Vector((q[j][0], q[j][1], 0)) + now["off"], now["was"].to_quaternion(), Vector((size,) * 3))
        elif do == "fly":
            u, a, z = (t - now["t"]) / now["secs"], now["was"].translation, Vector(now["to"])
            land = Vector(now["land"]) if now.get("land") else z
            if u < 1:
                q = a.lerp(z, u)
                q.z += now.get("arc", .3) * 4 * u * (1 - u)
                turn = Euler((now.get("spin", 6) * u, 0, 0))
            else:                                                   # bounces off and drops
                v = min(1.0, (t - now["t"] - now["secs"]) / .38)
                q = z.lerp(land, v)
                q.z = z.z + (land.z - z.z) * v * v + (.08 * math.sin(math.pi * v) if land != z else 0)
                turn = Euler((now.get("spin", 6) * (1 - v) + (now.get("flat", 1.57) * v), 0, .5 * v))
            m = Matrix.LocRotScale(q, turn, Vector((size,) * 3))
        else:
            q, side = people[now["by"]], now["hand"]
            if side == "both" or now.get("mode") == "up":
                turn = math.radians(now["yaw"]) if "yaw" in now else q.root.rotation_euler[2]
                at = (_mid(q) if side == "both" else q.hand[side].matrix_world @ Vector((0, 0, -.03))) + Euler((0, 0, turn)).to_matrix() @ Vector(now.get("off_by") or (0, 0, 0))
                m = Matrix.LocRotScale(at, Euler((now["tilt"], 0, 0)) if now.get("tilt") else Euler((0, 0, turn)), Vector((size,) * 3))
            else:
                at, rot = OWN_HOLDS.get(kind) or HOLDS.get(kind, ((0, -.08, -.08), (math.pi * .5, 0, 0)))
                m = q.hand[side].matrix_world.normalized() @ Matrix.LocRotScale(Vector(at), Euler(rot), Vector((size,) * 3))
            for e in events:
                if e["do"] == "aim" and e["t"] < t < e["back"]:     # the head of the hammer comes down on the thing, its face first
                    w = _smooth((t - e["t"]) / max(.01, e["at"] - e["t"])) if t < e["at"] else 1 if t < e["until"] else 1 - _smooth((t - e["until"]) / max(.01, e["back"] - e["until"]))
                    up, face = Vector(e["up"]).normalized(), Vector(e["face"]).normalized()
                    turn = Matrix((face, up.cross(face), up)).transposed().to_quaternion()
                    hold = m.translation - q.hand[side].matrix_world.translation
                    was = m.to_quaternion()
                    now_turn = was.slerp(turn, w)
                    m = Matrix.LocRotScale(q.hand[side].matrix_world.translation + now_turn @ (was.inverted() @ hold), now_turn, m.to_scale())
                if e["do"] == "over" and e["t"] < t:                # turned round in the hands: the other side up
                    m = m @ Matrix.Translation(core) @ Euler((math.pi * _smooth(min(1, (t - e["t"]) / e["secs"])), 0, 0)).to_matrix().to_4x4() @ Matrix.Translation(-core)
                if e["do"] == "unfold":                             # a folded sheet comes open
                    m = m @ Matrix.Diagonal((.5 + .5 * _smooth(max(0, min(1, (t - e["t"]) / e["secs"]))), 1, .34 + .66 * _smooth(max(0, min(1, (t - e["t"]) / e["secs"]))), 1))
                if e["do"] == "pour" and e["t"] <= t:
                    u = _smooth((t - e["t"]) / .3)
                    tip = Euler((0, e["way"] * 2.1 * u, 0)).to_matrix().to_4x4()
                    top = m.translation + Vector((0, 0, .1))
                    m = Matrix.Translation(top) @ tip @ Matrix.Translation(-top) @ m
                    if u > .5 and t < e["t"] + e["secs"] and i % 2 == 0:
                        pouring.append((t, tuple(m @ Vector((0, 0, .2))), tuple(e["to"]), e.get("color") or "#4aa3df"))
        if "was" in now and now["t"] > 0 and do in ("held", "rest", "worn") and t - now["t"] < .14:         # settles into the hand, or onto the door
            u = _smooth((t - now["t"]) / .14)
            a, z = now["was"], m
            m = Matrix.LocRotScale(a.translation.lerp(z.translation, u), a.to_quaternion().slerp(z.to_quaternion(), u), Vector((size,) * 3).lerp(z.to_scale(), u))
        for e in events:
            if e["do"] == "hit" and 0 <= t - e["t"] < .4:
                u = t - e["t"]
                m = Matrix.Translation(Vector((e.get("way", 1) * .05 * math.exp(-u * 8), 0, 0))) @ m @ Euler((0, e.get("way", 1) * .22 * math.exp(-u * 9) * math.sin(u * 34), 0)).to_matrix().to_4x4()
        left = next((e["left"] for e in reversed(events) if e["do"] == "bite" and e["t"] <= t), 1)      # how much of it isn't eaten yet
        for e in events:
            if e["do"] == "bite" and "mouth" in e and bite is None and e["t"] <= t:
                bite = m.inverted() @ people[e["mouth"]].mouth.matrix_world.translation
        real = any("mouth" in e for e in events if e["do"] == "bite") or "left" in x
        m = m @ Matrix.Diagonal((*[max(.0001, left)] * 3, 1)) if left < 1 and not real else m
        m = m @ Matrix.Diagonal((1.22, 1.22, .42, 1)) if x.get("squashed") else m      # somebody, or a couch, was on it
        gone = next((e["t"] for e in events if e["do"] == "appear"), 0) > t      # a hole that isn't there before the blow
        m = m @ Matrix.Diagonal((.0001, .0001, .0001, 1)) if gone else m
        taped.append(bool(now.get("tape")) or do == "worn" and now.get("at") != "head")
        rows.append(m)
    for e in events:
        if e["do"] == "appear":                                     # bits of the wall burst off
            made.matrix_basis = rest
            _pieces(made, kind, e["t"], n, e.get("way", 1), seed)
    split_t = next((e["t"] for e in events if e["do"] == "split"), None)
    if split_t is not None:
        in_two(made, core, rows, split_t, n, seed, kind)
        return made
    if any(e["do"] == "snap" for e in events) or kind in SNAPS and x.get("broken"):
        snapped(made, kind, core, rows, split, size, rest if x.get("broken") and not split else None, n)
        return made
    if x.get("tipped") or any(e["do"] == "tip" for e in events):
        t0 = next((e["t"] for e in events if e["do"] == "tip"), -1)
        way = next((e.get("way", way) for e in events if e["do"] == "tip"), way)
        corners = [Vector(v) for o in (made, *made.children_recursive) if o.type == "MESH" for v in (made.matrix_world.inverted() @ o.matrix_world @ Vector(q) for q in o.bound_box)]
        lo, hi = [min((v[k] for v in corners), default=0) for k in range(3)], [max((v[k] for v in corners), default=0) for k in range(3)]
        tall = hi[2] - lo[2] > .5 and hi[2] - lo[2] > .75 * (hi[0] - lo[0])      # over onto its side, about its bottom edge; what is low and wide only leans
        front = way == "front"                                     # towards us
        tall = tall or front and .35 < hi[2] - lo[2] > 1.5 * (hi[1] - lo[1])      # a suitcase falls flat on its face
        leans = (lambda v: Euler((v, 0, 0))) if front else (lambda v: Euler((0, way * v, 0)))
        edge = Matrix.Translation((0, lo[1], lo[2]) if front else (hi[0] if way > 0 else lo[0], 0, lo[2]))
        for i in range(frames):
            s = i / f - t0
            if tall:
                u = 1 if t0 < 0 else min(1, max(0, s) / .5) ** 2.2
                u -= .05 * math.sin(math.pi * min(1, (s - .5) / .2)) if t0 >= 0 and s > .5 else 0
                rows[i] = rows[i] @ edge @ leans(1.54 * u).to_matrix().to_4x4() @ edge.inverted()
            else:
                rows[i] = rows[i] @ leans(.16 * (_smooth(s / .3) if t0 >= 0 else 1)).to_matrix().to_4x4()
    if break_t is not None:
        at = rows[min(frames - 1, max(0, round(break_t * f)))]
        made.matrix_basis = at
        _pieces(made, kind, break_t, n, way, seed)
        if kind == "chair":
            ruin = wreck(at.translation, at.to_euler(), size, break_t, n)
            if break_t <= 0:                                        # what there is to see of it from the start
                made.scale = (.0001,) * 3
                return ruin
        gone = kind in FRAGILE or kind == "chair"
        if not gone and kind not in CRACKS and not any(e["do"] in ("held", "worn", "with", "drive", "fly") and e["t"] >= break_t for e in events):
            shatter(made, rows, break_t, n, seed)
            gone = True
        hurt = None if gone else _damage(made, kind, seed)
        k = max(1, 1 + round(break_t * f))
        for o, before, after in ((made, 1, .0001 if gone else 1), (hurt, .0001, 1)):
            if o is None:
                continue
            if o is hurt:
                for frame, v in ((1, after if k <= 1 else before), (max(1, k - 1), after if k <= 1 else before), (k, after)):
                    o.scale = (v,) * 3
                    o.keyframe_insert("scale", frame=frame)
        if gone:
            rows = [m if i / f < break_t else Matrix.LocRotScale(m.translation, m.to_quaternion(), Vector((.0001,) * 3)) for i, m in enumerate(rows)]
    for i, m in enumerate(rows):
        made.location, made.rotation_euler, made.scale = m.translation, m.to_euler("XYZ", made.rotation_euler), m.to_scale()
        for w in ("location", "rotation_euler", "scale"):
            made.keyframe_insert(w, frame=1 + i)
        for o in tape:
            o.scale = (1 if taped[i] else .0001,) * 3
            o.keyframe_insert("scale", frame=1 + i)
    if taken < 1 or any("mouth" in e for e in events if e["do"] == "bite"):
        eaten(made, kind, kw, rows, [(-1, taken)] + [(e["t"], e["left"]) for e in events if e["do"] == "bite"], bite)
    dial = next((e for e in events if e["do"] == "reads"), None)
    if dial:                                                        # a dial: the old number until then, the new one after it
        k = max(2, 1 + round(dial["t"] * f))
        new = _maker(kind)((0, 0, 0), None, (0, 0, 0), **{**kw, "words": dial.get("text") or ""})
        new["jv"] = f"thing {kind}"
        for i, m in enumerate(rows):
            there = 1 + i >= k
            new.location, new.rotation_euler, new.scale = m.translation, m.to_euler("XYZ", new.rotation_euler), m.to_scale() if there else (.0001,) * 3
            made.scale = (.0001,) * 3 if there else m.to_scale()
            for w in ("location", "rotation_euler", "scale"):
                new.keyframe_insert(w, frame=1 + i)
            made.keyframe_insert("scale", frame=1 + i)
    for color in {q[3] for q in pouring}:
        stream([q[:3] for q in pouring if q[3] == color], color, n)
    return made


# how a thing sits on a head: how high its own origin is, turned over, how big, tipped back so the face stays free
ON_HEAD = {"bucket": (.72, math.pi, 2.0, .2), "pan": (.53, math.pi, 1.5, .1), "cone": (-.1, 0, 1.0, -.3), "boxes": (.44, 0, .6, 0), "vase": (.74, math.pi, 1.7, .15), "parcel": (.46, 0, .8, 0),
           "cake": (.44, 0, 1.2, 0), "pizza": (.47, 0, 1.0, .1), "cat": (.45, 0, .7, 0), "duck": (.45, 0, 1.0, 0)}


def _tape(e):
    out = []
    for x in (-1, 1):
        out.append(box((.17, .006, .055), (x * .25, -.014, .17), mat("#f3c21a", .5), e, (0, x * .7, 0), .002))
    return out


def _mid(p):
    return (p.hand["L"].matrix_world.translation + p.hand["R"].matrix_world.translation) / 2


def snore(x, y, z, n):
    """Zzz over somebody who sleeps where they sit."""
    for k in range(int(n / .9) + 2):
        o, t = text("Z", .11 + .05 * (k % 3), (x, y, z), mat("#ffffff", .6, glow=.6)), (k - 1) * .9
        key(o, "scale", max(0, t - .01), (.01,) * 3), key(o, "scale", max(0, t + .3), (1,) * 3), key(o, "scale", max(.01, t + 1.7), (.01,) * 3)
        key(o, "location", max(0, t), (x, y, z)), key(o, "location", max(.01, t + 1.8), (x + .3, y, z + .7))


def _is(o, name):
    """Gives a thing its name, so the rehearsal can tell what stands in front of what."""
    if o is not None:
        o["jv"] = name
    return o


def _named(o, name):
    o.name = name
    return o


def _name(o):
    """What an object the camera hit belongs to: "prop couch", "thing phone", "held gus hammer", "who wife", or "" for the room."""
    while o is not None:
        if "jv" in o:
            return o["jv"]
        o = o.parent
    return ""


def related(c, p, people, things, shot):
    """How far off a relationship is, in metres: 0 when one really is on, in, under or against the other. Notes in c who sticks through the ceiling."""
    bpy.context.view_layer.update()
    other, thing, at = people.get(c["what"]), things.get(c["what"]), lambda o: o.matrix_world.translation      # noqa: E731
    top = p.head.matrix_world @ Vector((0, 0, .45))
    if c["rel"] in ("above", "on", "near") and any(o.get("jv") == "floor" for o in bpy.context.scene.objects) and top.z > 3.12 and shot["set"] not in ("street", "rooftop") and bpy.context.scene.objects.get("ceiling"):
        c["high"] = round(top.z - 3, 2)
    same = [o["jv"] for o in bpy.context.scene.objects if "jv" in o and o["jv"].split(" ", 1)[-1] == c["what"] and o["jv"].split(" ", 1)[0] in ("prop", "thing")] if not other else []
    if len(same) > 1:
        c["double"] = c["what"]
    if c["rel"] == "seen":
        return 0.0
    if c["rel"] == "worn":
        return 0.0 if any(o.get("wound") for o in p.root.children_recursive) else 9.0
    if c["rel"] == "through":
        return max(0.0, at(p.hips).z - .2)
    if c["rel"] == "grips":
        foot = min((_part(other, "ankle " + s) for s in "LR"), key=lambda q: (q - _part(p, "hand R")).length)
        return max(0.0, max((_part(p, "hand " + s) - foot).length for s in "LR") - .09)
    if other:
        away = math.hypot(at(p.hips).x - at(other.hips).x, at(p.hips).y - at(other.hips).y)
        if c["rel"] == "above":
            return max(0.0, away - .3) + max(0.0, at(other.head).z + .1 - at(p.head).z)
        return max(0.0, (at(p.spine) - at(other.spine)).length - .75)
    if thing is None:                                               # part of the room
        return 0.0
    lo, hi = _bounds(thing)
    hip = at(p.hips)
    out = math.hypot(max(lo.x - hip.x, 0, hip.x - hi.x), max(lo.y - hip.y, 0, hip.y - hi.y))
    if c["rel"] == "in":
        return math.hypot(max(lo.x - hip.x, 0, hip.x - hi.x), max(lo.z - hip.z, 0, hip.z - hi.z)) + max(0.0, abs(hip.y - lo.y) - .25)
    if c["rel"] == "under":
        return out + max(0.0, hip.z - (lo.z + hi.z) / 2) + max(0.0, lo.z - top.z - .3 if c.get("hands") else lo.z - max(top.z, hip.z) - .35)
    legs = min(at(p.shin[s]).z for s in "LR") - .3 * p.c["height"]
    low = min(hip.z - .12 * p.c["height"], hip.z) if c["rel"] == "on" else hip.z      # sitting: the hips are on it; standing: the feet are
    return out + (0.0 if lo.z - .05 < low < hi.z + .25 or abs(legs - hi.z) < .2 else min(abs(low - hi.z), abs(legs - hi.z)))


def touching(shot, people, objects, n):
    """Did it really happen? For every moment something has to be touched: how far the hand or foot is from it, and whether the camera sees that spot
    [{"t", "who", "what", "gap": metres, "in": 0/1, "free": 0/1, "size": how big the action is in the picture}]."""
    from bpy_extras.object_utils import world_to_camera_view as view
    s, cam, out = bpy.context.scene, bpy.context.scene.camera, []
    for c in shot.get("contacts") or []:
        s.frame_set(max(1, min(s.frame_end, 1 + round(c["t"] * fps()))))
        p = people.get(c["who"])
        if not p:
            out.append(dict(c, gap=9.0, free=0, size=0.0, **{"in": 0}))
            continue
        limbs = [p.head.matrix_world.translation.copy()] if c["with"] == "seat" else [p.shin["L" if c["with"][-1] == "L" else "R"].matrix_world @ Vector((0, -.12, -.26))] if c["with"].startswith("foot") else [p.hand[k].matrix_world @ Vector((0, 0, -.03)) for k in ("LR" if c["with"] == "both" else c["with"])]
        if c.get("on") in people:                                   # somebody who moves
            to = people[c["on"]].root.matrix_world @ Vector((0, 0, 1.0))
            q = min(limbs, key=lambda q: math.hypot(q.x - to.x, q.y - to.y))
            gap = math.hypot(q.x - to.x, q.y - to.y) - .24 - c.get("tool", 0)
            off = [to.x - q.x, to.y - q.y, 0]
            skull = people[c["on"]].head.matrix_world                # who sits or leans has their head somewhere else than over their feet: a hand on his forehead was "17 cm away" (scoreboard 4, cartoon 33, shots 18 and 19)
            gap = min(gap, min((q - skull @ Vector((0, 0, .2))).length for q in limbs) - .28 * skull.to_scale().x - c.get("tool", 0))
        elif c.get("body"):                                         # a spot on their own body
            to = p.root.matrix_world @ Vector(c["body"])
            q = min(limbs, key=lambda q: (q - to).length)
            gap, off = (q - to).length, None
        elif c.get("own"):                                          # nothing to reach for: it only has to be seen
            gap, off = 0.0, None
        else:
            to = Vector(c["at"])
            q = min(limbs, key=lambda q: (q - to).length)
            gap, off = (q - to).length - c.get("tool", 0), list(to - q)
        if c.get("rel"):
            c = dict(c)
            gap = related(c, p, people, {o["jv"].split(" ", 1)[-1]: o for o in objects or [] if o is not None and o.get("jv")}, shot)
        spot = sum(limbs, Vector()) / len(limbs)
        q, eye = view(s, cam, spot), cam.matrix_world.translation
        near, graph = [spot + Vector(o) for o in ((0, 0, 0), (.2, 0, 0), (-.2, 0, 0), (0, 0, .2))], bpy.context.evaluated_depsgraph_get()
        hit = all(s.ray_cast(graph, eye, (v - eye).normalized(), distance=max(.01, (v - eye).length - .3))[0] for v in near)       # a hand half behind a body still shows
        if c.get("jolt") is not None and c.get("on") in people:     # does whoever gets it show it?
            head = people[c["on"]].head
            was, most = view(s, cam, head.matrix_world.translation), 0.0
            for dt in (.12, .22, .33):
                s.frame_set(max(1, min(s.frame_end, 1 + round((c["t"] + dt) * fps()))))
                now = view(s, cam, head.matrix_world.translation)
                most = max(most, math.hypot((now.x - was.x) * .5625, now.y - was.y))
            c = dict(c, jolt=round(most, 3))
            s.frame_set(max(1, min(s.frame_end, 1 + round(c["t"] * fps()))))
        a, b = view(s, cam, spot + Vector((0, 0, .3))), view(s, cam, spot - Vector((0, 0, .3)))
        out.append(dict(c, gap=round(max(0.0, gap), 3), row=round(1 - q.y, 3), off=off and [round(v * max(0.0, gap) / max(1e-6, math.hypot(*off)), 3) for v in off], free=0 if hit else 1, size=round(abs(a.y - b.y), 3), **{"in": int(q.z > 0 and .02 < q.x < .98 and .05 < q.y < .97)}))
    return out


# ------------------------------------------------------------------------------------------ camera
def camera(spec, people, n, W, H):
    c = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", c)
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o
    on = spec.get("on")
    if isinstance(on, (list, tuple)):
        base, h = Vector(on), 0
        if spec.get("shot") in ("two", "wide", "medium", "low", "high", "down"):       # a point on the floor to stand people around
            base, h = Vector((on[0], on[1], spec.get("level", 0))), 1
    else:
        p = people.get(on) or next(iter(people.values()), None)
        base = Vector((*getattr(p, "home", p.root.location[:2]), 0)) if p else Vector((0, 0, 0))
        h = p.c["height"] if p else 1
        base.z += spec.get("level", 0) - getattr(p, "low", 0)                             # somebody lying down: the camera comes down too
    dist, height, aim, lens = {"wide": (4.0, 1.5, .85, 30), "medium": (2.45, 1.2, .98, 36), "close": (1.75, 1.42, 1.33, 42),
                               "low": (2.2, .35, 1.0, 28), "high": (3.0, 2.7, .8, 30), "two": (3.4, 1.3, .92, 34), "far": (9.0, 2.1, 1.6, 32), "house": (8.2, .3, -.95, 36), "down": (2.75, 2.05, .02, 32), "sky": (9.5, 7.5, .3, 34), "thing": (1.35, .75, 0, 42), "screen": (1.3, .5, 0, 42), "face": (1.2, 1.4, 1.36, 47), "shoulder": (2.4, 1.5, 1.2, 36), "top": (1.75, 2.72, .75, 26), "act": (1.0, .28, 0, 34)}[spec.get("shot", "medium")]
    a, dist = math.radians(spec.get("angle", 0)), dist * spec.get("back", 1)
    if spec.get("shot") == "sky":
        height *= spec.get("back", 1)
    target = base + Vector((spec.get("side", 0), 0, aim * (h or 1) + spec.get("up", 0)))      # up: room for a sign held high; side: for a page
    pos = base + Vector((math.sin(a) * dist + spec.get("side", 0), -math.cos(a) * dist, height + spec.get("above", 0)))
    pos.z = max(pos.z, spec.get("level", 0) + spec.get("over", 0))                        # never inside a heap of paper
    past = people.get(spec.get("past"))
    if spec.get("shot") == "shoulder" and past:                    # from behind one of them, at the face of the other
        a0, b0 = Vector((*past.root.location[:2], 0)), Vector((*base[:2], 0))
        way = (a0 - b0).normalized()
        off = Vector((-way.y, way.x, 0)) * (1 if way.x < 0 else -1)          # the side the room is open to
        pos = a0 + way * 1.15 + off * .78 + Vector((0, 0, 1.55 * past.c["height"]))
        target = b0 + way * .12 + off * .04 + Vector((0, 0, 1.17 * h))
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
    elif move == "still":
        end = pos.copy()
    elif move == "slide":
        end = pos + Vector((.35, 0, 0))
    runner = people.get(spec.get("along") or on) if spec.get("along") or isinstance(on, str) else None
    if move in ("track", "pan", "tilt", "arc") or spec.get("hand"):
        frames, home = max(2, round(n * fps())), getattr(runner, "home", None) or (base.x, base.y)
        to = spec.get("to")
        if move == "pan":
            q = people.get(to) if isinstance(to, str) else None
            to = Vector((*q.root.location[:2], q.ground + aim * q.c["height"])) if q else Vector(to) if to else target + Vector((.8, 0, 0))
        for i in range(frames + 1):
            t = i / frames
            q, tt = pos.lerp(end, t), target.copy()
            if move == "track" and runner:                         # beside them all the way
                x, y = runner.path[max(0, min(len(runner.path) - 1, i - 1))][:2]
                d = Vector((x - home[0], y - home[1], 0))
                q, tt = pos + d, target + d
            elif move == "pan":
                u = _smooth((t - .3) / .32)
                tt = target.lerp(to, u)
                q = pos + Vector(((to.x - target.x) * .55 * u, 0, 0))
            elif move == "tilt":                                   # from the floor up to the face
                u = _smooth(t / .7)
                tt = target.lerp(Vector((target.x, target.y, max(.1, target.z - .85))), 1 - u)
            elif move == "arc":
                around = pos - target
                turn = (t - .5) * .55
                q = target + Vector((around.x * math.cos(turn) - around.y * math.sin(turn), around.x * math.sin(turn) + around.y * math.cos(turn), around.z))
            if spec.get("hand"):
                k = spec["hand"] * dist
                s2 = i / fps()
                q = q + Vector((k * math.sin(s2 * 5.1 + 1), 0, k * .8 * math.sin(s2 * 6.7)))
            key(o, "location", i / fps(), q), key(o, "rotation_euler", i / fps(), (tt - q).to_track_quat("-Z", "Y").to_euler())
        return o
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
    return o


# ------------------------------------------------------------------------------------------ one shot
def build(shot, job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear(), SHAPES.clear(), ROAD_CONE.clear()
    ROAD_CONE.extend([1] if shot.get("road_cone") else [])
    s = bpy.context.scene
    s.render.fps = int(job.get("fps", 30))
    n = float(shot["seconds"])
    s.frame_start, s.frame_end = 1, max(1, round(n * s.render.fps))
    who = learn(shot)
    leaf = hallway(shot, shot["wall"]) if shot.get("wall") else (OWN_PLACES.get(shot["set"]) or SETS[shot["set"]])(shot) and None
    if shot.get("overhead"):
        overhead(shot, shot["overhead"])
    furniture = list(s.objects)
    people, looks, loose = {}, [], []
    paths = {c["who"]: _walked(c, n) for c in shot.get("cast") or []}      # where everybody is, for whoever touches them
    for c in shot.get("cast") or []:
        if c["who"] in who:
            c = dict(c, look=dict(who[c["who"]]["look"], hood=False, brow_out=0, head=(1, 1, 1), brows=None), wears=who[c["who"]])
        p = people[c["who"]] = Person(c)
        _is(p.root, "who " + c["who"])
        p.mood(_face("cry" if (c.get("body") or {}).get("sob") else c.get("does"), c.get("mood", "neutral")))
        talks, turns = c.get("talks") or c.get("does") in ("eat", "laugh"), c["then"][1] if c.get("then") and c.get("does") != "sleep" else n
        fun = c.get("laughs") or c.get("does") in LAUGHS
        joke = (0, c["then"][1] if c.get("then") and (c.get("next") or [""])[0] not in LAUGHS else n) if fun else (c["next"][1], n) if c.get("next") and c["next"][0] in LAUGHS else None
        if talks and not (joke and joke[0] == 0):
            p.talk(0, turns, 7)                                    # with the face they have by then, not the one that comes later
        if turns < n:
            p.mood(_face((c.get("next") or [c.get("does")])[0], c["then"][0]), c["then"][1])
        elif c.get("next") and c["next"][0] in FACES:
            p.mood(_face(c["next"][0], c.get("mood", "neutral")), c["next"][1])
            if c.get("talks") or talks and not c.get("next"):
                p.talk(turns + .15, n, 8)
        if c.get("does") == "sleep" and not c.get("awake"):
            for side in "LR":
                key(p.eye[side], "scale", 0, .06, 2)
        else:
            if not (c.get("beats") or {}).get("asleep"):
                p.blink(n, len(people))
        if joke:
            p.laugh(*joke, n)
        sideways = abs(math.sin(math.radians(c.get("turn", 0)))) > .5
        room = (8.0 if c.get("far") else 2.2) if shot["set"] == "street" and sideways else 1.7 if sideways else .9
        room = 0.0 if c.get("stays") else room                      # on a treadmill or a stage: on the spot
        cold = (c.get("body") or {}).get("shiver", 0)
        if cold:                                                    # shoulders up to the ears, the head between them
            for side in "LR":
                p.arm[side].location[2] += .035 * cold
            p.neck.location[2] -= .03 * cold
            if not talks:                                           # teeth chatter
                t = max(0, turns + .15 if turns < n else 0)
                while t < n:
                    p.lips(t, .062, .03), p.lips(t + .066, .062, .052)
                    t += .133
        for t in perform(p, c, n, len(people) + int(shot.get("seed", 0)), shot["set"] == "space", room):
            for side in "LR":                                      # eyes blink when they jump somewhere else
                z = p.eye[side].scale[2]
                key(p.eye[side], "scale", max(0, t - .04), z, 2), key(p.eye[side], "scale", t + .05, z * .15, 2), key(p.eye[side], "scale", t + .13, z, 2)
        if c.get("body"):
            bodily(p, c, n, len(people))
        if c.get("chews"):
            chews(p, c["chews"], n)
        for item, side in (c.get("holds") or {}).items():
            made = None
            if item == "megaphone" and "announce" not in (c.get("does"), (c.get("next") or [""])[0]):      # hanging from the hand: the face stays free
                _is(THINGS[item]((0, -.03, -.1), p.hand["L" if side == "both" else side], (math.pi * .5, 0, 0)), f"held {c['who']} {item}")
                continue
            at, rot = OWN_HOLDS.get(item) or HOLDS[item]
            if item in ("pizza", "cookie") and c.get("does") == "raise":                           # its top to the camera
                at, rot = (0, at[1] * .3, -.2), (-math.pi * .5, 0, 0)
            if item in ("pizza", "cookie") and c.get("does") in ("hold", "sit"):                   # flat in the hand it's only an edge
                rot = (3.27 if c["does"] == "hold" else 3.67, 0, 0)
            if c.get("does") == "raise" and item not in ("pizza", "cookie", "slipper", "pan", "bucket"):      # the hand is upside down up there
                at, rot = (0, 0, min(at[1], -.1) - .06), (math.pi, 0, 0)
            elif c.get("does") == "call" or c.get("phone") and item == "phone":                      # flat to the camera, so it reads as a phone
                rot = (0, 0, 0)
            if item == "suitcase" and side != "both":          # hangs by its handle beside the leg, its broad side out: it stuck through her knees like a plank (scoreboard 12, cartoon 38, shot 28)
                at, rot = (.07 if side == "L" else -.07, -.02, -.07), (0, 0, math.pi / 2)
            kw = {"words": c["text"]} if c.get("text") and (item in ("sign", "paper", "parcel", "notice") or item in OWN_THINGS) else {}
            if c.get("does") in ("type", "eat") and item in ("phone", "paper") and not c.get("phone"):
                rot = (math.pi * .75, 0, 0)
            if item == "megaphone":                            # at the mouth, wherever the head turns
                _is(THINGS[item](at, p.head), f"held {c['who']} {item}")
            elif side == "both":                                 # carried in front of the belly
                _is(_maker(item)((0, -.5, .2), p.spine, **kw), f"held {c['who']} {item}")
            else:
                made = _is(_maker(item)(at, p.hand[side], rot, **kw), f"held {c['who']} {item}")
                if item == "cake" and "eat" in (c.get("does"), (c.get("next") or [""])[0]):      # a whole one at the mouth hides the face
                    made.scale = (.5,) * 3
                if item == "clock":                                # as big as a face it would hide one
                    made.scale = (.62,) * 3
                if item == "money" and c.get("rich"):              # all she has is a wad, not one bill (cartoon 38, shot 30)
                    made.scale = (2.1, 2.1, 5)
                if p.grab is not None or p.lets_go is not None:
                    loose.append((p, item, made, kw))
        if c.get("cream"):                                     # a cake went in this face: the eyes stay free
            r, white, pink = random.Random(5), mat("#fff6ea", .5, coat=.3), mat("#f59ab5", .5, coat=.3)
            for k, (x, z) in enumerate(((0, .03), (-.09, .06), (.09, .05), (-.15, .13), (.15, .12), (-.05, .1), (.06, .1), (0, .2), (-.12, .34), (.05, .38), (.13, .33), (-.03, .36))):
                deep = -.2 + abs(x) * .55 + max(0, z - .2) * .3 - (.045 if .15 < z < .25 else 0)
                ball((r.uniform(.035, .055), r.uniform(.02, .035), r.uniform(.025, .04)), (x, deep, z), pink if k % 4 == 3 else white, p.head)
        if c.get("mess"):
            r, m = random.Random(9), mat("#f7f5ef" if c.get("dusty") else "#211e1d" if c.get("soot") else "#fbe3ea" if c.get("cream") else shot.get("tint", "#e8702c"), .5, coat=.2)       # frosting after a cake (cartoon 45 had orange stains), else sauce; dark red looked like blood
            for _ in range(int(16 * c["mess"])):
                a, z = r.uniform(-1.1, 1.1), r.uniform(.05, .45)
                k = .25 - z * .11
                ball((r.uniform(.015, .05), .008, r.uniform(.015, .055)), (math.sin(a) * k, -math.cos(a) * k, z), m, p.spine, (0, 0, a))
            if c.get("dusty"):                                      # all over: shoulders, sleeves, hair, and a little cloud where the hand wipes
                for _ in range(46):
                    a, z = r.uniform(-1.35, 1.35), r.uniform(.12, .6)
                    k = .262 - z * .11
                    ball((r.uniform(.02, .06), .01, r.uniform(.015, .05)), (math.sin(a) * k, -math.cos(a) * k, z), m, p.spine, (0, 0, a))
                for _ in range(16):
                    a, b = r.uniform(-1.4, 1.4), r.uniform(.33, .46)
                    ball((r.uniform(.03, .06), .03, r.uniform(.02, .035)), (math.sin(a) * .2, -math.cos(a) * .19, b), m, p.head)
            if c.get("soot") or c.get("dusty"):                     # on the face as well, beside the eyes and the mouth
                for x, z, w in SOOT_AT:
                    ball((w, .012, w * .6), (x, -math.sqrt(max(.01, .047 - x * x - (z - .19) ** 2 * .6)), z), m, p.head, (0, 0, x * 3))
    leave(loose, n, shot.get("throws") or {})
    for c in shot.get("cast") or []:                               # first who is only moved, so whoever moves them can follow
        p, frames = people[c["who"]], max(2, round(n * fps()) + 1)
        if c.get("shift"):
            nudge(p, c["shift"], n, c.get("reel"))
        if not paths[c["who"]]:
            paths[c["who"]] = []
            for i in range(frames):
                s.frame_set(1 + i)
                paths[c["who"]].append((p.root.location[0], p.root.location[1], p.root.rotation_euler[2]))
    held = {k[1]["j"] for c in shot.get("cast") or [] for side in "LR" for k in (c.get("beats") or {}).get(side) or [] if isinstance(k[1], dict) and "j" in k[1]}
    paths["joints"] = {}
    for c in bound(shot.get("cast") or []):
        if (c.get("beats") or {}).get("ride"):
            mounted(people[c["who"]], c["beats"]["ride"], people, n)
        if c.get("beats"):
            choreograph(people[c["who"]], c, n, paths)
            if c["who"] in held:
                paths["joints"][c["who"]] = recorded(people[c["who"]], n)
            if c["beats"].get("asleep"):
                a, down = c["beats"]["seat"]["at"], c["beats"]["seat"]["t"]
                for side in "LR":
                    if down:
                        key(people[c["who"]].eye[side], "scale", down + .3, 1, 2)
                    key(people[c["who"]].eye[side], "scale", down + .45 if down else 0, .06, 2)
                snore(a[0], a[1] - .25, a[2] + 1.25, n)
        elif c["who"] in held:
            paths["joints"][c["who"]] = recorded(people[c["who"]], n)
    for c in shot.get("cast") or []:                                # eyes squeezed shut, and they stay shut (aimed.py)
        for side in "LR" if c.get("eyes_shut") else ():
            shut = min(.3, n * .2)
            for i in range(round(shut * fps()), round(n * fps()) + 2):      # every frame: a blink in between would open them
                key(people[c["who"]].eye[side], "scale", i / fps(), .06, 2)
        if c.get("winks"):                                          # the eye nearest to us shuts hard, the other one is wide open
            a, b = (round(v * fps()) for v in c["winks"])
            near = "R" if (c.get("turn") or 0) >= 0 else "L"
            for side in "LR":
                e = people[c["who"]].eye[side]
                for i in range(a, b + 1):
                    key(e, "scale", i / fps(), .05 if side == near else 1.05, 2)
                key(e, "scale", (b + 2) / fps(), .8, 2)
    objects = [_is(act_out(x, people, paths, n, leaf), "thing " + x["kind"]) for x in shot.get("objects") or []]
    for x in shot.get("decks") or []:
        rest = []
        if x.get("pit"):
            bpy.context.view_layer.update()
            fell = loose_in(x["pit"], [o for o in furniture if o.name in s.objects])
            rest = [pit(shot, x["pit"]), *fell]
        deck(x, people, {q["kind"]: o for q, o in zip(shot.get("objects") or [], objects)}, rest, n)
    if shot.get("shower"):
        shower(shot["shower"], n)
    if shot.get("ceiling_sags"):
        sagging(n, shot["ceiling_sags"])
    if shot.get("wall_crack"):
        wall_crack(**shot["wall_crack"])
    for x in shot.get("blasts") or []:
        if x.get("dust"):
            dust(x["at"], x["dust"], x["t"])
        elif x.get("wet"):
            burst(x["at"], x["t"], n)
        else:
            blast(x["at"], x["t"], n)
    for x in shot.get("stars") or []:
        stars(people[x["who"]], x["t"], n)
    if shot.get("hearts"):
        hearts(shot["hearts"]["at"], shot["hearts"]["t"], n)
    s.frame_set(1)
    wine = mat(shot.get("tint", "#8c1026"), .25, coat=.6)
    for x in shot.get("props") or []:
        k = x["kind"]
        kw = {"color": x["color"]} if x.get("color") else {}
        if k in THINGS or k in OWN_THINGS:
            if (k in ("sign", "truck", "paper", "screen", "printer", "beam", "dog", "clock", "phone", "parcel") or k in OWN_THINGS) and x.get("text"):
                kw["words"] = x["text"]
            if k == "bed":
                kw["flat"] = bool(x.get("flat"))
            if k == "printer":
                kw["toss"] = x.get("toss", 1)
            if k == "pizza boxes":
                kw["size"] = x.get("size", 1)
            if x.get("face") in people:                             # in somebody's mouth: it goes where the head goes
                kw["parent"] = people[x["face"]].head
            e = _maker(k)(x["at"], rot=tuple(x.get("rot", (0, 0, 0))), **({a: v for a, v in kw.items() if k != "glass" or a == "parent"}))
            _is(e, "prop " + k)
            if x.get("pole"):                                       # a street clock on its post
                tube(.045, x["at"][2], (x["at"][0], x["at"][1] + .03, x["at"][2] / 2), mat("#2f3440", .5))
            e.scale = (x.get("size", 1) if k not in ("screen", "pizza boxes") else 1,) * 3
            if x.get("drives"):
                key(e, "location", 0, (x["at"][0] + x["drives"], x["at"][1], x["at"][2])), key(e, "location", min(n, .8), tuple(x["at"]))
            for t in x.get("hit") or []:                            # somebody's foot or hand just landed on it
                way = x.get("hit_way", 1)
                for dt, a in ((0, 0), (.05, .3), (.16, -.14), (.27, .08), (.38, 0)):
                    key(e, "rotation_euler", t + dt, way * a, 1), key(e, "location", t + dt, x["at"][0] + way * max(0, a) * .35, 0)
            if x.get("pops"):
                z = x["at"][2]
                for t, dz in ((0, -.16), (.25, -.16), (.4, .3), (.5, .36), (.6, .3), (.75, -.03), (n + .1, -.03)):
                    key(e, "location", t, (x["at"][0], x["at"][1], z + dz))
            if x.get("escapes"):                                    # jumps up and out through the window, tumbling
                (a, b, z), t0 = x["at"], min(.35, n * .2)
                for t, at in ((0, (a, b, z)), (t0, (a, b, z)), (t0 + .22, (a + .1, b + .25, z + .75)), (t0 + .55, (1.25, 2.0, 1.72)), (t0 + 1.0, (1.5, 5.5, 2.5)), (t0 + 1.5, (1.9, 11, 1.0))):
                    key(e, "location", t, at)
                swing(e, 0, [(t0, 0), (t0 + .22, -.5), (t0 + 1.5, -7.5)])
            if x.get("drops"):
                key(e, "location", 0, (x["at"][0], x["at"][1], x["at"][2] + 2.2)), key(e, "location", min(n, .3), tuple(x["at"]))
        elif k == "paint":
            pass                                               # town() and space() paint it on their roofs and globe
        elif k == "stain":
            stain(x["at"], x.get("r", .2), mat(x["color"], .25, coat=.6) if x.get("color") else wine, start=x.get("start", 0), rot=tuple(x.get("rot", (0, 0, 0))))
        elif k == "splash":
            splash(x["at"], x["to"], mat(x["color"], .1, coat=1) if x.get("color") else wine, start=x.get("start", 0), last=x.get("last", .5), n=x.get("n", 26), up=x.get("up", .38), size=(.009, .022) if x.get("fine") else (.03, .085) if x.get("fat") else (.012, .04))
        elif k == "smoke":
            smoke(x["at"], x.get("size", 1), n, x.get("seed", 1), x.get("color") or "#8b8892")
        elif k == "flood":
            flood(.16 * x.get("size", 1), x.get("color") or "#4aa3df", n, .16 * x.get("before", 0),
                  wide={"town": (70, 70), "street": (40, 19)}.get(shot["set"], (14, 9)))
        elif k == "papers":
            wide, count = {"town": ((16, 16, 0, 3), 9000), "street": ((13, 9, 0, -1.2), 7500)}.get(shot["set"], ((6.0, 5.4, .2, -.7), 2600))
            papers(.36 * x.get("size", 1), n, .36 * x.get("before", 0), x.get("seed", 6), wide, count, x.get("color") or "")
        elif k == "ducks":
            place = {"town": (13, 12, 0, 6), "street": (7, 5.5, 0, -.6), "bathroom": (5.2, 3.6, .2, -.2)}.get(shot["set"], (5.4, 3.8, .3, -.3))
            ducks((0, 0, 0), x.get("size", 1), n, place, x.get("seed", 4))
        elif k == "jet":
            gush(x["at"], x["to"], x.get("color") or "#4aa3df", n, x.get("size", 1)) if x.get("to") else jet(x["at"], x.get("color") or "#4aa3df", n, x.get("size", 1))
        elif k == "crowd":
            PARTY[:] = [1] if shot.get("party") else []
            crowd(x["at"], looks, seed=2 + len(looks), n=n, quiet=x.get("quiet"), **{k: x[k] for k in ("ring", "press", "comes", "cold", "open", "out", "far") if x.get(k)}, seen=math.radians((shot.get("camera") or {}).get("angle") or 0))           # everybody in their own colour: one for all looked undressed
        elif k == "line":
            crowd(x["at"], [], seed=5, n=n, line=True)
        elif k == "fire":
            fire(x["at"], x.get("size", 1), n, x.get("seed", 1), x.get("start", 0))
        elif k == "mosquito":
            on = people.get(x.get("on"))
            mosquito(x["at"], on.head if on else None, tuple(x.get("rot", (0, 0, 0))), x.get("size", 1), n, x.get("fly", False), x.get("to"))
        elif k == "tag":
            on = people.get(x.get("wear"))
            e = empty((0, -.262 * on.c["belly"] - .012, .3), on.spine, (.12, 0, 0)) if on else empty(x["at"], rot=tuple(x.get("rot", (0, 0, 0))))
            if on or x.get("beside"):
                e.scale = (1.35 if on else x.get("size", 1),) * 3
            box((.26, .012, .16), (0, 0, 0), mat("#d8322c", .6), e, bevel=.005), box((.235, .014, .135), (0, 0, 0), mat("#fff8e8", .7), e, bevel=.004)
            text(x["text"], .04, (0, -.01, 0), mat("#d8322c", .6), e, depth=.002)
            if on and x.get("size", 1) >= 2:                        # covered in them, chest, belly and arms
                rnd, b = random.Random(7), on.c["belly"]
                for i in range(int(16 * x["size"])):
                    a, high = rnd.uniform(-1.5, 1.5), rnd.uniform(-.08, .5)
                    if abs(a) < .75 and .12 < high < .46:           # never over the name on the first one
                        continue
                    r = .275 * b * (1.02 if high < .3 else .86)
                    more = empty((math.sin(a) * r, -math.cos(a) * r - .008 - .0006 * i, high), on.spine, (.1, rnd.uniform(-.4, .4), a))
                    box((.15, .008, .1), (0, 0, 0), mat(("#d8322c", "#2f6fd0", "#2f9e58")[i % 3], .6), more, bevel=.004), box((.135, .01, .062), (0, 0, -.008), mat("#fff8e8", .7), more, bevel=.003)
    camera(shot.get("camera") or {}, people, n, job["W"], job["H"])
    return people


def _maker(kind):
    return OWN_THINGS.get(kind) or THINGS[kind]


def leave(loose, n, throws):
    """Things that get picked up, dropped or thrown: in the hand for one part of the shot, on their own for the rest."""
    s, f = bpy.context.scene, fps()
    for p, item, made, kw in loose:
        size = made.scale[0]
        for t, there in ((p.grab, True), (p.lets_go, False)):
            if t is None:
                continue
            k = 1 + round(t * f)
            s.frame_set(k)
            where = made.matrix_world.translation.copy()
            floor = Vector((where.x, where.y, .06 if item not in ("paper", "sign") else .02))
            o = _maker(item)(tuple(floor if there else where), rot=(0, 0, .6), **kw)
            for frame, hand in ((1, not there), (k - 1, not there), (k, there)):       # in the hand, or not
                v = size if hand else .0001
                made.scale = (v, v, v)
                made.keyframe_insert("scale", frame=max(1, frame))
                v = .0001 if hand else size
                o.scale = (v, v, v)
                o.keyframe_insert("scale", frame=max(1, frame))
            if there:
                continue
            to = Vector(throws[p.spec["who"]]) if p.spec["who"] in throws else None
            if to is None and "throw" in (p.spec.get("does"), (p.spec.get("next") or [""])[0]):      # nowhere special: far off
                d = p.root.rotation_euler[2]
                to = where + Vector((math.sin(d) * 2.6, -math.cos(d) * 2.6, -.9))
            fall = .34 if to is None else .45
            to = floor if to is None else to
            for i in range(9):
                u = i / 8
                q = where.lerp(to, u)
                q.z = where.z + (to.z - where.z) * u * u if fall < .4 else where.z + (to.z - where.z) * u + .55 * u * (1 - u)
                key(o, "location", t + u * fall, q), key(o, "rotation_euler", t + u * fall, 2.2 * u if fall < .4 else 9 * u, 0)
            for dt, z in ((.1, .12), (.2, 0), (.26, .04), (.32, 0)):
                key(o, "location", t + fall + dt, max(.05, floor.z) + z if to.z < .3 else max(.05, to.z * (1 - dt / .32)), 2)
    s.frame_set(1)


SOLID = ("bed", "couch", "table", "dresser", "desk", "fridge", "nightstand")      # nobody walks or stands in these


def _stuck_in(p, stands):
    """{"bed": how far to come forward}: the big things whoever is on their feet has a foot in right now, seen from above."""
    feet = [p.shin[k].matrix_world @ Vector((0, 0, -.3)) for k in ("L", "R")]
    up = p.hips.matrix_world.translation.z
    if min(q.z for q in feet) > .25 or up < .42 * p.root.matrix_world.to_scale().z or p.head.matrix_world.translation.z < up + .3:      # on top of it, lying or kneeling
        return {}
    return {kind: max(q.y for q in feet) - lo.y + .2 for kind, lo, hi in stands for q in feet if lo.x + .1 < q.x < hi.x - .1 and lo.y + .1 < q.y < hi.y - .1}


BLOCKS = (*SOLID, "chair", "toilet", "bathtub", "box wall", "water cooler")      # two of these can't be in one place


def _through(a, b):
    """(sideways, towards us): how far the first of two boxes [lo, hi] has to go to be clear of the other, None when it is."""
    deep = [min(a[1][i], b[1][i]) - max(a[0][i], b[0][i]) for i in range(3)]
    small = [min(a[1][i] - a[0][i], b[1][i] - b[0][i]) for i in range(2)]
    if deep[2] < .2 or any(deep[i] < max(.14, .3 * small[i]) for i in range(2)):
        return None
    return (b[1].x - a[0].x if a[0].x + a[1].x >= b[0].x + b[1].x else b[0].x - a[1].x), b[0].y - a[1].y


def _one_body(p, q):
    """Are these two inside each other right now? The middle of one's head or chest is inside the other's."""
    size = (p.head.matrix_world.to_scale().x + q.head.matrix_world.to_scale().x) / 2
    spots = [(r.head.matrix_world @ Vector((0, 0, .2)), r.hips.matrix_world.translation.lerp(r.head.matrix_world.translation, .55)) for r in (p, q)]
    near = lambda i, k: (spots[0][i] - spots[1][k]).length / size      # noqa: E731
    return near(0, 0) < .3 or near(1, 1) < .26 or min(near(0, 1), near(1, 0)) < .27


def measure(shot, people):
    """What the camera really sees, without drawing anything: for everybody, how often the face is in the picture and free, and how
    much moves, how often what they hold is in front of the face ("held") and what hides it most ("over"), how often somebody else is in front of the mouth ("shut") and who ("by"), how often they have their back to us ("back"). "cut" = how often the edge of the
    picture goes through the head, "span" = from where to where the head is in it, sideways (-1 = the left edge, 1 = the right one), and "half" = how many metres half the picture is there. Under "" how often each thing is seen, by its name.
    Asked before a shot is drawn (make.rehearse)."""
    from bpy_extras.object_utils import world_to_camera_view as view
    s, cam = bpy.context.scene, bpy.context.scene.camera
    marks = [1 + round((s.frame_end - 1) * u) for u in (.08, .2, .32, .44, .56, .68, .8, .94)]
    seen = {who: {"in": 0, "free": 0, "moves": 0.0, "size": 0.0, "held": 0, "cut": 0, "shut": 0, "back": 0} for who in people}
    spans = {who: [] for who in people}
    rows, faces = {}, {who: [] for who in people}                   # how far down the picture things and faces are (0 = top): the caption's line is chosen by them (words.py)
    last, over, front = {}, {who: [] for who in people}, {who: [] for who in people}
    sitting = {c["who"] for c in shot.get("cast") or [] if {"seat", "ride"} & set(c.get("beats") or {}) or c.get("on") or c.get("lift") or c.get("bed")}
    solid, stuck = [(o, o.get("solid") or str(o["jv"]).split(" ", 1)[-1]) for o in s.objects if o.get("solid") or str(o.get("jv", "")).startswith(("prop ", "thing ")) and str(o["jv"]).split(" ", 1)[-1] in SOLID], {}
    blocks = [(o, o.get("solid") or str(o["jv"]).split(" ", 1)[-1], not o.get("solid")) for o in s.objects if o.get("solid") or str(o.get("jv", "")).startswith(("prop ", "thing ")) and str(o["jv"]).split(" ", 1)[-1] in BLOCKS]
    inside_of, one = {}, {}
    named = [o for o in s.objects if "jv" in o and not o["jv"].startswith("who ")]
    things = {o["jv"]: {"in": 0, "free": 0, "size": 0.0} for o in named}
    for k in marks:
        s.frame_set(k)
        dep, eye = bpy.context.evaluated_depsgraph_get(), cam.matrix_world.translation
        stands = [(kind, *_bounds(o)) for o, kind in solid]
        boxes = [(kind, mine, _bounds(o)) for o, kind, mine in blocks] if len(blocks) > 1 else []
        for i, (kind, mine, a) in enumerate(boxes):                 # the bed inside the couch, and no look at the pictures found it (cartoon 86, Connor)
            for other, his, b in boxes[:i]:
                (x, a2), (y, b2) = ((kind, a), (other, b)) if mine else ((other, b), (kind, a))
                far = _through(a2, b2) if mine or his else None
                if far:
                    inside_of[x, y] = inside_of.get((x, y), (0,))[0] + 1 / len(marks), far, not (mine and his)
        folk = list(people.items())
        for i, (who, p) in enumerate(folk):
            for other, q in folk[:i]:
                if _one_body(p, q):
                    one[who, other] = one.get((who, other), 0) + 1 / len(marks)
        for who, p in people.items():
            for kind, far in (_stuck_in(p, stands) if who not in sitting else {}).items():
                was = stuck.setdefault(who, {}).get(kind, (0, 0))
                stuck[who][kind] = was[0] + 1 / len(marks), max(was[1], far)
            face, got = p.head.matrix_world @ Vector((0, -.2, .2)), seen[who]
            q = view(s, cam, face)
            inside = q.z > 0 and .04 < q.x < .96 and .1 < q.y < .97
            got["in"] += inside / len(marks)
            top = view(s, cam, p.head.matrix_world @ Vector((0, 0, .45)))
            if inside:
                chin = view(s, cam, p.head.matrix_world @ Vector((0, -.2, -.02)))
                faces[who] += [1 - top.y, 1 - chin.y]
            got["size"] = max(got["size"], abs(top.y - q.y) * 2)
            mid = p.head.matrix_world @ Vector((0, 0, .2))
            near, wide = view(s, cam, mid), .3 * p.head.matrix_world.to_scale().x
            half = math.hypot(*[(view(s, cam, mid + Vector((wide, 0, 0))) - near)[a] * (.5625 if a == 0 else 1) for a in (0, 1)]) / .5625 or 1e-6      # half a head, in picture widths
            if near.z > 0 and -.1 < near.y < 1.1 and near.x + half > 0 and near.x - half < 1:
                got["cut"] += (near.x - half < -.01 or near.x + half > 1.01) / len(marks)
                spans[who].append((2 * (near.x - half) - 1, 2 * (near.x + half) - 1, wide / half / 2))
            if inside:
                hit, _, _, _, o, _ = s.ray_cast(dep, eye, (face - eye).normalized(), distance=max(.01, (face - eye).length - .16))
                name = _name(o) if hit else ""
                got["held"] += name.startswith("held " + who + " ") / len(marks)
                if hit and name != "who " + who:
                    over[who].append(name)
                while hit and o is not None and o != p.root:
                    o = o.parent
                got["free"] += (not hit or o == p.root) / len(marks)
                got["back"] += ((p.head.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized().dot((eye - face).normalized()) < .06) / len(marks)
                for at in ((0, -.02, 0), (.07, -.02, 0), (-.07, -.02, 0), (0, -.03, -.06)):      # somebody's arm, or half of their head, in front of the mouth (scoreboard 4, cartoon 38, shots 4, 16 and 23)
                    lips = p.mouth.matrix_world @ Vector(at)
                    hit, _, _, _, o, _ = s.ray_cast(dep, eye, (lips - eye).normalized(), distance=max(.01, (lips - eye).length - .03))
                    name = _name(o) if hit else ""
                    if name.startswith("who ") and name != "who " + who:
                        got["shut"] += 1 / len(marks)
                        front[who].append(name)
                        break
            spots = [view(s, cam, j.matrix_world.translation) for j in (p.head, p.hand["L"], p.hand["R"], p.hips, p.shin["L"], p.shin["R"])]
            if who in last:
                got["moves"] += sum(math.hypot((a.x - b.x) * .5625, a.y - b.y) for a, b in zip(spots, last[who])) / 6
            last[who] = spots
        sight = {}
        for e in named:
            lo, hi = _bounds(e)
            if (hi - lo).length < .02:                              # not there yet, or broken
                continue
            mid, half = (lo + hi) / 2, (hi - lo) * .3
            at = [q for q in (mid, mid + Vector((half.x, 0, half.z)), mid + Vector((-half.x, 0, half.z)), mid + Vector((-half.x, 0, -half.z)), mid + Vector((half.x, 0, -half.z)))]
            at = [q for q in at for v in [view(s, cam, q)] if v.z > 0 and .02 < v.x < .98 and .03 < v.y < .98]
            if at:
                a, b = view(s, cam, Vector((mid.x, mid.y, lo.z))), view(s, cam, Vector((mid.x, mid.y, hi.z)))
                c, d = view(s, cam, Vector((lo.x, mid.y, mid.z))), view(s, cam, Vector((hi.x, mid.y, mid.z)))
                things[e["jv"]]["size"] = max(things[e["jv"]]["size"], abs(a.y - b.y), abs(c.x - d.x) * .5625)
                rows.setdefault(e["jv"], []).extend((1 - a.y, 1 - b.y))
            free = 0
            for q in at:
                hit, _, _, _, o, _ = s.ray_cast(dep, eye, (q - eye).normalized(), distance=(q - eye).length + .5)
                free += not hit or _name(o) == e["jv"]
            was = sight.get(e["jv"], (0, 0))
            sight[e["jv"]] = max(was[0], int(bool(at))), max(was[1], int(free >= 2))
        for name, (inside, free) in sight.items():
            things[name]["in"] += inside / len(marks)
            things[name]["free"] += free / len(marks)
    out = {who: {**{a: round(v, 3) for a, v in got.items()}, "span": [round(min(a for a, _, _ in spans[who]), 3), round(max(b for _, b, _ in spans[who]), 3)] if spans[who] else None,
                 "half": round(sum(h for _, _, h in spans[who]) / len(spans[who]), 3) if spans[who] else 0, "over": max(set(over[who]), key=over[who].count) if over[who] else "", "by": max(set(front[who]), key=front[who].count) if front[who] else "",
                 **({"rows": [round(max(0, min(faces[who])), 3), round(min(1, max(faces[who])), 3)]} if faces[who] else {}), **({"stuck": {k: [round(a, 3), round(b, 3)] for k, (a, b) in stuck[who].items()}} if who in stuck else {})} for who, got in seen.items()}
    for (who, other), v in one.items():
        out[who].setdefault("one", {})[other] = round(v, 3)
    return {**out, **({"*": {f"{x}|{y}": [round(v, 3), round(far[0], 3), round(far[1], 3), room] for (x, y), (v, far, room) in inside_of.items()}} if inside_of else {}), "": {k: {**{a: round(v, 3) for a, v in r.items()}, **({"rows": [round(max(0, min(rows[k])), 3), round(min(1, max(rows[k])), 3)]} if rows.get(k) else {})} for k, r in things.items()}}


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
    only = shot.get("only", job.get("only"))
    if isinstance(only, list):                                      # stills at these shares of the shot
        for i, u in enumerate(only):
            s.frame_set(1 + round(u * (s.frame_end - 1)))
            r.filepath = str(out / f"still{i}.jpg")
            bpy.ops.render.render(write_still=True)
    elif only is not None:
        s.frame_set(1 + round(min(only, shot["seconds"]) * r.fps))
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
            people = build(shot, job)
            if job.get("measure"):
                r = bpy.context.scene.render                         # the tall picture that gets drawn: Blender's own is 1920 x 1080, and in that nobody at the sides was ever cut off
                r.resolution_x, r.resolution_y, r.resolution_percentage = job["W"], job["H"], 100
                clips.append({"out": shot["out"], "ok": True, "seen": measure(shot, people), "acts": touching(shot, people, [o for o in bpy.context.scene.objects if str(o.get("jv", "")).startswith(("thing ", "prop "))], float(shot["seconds"]))})
                continue
            render(shot, job)
            clips.append({"out": shot["out"], "ok": True, "seconds": round(time.time() - t, 1)})
        except Exception as e:
            if job.get("trace"):
                import traceback
                traceback.print_exc()
            import traceback
            at = traceback.extract_tb(e.__traceback__)[-1]          # where it broke: three shots of cartoon 72 were drawn without their phone, and the log couldn't say why
            clips.append({"out": shot["out"], "ok": False, "error": f"{type(e).__name__}: {e}"[:240] + f" (line {at.lineno}, in {at.name})"})
    Path(sys.argv[2]).write_text(json.dumps({"clips": clips}), encoding="utf-8")


if __name__ == "__main__":
    main()
