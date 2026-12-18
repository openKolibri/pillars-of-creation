"""Ten-second vertical (9:16) action reel for Instagram Stories, cut from the film's scenes.

Reuses the section builders in film.py (same parts, lights and LED patterns) with tight vertical
cameras, sped-up section time, a punch-in at the start of every shot and big kinetic titles.

    blender -b -P render/reel.py -- --gpu --out render/out/reel                          # 300 frames, 128 spp
    blender -b -P render/reel.py -- --res 270x480 --samples 16 --every 6 --out /tmp/reel  # quick look
    blender -b -P render/reel.py -- --encode --out render/out/reel                       # MP4 with titles

Run unattended on Chimera with render/chimera_film.sh reel-start.
"""
import argparse, math, os, sys, time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film as F                    # noqa: E402
A = F.A

FPS = 30
lerp, ease = F.lerp, F.ease


def out_cubic(u):
    u = min(max(u, 0.0), 1.0)
    return 1 - (1 - u) ** 3


# --------------------------------------------------------------------------- shots
# name, section, frames, section time (start, end) s, lens, f-stop, camera(u, section aim) -> aim, dist, yaw, pitch
SHOTS = [
    ("leds", "macro", 21, (3.0, 11.0), 100, 12,
     lambda u, a0: ((lerp(-3, 1, u), 0, lerp(14, 24, u)), lerp(44, 32, u), lerp(-34, -14, u), lerp(24, 16, u))),
    ("streak", "patterns", 18, (2.0, 5.0), 100, 10,
     lambda u, a0: ((0, 0, lerp(20, 23, u)), lerp(175, 150, u), lerp(18, 34, u), 6)),
    ("cell", "cell", 24, (0.0, 20.0), 60, 12,
     lambda u, a0: (a0, lerp(150, 118, u), lerp(78, 46, u), lerp(34, 24, u))),
    ("build", "assembly", 30, (7.6, 16.0), 85, 11,
     lambda u, a0: ((0, 0, lerp(16, 24, u)), lerp(190, 170, u), lerp(-44, -12, u), lerp(18, 12, u))),
    ("close", "assembly", 30, (18.0, 39.0), 85, 11,
     lambda u, a0: ((0, 0, lerp(28, 36, u)), lerp(250, 240, u), lerp(4, 36, u), lerp(14, 8, u))),
    ("fold", "fold", 33, (2.0, 17.5), 85, 11,
     lambda u, a0: ((0, 0, 28), lerp(205, 160, u), lerp(-40, 22, u), lerp(26, 14, u))),
    ("shell", "fold", 18, (27.6, 33.0), 85, 11,
     lambda u, a0: ((0, 0, 32), lerp(215, 200, u), lerp(42, 62, u), 10)),
    ("snap", "breakaway", 24, (3.7, 6.8), 85, 11,
     lambda u, a0: ((6, 0, 27), lerp(240, 225, u), lerp(-14, 10, u), 8)),
    ("rings", "patterns", 18, (18.0, 22.5), 100, 10,
     lambda u, a0: ((0, 0, 21), lerp(165, 145, u), lerp(-38, -18, u), 8)),
    ("case", "case_fuse", 27, (4.3, 10.8), 60, 14,
     lambda u, a0: ((0, 0, 9), lerp(215, 185, u), lerp(-52, -30, u), lerp(46, 40, u))),
    ("cases", "cases_all", 15, (0.0, 4.0), 60, 13,
     lambda u, a0: ((0, 2, 12), lerp(360, 330, u), lerp(70, 84, u), 48)),
    ("hero", "title", 42, (2.0, 7.0), 100, 16,
     lambda u, a0: ((0, 0, 41), lerp(310, 280, u), lerp(-9, 7, u), 5)),
]

# start, end frame (0-based, end exclusive), headline, sub
TITLES = [
    (0, 39, "870 LEDs", "charlieplexed 0201s on flex"),
    (39, 63, "Ø6.5 mm CELL", "80 mAh Li-ion inside the pillar"),
    (63, 123, "BUILT AROUND IT", "nRF54 Bluetooth · mics · hall sensor"),
    (123, 174, "FLAT FLEX\n→ HEX PILLAR", "one flex, six faces"),
    (174, 198, "MAGNETIC\nBREAKAWAY", "snags pull free · the lever stays locked"),
    (198, 216, "PROGRAMMABLE\nLIGHT", "streaks · rings · sound-reactive"),
    (216, 258, "POGO-PIN\nCHARGING CASES", "CNC aluminium · resin · FDM"),
    (258, 300, "PILLARS OF\nCREATION", "light-up earring concept · open hardware"),
]
FLASHES = [63, 123, 174, 216, 258]


