"""Five-minute design-review film: assembly, options, ideas and flagged issues, with captions.

Renders frame by frame (resumable: existing frames are skipped), section by section, then a second
pass lays the frames into an MP4 with caption strips in Blender's sequencer. No ffmpeg needed.

    blender -b -P render/film.py -- --gpu --out render/film                         # all frames (128 spp)
    blender -b -P render/film.py -- --gpu --section fold --every 48 --res 640x360    # quick look
    blender -b -P render/film.py -- --gpu --probe --out render/film/probe            # one frame per section, timed
    blender -b -P render/film.py -- --encode --out render/film                       # MP4 with captions

Run unattended on Chimera with render/chimera_film.sh.
"""
import argparse, json, math, os, sys, time

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import assembly_scene as A          # noqa: E402  (materials, parts, LEDs, lights)
import battery_scene as B           # noqa: E402  (the labelled cell)

FPS = 24
T, R, MM = A.T, A.R, A.MM


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ramp(t, t0, t1):
    return ease((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)


def lerp(a, b, s):
    return a + (b - a) * s


# --------------------------------------------------------------------------- camera
class Cam:
    """A camera that orbits an aim point; every frame sets yaw, pitch, distance, aim and focus."""
    def __init__(self, lens=85, fstop=None):
        cd = bpy.data.cameras.new("FilmCam")
        cd.lens, cd.sensor_width, cd.clip_start, cd.clip_end = lens, 36, 0.001, 20
        cd.sensor_fit = "HORIZONTAL"
        if fstop:
            cd.dof.use_dof, cd.dof.aperture_fstop = True, fstop
        self.ob = bpy.data.objects.new("FilmCam", cd)
        bpy.context.scene.collection.objects.link(self.ob)
        bpy.context.scene.camera = self.ob

    def set(self, aim_mm, dist_mm, yaw, pitch):
        d = Vector((math.cos(math.radians(pitch)) * math.sin(math.radians(yaw)),
                    -math.cos(math.radians(pitch)) * math.cos(math.radians(yaw)),
                    math.sin(math.radians(pitch))))
        aim = Vector(aim_mm) * MM
        self.ob.location = aim + d * dist_mm * MM
        self.ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        self.ob.data.dof.focus_distance = dist_mm * MM


def studio():
    """Dark set with a satin floor: the glossy floor of the stills mirrors the key light as a white blob."""
    A.world((0.003, 0.003, 0.004))
    bpy.ops.mesh.primitive_plane_add(size=3.0)
    m, _ = A.bsdf_mat("Satin", (0.01, 0.01, 0.012), 0.0, 0.45)
    bpy.context.active_object.data.materials.append(m)


def key_lights(c_mm, s=1.0, warm=False):
    c = Vector(c_mm) * MM
    A.area("Key", c + Vector((-0.12, -0.14, 0.09)) * s, c, 16 * s * s, 0.18 * s)
    A.area("Rim L", c + Vector((-0.1, 0.1, 0.03)) * s, c, 26 * s * s, 0.02 * s, 0.15 * s, color=(0.7, 0.85, 1.0))
    A.area("Rim R", c + Vector((0.1, 0.1, 0.03)) * s, c, 26 * s * s, 0.02 * s, 0.15 * s, color=(1.0, 0.8, 0.6))
    A.area("Top", c + Vector((0, 0.02, 0.2)) * s, c, 4 * s * s, 0.1 * s)


# --------------------------------------------------------------------------- animated LEDs
class Leds:
    """One LED mesh built by assembly_scene.layout_leds (6 faces per LED, in layout order)."""
    def __init__(self, ob, layout):
        self.ob, self.d = ob, layout
        self.n = len(layout["leds"])

    def show(self, fn, t):
        """fn(e, t) -> (power, (r, g, b))"""
        pw, col = [], []
        for e in self.d["leds"]:
            p, c = fn(e, t)
            if p < 0.01:
                p, c = 0.0, A.OFF
            pw += [p] * 6
            col += [c[0], c[1], c[2], 1.0] * 6
        me = self.ob.data
        me.attributes["led_power"].data.foreach_set("value", pw)
        me.attributes["led"].data.foreach_set("color", col)
        me.update()


AMBER = (1.0, 0.42, 0.06)


def v_of(e, d):
    z0, z1 = d["field_z"]
    return (e["y"] - z0) / (z1 - z0)


def hash01(*k):
    s = math.sin(sum(a * b for a, b in zip(k, (12.9898, 78.233, 37.719, 4.581)))) * 43758.5453
    return s - math.floor(s)


def pat_wave(power=8.0, seed=0.0, palette=A.nebula, speed=0.14):
    def f(e, t, d=None):
        d = d or f.d
        v, a = v_of(e, d), e["line"] / d["pins"]
        c = ((t * speed + seed) % 1.3) - 0.15
        band = math.exp(-(((v - c - 0.16 * math.sin(2 * math.pi * a + seed * 3)) / 0.07) ** 2))
        k = int(t * 6)
        spark = 1.0 if hash01(e["line"], e["ring"], k, seed) > 0.965 else 0.0
        p = power * max(band, 0.7 * spark)
        return p, palette(e["x"] / d["flex_width"], v)
    return f


def bind(fn, d):
    fn.d = d
    return lambda e, t: fn(e, t, d)


def pat_glow(power, palette=A.nebula, seed=0.0):
    def f(e, t, d=None):
        d = d or f.d
        tw = 0.75 + 0.25 * math.sin(t * 1.3 + e["line"] * 0.7 + e["ring"] * 0.45 + seed)
        return power * tw, palette(e["x"] / d["flex_width"], v_of(e, d))
    return f


# --------------------------------------------------------------------------- sections
SECTIONS = []          # (name, seconds, builder, captions[(t0, t1, text, kind)])


def section(name, seconds, captions):
    def wrap(fn):
        SECTIONS.append((name, seconds, fn, captions))
        return fn
    return wrap


def hanging_pillar(kind, M, pattern, layout=None):
    obs, frame = A.pillar(M, bail=True, lit=False, kind=kind)
    name = layout or f"{kind}_n24"
    leds = Leds(A.layout_leds(name, M), A.load_layout(name))
    lev = A.leverback(M @ T(frame["leverback_origin"]) @ R("X", frame["leverback_rotate_x_deg"]))
    return obs, leds, lev, frame


@section("title", 16, [(1.0, 15.0, "PILLARS OF CREATION\nLight-up earrings · design review, revision 3", "title")])
def s_title():
    studio()
    sets = []
    for x, kind, turn, seed in [(-15, "round", 0, 0.0), (0, "square", 30, 0.4), (15, "hex", 15, 0.8)]:
        M = T((x, 0, 6)) @ R("Z", turn)
        obs, leds, lev, fr = hanging_pillar(kind, M, None)
        sets.append((leds, bind(pat_wave(9.0, seed), leds.d)))
    key_lights((0, 0, 32), 1.2)
    cam = Cam(100, 16)
    def update(t):
        for leds, fn in sets:
            leds.show(fn, t)
        cam.set((0, 0, 37), lerp(360, 320, ease(t / 16)), lerp(-14, 10, t / 16), 6)
    return update


@section("cell", 20, [(0.5, 9.5, "THE CELL: HCC6538\nLiCoO2 3.7 V · 80 mAh · Ø6.5 × 38 mm · 2.8 g", "note"),
                      (10.0, 19.5, "Charge at 0.5C = 40 mA → the nPM1300 is fine\nStill needed: max charge current, cycle life, UN38.3", "note")])
def s_cell():
    objs = {n: B.import_part(n) for n in B.PARTS}
    xs = [v.co.x for v in objs["Sleeve"].data.vertices]
    zs = [v.co.z for v in objs["Sleeve"].data.vertices]
    Rr, L = max(xs) / MM, (max(zs) - min(zs)) / MM
    B.build_materials(objs, Rr, L)
    rig = bpy.data.objects.new("Cell", None)
    bpy.context.scene.collection.objects.link(rig)
    for o in objs.values():
        o.parent = rig
    rig.location = (0, 0, Rr * MM)
    B.world((0.01, 0.011, 0.013))
    B.floor("Mat", (0.045, 0.047, 0.05), 0.7, 380, 0.25)
    c = (0, 0, Rr)
    key_lights(c, 0.55)
    cam = Cam(90, 18)
    def update(t):
        th = math.radians(lerp(-55, -5, t / 20))
        rig.rotation_euler = (0, math.radians(90), th)
        rig.matrix_world = Matrix.Translation((0, 0, Rr * MM)) @ Matrix.Rotation(th, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "Y")
        bpy.context.view_layer.update()
        mid = rig.matrix_world @ Vector((0, 0, (max(zs) + min(zs)) / 2))   # the rig pivots on the cell's end
        cam.set(mid / MM, lerp(175, 150, ease(t / 20)), 20, 18)
    return update


ASSEMBLY = [  # body, offset (mm) it flies in from, start (s)
    ("Bottom cap", (0, 0, -30), 0.5), ("Contact bush", (0, 0, -40), 1.5), ("Contact pin", (0, 0, -48), 2.5),
    ("Bottom board", (0, 0, -22), 5.0), ("Cell", (0, 0, -60), 9.0), ("LED flex", (0, 0, -60), 9.0),
    ("LEDS", (0, 0, -60), 9.0), ("Glass tube", (0, 0, 70), 19.0), ("Top board", (0, 0, 30), 25.0),
    ("Top magnet", (0, 0, 40), 27.5), ("Top cap", (0, 0, 50), 30.0), ("Bail magnet", (0, 0, 60), 33.0),
    ("Bail", (0, 0, 60), 33.0), ("LEVER", (0, 0, 70), 36.0)]


@section("assembly", 44, [
    (0.5, 8.8, "BOTTOM TIP = CHARGE CONTACTS\nGold centre pin (CHG+) in a resin bush, cap ring = GND · any rotation", "note"),
    (9.0, 18.5, "LED WRAP\n552 charlieplexed 0201s from 24 nRF54L15 GPIOs (870 with a co-processor)", "note"),
    (19.0, 24.5, "FROSTED 9 × 0.5 mm GLASS TUBE\nfrosted inside only · 0.38 mm gap helps diffusion", "note"),
    (25.0, 32.5, "ONE MAGNET, IN THE TOP CAP\nnRF54L15 · TMAG5273 hall · mic 1 under it · the magnet is the breakaway", "note"),
    (33.0, 43.5, "HALO-90 LOCKING LEVERBACK + MAGNETIC BAIL\n44 mm tip to tip · ≈ 6.5 g", "note")])
def s_assembly():
    studio()
    M = T((0, 0, 4))
    obs, frame = A.pillar(M, bail=True, lit=False)
    led_ob = A.layout_leds("round_n24", M)
    leds = Leds(led_ob, A.load_layout("round_n24"))
    lev = A.leverback(M @ T(frame["leverback_origin"]) @ R("X", frame["leverback_rotate_x_deg"]))
    parts = {o.name.split(":", 1)[1]: [o] for o in obs}
    parts["LEDS"] = [led_ob]
    parts["LEVER"] = lev
    base = {o: o.matrix_world.copy() for g in parts.values() for o in g}
    fn = bind(pat_glow(5.0), leds.d)
    key_lights((0, 0, 30), 1.1)
    cam = Cam(85, 11)
    def update(t):
        for name, off, t0 in ASSEMBLY:
            s = ramp(t, t0, t0 + 2.2)
            for o in parts.get(name, []):
                o.matrix_world = T([c * (1 - s) for c in off]) @ base[o]
                o.hide_render = t < t0 - 0.01
        lit = ramp(t, 12, 15)
        leds.show(lambda e, tt: (fn(e, tt)[0] * lit, fn(e, tt)[1]), t)
        z = lerp(4, 34, ramp(t, 2, 38))
        cam.set((0, 0, z), lerp(125, 295, ramp(t, 3, 38)), lerp(-35, 40, t / 44), lerp(28, 8, ramp(t, 0, 30)))
    return update


@section("breakaway", 20, [
    (0.5, 8.0, "MAGNETIC BREAKAWAY\nA snag pulls the pillar off the bail; the lever keeps the wire locked in the ear", "note"),
    (8.5, 19.5, "RISK R1 · BREAKAWAY FORCE\nTwo Ø4 N52 through 2 × 0.25 mm floors ≈ 3–4 N vs a 1–2 N target → test Ø3 × 1 or a steel bail", "warn")])
def s_breakaway():
    studio()
    M = T((0, 0, 4))
    obs, leds, lev, frame = hanging_pillar("round", M, None)
    moving = [o for o in obs if not o.name.split(":", 1)[1].startswith("Bail")] + [leds.ob]
    base = {o: o.matrix_world.copy() for o in moving}
    pivot = (0, 0, 4 + frame["length"])
    fn = bind(pat_wave(7.0, 0.3), leds.d)
    key_lights((0, 0, 40), 1.1)
    cam = Cam(85, 11)
    def update(t):
        out = ramp(t, 4.0, 5.2) - ramp(t, 12.5, 14.5)
        swing = math.sin((t - 4) * 4.5) * math.exp(-(t - 4) * 0.6) * 14 if t > 4 else 0
        X = T((18 * out, 0, -22 * out)) @ A.about("Y", swing * out + 22 * out, pivot)
        for o in moving:
            o.matrix_world = X @ base[o]
        leds.show(fn, t)
        cam.set((0, 0, lerp(34, 30, out)), lerp(300, 340, out), lerp(-20, 25, t / 20), 8)
    return update


def pat_lines(power, color=AMBER):
    def f(e, t, d=None):
        d = d or f.d
        n = d["pins"]
        k = (t * 5.0) % n
        dd = (k - e["line"]) % n
        return power * (math.exp(-dd * 1.2) if dd < 4 else 0.0), color
    return f


def pat_rings(power, color=AMBER):
    def f(e, t, d=None):
        d = d or f.d
        n = d["pins"]
        k = (t * 6.0) % n
        dd = (k - e["ring"]) % n
        return power * (math.exp(-dd * 1.1) if dd < 4 else 0.0), color
    return f


@section("patterns", 36, [
    (0.5, 8.5, "SPARSE FRAMES ARE BRIGHT\nA charlieplex lights one common pin at a time; design the animation for it", "note"),
    (9.0, 17.5, "STREAKS ALONG A LINE\nup to 8 LEDs share a 16 mA extra-drive pin · 1/3 duty ≈ 0.7 mA each", "note"),
    (18.0, 26.5, "RINGS AROUND THE PILLAR\ndrive ring j as the common · same 1/3 duty", "note"),
    (27.0, 35.5, "RISK · ALL ON IS DIM\n552 LEDs at 1/72 duty ≈ 28 µA each · and keep it single-colour amber/red (2·Vf > VDD)", "warn")])
def s_patterns():
    studio()
    M = T((0, 0, 0)) @ R("Z", 10)
    obs, leds, lev, frame = hanging_pillar("round", M, None)
    d = leds.d
    wave, lines, rings = bind(pat_wave(9.0, 0.6), d), bind(pat_lines(16.0), d), bind(pat_rings(16.0), d)
    dim = lambda e, t: (0.55, AMBER)
    key_lights((0, 0, 22), 0.9)
    cam = Cam(100, 9)
    def update(t):
        fn = wave if t < 9 else lines if t < 18 else rings if t < 27 else dim
        leds.show(fn, t)
        cam.set((0, 0, 24), lerp(270, 235, ease(t / 36)), lerp(-25, 25, t / 36), lerp(10, 4, t / 36))
    return update


@section("macro", 24, [
    (0.5, 8.0, "THE LINE / RING CHARLIEPLEX\nLED (i, j): anode on axial line i, cathode by a via to ring j · 2 copper layers", "note"),
    (8.5, 15.5, "TIE VIAS ON THE DIAGONAL\njoin line i to ring i · they wrap the pillar as a helix of empty sites", "note"),
    (16.0, 23.5, "RISK · 870 LEDs AT 0.71 mm LINE PITCH\nnear JLC's FPC trace/space/via limits → verify before ordering · 552 at 0.88 mm is comfortable", "warn")])
def s_macro():
    studio()
    d = A.load_layout("round_n30")
    W, (z0, z1) = d["flex_width"], d["field_z"]
    M = Matrix()
    led_ob = A.layout_leds("round_n30", M, flat=True)
    leds = Leds(led_ob, d)
    off = W / 2
    A.dots("Cathode vias", [(e["x"] - off + 0.3, e["y"] - 0.22) for e in d["leds"]], 0.1, 0.02, "gold", M)
    A.dots("Pads", [(e["x"] - off, e["y"] + sg * 0.27) for e in d["leds"] for sg in (-1, 1)], 0.16, 0.015, "gold", M)
    A.dots("Tie vias", [(v["x"] - off, v["y"]) for v in d["vias"]], 0.2, 0.03, "gold", M)
    import bmesh
    me = bpy.data.meshes.new("Flex sheet")
    bm = bmesh.new()
    vs = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0, (z0 + z1) / 2)) @ Matrix.Diagonal((W + 2, 0.12, z1 - z0 + 4, 1)), verts=vs)
    bm.to_mesh(me)
    bm.free()
    me.transform(Matrix.Scale(MM, 4))
    A.place("Flex sheet", me, A.material("flex"), M)
    fn = bind(pat_wave(6.0, 1.1, speed=0.05), d)
    c = Vector((0, 0, (z0 + z1) / 2)) * MM
    A.area("Key", c + Vector((-0.06, -0.08, 0.06)), c, 1.2, 0.1)
    A.area("Grazing", c + Vector((0.09, -0.02, -0.01)), c, 2.0, 0.02, 0.1, color=(1.0, 0.85, 0.7))
    cam = Cam(100, 14)
    def update(t):
        leds.show(fn, t)
        s = ease(t / 24)
        cam.set((lerp(-7, 6, s), 0, lerp(z0 + 8, z1 - 10, s)), lerp(34, 46, s), lerp(-25, 15, s), lerp(22, 12, s))
    return update


