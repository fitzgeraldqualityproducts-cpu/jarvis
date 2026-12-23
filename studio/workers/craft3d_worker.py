"""Films one of NASA's own 3D spacecraft models with Blender (runs inside tools/blender, like the cartoon's drawings).
In: {"model": a .glb file, "shots": [{"folder", "move", "n", "only"?, "turn"?, "far"?, "calm"?, "lift"?, "aim", "sky", "seed"}], "W", "H", "engine":
"eevee"|"cycles", "samples"}. Out: {"clips": [{"out", "ok", "error"?, "seconds"}], "device"}: frames 00001.jpg... in each
shot's folder. "only" draws just that share (0-1) of the move, as one frame: the scene's still picture.

The model is centred on its body and scaled by its body, not by its longest boom, so every spacecraft fills the frame the
same way. MOVES are camera paths around it: at(x) gives (angle around, angle up, distance, spin, sideways), x from 0 to 1."""
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector


def ease(x):
    return x * x * (3 - 2 * x)


def mix(a, b, x):
    return a + (b - a) * x


# each from its own height, so two in a row never look like one shot (the first two Voyagers of Short 133 did): the opening
# circles just above it, "leave" looks down into the dish, "pass" looks up from below
MOVES = {        # degrees, degrees, body sizes, degrees, body sizes
    "circle": lambda x: (mix(-38, 62, ease(x)), mix(4, 24, ease(x)), mix(2.6, 3.4, ease(x)), 0, 0),
    "arrive": lambda x: (mix(118, 100, x), mix(18, 6, x), mix(4.6, 2.5, ease(x) ** 0.8), mix(0, 32, x), 0),
    "pass": lambda x: (mix(200, 244, x), mix(-10, -2, x), mix(3.5, 2.7, x), mix(0, 14, x), mix(-.45, .35, x)),
    "leave": lambda x: (mix(296, 330, x), mix(58, 38, x), mix(2.8, 4.0, ease(x)), mix(0, 24, x), 0),
}