def timeline():
    out, f = [], 0
    for s in SHOTS:
        out.append((f,) + s)
        f += s[2]
    return out, f


def section_builder(name):
    return next(fn for n, secs, fn, caps in F.SECTIONS if n == name)


def frame_cam(sc, lens, fstop, aim, dist, yaw, pitch):
    ob = sc.camera
    cd = ob.data
    cd.sensor_fit, cd.sensor_height, cd.lens = "VERTICAL", 36, lens
    cd.dof.use_dof, cd.dof.aperture_fstop = True, fstop
    d = Vector((math.cos(math.radians(pitch)) * math.sin(math.radians(yaw)),
                -math.cos(math.radians(pitch)) * math.cos(math.radians(yaw)),
                math.sin(math.radians(pitch))))
    ob.location = Vector(aim) * F.MM + d * dist * F.MM
    ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cd.dof.focus_distance = dist * F.MM


def section_aim(sc):
    """Where the section's own camera was looking (mm): shots can reuse it."""
    ob = sc.camera
    fwd = ob.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    return tuple((ob.matrix_world.translation + fwd * ob.data.dof.focus_distance) / F.MM)


# --------------------------------------------------------------------------- render
def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=os.path.join(HERE, "out", "reel"))
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--res", default="1080x1920")
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--shot", action="append")
    p.add_argument("--every", type=int, default=1)
    p.add_argument("--encode", action="store_true")
    p.add_argument("--still", type=int, action="append", help="with --encode: just this frame (1-based), titles on")
    return p.parse_args(argv)


def frame_path(frames_dir, k):
    return os.path.join(frames_dir, f"r_{k + 1:04d}.jpg")


