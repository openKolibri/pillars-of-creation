"""Blender (Cycles) scene for the HCC Li-ion cell.

Loads the per-body STL meshes exported from SolidCraft (cad/battery/mesh), assigns materials
(printed PVC sleeve with a procedural label texture, aluminium can, rubber seal, tinned leads),
builds a studio set and renders one of the shots.

Usage (paths are resolved relative to this file, so it runs from anywhere):

    blender -b -P render/battery_scene.py -- --shot hero   --samples 64  --out render/out/battery_hero.jpg
    blender -b -P render/battery_scene.py -- --shot pillar --samples 512 --gpu --out render/out/battery_pillar.jpg

Options after "--":
    --shot hero|pillar|ends   which camera/set to build (default hero)
    --samples N               Cycles samples (default 128)
    --res WxH                 resolution (default depends on shot)
    --gpu                     use the GPU (OptiX/CUDA on Windows/Linux, Metal on macOS)
    --out PATH                output image; .jpg (default), .png (8-bit) or .exr (16-bit float)
    --save-blend PATH         also save the .blend for hand tweaking
    --roll DEG                roll of the cell about its own axis (default per shot)
"""

import argparse
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
MESH_DIR = os.path.join(REPO, "cad", "battery", "mesh")
PARTS = ["Sleeve", "Can", "Seal", "LeadPos", "LeadNeg"]
MM = 0.001  # STL is in mm, the scene is in metres
LIGHT_SCALE = 0.07  # the set is ~20 cm across, so lights are dimmed to studio levels


# --------------------------------------------------------------------------- args
def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--shot", default="hero", choices=["hero", "pillar", "ends"])
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--res", default=None)
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--out", default=None)
    p.add_argument("--save-blend", default=None)
    p.add_argument("--roll", type=float, default=None)
    return p.parse_args(argv)


# --------------------------------------------------------------------------- scene
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    return scene


def setup_cycles(scene, samples, gpu):
    cy = scene.cycles
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    cy.max_bounces = 12
    cy.glossy_bounces = 6
    cy.transmission_bounces = 12
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.device = "CPU"
    if gpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = backend
            except TypeError:
                continue
            prefs.refresh_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = d.type == backend
                cy.device = "GPU"
                print(f"[render] GPU backend {backend}: {[d.name for d in devs]}")
                break
        else:
            print("[render] no GPU backend found, rendering on CPU")
    vs = scene.view_settings
    try:
        vs.view_transform = "AgX"
        for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
            try:
                vs.look = look
                break
            except TypeError:
                continue
    except TypeError:
        pass
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "8"


# --------------------------------------------------------------------------- import
def import_part(name):
    path = os.path.join(MESH_DIR, f"{name}.stl")
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=path)
    obj = next(o for o in bpy.data.objects if o not in before)
    obj.name = name
    me = obj.data
    me.transform(Matrix.Scale(MM, 4))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-8)
    sharp = math.radians(35)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if not e.is_manifold or (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > sharp):
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    me.update()
    return obj


# --------------------------------------------------------------------------- label texture
YELLOW = np.array([0.87, 0.89, 0.17, 1.0])
INK = np.array([0.025, 0.025, 0.025, 1.0])


