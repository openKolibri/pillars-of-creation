"""Blender (Cycles) scenes for the earring and the case concepts.

Reads the meshes and material tags that cad/build.py writes (cad/*/bodies.json), assembles them,
adds the LED field procedurally on the flex wrap, and renders a shot.

    blender -b -P render/assembly_scene.py -- --shot earring --samples 32 --gpu --res 960x540 --out /tmp/e.jpg
    render/chimera.sh assembly_scene.py 512 earring exploded case_fuse case_silo case_rail cases

Shots: earring, exploded, case_fuse, case_silo, case_rail, cases.
"""
import argparse, colorsys, json, math, os, sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
CAD = os.path.join(os.path.dirname(HERE), "cad")
LAYOUTS = os.path.join(os.path.dirname(HERE), "hardware", "flex-led", "layouts")
MM = 0.001
LIGHT_SCALE = 0.07


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--shot", default="earring")
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--res", default=None)
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--out", default=None)
    p.add_argument("--save-blend", default=None)
    return p.parse_args(argv)


# --------------------------------------------------------------------------- setup
def setup(samples, gpu):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.samples, cy.use_adaptive_sampling, cy.use_denoising = samples, True, True
    cy.max_bounces, cy.transmission_bounces, cy.glossy_bounces = 16, 16, 8
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.device = "CPU"
    if gpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = backend
            except TypeError:
                continue
            prefs.refresh_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == backend
                cy.device = "GPU"
                print(f"[render] GPU backend {backend}")
                break
    vs = sc.view_settings
    try:
        vs.view_transform = "AgX"
        for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
            try:
                vs.look = look; break
            except TypeError:
                pass
    except TypeError:
        pass
    sc.render.image_settings.file_format = "PNG"
    return sc


# --------------------------------------------------------------------------- materials
MATS = {}


def bsdf_mat(name, color, metallic=0.0, rough=0.5, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    for k, v in kw.items():
        if k in b.inputs:
            b.inputs[k].default_value = v
    return m, b


def bump(m, b, node="ShaderNodeTexNoise", strength=0.1, distance=0.00003, setup=None):
    nt = m.node_tree
    t = nt.nodes.new(node)
    if setup:
        setup(t)
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = distance
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], t.inputs["Vector"])
    out = t.outputs["Fac"] if "Fac" in t.outputs else t.outputs[0]
    nt.links.new(out, bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])


def noise_setup(scale, detail=6):
    def f(t):
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = detail
    return f


def layer_lines(t):        # FDM: 0.2 mm layers along Z (object space is metres)
    t.wave_type = "BANDS"
    t.bands_direction = "Z"
    t.inputs["Scale"].default_value = 1570      # Blender's wave period is about 0.314 / scale: 0.2 mm
    t.inputs["Distortion"].default_value = 0.4