def fold_chain(frame, n, alpha):
    """Pose of face k (in face-0 coordinates) when every bend is folded by alpha degrees (0 = flat)."""
    w = frame["flex_w"]
    a = frame["flex_apothem"] - 0.06
    hinge = T((a, w / 2, 0)) @ R("Z", alpha) @ T((-a, w / 2, 0))     # = rotate about the corner, after shifting by w
    poses, P = [], Matrix()
    for k in range(n):
        poses.append(P.copy())
        P = P @ hinge
    return poses


@section("fold", 40, [
    (0.5, 9.0, "FACETED IDEA: ONE FLEX, SIX FACES\nJLC FPC with an FR4 stiffener under each face · JLC makes no rigid-flex", "note"),
    (9.5, 17.5, "BARE POLYIMIDE BENDS\nstiffeners stop 0.25 mm short of each bend · the ring nets cross every bend", "note"),
    (18.0, 27.0, "RADIO ZONE ABOVE THE CELL\nnRF54L15, mic and hall inside · antenna outside, behind a pane → fixes blocker B2", "note"),
    (27.5, 39.5, "HEX: 9.7 mm ACROSS FLATS · 49.5 mm · 552 LEDs · ≈ 7.6 g\ntitanium frame with frosted panes · gold caps, same pogo contacts", "note")])