def load(path):
    """The model at the middle of the world, its body one unit in size."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    s = bpy.context.scene
    spots, weights = [], []
    for o in s.objects:
        if o.type == "MESH":
            size = abs(o.matrix_world.to_3x3().determinant()) ** (2 / 3)
            for p in o.data.polygons:
                spots.append(o.matrix_world @ p.center)
                weights.append(p.area * size + 1e-12)
    if not spots:
        raise RuntimeError("the model is empty")
    some = random.Random(1).choices(spots, weights=weights, k=4000)
    mid = Vector([sorted(p[i] for p in some)[2000] for i in range(3)])
    r = sorted((p - mid).length for p in some)[3600]
    if r <= 0:
        raise RuntimeError("the model has no size")
    turn = bpy.data.objects.new("turn", None)
    s.collection.objects.link(turn)
    for o in list(s.objects):
        if o.parent is None and o is not turn:
            m = o.matrix_world.copy()
            o.parent = turn
            o.matrix_world = m
    fit = bpy.data.objects.new("fit", None)
    s.collection.objects.link(fit)
    turn.parent = fit
    turn.scale, turn.location = (1 / r,) * 3, -mid / r
    return s, fit


def light(s, to, strength, color, angle=.01):
    d = bpy.data.lights.new("light", "SUN")
    d.energy, d.color, d.angle = strength, color, angle
    o = bpy.data.objects.new("light", d)
    o.rotation_euler = Vector(to).to_track_quat("-Z", "Y").to_euler()
    s.collection.objects.link(o)


def glow(color, strength):
    m = bpy.data.materials.new("star")
    m.use_nodes = True
    n = m.node_tree
    n.nodes.clear()
    e = n.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value, e.inputs[1].default_value = (*color, 1), strength
    n.links.new(e.outputs[0], n.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    return m


def milky_way(n, seed, lit):
    """The sky the camera sees: a band of soft blue and violet cloud across deep blue, turning with the camera. On flat
    black a small machine read as an empty screen (Short 136, 2026-12-23: "black frames"). lit: brighter still."""
    def node(kind, **put):
        x = n.nodes.new(kind)
        for k, v in put.items():
            setattr(x, k, v)
        return x

    def ramp(value, *stops):
        x = node("ShaderNodeValToRGB")
        e = x.color_ramp.elements
        for i, (at, c) in enumerate(stops):
            p = e[i] if i < 2 else e.new(at)
            p.position, p.color = at, (*c, 1)
        n.links.new(value, x.inputs[0])
        return x.outputs[0]

    def mixed(how, share, a, b):
        x = node("ShaderNodeMixRGB", blend_type=how)
        x.inputs[0].default_value = share
        n.links.new(a, x.inputs[1])
        n.links.new(b, x.inputs[2])
        return x.outputs[0]
    way = node("ShaderNodeTexCoord").outputs["Generated"]
    cloud, dust = node("ShaderNodeTexNoise"), node("ShaderNodeTexNoise")
    for x, scale, detail in ((cloud, 2.2, 7), (dust, 6.5, 9)):
        x.inputs["Scale"].default_value, x.inputs["Detail"].default_value = scale, detail
        shift = node("ShaderNodeVectorMath", operation="ADD")
        shift.inputs[1].default_value = (seed * 1.7 + scale, seed, 0)
        n.links.new(way, shift.inputs[0])
        n.links.new(shift.outputs[0], x.inputs["Vector"])
    across = node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    across.inputs[1].default_value = Vector((.42, .30, .86)).normalized()
    n.links.new(way, across.inputs[0])
    far = node("ShaderNodeMath", operation="ABSOLUTE")
    n.links.new(across.outputs["Value"], far.inputs[0])
    k = 2.0 if lit else 1.2
    band = ramp(far.outputs[0], (0, (1, 1, 1)), (.55, (.05, .05, .06)))
    soft = ramp(cloud.outputs[0], (.36, (.001, .002, .005)), (.70, (.060 * k, .046 * k, .062 * k)), (.53, (.012 * k, .016 * k, .036 * k)))
    dark = ramp(dust.outputs[0], (.40, (.12, .12, .15)), (.60, (1.3, 1.25, 1.15)))
    both = mixed("MULTIPLY", 1, mixed("MULTIPLY", 1, soft, dark), band)
    base = node("ShaderNodeRGB")
    base.outputs[0].default_value = (.0042, .0085, .0205, 1) if not lit else (.0150, .0290, .0620, 1)
    return mixed("ADD", 1, both, base.outputs[0])


def sky(s, seed, lit):
    """Stars before a band of cloud, and a sky that lights the machine's dark side a little. lit: the opening's, brighter
    (the first seconds may not be an empty dark screen, qa.OPEN_DARK_MAX)."""
    w = bpy.data.worlds.new("sky")
    s.world = w
    if not w.node_tree:
        w.use_nodes = True
    n = w.node_tree
    n.nodes.clear()
    fill, seen = n.nodes.new("ShaderNodeBackground"), n.nodes.new("ShaderNodeBackground")
    fill.inputs[0].default_value, fill.inputs[1].default_value = (.02, .03, .06, 1), 1.0
    n.links.new(milky_way(n, seed, lit), seen.inputs[0])
    seen.inputs[1].default_value = 1.0
    which, both = n.nodes.new("ShaderNodeLightPath"), n.nodes.new("ShaderNodeMixShader")
    n.links.new(which.outputs["Is Camera Ray"], both.inputs[0])
    n.links.new(fill.outputs[0], both.inputs[1])
    n.links.new(seen.outputs[0], both.inputs[2])
    n.links.new(both.outputs[0], n.nodes.new("ShaderNodeOutputWorld").inputs[0])
    r = random.Random(seed)
    for count, size, color, strength in ((2600, .5, (.8, .87, 1), 1.2), (430, .8, (1, .95, .88), 3), (65, 1.2, (1, 1, 1), 7)):
        points, faces = [], []
        for _ in range(count):
            d = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
            a = d.orthogonal().normalized()
            b, z, k = d.cross(a), size * r.uniform(.6, 1.2), len(points)
            points += [d * 900 + (a * math.cos(j * math.pi / 3) + b * math.sin(j * math.pi / 3)) * z for j in range(6)]
            faces.append(tuple(range(k, k + 6)))
        mesh = bpy.data.meshes.new("stars")
        mesh.from_pydata(points, [], faces)
        mesh.materials.append(glow(color, strength))
        o = bpy.data.objects.new("stars", mesh)
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
        s.collection.objects.link(o)


def setup(s, job):
    r = s.render
    r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = job["W"], job["H"], 100, 30
    r.image_settings.file_format, r.image_settings.quality = "JPEG", 95
    r.use_persistent_data = True
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    if job.get("engine") == "cycles":
        r.engine = "CYCLES"
        c = s.cycles
        c.samples, c.use_denoising, c.max_bounces = job.get("samples", 14), True, 2
        c.use_adaptive_sampling, c.adaptive_threshold = True, .05
        c.denoising_quality = "FAST"
    else:
        r.engine = "BLENDER_EEVEE"
        s.eevee.taa_render_samples = job.get("samples", 32)
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    s.collection.objects.link(cam)
    s.camera = cam
    cam.data.sensor_fit, cam.data.lens = "HORIZONTAL", 50
    cam.data.clip_start, cam.data.clip_end = .02, 2000
    return cam


def film(s, fit, cam, shot, W, H):
    # aim: how far down the screen the machine sits (0 top, 1 bottom), clear of the captions and the diagram cards
    cam.data.shift_y = -(0.5 - float(shot.get("aim", .4))) * H / W
    turn = float(shot.get("turn") or 0)                  # degrees: starts the move from this machine's good side
    out, n = Path(shot["folder"]), int(shot["n"])
    out.mkdir(parents=True, exist_ok=True)
    only = shot.get("only")
    for i in range(1 if only is not None else n):
        x = float(only) if only is not None else i / max(1, n - 1)
        around, up, far, spin, side = MOVES[shot["move"]](x)
        if shot.get("calm"):                             # over a card: it turns but hardly comes closer, so it never reaches the card
            far = 3.0 + (far - 2.5) * .3
        a, e = math.radians(around + turn), math.radians(up + float(shot.get("lift") or 0))
        at = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * far * float(shot.get("far") or 1)
        cam.location = at
        cam.rotation_euler = (-at).to_track_quat("-Z", "Y").to_euler()
        across = cam.rotation_euler.to_matrix() @ Vector((1, 0, 0))
        fit.rotation_euler, fit.location = (0, 0, math.radians(spin)), across * side
        s.render.filepath = str(out / f"{i + 1:05d}.jpg")
        bpy.ops.render.render(write_still=True)


def main():
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    clips = []
    for shot in job["shots"]:
        t = time.time()
        try:
            s, fit = load(job["model"])
            sky(s, shot.get("seed", 4), bool(shot.get("sky")))
            cam = setup(s, job)
            # sunlight from beside the camera's path, a weak blue light from behind: metal reads as metal, never a black shape
            mid = math.radians(MOVES[shot["move"]](.5)[0] + float(shot.get("turn") or 0))
            for turn, up, power, color in ((-50, 35, 4.6, (1, .95, .87)), (150, 5, 1.6, (.45, .6, 1)), (60, -10, .5, (1, .9, .8))):
                a, e = mid + math.radians(turn), math.radians(up + float(shot.get("lift") or 0))
                light(s, (-math.cos(a) * math.cos(e), -math.sin(a) * math.cos(e), -math.sin(e)), power, color)
            film(s, fit, cam, shot, job["W"], job["H"])
            clips.append({"out": shot["folder"], "ok": True, "seconds": round(time.time() - t, 1)})
        except Exception as e:
            clips.append({"out": shot["folder"], "ok": False, "error": f"{type(e).__name__}: {e}"[:300]})
    Path(sys.argv[2]).write_text(json.dumps({"clips": clips}), encoding="utf-8")


if __name__ == "__main__":
    main()
