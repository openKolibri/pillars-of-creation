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
        m, b = bsdf_mat(tag, (0.9, 0.96, 1.0), 0.0, 0.3, **{"Transmission Weight": 0.6, "Emission Color": (0.25, 0.9, 0.85, 1), "Emission Strength": 2.2})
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


def leds(frame, M, power=6.0, around=16, along=15, palette=nebula, seed=0.0):
    """Variant A: 16 x 15 charlieplexed 0201s on the flex wrap, as one mesh with colour attributes."""
    r = frame["led_radius"]
    z0, z1 = frame["led_z"]
    me = bpy.data.meshes.new("LEDs")
    bm = bmesh.new()
    pows = []
    for j in range(along):
        z = z0 + (z1 - z0) * j / (along - 1)
        for i in range(around):
            a = 2 * math.pi * (i + 0.5 * (j % 2)) / around
            c = Vector((math.cos(a), math.sin(a), 0))
            t = Vector((-math.sin(a), math.cos(a), 0))
            res = bmesh.ops.create_cube(bm, size=1.0)
            vs = res["verts"]
            S = Matrix.Diagonal((0.25, 0.6, 0.3, 1))      # thickness (radial), length (tangent), width (axial)
            rot = Matrix((c, t, (0, 0, 1))).transposed().to_4x4()
            loc = Matrix.Translation((c * (r + 0.125)) + Vector((0, 0, z)))
            bmesh.ops.transform(bm, matrix=loc @ rot @ S, verts=vs)
            pows.append(0.55 + 0.45 * (0.5 + 0.5 * math.sin(i * 2.3 + j * 1.7 + seed)))
    bm.to_mesh(me)
    bm.free()
    ca = me.color_attributes.new("led", "FLOAT_COLOR", "FACE")
    pa = me.attributes.new("led_power", "FLOAT", "FACE")
    for k, poly in enumerate(me.polygons):
        led = k // 6
        col = palette((led % around) / around, (led // around) / (along - 1))
        ca.data[k].color = (*col, 1)
        pa.data[k].value = power * pows[led]
    me.transform(Matrix.Scale(MM, 4))
    ob = bpy.data.objects.new("LEDs", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.matrix_world = M
    ob.data.materials.append(material("led"))
    return ob


def pillar(M, bail=False, lit=True, power=6.0, seed=0.0, explode=None):
    skip = () if bail else ("Bail", "Bail magnet")
    part_M = (lambda n: T(explode.get(n, (0, 0, 0)))) if explode else None
    obs, data = design("pillar", "pillar", M, skip=skip, part_M=part_M)
    frame = data["frame"]
    if lit:
        lm = M @ T(explode.get("LED flex", (0, 0, 0))) if explode else M
        obs.append(leds(frame, lm, power=power, seed=seed))
    return obs, frame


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
def shot_earring():
    """The pair hanging from their leverbacks, lit."""
    objs = []
    for k, (x, turn, seed) in enumerate([(-7.5, 25, 0.0), (7.5, -35, 2.1)]):
        M = T((x, 0, 6)) @ R("Z", turn)
        o, frame = pillar(M, bail=True, power=7.0, seed=seed)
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
    ex = {"Bottom cap": (0, 0, -16), "Bottom magnet": (0, 0, -10), "Bottom board": (0, 0, -5),
          "Top board": (0, 0, 5), "Top magnet": (0, 0, 10), "Top cap": (0, 0, 16),
          "Bail": (0, 0, 24), "Bail magnet": (0, 0, 20), "Glass tube": (15, 0, 0)}
    M = T((0, 0, 20)) @ R("Z", -30)
    objs, frame = pillar(M, bail=True, power=5.0, explode=ex)
    objs += leverback(M @ T((0, 0, 24)) @ T(frame["leverback_origin"]) @ R("X", frame["leverback_rotate_x_deg"]))
    studio_dark()
    res = (1200, 1600)
    cam, c, d = camera_fit(objs, yaw=25, pitch=10, lens=85, res=res, margin=1.08)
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


SHOTS = {
    "earring": shot_earring,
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