def s_fold():
    studio()
    n, folder, key = 6, "pillar-hex", "pillarHex"
    data = A.manifest(folder)[key]
    frame = data["frame"]
    th = 360 / n
    Base = T((0, 0, 4)) @ R("Z", -150)
    obs, _ = A.design(folder, key, Base, skip=["Flex wrap"])
    byname = {o.name.split(":", 1)[1]: o for o in obs}
    face_of = {b: k for k, b in enumerate(frame["boards"])}
    face_of.update(frame["attach"])
    import bmesh
    z0, z1 = frame["board_z"]
    w, fo = frame["flex_w"], frame["flex_apothem"]
    d = A.load_layout("hex_n24")
    strips, led_faces = [], []
    for k in range(n):
        me = bpy.data.meshes.new(f"Flex face {k}")
        bm = bmesh.new()
        vs = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.transform(bm, matrix=Matrix.Translation((fo - 0.06, 0, (z0 + z1) / 2)) @ Matrix.Diagonal((0.12, w + 0.03, z1 - z0, 1)), verts=vs)
        bm.to_mesh(me)
        bm.free()
        me.transform(Matrix.Scale(MM, 4))
        strips.append(A.place(f"Flex face {k}", me, A.material("flex"), Base))
        items, idx = [], []
        for e in d["leds"]:
            if e["face"] == k:
                items.append((Vector((frame["led_apothem"] + 0.125, e["u"], e["y"])), Vector((1, 0, 0)), Vector((0, 0, 1)), A.OFF, 0.0))
                idx.append(e)
        ob = A.led_mesh(items, Base, f"LEDs face {k}")
        led_faces.append(Leds(ob, dict(d, leds=idx)))
    shell = ["Frame"] + [b for b in data["bodies"] if b.startswith("Pane")] + ["Top cap", "Top magnet", "Bail", "Bail magnet"]
    bottom = ["Bottom cap", "Contact bush", "Contact pin", "Power board"]
    sbase = {nme: byname[nme].matrix_world.copy() for nme in shell + bottom}
    fn = pat_wave(8.0, 0.2)
    key_lights((0, 0, 28), 1.0)
    cam = Cam(85, 11)
    def update(t):
        alpha = th * ramp(t, 3.0, 15.0)
        poses = fold_chain(frame, n, alpha)
        for k in range(n):
            strips[k].matrix_world = Base @ poses[k]
            led_faces[k].ob.matrix_world = Base @ poses[k]
        for nme, k in face_of.items():
            if nme in byname:
                byname[nme].matrix_world = Base @ poses[k] @ R("Z", -k * th)
        s_shell = ramp(t, 27.5, 31.0)
        for nme in shell:
            o = byname[nme]
            o.matrix_world = T((0, 0, 70 * (1 - s_shell))) @ sbase[nme]
            o.hide_render = t < 27.4
        s_bot = ramp(t, 29.0, 32.0)
        for nme in bottom:
            byname[nme].matrix_world = T((0, 0, -40 * (1 - s_bot))) @ sbase[nme]
            byname[nme].hide_render = t < 28.9
        lit = ramp(t, 15.5, 17.5)
        for lf in led_faces:
            lf.show(lambda e, tt: (fn(e, tt, d)[0] * lit, fn(e, tt, d)[1]), t)
        dist = lerp(240, 270, ramp(t, 0, 15)) if t < 27 else lerp(270, 330, ramp(t, 27, 33))
        cam.set((0, 0, lerp(26, 32, ramp(t, 27, 33))), dist, lerp(-40, 70, t / 40), lerp(30, 12, ramp(t, 0, 25)))
    return update