def material(tag):
    if tag in MATS:
        return MATS[tag]
    if tag == "alu_gunmetal":
        m, b = bsdf_mat(tag, (0.16, 0.17, 0.18), 1.0, 0.36, Anisotropic=0.3)
        bump(m, b, strength=0.04, setup=noise_setup(4000))
    elif tag == "alu_blast":
        m, b = bsdf_mat(tag, (0.72, 0.73, 0.74), 1.0, 0.42)
        bump(m, b, strength=0.12, setup=noise_setup(9000))
    elif tag == "steel_black":
        m, b = bsdf_mat(tag, (0.045, 0.045, 0.05), 0.9, 0.32)
    elif tag == "steel_bright":
        m, b = bsdf_mat(tag, (0.82, 0.82, 0.84), 1.0, 0.14)
    elif tag == "gold":
        m, b = bsdf_mat(tag, (1.0, 0.77, 0.40), 1.0, 0.16)
    elif tag == "magnet":
        m, b = bsdf_mat(tag, (0.72, 0.72, 0.70), 1.0, 0.2)
    elif tag == "resin_black":
        m, b = bsdf_mat(tag, (0.018, 0.018, 0.02), 0.0, 0.42, **{"Coat Weight": 0.2})
    elif tag == "resin_smoke":
        m, b = bsdf_mat(tag, (0.42, 0.44, 0.47), 0.0, 0.04, **{"Transmission Weight": 1.0, "IOR": 1.5})
    elif tag == "resin_clear":
        m, b = bsdf_mat(tag, (0.92, 0.96, 1.0), 0.0, 0.2, **{"Transmission Weight": 1.0, "IOR": 1.5})
    elif tag == "light_glow":
        m, b = bsdf_mat(tag, (0.9, 0.96, 1.0), 0.0, 0.3, **{"Transmission Weight": 0.6, "Emission Color": (0.25, 0.9, 0.85, 1), "Emission Strength": 1.0})
    elif tag == "fdm_asa":
        m, b = bsdf_mat(tag, (0.07, 0.075, 0.08), 0.0, 0.62)
        bump(m, b, node="ShaderNodeTexWave", strength=0.25, distance=0.00004, setup=layer_lines)
    elif tag == "tpu":
        m, b = bsdf_mat(tag, (0.025, 0.025, 0.025), 0.0, 0.8)
    elif tag == "glass_frosted":
        m, b = bsdf_mat(tag, (1, 1, 1), 0.0, 0.32, **{"Transmission Weight": 1.0, "IOR": 1.46})
    elif tag == "flex":
        m, b = bsdf_mat(tag, (0.55, 0.28, 0.04), 0.0, 0.3, **{"Coat Weight": 0.5})
    elif tag == "pcb":
        m, b = bsdf_mat(tag, (0.02, 0.06, 0.035), 0.0, 0.4)
    elif tag == "ti_dark":
        m, b = bsdf_mat(tag, (0.2, 0.19, 0.18), 1.0, 0.3, Anisotropic=0.4)
        bump(m, b, strength=0.05, setup=noise_setup(6000))
    elif tag == "fr4":
        m, b = bsdf_mat(tag, (0.55, 0.5, 0.25), 0.0, 0.45, **{"Transmission Weight": 0.3})
    elif tag == "pcb_black":
        m, b = bsdf_mat(tag, (0.012, 0.012, 0.014), 0.0, 0.32, **{"Coat Weight": 0.4})
    elif tag == "chip":
        m, b = bsdf_mat(tag, (0.04, 0.04, 0.045), 0.0, 0.5)
    elif tag == "cell":
        m, b = bsdf_mat(tag, (0.8, 0.85, 0.2), 0.0, 0.35)
    elif tag == "led":
        m = bpy.data.materials.new(tag)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "led"
        nt.links.new(attr.outputs["Color"], b.inputs["Emission Color"])
        nt.links.new(attr.outputs["Color"], b.inputs["Base Color"])
        strength = nt.nodes.new("ShaderNodeAttribute")
        strength.attribute_name = "led_power"
        nt.links.new(strength.outputs["Fac"], b.inputs["Emission Strength"])
    else:
        m, b = bsdf_mat(tag, (0.5, 0.5, 0.5), 0.0, 0.5)
    MATS[tag] = m
    return m


# --------------------------------------------------------------------------- loading
MESH_CACHE = {}


def manifest(folder):
    with open(os.path.join(CAD, folder, "bodies.json")) as f:
        return json.load(f)


def load_mesh(folder, rel):
    key = (folder, rel)
    if key in MESH_CACHE:
        return MESH_CACHE[key]
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=os.path.join(CAD, folder, rel))
    ob = next(o for o in bpy.data.objects if o not in before)
    me = ob.data
    me.transform(Matrix.Scale(MM, 4))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-8)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if not e.is_manifold or (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(32)):
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    bpy.data.objects.remove(ob)
    MESH_CACHE[key] = me
    return me


def place(name, mesh, mat, M):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.matrix_world = M
    if not ob.data.materials:
        ob.data.materials.append(mat)
    else:
        ob.material_slots[0].link = "OBJECT"
        ob.material_slots[0].material = mat
    return ob