def make_label_image(radius_mm, length_mm, px_per_mm=96):
    """Unwrapped sleeve print. Columns run around the cell (u, 0 at angle -pi), rows run along it (z).

    Layout follows the photos: a black polarity stripe centred on the +X side (the positive lead)
    with a row of yellow '+' marks, lines of small print beside it, and outlined warning boxes on
    the far side. The 'text' is abstract glyph blocks, not real lettering.
    """
    circ = 2 * math.pi * radius_mm
    W = int(round(circ * px_per_mm))
    H = int(round(length_mm * px_per_mm))
    img = np.empty((H, W, 4), dtype=np.float32)
    img[:] = YELLOW
    rng = np.random.default_rng(4203)

    def rect(u0, u1, z0, z1, col):
        c0, c1 = int(round(u0 * px_per_mm)), int(round(u1 * px_per_mm))
        r0, r1 = max(0, int(round(z0 * px_per_mm))), min(H, int(round(z1 * px_per_mm)))
        if r1 <= r0 or c1 <= c0:
            return
        cols = np.arange(c0, c1) % W
        img[r0:r1, cols] = col

    def text_row(u_centre, height, z0, z1, col=INK):
        z = z0
        while z < z1:
            word = rng.integers(3, 9)
            for _ in range(word):
                w = rng.uniform(0.18, 0.34)
                if z + w > z1:
                    break
                h = height * rng.choice([0.62, 0.62, 0.62, 0.85, 1.0])
                # glyphs are read along the axis, so they sit on one side of the row's centre line
                rect(u_centre - height / 2, u_centre - height / 2 + h, z, z + w, col)
                z += w + 0.07
            z += rng.uniform(0.28, 0.4)

    u_pos = circ / 2  # angle 0 (+X)
    stripe = 0.24 * circ
    # polarity stripe with '+' marks
    rect(u_pos - stripe / 2, u_pos + stripe / 2, 0, length_mm, INK)
    pitch, arm, bar = 4.6, 1.7, 0.36
    z = 2.2
    while z < length_mm - 1.2:
        rect(u_pos - arm / 2, u_pos + arm / 2, z - bar / 2, z + bar / 2, YELLOW)
        rect(u_pos - bar / 2, u_pos + bar / 2, z - arm / 2, z + arm / 2, YELLOW)
        z += pitch
    # small print beside the stripe (two rows each side)
    for side in (-1, 1):
        for k, off in enumerate((1.05, 2.15)):
            text_row(u_pos + side * (stripe / 2 + off), 0.62, 1.2 + 0.9 * k, length_mm - 1.5)
    # warning boxes on the far side
    u_far = 0.0 if u_pos > circ / 2 - 1 else circ / 2
    box_w, box_l, line = 3.3, 15.5, 0.11
    for z0 in (2.5, 2.5 + box_l + 3.0):
        z1 = min(z0 + box_l, length_mm - 1.5)
        for ua, ub in ((u_far - box_w / 2, u_far - box_w / 2 + line), (u_far + box_w / 2 - line, u_far + box_w / 2)):
            rect(ua, ub, z0, z1, INK)
        rect(u_far - box_w / 2, u_far + box_w / 2, z0, z0 + line, INK)
        rect(u_far - box_w / 2, u_far + box_w / 2, z1 - line, z1, INK)
        rect(u_far - box_w / 2, u_far + box_w / 2, z0 + 2.6, z0 + 2.6 + line, INK)  # divider after icon cell
        # a triangle-ish icon and recycling-ish dots
        for i in range(8):
            w = 1.6 * (1 - i / 8)
            rect(u_far - w / 2, u_far + w / 2, z0 + 0.6 + i * 0.16, z0 + 0.6 + (i + 1) * 0.16, INK)
        text_row(u_far - 0.55, 0.6, z0 + 3.0, z1 - 0.4)
        text_row(u_far + 0.75, 0.6, z0 + 3.0, z1 - 4.0)

    image = bpy.data.images.new("SleeveLabel", width=W, height=H, alpha=True)
    image.pixels.foreach_set(img.ravel())
    image.pack()
    return image


# --------------------------------------------------------------------------- materials
def principled(name, color, metallic=0.0, roughness=0.5, **extra):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = roughness
    for k, v in extra.items():
        if k in b.inputs:
            b.inputs[k].default_value = v
    return m, b