@section("rf", 20, [
    (0.5, 9.5, "BLOCKER B2 · THE RADIO SITS INSIDE THE METAL TOP CAP\nbrass cap + magnet + cell can around the antenna: 2.4 GHz will not get out", "warn"),
    (10.0, 19.5, "FIXES\nzirconia/resin collar as an RF window · drive the cap as the radiator · or the faceted radio zone", "note")])
def s_rf():
    studio()
    M = Matrix()
    obs, leds, lev, frame = hanging_pillar("round", M, None)
    cap = next(o for o in obs if o.name.endswith(":Top cap"))
    warn = A.bsdf_mat("Warn", (1.0, 0.05, 0.02), 0.0, 0.5)[0]
    b = warn.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (1.0, 0.08, 0.02, 1)
    ghost = A.place("Cap warning", cap.data, warn, cap.matrix_world @ Matrix.Diagonal((1.04, 1.04, 1.02, 1)))
    fn = bind(pat_glow(4.0), leds.d)
    key_lights((0, 0, 40), 0.9)
    cam = Cam(100, 10)
    def update(t):
        pulse = (0.5 + 0.5 * math.sin(t * 4.0)) * (1 - ramp(t, 9.5, 11))
        b.inputs["Emission Strength"].default_value = 2.5 * pulse
        ghost.hide_render = pulse < 0.02
        leds.show(fn, t)
        cam.set((0, 0, lerp(42, 34, ramp(t, 10, 18))), lerp(120, 230, ramp(t, 9, 18)), lerp(-30, 30, t / 20), lerp(16, 8, t / 20))
    return update