def T(v):
    return Matrix.Translation(Vector(v) * MM)


def R(axis, deg):
    return Matrix.Rotation(math.radians(deg), 4, axis)


def about(axis, deg, pivot):
    return T(pivot) @ R(axis, deg) @ T([-c for c in pivot])


def design(folder, key, M=Matrix(), skip=(), part_M=None, mat_override=None):
    """Place every body of one design. part_M(name) -> extra local matrix, mat_override(name, tag) -> tag."""
    data = manifest(folder)[key]
    obs = []
    for name, b in data["bodies"].items():
        if name in skip:
            continue
        tag = b["material"]
        if "Light" in name:
            tag = "light_glow"
        if mat_override:
            tag = mat_override(name, tag)
        local = part_M(name) if part_M else Matrix()
        obs.append(place(f"{key}:{name}", load_mesh(folder, b["mesh"]), material(tag), M @ local))
    return obs, data


# --------------------------------------------------------------------------- the LED field
def nebula(u, v):
    """Pillars-of-Creation palette: teal base rising into gold, rust and magenta tips."""
    stops = [(0.0, (0.05, 0.55, 0.65)), (0.35, (0.1, 0.8, 0.7)), (0.6, (1.0, 0.65, 0.15)),
             (0.82, (0.95, 0.25, 0.1)), (1.0, (0.85, 0.15, 0.6))]
    w = v + 0.08 * math.sin(6.2832 * u * 2 + v * 9)
    w = min(max(w, 0), 1)
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if w <= b:
            t = (w - a) / (b - a)
            return tuple(ca[i] + (cb[i] - ca[i]) * t for i in range(3))
    return stops[-1][1]