def render(a):
    tl, total = timeline()
    frames_dir = os.path.join(a.out, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    res = tuple(int(x) for x in a.res.lower().split("x"))
    log = open(os.path.join(a.out, "progress.log"), "a")
    F.keep_awake()
    jobs = {}                                   # section -> shots, so each scene is built once
    for f0, name, sec, n, tr, lens, fstop, cam in tl:
        if a.shot and name not in a.shot:
            continue
        todo = [i for i in range(0, n, a.every) if not os.path.exists(frame_path(frames_dir, f0 + i))]
        if todo:
            jobs.setdefault(sec, []).append((f0, name, n, tr, lens, fstop, cam, todo))
    left = sum(len(j[-1]) for js in jobs.values() for j in js)
    for sec, shots in jobs.items():
        sc = A.setup(a.samples, a.gpu)
        A.MATS.clear()
        A.MESH_CACHE.clear()
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.resolution_percentage = 100
        sc.render.use_persistent_data = True
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
        if hasattr(sc.cycles, "denoising_use_gpu"):
            sc.cycles.denoising_use_gpu = a.gpu
        sc.render.image_settings.file_format = "JPEG"
        sc.render.image_settings.quality = 95
        update = section_builder(sec)()
        for ob in sc.objects:
            if ob.type == "LIGHT":
                ob.visible_camera = False
        for f0, name, n, tr, lens, fstop, cam, todo in shots:
            for i in todo:
                t0 = time.time()
                u = i / max(n - 1, 1)
                update(lerp(tr[0], tr[1], u))
                bpy.context.view_layer.update()
                aim, dist, yaw, pitch = cam(out_cubic(u), section_aim(sc))
                punch = 1 + 0.22 * (1 - out_cubic(min(u * 3.5, 1.0)))          # snap-zoom in on every cut
                frame_cam(sc, lens, fstop, aim, dist * punch, yaw, pitch)
                sc.render.filepath = frame_path(frames_dir, f0 + i)
                bpy.ops.render.render(write_still=True)
                dt = time.time() - t0
                left -= 1
                msg = f"[reel] {name} frame {f0 + i + 1}/{total} {dt:.1f}s | {left} left, ETA ~{left * dt / 60:.0f} min"
                print(msg)
                log.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
                log.flush()


# --------------------------------------------------------------------------- encode
def text_strip(strips, name, text, fs, fe, size, y, col, k, ch, anchor_y="CENTER", font=None):
    kw = dict(name=name, type="TEXT", channel=ch, frame_start=fs)
    try:
        s = strips.new_effect(length=fe - fs, **kw)
    except TypeError:
        s = strips.new_effect(frame_end=fe, **kw)
    s.text, s.color = text, col
    if font and hasattr(s, "font"):
        s.font = font
    if hasattr(s, "use_bold"):
        s.use_bold = not (font and "Arial" in font.filepath)
    if hasattr(s, "wrap_width"):
        s.wrap_width = 0.9
    s.location = (0.5, y)
    for attr, val in (("anchor_x", "CENTER"), ("anchor_y", anchor_y), ("align_x", "CENTER")):
        if hasattr(s, attr):
            setattr(s, attr, val)
    s.use_shadow = True
    if hasattr(s, "shadow_offset"):
        s.shadow_offset = 0.06
    if hasattr(s, "use_outline"):
        s.use_outline, s.outline_color, s.outline_width = True, (0, 0, 0, 0.9), 0.16
    # pop: oversize on the first frames, settle in 4 frames
    try:
        s.font_size = size * k * 1.35
        s.keyframe_insert("font_size", frame=fs)
        s.font_size = size * k
        s.keyframe_insert("font_size", frame=fs + 4)
    except Exception:
        s.font_size = size * k
    return s


def load_font(paths):
    for p in paths:
        if os.path.exists(p):
            try:
                return bpy.data.fonts.load(p)
            except Exception:
                pass
    return None


def encode(a):
    F.keep_awake()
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
    nums = sorted(int(f[2:6]) for f in os.listdir(frames_dir) if f.startswith("r_") and f.endswith(".jpg"))
    run = []
    def flush(run):
        if not run:
            return
        kw = dict(name=f"frames {run[0]}", filepath=os.path.join(frames_dir, f"r_{run[0]:04d}.jpg"), channel=1, frame_start=run[0])
        try:
            st = strips.new_image(fit_method="FIT", **kw)
        except TypeError:
            st = strips.new_image(**kw)
        for j in run[1:]:
            st.elements.append(f"r_{j:04d}.jpg")
        if hasattr(st, "frame_final_duration"):
            st.frame_final_duration = len(run)
    for j in nums:
        if run and j != run[-1] + 1:
            flush(run)
            run = []
        run.append(j)
    flush(run)
    k = res[0] / 1080
    ch = 2
    sc.view_settings.view_transform = "Standard"           # the frames are display-ready: no second AgX pass
    inter = os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts", "Inter.woff2")
    heavy = load_font(["C:/Windows/Fonts/ariblk.ttf", "/System/Library/Fonts/Supplemental/Arial Black.ttf", inter])
    font = load_font([inter])
    # Stories UI covers ~13 % at the top and ~18 % at the bottom: keep titles in the band between
    for f0, f1, head, sub in TITLES:
        text_strip(strips, f"h {f0}", head, f0 + 1, f1 + 1, 86, 0.775, (1, 1, 1, 1), k, ch, "BOTTOM", heavy)
        text_strip(strips, f"s {f0}", sub, f0 + 2, f1 + 1, 42, 0.765, (1.0, 0.74, 0.45, 1), k, ch + 1, "TOP", font)
        ch = 2 + (ch % 4)
    for f in FLASHES:
        kw = dict(name=f"flash {f}", type="COLOR", channel=9, frame_start=f + 1)
        try:
            s = strips.new_effect(length=3, **kw)
        except TypeError:
            s = strips.new_effect(frame_end=f + 4, **kw)
        s.color = (1.0, 0.86, 0.7)
        s.blend_type = "ADD"
        s.blend_alpha = 0.75
        s.keyframe_insert("blend_alpha", frame=f + 1)
        s.blend_alpha = 0.0
        s.keyframe_insert("blend_alpha", frame=f + 4)
    ims = sc.render.image_settings
    sc.render.use_sequencer = True
    if a.still:
        for f in a.still:
            sc.frame_set(f)
            if hasattr(ims, "media_type"):
                ims.media_type = "IMAGE"
            ims.file_format = "JPEG"
            sc.render.filepath = os.path.join(a.out, f"still_{f:04d}.jpg")
            bpy.ops.render.render(write_still=True)
        return
    if hasattr(ims, "media_type"):
        ims.media_type = "VIDEO"
    ims.file_format = "FFMPEG"
    ff = sc.render.ffmpeg
    ff.format, ff.codec = "MPEG4", "H264"
    ff.constant_rate_factor = "HIGH"
    ff.ffmpeg_preset = "GOOD"
    ff.gopsize = FPS
    out = os.path.join(a.out, "pillars_reel_story.mp4")
    sc.render.filepath = out
    bpy.ops.render.render(animation=True)
    print(f"[reel] wrote {out}")


def main():
    a = parse_args()
    a.out = os.path.abspath(a.out)
    if a.encode:
        encode(a)
    else:
        render(a)
        print(f"[reel] {timeline()[1]} frames = {timeline()[1] / FPS:.1f} s")


if __name__ == "__main__":
    main()