def animated_case(folder, key, M=Matrix()):
    data = A.manifest(folder)[key]
    obs, _ = A.design(folder, key, M)
    byname = {o.name.split(":", 1)[1]: o for o in obs}
    base = {o: o.matrix_world.copy() for o in obs}
    def lid(s, spec="open"):
        sp = data.get(spec)
        if not sp:
            return
        for nme in sp["parts"]:
            o = byname[nme]
            o.matrix_world = M @ A.about(sp["axis"], sp["angle_deg"] * s, sp["pivot"]) @ M.inverted() @ base[o]
    return data, byname, lid


@section("case_fuse", 28, [
    (0.5, 8.5, "POGO CHARGING · 3 PINS PER WELL\ncentre pin = CHG+ on the earring's centre pin · two ring pins = GND", "note"),
    (9.0, 16.5, "RISK · HOLD-DOWN\nthe pillar weighs 0.06 N against ~0.75 N of pogo springs → seating magnet under the top cap", "warn"),
    (17.0, 27.5, "RISK · UPSIDE DOWN = SHORT\nthe gold top cap bridges the pins → current-limited, fault-reporting switch per well", "warn")])
def s_case_fuse():
    A.industrial()
    data, byname, lid = animated_case("case-fuse", "caseFuse")
    pillars = []
    for k, pl in enumerate(data["pillars"]):
        PM = T(pl["at"]) @ R("Y", pl.get("rotate_y_deg", 0))
        obs, _ = A.pillar(PM, lit=False)
        led_ob = A.layout_leds("round_n24", PM)
        leds = Leds(led_ob, A.load_layout("round_n24"))
        grp = obs + [led_ob]
        pillars.append((grp, {o: o.matrix_world.copy() for o in grp}, leds, k))
    glow = pat_glow(1.6)
    A.lights_industrial(Vector((0, 0, 10)) * MM, 1.0)
    cam = Cam(70, 16)
    pins = (data["pillars"][0]["at"][0] - 0.3, -7.5, 11)
    def update(t):
        lid(ramp(t, 0.5, 3.0))
        if "latch" in data:
            lid(ramp(t, 0.0, 0.8), "latch")
        for grp, base, leds, k in pillars:
            t0 = 5.0 + 1.2 * k
            drop = 1 - ramp(t, t0, t0 + 2.5)
            slide = 1 - ramp(t, t0 + 2.6, t0 + 3.6)
            X = T((10 * slide, 0, 32 * drop))
            for o in grp:
                o.matrix_world = X @ base[o]
            on = ramp(t, t0 + 3.6, t0 + 5.0)
            leds.show(lambda e, tt, d=leds.d: (glow(e, tt, d)[0] * on * (0.6 + 0.4 * math.sin(tt * 2.2)), glow(e, tt, d)[1]), t)
        s = ramp(t, 2, 14)
        aim = [lerp(a, b, s) for a, b in zip(pins, (0, 0, 10))]
        cam.set(aim, lerp(90, 185, s), lerp(-60, -25, ease(t / 28)), lerp(25, 38, s))
    return update