def led_mesh(items, M, name="LEDs"):
    """items: (centre, outward normal, tangent, colour, power) in mm. One mesh, colour per face."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    S = Matrix.Diagonal((0.25, 0.6, 0.3, 1))      # thickness (normal), length (tangent), width (axial)
    for c, nrm, tan, _, _ in items:
        vs = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        rot = Matrix((nrm, tan, nrm.cross(tan))).transposed().to_4x4()
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ rot @ S, verts=vs)
    bm.to_mesh(me)
    bm.free()
    ca = me.color_attributes.new("led", "FLOAT_COLOR", "FACE")
    pa = me.attributes.new("led_power", "FLOAT", "FACE")
    for k in range(len(me.polygons)):
        _, _, _, col, pw = items[k // 6]
        ca.data[k].color = (*col, 1)
        pa.data[k].value = pw
    me.transform(Matrix.Scale(MM, 4))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.matrix_world = M
    ob.data.materials.append(material("led"))
    return ob


def flicker(i, j, seed):
    return 0.55 + 0.45 * (0.5 + 0.5 * math.sin(i * 2.3 + j * 1.7 + seed))


def leds(frame, M, power=6.0, around=16, along=15, palette=nebula, seed=0.0):
    """Variant A on the round flex wrap: 16 x 15 charlieplexed 0201s."""
    r = frame["led_radius"]
    z0, z1 = frame["led_z"]
    items = []
    for j in range(along):
        z = z0 + (z1 - z0) * j / (along - 1)
        for i in range(around):
            a = 2 * math.pi * (i + 0.5 * (j % 2)) / around
            c = Vector((math.cos(a), math.sin(a), 0))
            items.append((c * (r + 0.125) + Vector((0, 0, z)), c, Vector((-c.y, c.x, 0)),
                          palette(i / around, j / (along - 1)), power * flicker(i, j, seed)))
    return led_mesh(items, M)


def facet_leds(frame, M, power=6.0, seed=0.0, board_M=None, palette=nebula):
    """LEDs on the outer face of every rigid board: cols x rows per face. board_M(k) overrides the fold."""
    n, cols, rows = frame["sides"], frame["led_cols"], frame["led_rows"]
    ap, bw = frame["led_apothem"], frame["board_w"]
    z0, z1 = frame["led_z"]
    obs = []
    for k in range(n):
        items = []
        for j in range(rows):
            z = z0 + (z1 - z0) * j / (rows - 1)
            for i in range(cols):
                y = (i - (cols - 1) / 2) * (bw - 1.0) / max(cols - 1, 1)
                items.append((Vector((ap + 0.125, y, z)), Vector((1, 0, 0)), Vector((0, 1, 0)),
                              palette((k * cols + i) / (n * cols), j / (rows - 1)), power * flicker(k * cols + i, j, seed)))
        bm_ = board_M(k) if board_M else R("Z", k * 360 / n)
        obs.append(led_mesh(items, M @ bm_, f"LEDs {k + 1}"))
    return obs


def load_layout(name):
    with open(os.path.join(LAYOUTS, name + ".json")) as f:
        return json.load(f)


OFF = (0.72, 0.7, 0.64)          # unlit 0201: white diffuser package


def pattern_power(e, d, pattern, power, seed):
    """Brightness of one LED for a still frame. 'glow': everything on (dim in reality, see docs);
    'wave': a rising helical band plus sparks, the sparse kind of frame a charlieplex shows brightest."""
    z0, z1 = d["field_z"]
    v = (e["y"] - z0) / (z1 - z0)
    if pattern == "glow":
        return power * flicker(e["line"], e["ring"], seed)
    a = e["line"] / d["pins"]
    band = math.exp(-(((v - 0.55 - 0.18 * math.sin(2 * math.pi * a + seed)) / 0.07) ** 2))
    spark = 1.0 if (math.sin(e["line"] * 12.9898 + e["ring"] * 78.233 + seed * 3.1) * 43758.5453) % 1.0 > 0.94 else 0.0
    return power * max(band, 0.7 * spark)


def layout_leds(name, M, power=6.0, seed=0.0, pattern="glow", flat=False, palette=nebula):
    """Place every 0201 of a charlieplex layout from hardware/flex-led/layouts/<name>.json."""
    d = load_layout(name)
    fr = d["frame"]
    z0, z1 = d["field_z"]
    items = []
    for e in d["leds"]:
        z = e["y"]
        if flat:
            c, nrm = Vector((e["x"] - d["flex_width"] / 2, -0.06 - 0.125, z)), Vector((0, -1, 0))
        elif d["design"] == "round":
            r = fr["led_radius"]
            a = e["x"] / r
            nrm = Vector((math.cos(a), math.sin(a), 0))
            c = nrm * (r + 0.125) + Vector((0, 0, z))
        else:
            ang = 2 * math.pi * e["face"] / fr["sides"]
            ca, sa = math.cos(ang), math.sin(ang)
            ap, u = fr["led_apothem"] + 0.125, e["u"]
            c = Vector((ap * ca - u * sa, ap * sa + u * ca, z))
            nrm = Vector((ca, sa, 0))
        pw = pattern_power(e, d, pattern, power, seed)
        col = palette(e["x"] / d["flex_width"], (z - z0) / (z1 - z0)) if pw > 0.01 else OFF
        items.append((c, nrm, Vector((0, 0, 1)), col, pw))
    return led_mesh(items, M, name)


PILLARS = {"round": ("pillar", "pillar"), "square": ("pillar-square", "pillarSquare"), "hex": ("pillar-hex", "pillarHex")}


def pillar(M, bail=False, lit=True, power=6.0, seed=0.0, explode=None, kind="round", pattern="glow", layout=None):
    folder, key = PILLARS[kind]
    skip = () if bail else ("Bail", "Bail magnet")
    part_M = (lambda n: T(explode.get(n, (0, 0, 0)))) if explode else None
    obs, data = design(folder, key, M, skip=skip, part_M=part_M)
    frame = data["frame"]
    if lit:
        lm = M @ T(explode.get("LED flex", (0, 0, 0))) if explode else M
        obs.append(layout_leds(layout or kind + "_n24", lm, power=power, seed=seed, pattern=pattern))
    return obs, frame


def unfold_M(frame, x0=0.0):
    """Board k laid flat in a row, outer face towards -Y, as the rigid-flex panel comes from JLC."""
    n = frame["sides"]
    pitch = frame["flex_w"]
    mid = frame["board_apothem"] + frame["board_t"] / 2
    return lambda k: T((x0 + k * pitch - (n - 1) * pitch / 2, mid, 0)) @ R("Z", -90) @ R("Z", -k * 360 / n), pitch


def panel(kind, M, power=5.0, seed=0.0, back=False, pattern="glow"):
    """The flex of a faceted pillar laid flat as it comes from JLC: one sheet, FR4 stiffeners behind each face,
    radio parts in the zone above the LED field. back=True turns it round to show the stiffener side."""
    folder, key = PILLARS[kind]
    data = manifest(folder)[key]
    frame = data["frame"]
    bmf, pitch = unfold_M(frame)
    n = frame["sides"]
    if back:
        M = M @ R("Z", 180)
    idx = {b: k for k, b in enumerate(frame["boards"])}
    idx.update(frame["attach"])
    skip = [b for b in data["bodies"] if b not in idx]
    obs, _ = design(folder, key, M, skip=skip, part_M=lambda nme: bmf(idx[nme]))
    obs.append(layout_leds(kind + "_n24", M, power=power, seed=seed, pattern=pattern, flat=True))
    z0, z1 = frame["board_z"]
    mesh = bpy.data.meshes.new("Flex sheet")
    bm = bmesh.new()
    vs = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0, -0.06 + 0.06 - 0.06, (z0 + z1) / 2)) @ Matrix.Diagonal((n * pitch, 0.12, z1 - z0, 1)), verts=vs)
    bm.to_mesh(mesh)
    bm.free()
    mesh.transform(Matrix.Scale(MM, 4))
    obs.append(place("Flex sheet", mesh, material("flex"), M))
    return obs


def leverback(M):
    obs = []
    for key in ("earwire", "lever", "rivet"):
        o, _ = design("leverback", key, M)
        obs += o
    return obs


# --------------------------------------------------------------------------- set dressing
def area(name, loc, target, energy, size, size_y=None, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy * LIGHT_SCALE
    ld.color = color
    if size_y:
        ld.shape, ld.size, ld.size_y = "RECTANGLE", size, size_y
    else:
        ld.shape, ld.size = "DISK", size
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def world(color, strength=1.0):
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*color, 1)
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = w


def concrete_floor(z=0.0, size=3.0, tone=0.16):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    ob = bpy.context.active_object
    m, b = bsdf_mat("Concrete", (tone, tone, tone * 1.02), 0.0, 0.78)
    nt = m.node_tree
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 180
    n.inputs["Detail"].default_value = 10
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (tone * 0.7, tone * 0.7, tone * 0.72, 1)
    ramp.color_ramp.elements[1].color = (tone * 1.25, tone * 1.25, tone * 1.25, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump(m, b, strength=0.25, distance=0.0004, setup=noise_setup(900, 12))
    ob.data.materials.append(m)
    return ob


def gloss_floor(z=0.0, size=3.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    ob = bpy.context.active_object
    m, _ = bsdf_mat("Gloss", (0.008, 0.008, 0.01), 0.0, 0.14)
    ob.data.materials.append(m)
    return ob


def bounds(objs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def camera_fit(objs, yaw, pitch, lens, res, margin=1.15, fstop=None, aim=None):
    lo, hi = bounds(objs)
    centre = aim if aim is not None else (lo + hi) / 2
    radius = (hi - lo).length / 2 * margin
    cd = bpy.data.cameras.new("Camera")
    cd.lens, cd.sensor_width, cd.clip_start, cd.clip_end = lens, 36, 0.001, 20
    cd.sensor_fit = "HORIZONTAL" if res[0] >= res[1] else "VERTICAL"
    fov = 2 * math.atan(18 / lens)
    dist = radius / math.sin(fov / 2)
    d = Vector((math.cos(math.radians(pitch)) * math.sin(math.radians(yaw)),
                -math.cos(math.radians(pitch)) * math.cos(math.radians(yaw)),
                math.sin(math.radians(pitch))))
    cam = bpy.data.objects.new("Camera", cd)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = centre + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = dist
    bpy.context.scene.camera = cam
    return cam, centre, dist


def studio_dark():
    world((0.003, 0.003, 0.004))
    gloss_floor(-0.0)


def industrial(tone=0.16):
    world((0.02, 0.022, 0.025), 1.0)
    concrete_floor(0, tone=tone)


# --------------------------------------------------------------------------- shots
def shot_earring(kind="round"):
    """The pair hanging from their leverbacks, lit."""
    objs = []
    sep = 7.5 if kind == "round" else 8.5
    for k, (x, turn, seed) in enumerate([(-sep, 25, 0.0), (sep, -35, 2.1)]):
        M = T((x, 0, 6)) @ R("Z", turn)
        o, frame = pillar(M, bail=True, power=7.0, seed=seed, kind=kind)
        objs += o
        objs += leverback(M @ T(frame["leverback_origin"]) @ R("X", frame["leverback_rotate_x_deg"]))
    studio_dark()
    res = (1200, 1500)
    cam, c, d = camera_fit(objs, yaw=12, pitch=8, lens=100, res=res, margin=1.12, fstop=11)
    area("Key", c + Vector((-0.12, -0.14, 0.08)), c, 14, 0.18)
    area("Rim L", c + Vector((-0.1, 0.1, 0.02)), c, 30, 0.02, 0.15, color=(0.7, 0.85, 1.0))
    area("Rim R", c + Vector((0.1, 0.1, 0.02)), c, 30, 0.02, 0.15, color=(1.0, 0.8, 0.6))
    area("Top", c + Vector((0, 0.02, 0.2)), c, 4, 0.1)
    return res


def shot_exploded():
    """One earring pulled apart along its axis, glass set to the side."""
    ex = {"Bottom cap": (0, 0, -16), "Contact bush": (0, 0, -12), "Contact pin": (0, 0, -9), "Bottom board": (0, 0, -5),
          "Top board": (0, 0, 5), "Top magnet": (0, 0, 10), "Top cap": (0, 0, 16),
          "Bail": (0, 0, 24), "Bail magnet": (0, 0, 20), "Glass tube": (15, 0, 0)}
    M = T((0, 0, 20)) @ R("Z", -30)
    objs, frame = pillar(M, bail=True, power=5.0, explode=ex)
    objs += leverback(M @ T((0, 0, 24)) @ T(frame["leverback_origin"]) @ R("X", frame["leverback_rotate_x_deg"]))
    studio_dark()
    res = (1200, 1600)
    cam, c, d = camera_fit(objs, yaw=25, pitch=10, lens=85, res=res, margin=1.45)
    area("Key", c + Vector((-0.14, -0.16, 0.1)), c, 20, 0.2)
    area("Rim", c + Vector((0.12, 0.12, 0.05)), c, 25, 0.03, 0.2, color=(0.8, 0.9, 1.0))
    area("Fill", c + Vector((0.16, -0.1, -0.02)), c, 5, 0.2)
    return res


def open_parts(data, key="open"):
    spec = data.get(key)
    if not spec:
        return lambda n: Matrix()
    def f(n):
        if n not in spec["parts"]:
            return Matrix()
        M = about(spec["axis"], spec["angle_deg"], spec["pivot"])
        if "translate" in spec:
            M = T(spec["translate"]) @ M
        return M
    return f


def case_open(folder, key, yaw, pitch, lens, res, closed=False, M=Matrix(), charging=True):
    data = manifest(folder)[key]
    op = open_parts(data)
    la = open_parts(data, "latch")
    part_M = None if closed else (lambda n: op(n) @ la(n) if n in data.get("latch", {}).get("parts", []) else op(n))
    objs, _ = design(folder, key, M, part_M=part_M)
    for k, pl in enumerate(data["pillars"]):
        PM = M @ T(pl["at"]) @ R("Y", pl.get("rotate_y_deg", 0))
        o, _ = pillar(PM, lit=charging, power=1.6, seed=k * 1.7)
        objs += o
    return objs


def lights_industrial(c, scale=1.0):
    area("Key", c + Vector((-0.25, -0.22, 0.3)) * scale, c, 50 * scale * scale, 0.35 * scale)
    area("Hard", c + Vector((0.3, -0.05, 0.22)) * scale, c, 30 * scale * scale, 0.04 * scale, color=(1.0, 0.92, 0.82))
    area("Rim", c + Vector((0.05, 0.35, 0.12)) * scale, c, 30 * scale * scale, 0.05 * scale, 0.3 * scale, color=(0.75, 0.85, 1.0))


def shot_case(folder, key, yaw, pitch, lens=70):
    res = (1920, 1280)
    objs = case_open(folder, key, yaw, pitch, lens, res)
    industrial()
    cam, c, d = camera_fit(objs, yaw=yaw, pitch=pitch, lens=lens, res=res, margin=1.05, fstop=11)
    lights_industrial(c, max(d / 0.3, 0.6))
    return res


def shot_cases():
    """All three concepts closed, side by side."""
    objs = []
    objs += case_open("case-silo", "caseSilo", 0, 0, 0, None, closed=True, M=T((-62, 8, 0)), charging=False)
    objs += case_open("case-fuse", "caseFuse", 0, 0, 0, None, closed=True, M=T((0, -6, 0)) @ R("Z", 8), charging=True)
    objs += case_open("case-rail", "caseRail", 0, 0, 0, None, closed=True, M=T((58, 10, 0)) @ R("Z", -12), charging=False)
    industrial(0.14)
    res = (2200, 1100)
    cam, c, d = camera_fit(objs, yaw=-8, pitch=22, lens=60, res=res, margin=0.95, fstop=13)
    lights_industrial(c, max(d / 0.3, 0.8))
    return res


def shot_lineup():
    """Round flex wrap, square and hexagonal rigid-flex pillars side by side, lit, on their leverbacks."""
    objs = []
    for x, kind, turn, seed in [(-15, "round", 0, 0.0), (0, "square", 30, 1.3), (15, "hex", 15, 2.6)]:
        M = T((x, 0, 6)) @ R("Z", turn)
        o, frame = pillar(M, bail=True, power=9.0, seed=seed, kind=kind, pattern="wave")
        objs += o
        objs += leverback(M @ T(frame["leverback_origin"]) @ R("X", frame["leverback_rotate_x_deg"]))
    studio_dark()
    res = (1800, 1500)
    cam, c, d = camera_fit(objs, yaw=6, pitch=6, lens=100, res=res, margin=1.0, fstop=16)
    area("Key", c + Vector((-0.14, -0.16, 0.1)), c, 18, 0.2)
    area("Rim L", c + Vector((-0.12, 0.1, 0.02)), c, 30, 0.02, 0.15, color=(0.7, 0.85, 1.0))
    area("Rim R", c + Vector((0.12, 0.1, 0.02)), c, 30, 0.02, 0.15, color=(1.0, 0.8, 0.6))
    return res


def shot_unfold():
    """Square and hex: the assembled pillar beside its rigid-flex panel laid flat."""
    objs = []
    for kind, x0, xp in [("square", -40, -18), ("hex", 40, 17)]:
        o, _ = pillar(T((x0, 0, 0)) @ R("Z", -20), bail=True, power=5.0, kind=kind)
        objs += o
        objs += panel(kind, T((xp, 0, 0)), power=5.0, seed=0.7, back=(kind == "hex"))
    studio_dark()
    res = (2200, 1300)
    cam, c, d = camera_fit(objs, yaw=0, pitch=12, lens=85, res=res, margin=1.04, fstop=16)
    area("Key", c + Vector((-0.2, -0.25, 0.15)), c, 40, 0.3)
    area("Rim", c + Vector((0.2, 0.2, 0.08)), c, 30, 0.04, 0.3, color=(0.8, 0.9, 1.0))
    area("Fill", c + Vector((0.25, -0.15, 0.0)), c, 8, 0.3)
    return res


def dots(name, pts, r, h, mat, M):
    """Many small discs (pads, vias) as one mesh; pts in mm on the flat flex, facing -Y."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    for (x, z) in pts:
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r, radius2=r, depth=h)
        bmesh.ops.transform(bm, matrix=Matrix.Translation((x, -0.06 - h / 2, z)) @ Matrix.Rotation(math.pi / 2, 4, "X"), verts=res["verts"])
    bm.to_mesh(me)
    bm.free()
    me.transform(Matrix.Scale(MM, 4))
    return place(name, me, material(mat), M)