def add_micro_bump(m, bsdf, scale, strength, distance=0.00002):
    nt = m.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 8
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def sleeve_material(radius_mm, length_mm):
    m, b = principled("PVC sleeve", (1, 1, 1), roughness=0.32, **{"Coat Weight": 0.25, "Coat Roughness": 0.08})
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    atan = nt.nodes.new("ShaderNodeMath")
    atan.operation = "ARCTAN2"
    nt.links.new(sep.outputs["Y"], atan.inputs[0])
    nt.links.new(sep.outputs["X"], atan.inputs[1])
    u = nt.nodes.new("ShaderNodeMath")
    u.operation = "MULTIPLY_ADD"
    nt.links.new(atan.outputs[0], u.inputs[0])
    u.inputs[1].default_value = 1 / (2 * math.pi)
    u.inputs[2].default_value = 0.5
    v = nt.nodes.new("ShaderNodeMath")
    v.operation = "DIVIDE"
    nt.links.new(sep.outputs["Z"], v.inputs[0])
    v.inputs[1].default_value = length_mm * MM
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(u.outputs[0], comb.inputs["X"])
    nt.links.new(v.outputs[0], comb.inputs["Y"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = make_label_image(radius_mm, length_mm)
    tex.extension = "EXTEND"
    tex.interpolation = "Cubic"
    nt.links.new(comb.outputs[0], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    add_micro_bump(m, b, scale=9000, strength=0.05)
    return m


def build_materials(objs, radius_mm, length_mm):
    objs["Sleeve"].data.materials.append(sleeve_material(radius_mm, length_mm))
    can, cb = principled("Aluminium can", (0.91, 0.92, 0.93), metallic=1.0, roughness=0.22, Anisotropic=0.5)
    add_micro_bump(can, cb, scale=3000, strength=0.08)
    objs["Can"].data.materials.append(can)
    seal, _ = principled("Rubber seal", (0.018, 0.018, 0.02), roughness=0.62, **{"Sheen Weight": 0.3})
    objs["Seal"].data.materials.append(seal)
    lead, _ = principled("Tinned lead", (0.82, 0.82, 0.8), metallic=1.0, roughness=0.18)
    objs["LeadPos"].data.materials.append(lead)
    objs["LeadNeg"].data.materials.append(lead)


# --------------------------------------------------------------------------- set
def area_light(name, loc, target, energy, size, size_y=None, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy * LIGHT_SCALE
    ld.color = color
    if size_y:
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = size, size_y
    else:
        ld.shape = "DISK"
        ld.size = size
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    return ob


def look_at(ob, target):
    d = Vector(target) - Vector(ob.location)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def world(color, strength=1.0):
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*color, 1)
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = w


def floor(name, color, roughness, bump_scale, bump_strength, size=2.0, z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    ob = bpy.context.active_object
    ob.name = name
    m, b = principled(name, color, roughness=roughness)
    if bump_strength:
        add_micro_bump(m, b, scale=bump_scale, strength=bump_strength, distance=0.0003)
    ob.data.materials.append(m)
    return ob


def camera(loc, target, lens, fstop=None, focus=None):
    cd = bpy.data.cameras.new("Camera")
    cd.lens = lens
    cd.sensor_width = 36
    cd.clip_start = 0.001
    cd.clip_end = 10
    cam = bpy.data.objects.new("Camera", cd)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = loc
    look_at(cam, target)
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = (Vector(focus or target) - Vector(loc)).length
    bpy.context.scene.camera = cam
    return cam


# --------------------------------------------------------------------------- shots
def shot_hero(rig, R, L, roll):
    """Cell lying on a dark textured mat like the reference photos, three-quarter view."""
    rig.rotation_euler = (0, 0, 0)
    rig.matrix_world = (
        Matrix.Translation((0, 0, R * MM))
        @ Matrix.Rotation(math.radians(-28), 4, "Z")
        @ Matrix.Rotation(math.radians(90), 4, "Y")
        @ Matrix.Translation((0, 0, -L * MM / 2))
        @ Matrix.Rotation(math.radians(roll), 4, "Z")
    )
    world((0.012, 0.013, 0.016), 1.0)
    floor("Mat", (0.022, 0.022, 0.024), 0.55, bump_scale=900, bump_strength=0.35)
    c = (0, 0, R * MM)
    area_light("Key", (-0.10, -0.09, 0.16), c, 14, 0.16, color=(1.0, 0.96, 0.9))
    area_light("Rim", (0.12, 0.14, 0.05), c, 9, 0.05, 0.25, color=(0.85, 0.92, 1.0))
    area_light("Fill", (0.14, -0.12, 0.03), c, 2.5, 0.2)
    camera((-0.035, -0.135, 0.085), (0.002, 0.002, R * MM * 0.9), lens=100, fstop=5.6,
           focus=(0.003, -0.002, R * MM))
    return (1920, 1080)


def shot_pillar(rig, R, L, roll):
    """Cell upright like the finished earring, leads down, floating over glossy black."""
    lift = 0.012
    rig.matrix_world = Matrix.Translation((0, 0, lift)) @ Matrix.Rotation(math.radians(roll), 4, "Z")
    world((0.004, 0.004, 0.005), 1.0)
    floor("Gloss floor", (0.01, 0.01, 0.012), 0.12, 0, 0)
    mid = (0, 0, lift + L * MM / 2)
    area_light("Rim L", (-0.09, 0.08, lift + 0.03), mid, 25, 0.02, 0.14, color=(0.8, 0.88, 1.0))
    area_light("Rim R", (0.09, 0.08, lift + 0.03), mid, 25, 0.02, 0.14, color=(1.0, 0.86, 0.7))
    area_light("Key", (-0.12, -0.12, lift + 0.08), mid, 20, 0.15)
    area_light("Top", (0, 0.02, lift + 0.2), mid, 3, 0.08)
    camera((0.03, -0.24, lift + 0.026), (0, 0, lift + 0.019), lens=135, fstop=8)
    return (1080, 1350)


def shot_ends(rig, R, L, roll):
    """Macro of the scored vent end with the cell standing on its leads."""
    rig.matrix_world = Matrix.Translation((0, 0, 0.006)) @ Matrix.Rotation(math.radians(roll), 4, "Z")
    world((0.012, 0.013, 0.016), 1.0)
    floor("Mat", (0.022, 0.022, 0.024), 0.55, bump_scale=900, bump_strength=0.35)
    top = (0, 0, 0.006 + L * MM)
    area_light("Key", (-0.06, -0.05, 0.11), top, 8, 0.1, color=(1.0, 0.96, 0.9))
    area_light("Rim", (0.06, 0.07, 0.06), top, 6, 0.03, 0.15, color=(0.85, 0.92, 1.0))
    area_light("Top", (0.0, 0.03, 0.16), top, 5, 0.12)
    camera((0.02, -0.05, 0.075), (0, 0, 0.006 + L * MM - 0.004), lens=100, fstop=8,
           focus=(0, 0, 0.006 + L * MM))
    return (1600, 1600)


SHOTS = {"hero": (shot_hero, 200), "pillar": (shot_pillar, -50), "ends": (shot_ends, 160)}


# --------------------------------------------------------------------------- main
def main():
    args = parse_args()
    scene = reset_scene()
    setup_cycles(scene, args.samples, args.gpu)

    objs = {n: import_part(n) for n in PARTS}
    sleeve = objs["Sleeve"]
    xs = [v.co.x for v in sleeve.data.vertices]
    zs = [v.co.z for v in sleeve.data.vertices]
    R = max(xs) / MM
    L = (max(zs) - min(zs)) / MM
    print(f"[render] cell from mesh: D={2 * R:.2f} mm, L={L:.2f} mm")
    build_materials(objs, R, L)

    rig = bpy.data.objects.new("Cell", None)
    scene.collection.objects.link(rig)
    for o in objs.values():
        o.parent = rig

    fn, default_roll = SHOTS[args.shot]
    res = fn(rig, R, L, args.roll if args.roll is not None else default_roll)
    if args.res:
        res = tuple(int(x) for x in args.res.lower().split("x"))
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100

    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save_blend))
    out = args.out or os.path.join(HERE, "out", f"battery_{args.shot}.jpg")
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    scene.render.filepath = out
    if out.lower().endswith((".jpg", ".jpeg")):
        scene.render.image_settings.file_format = "JPEG"
        scene.render.image_settings.quality = 92
    elif out.lower().endswith(".exr"):
        scene.render.image_settings.file_format = "OPEN_EXR"
        scene.render.image_settings.color_depth = "16"
    bpy.ops.render.render(write_still=True)
    print(f"[render] wrote {out}")


if __name__ == "__main__":
    main()