@section("case_rail", 14, [
    (0.5, 13.5, "RAIL CASE · PRESS PADS\nstanding wells: a TPU pad in the lid pushes each pillar onto its pogo pins", "note")])
def s_case_rail():
    A.industrial()
    data, byname, lid = animated_case("case-rail", "caseRail")
    pillars = []
    for k, pl in enumerate(data["pillars"]):
        PM = T(pl["at"])
        obs, _ = A.pillar(PM, lit=False)
        led_ob = A.layout_leds("round_n24", PM)
        grp = obs + [led_ob]
        pillars.append((grp, {o: o.matrix_world.copy() for o in grp}, Leds(led_ob, A.load_layout("round_n24")), k))
    glow = pat_glow(1.6)
    A.lights_industrial(Vector((0, 0, 30)) * MM, 1.0)
    cam = Cam(70, 10)
    def update(t):
        lid(ramp(t, 0.3, 2.3) - ramp(t, 9.0, 11.0))
        for grp, base, leds, k in pillars:
            t0 = 2.5 + 0.8 * k
            X = T((0, 0, 45 * (1 - ramp(t, t0, t0 + 3.0))))
            for o in grp:
                o.matrix_world = X @ base[o]
            on = ramp(t, 11, 12.5)
            leds.show(lambda e, tt, d=leds.d: (glow(e, tt, d)[0] * (0.3 + on), glow(e, tt, d)[1]), t)
        cam.set((0, 0, 34), lerp(300, 270, ease(t / 14)), lerp(-35, -10, t / 14), 28)
    return update