def shot_macro(name="round_n30"):
    """The densest layout laid flat: 0201s on their lines, a cathode via beside each, gold tie vias on the helix."""
    d = load_layout(name)
    W, (z0, z1) = d["flex_width"], d["field_z"]
    M = Matrix()
    objs = [layout_leds(name, M, power=7.0, seed=1.1, pattern="wave", flat=True)]
    off = W / 2
    objs.append(dots("Cathode vias", [(e["x"] - off + 0.3, e["y"] - 0.22) for e in d["leds"]], 0.1, 0.02, "gold", M))
    objs.append(dots("Pads", [(e["x"] - off, e["y"] + sg * 0.27) for e in d["leds"] for sg in (-1, 1)], 0.16, 0.015, "gold", M))
    objs.append(dots("Tie vias", [(v["x"] - off, v["y"]) for v in d["vias"]], 0.2, 0.03, "gold", M))
    me = bpy.data.meshes.new("Flex sheet")
    bm = bmesh.new()
    vs = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0, (z0 + z1) / 2)) @ Matrix.Diagonal((W + 2, 0.12, z1 - z0 + 4, 1)), verts=vs)
    bm.to_mesh(me)
    bm.free()
    me.transform(Matrix.Scale(MM, 4))
    sheet = place("Flex sheet", me, material("flex"), M)
    studio_dark()
    res = (2000, 1300)
    focus = Vector((-0.002, 0, (z0 + 0.42 * (z1 - z0)) * MM))
    cam, c, dist = camera_fit([sheet], yaw=-22, pitch=20, lens=100, res=res, margin=0.5, fstop=16, aim=focus)
    area("Key", c + Vector((-0.06, -0.08, 0.06)), c, 1.2, 0.1)
    area("Grazing", c + Vector((0.09, -0.02, -0.01)), c, 2.0, 0.02, 0.1, color=(1.0, 0.85, 0.7))
    return res