@section("cases_all", 12, [
    (0.5, 11.5, "THREE INDUSTRIAL CASES\nsilo · fuse block · rail — CNC aluminium, SLA resin, FDM ASA, TPU feet", "note")])
def s_cases_all():
    objs = []
    objs += A.case_open("case-silo", "caseSilo", 0, 0, 0, None, closed=True, M=T((-62, 8, 0)), charging=False)
    objs += A.case_open("case-fuse", "caseFuse", 0, 0, 0, None, closed=True, M=T((0, -6, 0)) @ R("Z", 8), charging=True)
    objs += A.case_open("case-rail", "caseRail", 0, 0, 0, None, closed=True, M=T((58, 10, 0)) @ R("Z", -12), charging=False)
    A.industrial(0.14)
    A.lights_industrial(Vector((0, 0, 20)) * MM, 1.4)
    cam = Cam(60, 13)
    def update(t):
        cam.set((0, 2, 22), lerp(300, 260, ease(t / 12)), lerp(-20, 15, t / 12), 22)
    return update


@section("outro", 30, [
    (0.5, 9.5, "NEXT STEPS\n1 · capacity test + UN38.3 for the HCC6538     2 · RF mock-up of the capped tube", "note"),
    (10.0, 19.5, "NEXT STEPS\n3 · breakaway and pogo insertion tests     4 · round_n24 LED test coupon on JLC flex", "note"),
    (20.0, 29.5, "PILLARS OF CREATION\n5 · JLC 6-layer top and bottom boards     github.com/openKolibri/pillars-of-creation", "title")])
def s_outro():
    studio()
    sets = []
    for x, kind, turn, seed in [(-15, "round", 0, 0.0), (0, "square", 30, 0.4), (15, "hex", 15, 0.8)]:
        M = T((x, 0, 6)) @ R("Z", turn)
        obs, leds, lev, fr = hanging_pillar(kind, M, None)
        sets.append((leds, bind(pat_wave(9.0, seed + 0.5), leds.d)))
    key_lights((0, 0, 32), 1.2)
    cam = Cam(100, 16)
    def update(t):
        for leds, fn in sets:
            leds.show(fn, t)
        cam.set((0, 0, 37), lerp(320, 420, ease(t / 30)), lerp(12, -18, t / 30), lerp(6, 14, t / 30))
    return update


# --------------------------------------------------------------------------- driver
def timeline():
    out, f = [], 0
    for name, secs, fn, caps in SECTIONS:
        n = int(round(secs * FPS))
        out.append((name, f, n, fn, caps))
        f += n
    return out, f


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=os.path.join(HERE, "film"))
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--res", default="1920x1080")
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--section", action="append")
    p.add_argument("--every", type=int, default=1, help="render every Nth frame (previews)")
    p.add_argument("--probe", action="store_true", help="one frame from the middle of each section, timed")
    p.add_argument("--max", type=int, default=0, help="at most N frames per section (timing)")
    p.add_argument("--encode", action="store_true")
    p.add_argument("--still", type=int, action="append", help="with --encode: render just this frame, captions on")
    return p.parse_args(argv)