SHOTS = {
    "earring": shot_earring,
    "macro": shot_macro,
    "earring_square": lambda: shot_earring("square"),
    "earring_hex": lambda: shot_earring("hex"),
    "lineup": shot_lineup,
    "unfold": shot_unfold,
    "exploded": shot_exploded,
    "case_fuse": lambda: shot_case("case-fuse", "caseFuse", yaw=-28, pitch=38),
    "case_silo": lambda: shot_case("case-silo", "caseSilo", yaw=-20, pitch=28),
    "case_rail": lambda: shot_case("case-rail", "caseRail", yaw=-32, pitch=24),
    "cases": shot_cases,
}


def main():
    a = parse_args()
    sc = setup(a.samples, a.gpu)
    res = SHOTS[a.shot]()
    if a.res:
        res = tuple(int(x) for x in a.res.lower().split("x"))
    sc.render.resolution_x, sc.render.resolution_y = res
    out = os.path.abspath(a.out or os.path.join(HERE, "out", f"{a.shot}.jpg"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if a.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.save_blend))
    sc.render.filepath = out
    if out.lower().endswith((".jpg", ".jpeg")):
        sc.render.image_settings.file_format = "JPEG"
        sc.render.image_settings.quality = 92
    bpy.ops.render.render(write_still=True)
    print(f"[render] wrote {out}")


if __name__ == "__main__":
    main()