def keep_awake():
    """Windows: hold a 'system required' power request while this process runs (released when it exits)."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def render_sections(a):
    tl, total = timeline()
    frames_dir = os.path.join(a.out, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    res = tuple(int(x) for x in a.res.lower().split("x"))
    log = open(os.path.join(a.out, "progress.log"), "a")
    keep_awake()
    left = sum(1 for name, f0, n, fn, caps in tl if not a.section or name in a.section
               for i in ([n // 2] if a.probe else range(0, n, a.every))
               if not os.path.exists(os.path.join(frames_dir, f"f_{f0 + i + 1:05d}.jpg")))
    recent = []
    for name, f0, n, fn, caps in tl:
        if a.section and name not in a.section:
            continue
        frames = [n // 2] if a.probe else list(range(0, n, a.every))
        todo = [i for i in frames if not os.path.exists(os.path.join(frames_dir, f"f_{f0 + i + 1:05d}.jpg"))]
        if a.max:
            todo = todo[:a.max]
        if not todo:
            print(f"[film] {name}: done already")
            continue
        sc = A.setup(a.samples, a.gpu)
        A.MATS.clear()
        A.MESH_CACHE.clear()
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.resolution_percentage = 100
        sc.render.use_persistent_data = True
        # OIDN on the CPU costs ~10 s a 1080p frame on Chimera; on the GPU the whole frame takes ~3 s at 128 spp
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
        if hasattr(sc.cycles, "denoising_use_gpu"):
            sc.cycles.denoising_use_gpu = a.gpu
        sc.render.image_settings.file_format = "JPEG"
        sc.render.image_settings.quality = 94
        sc.render.fps = FPS
        update = fn()
        for ob in sc.objects:
            if ob.type == "LIGHT":
                ob.visible_camera = False
        for i in todo:
            t0 = time.time()
            update(i / FPS)
            path = os.path.join(frames_dir, f"f_{f0 + i + 1:05d}.jpg")
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
            dt = time.time() - t0
            left -= 1
            recent = (recent + [dt])[-60:]
            eta = left * sum(recent) / len(recent)
            msg = (f"[film] {name} frame {f0 + i + 1}/{total} ({i + 1}/{n}) {dt:.1f}s"
                   f" | {left} left, ETA {eta / 3600:.1f} h (~{time.strftime('%a %H:%M', time.localtime(time.time() + eta))})")
            print(msg)
            log.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
            log.flush()


def encode(a):
    """Frames + caption strips → MP4 (H.264) with Blender's sequencer."""
    keep_awake()
    tl, total = timeline()
    frames_dir = os.path.join(a.out, "frames")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    res = tuple(int(x) for x in a.res.lower().split("x"))
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, total
    ed = sc.sequence_editor_create()
    strips = ed.strips if hasattr(ed, "strips") else ed.sequences
    files = sorted(f for f in os.listdir(frames_dir) if f.endswith(".jpg"))
    # one image strip per contiguous run, so a missing frame never shifts the rest
    nums = [int(f[2:7]) for f in files]
    run = []
    def flush(run):
        if not run:
            return
        kw = dict(name=f"frames {run[0]}", filepath=os.path.join(frames_dir, f"f_{run[0]:05d}.jpg"), channel=1, frame_start=run[0])
        try:
            st = strips.new_image(fit_method="FIT", **kw)
        except TypeError:
            st = strips.new_image(**kw)
        for k in run[1:]:
            st.elements.append(f"f_{k:05d}.jpg")
        if hasattr(st, "frame_final_duration"):
            st.frame_final_duration = len(run)
    for k in nums:
        if run and k != run[-1] + 1:
            flush(run)
            run = []
        run.append(k)
    flush(run)
    ch = 2
    for name, f0, n, fn, caps in tl:
        for (c0, c1, text, kind) in caps:
            fs, fe = f0 + int(c0 * FPS) + 1, f0 + int(c1 * FPS) + 1
            head, _, sub = text.partition("\n")
            k = res[1] / 1080
            for line, size, y, col in [(head, 46 if kind == "title" else 38, 0.155, (1, 0.35, 0.25, 1) if kind == "warn" else (1, 1, 1, 1)),
                                       (sub, 28, 0.088, (0.86, 0.88, 0.9, 1))]:
                if not line:
                    continue
                kw = dict(name=f"{name} {c0} {size}", type="TEXT", channel=ch, frame_start=fs)
                try:
                    s = strips.new_effect(length=fe - fs, **kw)
                except TypeError:
                    s = strips.new_effect(frame_end=fe, **kw)
                s.text, s.font_size, s.color = line, size * k, col
                if hasattr(s, "wrap_width"):
                    s.wrap_width = 0.92
                s.location = (0.5, y)
                for attr, val in (("anchor_x", "CENTER"), ("anchor_y", "CENTER"), ("align_x", "CENTER")):
                    if hasattr(s, attr):
                        setattr(s, attr, val)
                s.use_shadow = True
                if hasattr(s, "use_outline"):
                    s.use_outline, s.outline_color, s.outline_width = True, (0, 0, 0, 0.8), 0.08
                if hasattr(s, "use_box"):
                    s.use_box = True
                    s.box_color = (0, 0, 0, 0.55)
                    if hasattr(s, "box_margin"):
                        s.box_margin = 0.012
                ch = 2 + (ch - 1) % 6
    ims = sc.render.image_settings
    if hasattr(ims, "media_type"):
        ims.media_type = "VIDEO"
    ims.file_format = "FFMPEG"
    ff = sc.render.ffmpeg
    ff.format, ff.codec = "MPEG4", "H264"
    ff.constant_rate_factor = "HIGH"
    ff.ffmpeg_preset = "GOOD"
    sc.render.use_sequencer = True
    out = os.path.join(a.out, "pillars_design_review.mp4")
    if a.still:
        for f in a.still:
            sc.frame_set(f)
            if hasattr(ims, "media_type"):
                ims.media_type = "IMAGE"
            ims.file_format = "JPEG"
            sc.render.filepath = os.path.join(a.out, f"still_{f:05d}.jpg")
            bpy.ops.render.render(write_still=True)
        return
    sc.render.filepath = out
    bpy.ops.render.render(animation=True)
    print(f"[film] wrote {out}")


def main():
    a = parse_args()
    a.out = os.path.abspath(a.out)
    if a.encode:
        encode(a)
    else:
        render_sections(a)
        tl, total = timeline()
        print(f"[film] timeline {total} frames = {total / FPS:.0f} s")


if __name__ == "__main__":
    main()
