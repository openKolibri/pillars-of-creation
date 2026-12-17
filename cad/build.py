"""Generate the Pillars of Creation CAD with the SolidCraft CLI.

    python3 cad/build.py                 # everything
    python3 cad/build.py pillar caseFuse # some designs

Each design is written to cad/<name>/ as <name>.sc (parametric SolidCraft), <name>.step and
mesh/<body>.stl, plus bodies.json, which maps every body to a material tag for render/assembly_scene.py.

The leverback earwire (earwire, lever, rivet) is copied from openKolibri/halo-90
(case/solidcraft/build.py at 4be028b), with the traced curves in cad/leverback/archive-curves.json.

Units are mm. Z is up. The pillar stands with its bottom (CHG-) cap tip at z = 0.
"""
import json, math, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLI = shutil.which("solidcraft-cli") or "/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli"
C, P, BODIES = [], {}, {}


# ----------------------------------------------------------------------------- helpers (halo-90 style)
def params(**kw): P.update(kw)
def cmd(command, **kw): C.append(dict(command=command, params=kw))
def primitive(kind, name, operation, mat=None, **kw):
    if operation == 'new':
        kw.setdefault('body_name', name)
        BODIES[kw['body_name']] = mat or 'default'
    cmd('solid.' + kind, name=name, operation=operation, **kw)
def cyl(name, r, z, h, op='cut', x=0, y=0, **kw):
    primitive('cylinder', name, op, base=[x, y, z], radius=r, height=h, **kw)
def xcyl(name, r, x, y, z, h, op='cut', **kw):        # cylinder along +X starting at x
    primitive('cylinder', name, op, base=[x, y, z], radius=r, height=h, axis=[1, 0, 0], **kw)
def ycyl(name, r, x, y, z, h, op='cut', **kw):        # cylinder along +Y starting at y
    primitive('cylinder', name, op, base=[x, y, z], radius=r, height=h, axis=[0, 1, 0], **kw)
def box(name, x, y, z, l, w, h, op='cut', **kw):
    primitive('box', name, op, corner=[x, y, z], length=l, width=w, height=h, **kw)
def edge(name, size, pts, rounding=False, **kw):
    cmd('solid.fillet' if rounding else 'solid.chamfer', name=name, edges=pts,
        **({'radius': size} if rounding else {'distance': size}), **kw)
def sketch(name, z, plane='XY'): cmd('sketch.create', plane=plane, offset=z, name=name)
def line(pts, closed=False): cmd('sketch.line', points=pts, closed=closed, infer=False)
def finish():
    cmd('sketch.solve'); cmd('sketch.finish')
def extrude(name, h, op, **kw):
    finish(); primitive('extrude', name, op, distance=h, **kw)
def sign(x, s): return f'-({x})' if s < 0 else x
def loop(name, points, z, h, op='cut', plane='XY', **kw):
    """The first vertex is followed by line endpoints or (via, end) arcs."""
    sketch(name + ' outline', z, plane)
    prev = points[0]
    for v in points[1:] + [points[0]]:
        if isinstance(v, tuple):
            via, b = v
            cmd('sketch.arc.three_point', start=prev, through=via, end=b)
        else:
            b = v
            if prev != b: line([prev, b])
        prev = b
    extrude(name, h, op, **kw)
def hexsocket(name, x, y, ztop, across, depth):
    """Hex socket cut down into a screw head whose top face is at ztop."""
    sketch(name + ' hex', ztop)
    cmd('sketch.polygon.circumscribed', center=[x, y], radius=across / 2, sides=6)
    finish()
    primitive('extrude', name, 'cut', distance=depth, direction='negative')
def button_screw(name, x, y, z, r=1.6, h=1.0, mat='steel_black'):
    cyl(name, r, z, h, 'new', x, y, mat=mat)
    edge(name + ' dome', h * 0.6, [[x + r, y, z + h]], True)
    hexsocket(name + ' socket', x, y, z + h, r * 0.9, h * 0.6)


# ----------------------------------------------------------------------------- leverback (copied from halo-90)
def hardware():
    params(wireD=.8, wireScale=1, ringID=1.85, ringOD=2.7, paddleT=.6, rivetD=.55, rivetHead=.8,
           rivetRise=.12, metal=.15, wirePlay=.1, gap='wireD+wirePlay', foldR='gap/2+metal',
           pivotX='-3.327392668*wireScale', pivotY='2.938325719*wireScale')
    return json.loads((ROOT / 'leverback' / 'archive-curves.json').read_text())
def scale(p, k='wireScale'): return [f'{v}*{k}' for v in p]
def spline(points): cmd('sketch.spline.fit_point', points=[scale(p) for p in points])
def rivet():
    hardware()
    params(domeR='(rivetHead*rivetHead/4+rivetRise*rivetRise)/(2*rivetRise)',
           crownMid='sqrt(domeR*domeR-rivetHead*rivetHead/16)-domeR+rivetRise')
    pl = dict(origin=['pivotX', 'pivotY', 0], x_dir=[1, 0, 0], y_dir=[0, 0, 1])
    sketch('Rivet section', 0, pl)
    line([['rivetHead/2', '-foldR'], ['rivetD/2', '-foldR'], ['rivetD/2', 'foldR'], ['rivetHead/2', 'foldR']])
    for s in [1, -1]:
        cmd('sketch.arc.three_point', start=['rivetHead/2', sign('foldR', s)],
            through=['rivetHead/4', sign('foldR+crownMid', s)], end=[0, sign('foldR+rivetRise', s)])
    line([[0, '-foldR-rivetRise'], [0, 'foldR+rivetRise']])
    finish()
    primitive('revolve', 'Pivot rivet', 'new', mat='gold', axis='y')
def pivot(): cyl('Pivot bore', 'rivetD/2', '-foldR-1 mm', '2*foldR+2 mm', 'cut', 'pivotX', 'pivotY')
def earwire():
    data = hardware()
    path = data['hook']
    sketch('Wire path', 0); spline(path); finish()
    primitive('pipe', 'Round wire', 'new', mat='gold', path_sketch='Wire path', path=['s1'], diameter='wireD')
    for n, p in [('Root', path[0]), ('Tip', path[-1])]:
        primitive('sphere', n, 'join', radius='wireD/2', center=scale(p) + [0])
    pad = data['paddle']
    def point(p):
        for d, k in [(1.35, 'ringOD'), (.925, 'ringID')]:
            if abs(math.hypot(*p) - d) < 1e-6: return scale([x / (2 * d) for x in p], k)
        return scale(p)
    pts = [point(pad[0][0])]
    for i, (_, m, b) in enumerate(pad):
        if i in (17, 18, 30, 31): continue
        pts.append(point(b) if i in (0, 4, 7, 10, 12, 14, 16, 19, 21, 23, 25) else (point(m), point(b)))
    loop('Split eye and paddle', pts, '-paddleT/2', 'paddleT', 'join')
    pivot()
def lever():
    data = hardware()
    outer = data['fold']
    sketch('Fold path', 0); spline(outer); finish()
    normal = [-0.77055, -0.63738, 0]
    sketch('Fold wall', 0, dict(origin=scale(outer[0]) + [0], x_dir=normal, y_dir=[0, 0, 1]))
    for r in ['foldR', 'gap/2']:
        cmd('sketch.arc.three_point', start=[0, '-' + r], end=[0, r], through=[r, 0])
    for s in [1, -1]: line([[0, sign('foldR', s)], [0, sign('gap/2', s)]])
    finish()
    primitive('sweep', 'Folded spine', 'new', mat='gold', sketch='Fold wall', path_sketch='Fold path', path=['s1'])
    for k, z in [('Upper', 'gap/2'), ('Lower', '-foldR')]:
        sketch(k + ' wall', z)
        for pts in [data['clevis'], outer, data['inside']]: spline(pts)
        for p, q in [(data['clevis'], outer), (outer, data['inside']), (data['inside'], data['clevis'])]:
            line([scale(p[-1]), scale(q[0])])
        extrude(k + ' cheek', 'metal', 'join')
    pivot()


# ----------------------------------------------------------------------------- the pillar
# Stack along Z (mm). See docs/mechanical.md for the budget.
OD, ID = 9.0, 8.0            # glass tube
BAND, SPIG = 2.0, 1.5        # cap band height outside the glass, spigot length inside it
SPIG_D, CAV_D = 7.9, 7.0     # spigot OD, cavity for the board
MAG_D, MAG_H, FLOOR = 4.0, 1.5, 0.25
PCB_D, PCB_T = 7.0, 0.8
CELL_D, CELL_L, CELL_Z = 6.5, 38.0, 2.4   # HCC6538: 6.5 x 38 mm, 80 mAh LiCoO2, 2.8 g
FLEX_T = 0.12
LTOT = 44.0                  # tip to tip, without the bail
BFLOOR, PIN_D, BUSH_D = 0.6, 1.4, 2.6     # bottom cap floor; CHG+ centre pin in an insulating bush
BAIL_D, BAIL_H = 6.0, 2.0
EYE_HOLE = 1.0
RING_MID = (1.85 / 2 + 2.7 / 2) / 2      # leverback ring centre-line radius, 1.1375
HOLE_Z = LTOT + BAIL_H + 1.2             # bail eye hole axis (along X)
EYE_Z = HOLE_Z + RING_MID                # where the leverback's ring centre (its origin) goes
PILLAR_FRAME = dict(leverback_origin=[0, 0, EYE_Z], leverback_rotate_x_deg=90,
                    led_radius=CELL_D / 2 + FLEX_T, led_z=[CELL_Z + 1.0, CELL_Z + CELL_L - 1.0],
                    length=LTOT, od=OD)


def end_cap(top):
    """Turned brass caps. Top: the single magnet (breakaway to the bail) behind a 0.25 mm floor.
    Bottom: no magnet; the cap ring is GND and a gold pin in an insulating bush is CHG+, for case pogo pins."""
    z_tip = LTOT if top else 0.0
    name = 'Top cap' if top else 'Bottom cap'
    def z(a, h):                    # a span starting a mm in from the tip, h long, as (base, height)
        return (z_tip - a - h, h) if top else (z_tip + a, h)
    b, h = z(0, BAND); cyl(name, OD / 2, b, h, 'new', mat='gold')
    b, h = z(BAND, SPIG); cyl(name + ' spigot', SPIG_D / 2, b, h, 'join')
    edge(name + ' tip round', 0.6, [[OD / 2, 0, z_tip]], True)
    if top:
        b, h = z(FLOOR + MAG_H, BAND + SPIG - FLOOR - MAG_H + 0.01); cyl(name + ' cavity', CAV_D / 2, b, h, 'cut', targets=[name])
        b, h = z(FLOOR, MAG_H); cyl(name + ' magnet pocket', MAG_D / 2 + 0.02, b, h, 'cut', targets=[name])
        b, h = z(FLOOR, MAG_H); cyl('Top magnet', MAG_D / 2, b, h, 'new', mat='magnet')
        b, h = z(FLOOR + MAG_H + 0.05, PCB_T); cyl('Top board', PCB_D / 2, b, h, 'new', mat='pcb')
    else:
        cyl(name + ' cavity', CAV_D / 2, BFLOOR, BAND + SPIG - BFLOOR + 0.01, 'cut', targets=[name])
        cyl(name + ' bush hole', BUSH_D / 2, -0.1, BFLOOR + 0.2, 'cut', targets=[name])
        cyl('Contact bush', BUSH_D / 2, 0.02, BFLOOR - 0.02, 'new', mat='resin_black')
        cyl('Contact bush bore', PIN_D / 2, -0.1, BFLOOR + 0.2, 'cut', targets=['Contact bush'])
        cyl('Contact pin', PIN_D / 2, 0.05, BFLOOR + 0.05 - 0.05, 'new', mat='gold')
        cyl('Bottom board', PCB_D / 2, BFLOOR + 0.05, PCB_T, 'new', mat='pcb')


def pillar():
    end_cap(False)
    end_cap(True)
    cyl('Glass tube', OD / 2, BAND, LTOT - 2 * BAND, 'new', mat='glass_frosted')
    cyl('Glass bore', ID / 2, BAND - 1, LTOT - 2 * BAND + 2, 'cut', targets=['Glass tube'])
    cyl('Cell', CELL_D / 2, CELL_Z, CELL_L, 'new', mat='cell')
    cyl('LED flex', CELL_D / 2 + FLEX_T, CELL_Z, CELL_L, 'new', mat='flex')
    cyl('Flex bore', CELL_D / 2, CELL_Z - 1, CELL_L + 2, 'cut', targets=['LED flex'])
    bail(LTOT)


def bail(lt):
    """Breakaway bail that stays on the ear wire: steel cup, magnet inside (S down), eye for the leverback ring."""
    hole_z = lt + BAIL_H + 1.2
    cyl('Bail', BAIL_D / 2, lt, BAIL_H, 'new', mat='steel_bright')
    edge('Bail top round', 0.6, [[BAIL_D / 2, 0, lt + BAIL_H]], True)
    edge('Bail bottom chamfer', 0.2, [[BAIL_D / 2, 0, lt]])
    cyl('Bail magnet pocket', MAG_D / 2 + 0.02, lt + FLOOR, MAG_H, 'cut', targets=['Bail'])
    cyl('Bail magnet', MAG_D / 2, lt + FLOOR, MAG_H, 'new', mat='magnet')
    t = 0.7
    box('Bail tab', -t / 2, -1.0, lt + BAIL_H - 0.2, t, 2.0, hole_z - (lt + BAIL_H - 0.2), 'join', targets=['Bail'])
    xcyl('Bail tab crown', 1.0, -t / 2, 0, hole_z, t, 'join', targets=['Bail'])
    xcyl('Bail eye', EYE_HOLE / 2, -1, 0, hole_z, 2, 'cut', targets=['Bail'])
    return hole_z + RING_MID


# ----------------------------------------------------------------------------- faceted pillars (design idea)
# 4 or 6 rigid boards of one rigid-flex panel fold around the cell. A machined frame with corner rails
# and a frosted pane in every face holds them. Power sits on an end board at the cell leads; radio,
# mic and hall sit on the inner faces in a radio zone above the cell, behind non-metal panes.
F_IN, F_STIF, F_FLEX = CELL_D / 2 + 0.05, 0.2, 0.12   # stiffener inner apothem, FR4 stiffener, 2-layer flex
F_PANE, F_FR_IN, F_FR = 4.15, 4.5, 4.85
F_CELL_Z = (3.5, 3.5 + CELL_L)
F_BOARD = (3.0, F_CELL_Z[1] + 5.5)
F_FRAME, F_LT = (2.0, F_BOARD[1] + 0.5), F_BOARD[1] + 2.5
F_RZ = F_CELL_Z[1] + 0.7          # radio zone base
_w = (F_FRAME[1] - 1.5 - 4.0 - 1.6) / 3
F_WIN = [(round(4.0 + k * (_w + 0.8), 3), round(4.0 + k * (_w + 0.8) + _w, 3)) for k in range(3)]
FACETS = {}


def prism(name, n, apothem, z, h, op, mat=None, **kw):
    sketch(name + ' outline', z)
    cmd('sketch.polygon.circumscribed', center=[0, 0], radius=apothem, sides=n, angle=0)
    finish()
    primitive('extrude', name, op, mat=mat, distance=h, **kw)


def ring_names(base, n):
    return [base] + [f'{base} ({k})' for k in range(2, n + 1)]


def facet_pillar(n):
    th = 180 / n
    tan = math.tan(math.pi / n)
    rail = 1.5 if n == 4 else 1.0
    ww = 2 * F_FR * tan - 2 * rail                # window width in the outer face
    pw = min(ww + 1.2, 2 * F_PANE * tan - 0.15)   # pane width, tucked behind the rails
    def around(r, ang_deg, z):
        return [round(r * math.cos(math.radians(ang_deg)), 5), round(r * math.sin(math.radians(ang_deg)), 5), z]
    # gold caps, polygonal: the magnet only in the top cap; centre pin + ring contacts on the bottom tip
    for top in (False, True):
        nm = 'Top cap' if top else 'Bottom cap'
        z0 = F_FRAME[1] if top else 0.0
        prism(nm, n, F_FR, z0, 2.0, 'new', mat='gold')
        zt = z0 + 2.0 if top else 0.0
        edge(nm + ' tip chamfer', 0.4, [around(F_FR, k * 360 / n, zt) for k in range(n)])
        if top:
            zm = zt - FLOOR - MAG_H
            cyl(nm + ' magnet pocket', MAG_D / 2 + 0.02, zm, MAG_H, 'cut', targets=[nm])
            cyl('Top magnet', MAG_D / 2, zm, MAG_H, 'new', mat='magnet')
        else:
            cyl(nm + ' pocket', 3.3, BFLOOR, 2.0, 'cut', targets=[nm])
            cyl(nm + ' bush hole', BUSH_D / 2, -0.1, BFLOOR + 0.2, 'cut', targets=[nm])
            cyl('Contact bush', BUSH_D / 2, 0.02, BFLOOR - 0.02, 'new', mat='resin_black')
            cyl('Contact bush bore', PIN_D / 2, -0.1, BFLOOR + 0.2, 'cut', targets=['Contact bush'])
            cyl('Contact pin', PIN_D / 2, 0.05, 2.05, 'new', mat='gold')
    # frame: hollow prism, chamfered corner rails, three windows per face
    prism('Frame', n, F_FR, F_FRAME[0], F_FRAME[1] - F_FRAME[0], 'new', mat='ti_dark')
    edge('Rail chamfers', 0.5 if n == 4 else 0.3, [around(F_FR / math.cos(math.pi / n), th + k * 360 / n, 25) for k in range(n)])
    prism('Frame bore', n, F_FR_IN, F_FRAME[0] - 1, F_FRAME[1] - F_FRAME[0] + 2, 'cut', targets=['Frame'])
    wins = []
    for i, (a, b) in enumerate(F_WIN):
        box(f'Window {i + 1}', F_FR_IN - 0.2, -ww / 2, a, 1.0, ww, b - a, 'cut', targets=['Frame'])
        wins.append(f'Window {i + 1}')
    cmd('solid.pattern.circular', name='Windows', features=wins, axis='Z', count=n)
    # frosted panes behind the windows
    box('Pane', F_PANE, -pw / 2, F_WIN[0][0] - 0.4, F_FR_IN - F_PANE, pw, F_WIN[-1][1] - F_WIN[0][0] + 0.8, 'new', mat='glass_frosted')
    cmd('solid.pattern.circular', name='Panes', bodies=['Pane'], axis='Z', count=n)
    for k in ring_names('Pane', n)[1:]: BODIES[k] = 'glass_frosted'
    # one flex sleeve, bent at the corners, with an FR4 stiffener under every face (inside, not under the bends)
    fo, fi = F_IN + F_STIF + F_FLEX, F_IN + F_STIF
    prism('Flex wrap', n, fo, F_BOARD[0], F_BOARD[1] - F_BOARD[0], 'new', mat='flex')
    prism('Flex wrap bore', n, fi, F_BOARD[0] - 1, F_BOARD[1] - F_BOARD[0] + 2, 'cut', targets=['Flex wrap'])
    sw = 2 * F_IN * tan - 0.5
    box('Stiffener', F_IN, -sw / 2, F_BOARD[0], F_STIF, sw, F_CELL_Z[1] - F_BOARD[0], 'new', mat='fr4')
    cmd('solid.pattern.circular', name='Stiffeners', bodies=['Stiffener'], axis='Z', count=n)
    for k in ring_names('Stiffener', n)[1:]: BODIES[k] = 'fr4'
    cyl('Cell', CELL_D / 2, F_CELL_Z[0], F_CELL_Z[1] - F_CELL_Z[0], 'new', mat='cell')
    prism('Power board', n, 4.3, 2.1, 0.8, 'new', mat='pcb_black')
    # radio zone above the cell (no stiffener there): parts on the inner side of the flex, antenna on the outer side
    box('nRF54L15', fi - 0.4, -1.1, F_RZ + 0.2, 0.4, 2.2, 2.4, 'new', mat='chip')
    box('Crystal', fi - 0.45, -0.8, F_RZ + 3.0, 0.45, 1.6, 1.2, 'new', mat='steel_bright')
    box('Mic 1', -fi, -1.325, F_RZ + 0.2, 0.98, 2.65, 3.5, 'new', mat='steel_bright')
    box('Hall TMAG5273', -fi, -1.45, F_RZ + 3.9, 0.8, 2.9, 1.0, 'new', mat='chip')
    box('PI stiffener', fo, -sw / 2, F_RZ, 0.1, sw, F_BOARD[1] - F_RZ, 'new', mat='fr4')
    box('Antenna', fo + 0.1, -sw / 2 + 0.3, F_RZ + 0.3, 0.03, sw - 0.6, F_BOARD[1] - F_RZ - 0.6, 'new', mat='gold')
    eye = bail(F_LT)
    FACETS.update(frame=dict(sides=n, board_apothem=F_IN, board_t=F_STIF + F_FLEX, board_w=2 * fo * tan - 0.6,
                             flex_apothem=fo, flex_w=2 * (fo - F_FLEX / 2) * tan, stiffener_w=sw, board_z=list(F_BOARD),
                             led_apothem=fo, led_z=[F_WIN[0][0] + 0.6, F_CELL_Z[1] - 0.8],
                             led_cols=5 if n == 4 else 3, led_rows=15, length=F_LT,
                             leverback_origin=[0, 0, eye], leverback_rotate_x_deg=90,
                             boards=ring_names('Stiffener', n),
                             attach={'nRF54L15': 0, 'Crystal': 0, 'Antenna': 0, 'PI stiffener': 0, 'Mic 1': n // 2, 'Hall TMAG5273': n // 2}))


def pillarSquare(): facet_pillar(4); return dict(frame=FACETS['frame'])
def pillarHex(): facet_pillar(6); return dict(frame=FACETS['frame'])


# ----------------------------------------------------------------------------- cases
WELL_R = 4.8               # 9.6 mm bore for the 9 mm pillar
POGO_LIFT = 0.3          # plunger tips stand this far proud of the well floor at working height
POGO_RING = 2.7          # radius of the two GND pins: they land on the bottom cap's ring, any rotation


def pogo_set(name, x, y, z, axis='z', host=None):
    """Centre pogo (CHG+) + two ring pogos (GND) in a pocket under the well floor at (x, y, z).
    axis 'z': the pillar stands on them; axis 'x': the pillar lies along +X and its tip faces -X."""
    for k, off in enumerate((0.0, POGO_RING, -POGO_RING)):
        nm = f'{name} pin {k + 1}'
        if axis == 'z':
            px, py = x + off, y
            if host: cyl(nm + ' bore', 0.55, z - 2.6, 2.61, 'cut', px, py, targets=[host])
            cyl(nm, 0.5, z - 2.6, 2.6, 'new', px, py, mat='gold')
            cyl(nm + ' plunger', 0.3, z - 0.1, POGO_LIFT + 0.1, 'new', px, py, mat='gold')
        else:
            py = y + off                 # ring pins side by side: the fuse tray is shallow above the axis
            if host: xcyl(nm + ' bore', 0.55, x - 2.6, py, z, 2.61, 'cut', targets=[host])
            xcyl(nm, 0.5, x - 2.6, py, z, 2.6, 'new', mat='gold')
            xcyl(nm + ' plunger', 0.3, x - 0.1, py, z, POGO_LIFT + 0.1, 'new', mat='gold')


def seat_magnet(name, x, y, z, axis='z', host=None):
    """Case magnet beside the pillar's top magnet, set 1 mm towards the pogo pins so it pulls the pillar onto them."""
    if axis == 'z':
        if host: cyl(name + ' pocket', 1.52, z, 3.01, 'cut', x, y, targets=[host])
        cyl(name, 1.5, z, 3.0, 'new', x, y, mat='magnet')
    else:
        if host: ycyl(name + ' pocket', 1.52, x, y, z, 3.01, 'cut', targets=[host])
        ycyl(name, 1.5, x, y, z, 3.0, 'new', mat='magnet')


def caseFuse():
    """Horizontal 'fuse block': pillars lie between magnetic end contacts like cartridge fuses."""
    L, W, H, LID = 72, 36, 12, 6
    zc = 11.0                                         # pillar axis height
    box('Fuse body', -L / 2, -W / 2, 0, L, W, H, 'new', mat='alu_gunmetal')
    edge('Body corners', 3, [[sx * L / 2, sy * W / 2, H / 2] for sx in (-1, 1) for sy in (-1, 1)], True)
    edge('Body base chamfer', 0.8, [[0, -W / 2, 0]])
    edge('Body top chamfer', 0.4, [[0, -W / 2, H]])
    box('Tray pocket', -30.5, -15.5, 3, 61, 31, 10, 'cut', targets=['Fuse body'])
    box('Fuse tray', -30.4, -15.4, 3, 60.8, 30.8, H - 3, 'new', mat='resin_black')
    half = LTOT / 2 + 0.05
    x_tip = -half - 2.0                              # pogo face: the pillar's bottom tip sits here
    for i, y in enumerate((-7.5, 7.5)):
        xcyl(f'Trough {i + 1}', WELL_R, x_tip, y, zc, 2 * half + 2.5, 'cut', targets=['Fuse tray'])
        pogo_set(f'Pogo {i + 1}', x_tip, y, zc, 'x', host='Fuse tray')
        # under the trough, 1 mm short of the top magnet's centre: pulls down into the trough and back onto the pins
        seat_magnet(f'Seat magnet {i + 1}', x_tip + POGO_LIFT + LTOT - FLOOR - MAG_H / 2 - 1.0, y - 1.5, zc - WELL_R - 1.6, 'y', host='Fuse tray')
    ycyl('Finger scoop', 10, 0, -16, 20, 32, 'cut', targets=['Fuse tray'])
    # lid: aluminium frame around a smoked resin window, hinged at the back
    zl = H + 0.2
    box('Lid frame', -L / 2, -W / 2, zl, L, W, LID, 'new', mat='alu_gunmetal')
    edge('Lid corners', 3, [[sx * L / 2, sy * W / 2, zl + LID / 2] for sx in (-1, 1) for sy in (-1, 1)], True)
    edge('Lid top chamfer', 1.0, [[0, -W / 2, zl + LID]])
    box('Window opening', -29, -13, zl - 1, 58, 26, LID + 2, 'cut', targets=['Lid frame'])
    box('Lid window', -29, -13, zl, 58, 26, LID - 0.4, 'new', mat='resin_smoke')
    for i, y in enumerate((-7.5, 7.5)):
        xcyl(f'Window relief {i + 1}', WELL_R, -half, y, zc, 2 * half, 'cut', targets=['Lid window'])
    for i, (x, y) in enumerate([(sx * 32.5, sy * 15) for sx in (-1, 1) for sy in (-1, 1)]):
        button_screw(f'Lid screw {i + 1}', x, y, zl + LID, r=1.5, h=0.9)
    # hinge: knuckles on body and lid, steel pin
    hy, hz, kr = W / 2 + 1.2, H + 0.1, 1.9
    for i, (x0, x1) in enumerate([(-34, -22), (-6, 6), (22, 34)]):
        xcyl(f'Body knuckle {i + 1}', kr, x0, hy, hz, x1 - x0, 'join', targets=['Fuse body'])
    for i, (x0, x1) in enumerate([(-21.6, -6.4), (6.4, 21.6)]):
        xcyl(f'Lid knuckle {i + 1}', kr, x0, hy, hz, x1 - x0, 'join', targets=['Lid frame'])
    xcyl('Hinge pin', 0.8, -34.6, hy, hz, 69.2, 'new', mat='steel_bright')
    # front draw latch (steel), pivoting on a boss on the body
    box('Latch', -7, -W / 2 - 1.4, 5, 14, 1.0, zl + LID - 5, 'new', mat='steel_black')
    box('Latch hook', -7, -W / 2 - 1.4, zl + LID, 14, 3.4, 0.8, 'join', targets=['Latch'])
    xcyl('Latch pivot', 1.2, -8, -W / 2 - 1.2, 6.5, 16, 'new', mat='steel_bright')
    # USB-C on the right end, status light pipe on the front
    box('USB-C', L / 2 - 3, -4.5, 4.4, 4, 9, 3.2, 'cut', targets=['Fuse body'])
    ycyl('Light pipe hole', 0.8, 14, -W / 2 - 0.5, 6.5, 4, 'cut', targets=['Fuse body'])
    ycyl('Light pipe', 0.8, 14, -W / 2, 6.5, 3.5, 'new', mat='resin_clear')
    for i, (x, y) in enumerate([(sx * 30, sy * 12) for sx in (-1, 1) for sy in (-1, 1)]):
        cyl(f'Foot {i + 1}', 3, -0.8, 0.8, 'new', x, y, mat='tpu')
    return dict(pillars=[dict(at=[x_tip + POGO_LIFT, y, zc], rotate_y_deg=90) for y in (-7.5, 7.5)],
                open=dict(parts=['Lid frame', 'Lid window'] + [f'Lid screw {i}' for i in range(1, 5)],
                          axis='X', pivot=[0, hy, hz], angle_deg=-105),
                latch=dict(parts=['Latch'], axis='X', pivot=[0, -W / 2 - 1.2, 6.5], angle_deg=70))


def caseSilo():
    """Upright machined canister: two wells, cap with the top contacts, resin light ring at the seam."""
    R = 17.0
    floor = 7.0
    zb = 3.0
    zr = floor + POGO_LIFT + LTOT - 6.0
    zc0, zc1 = zr + 1.0, zr + 18.0
    cyl('Silo base', R - 0.5, 0, zb, 'new', mat='fdm_asa')
    edge('Base round', 1.0, [[R - 0.5, 0, 0]], True)
    cyl('Silo body', R, zb, zr - zb, 'new', mat='alu_blast')
    edge('Body lower chamfer', 0.6, [[R, 0, zb]])
    edge('Body upper chamfer', 0.6, [[R, 0, zr]])
    top = floor + POGO_LIFT + LTOT
    for i, x in enumerate((-7.5, 7.5)):
        cyl(f'Well {i + 1}', WELL_R, floor, zr - floor + 1, 'cut', x, 0, targets=['Silo body'])
        pogo_set(f'Pogo {i + 1}', x, 0, floor, host='Silo body')
    # grip flutes around the body
    cyl('Flute', 1.0, 14, 22, 'cut', R + 0.45, 0, targets=['Silo body'])
    cmd('solid.pattern.circular', name='Flutes', features=['Flute'], axis='Z', count=36)
    cyl('Light ring', R, zr, zc0 - zr, 'new', mat='resin_clear')
    for i, x in enumerate((-7.5, 7.5)):
        cyl(f'Ring bore {i + 1}', WELL_R, zr - 1, 3, 'cut', x, 0, targets=['Light ring'])
    cyl('Silo cap', R, zc0, zc1 - zc0, 'new', mat='alu_gunmetal')
    edge('Cap top round', 2.0, [[R, 0, zc1]], True)
    edge('Cap seam chamfer', 0.6, [[R, 0, zc0]], body='Silo cap')
    for i, x in enumerate((-7.5, 7.5)):
        cyl(f'Cap well {i + 1}', WELL_R, zc0 - 1, top - zc0 + 1, 'cut', x, 0, targets=['Silo cap'])
        cyl(f'Press pad {i + 1}', WELL_R - 0.3, top, 1.2, 'new', x, 0, mat='tpu')
    cyl('Cap flute', 0.8, 49, 9, 'cut', R + 0.35, 0, targets=['Silo cap'])
    cmd('solid.pattern.circular', name='Cap flutes', features=['Cap flute'], axis='Z', count=48)
    for i, a in enumerate((90, 210, 330)):
        x, y = 12.5 * math.cos(math.radians(a)), 12.5 * math.sin(math.radians(a))
        button_screw(f'Cap screw {i + 1}', round(x, 4), round(y, 4), zc1, r=1.6, h=0.9)
    sketch('USB-C outline', -R - 1, 'XZ')
    cmd('sketch.slot.overall', p0=[-3.3, -6.6], p1=[3.3, -6.6], width=3.2)
    finish()
    primitive('extrude', 'USB-C', 'cut', distance=4, targets=['Silo body'])
    ycyl('Bayonet pin', 0.9, 0, -R - 0.6, zr - 2.5, 1.2, 'new', mat='steel_bright')
    return dict(pillars=[dict(at=[x, 0, floor + POGO_LIFT]) for x in (-7.5, 7.5)],
                open=dict(parts=['Silo cap'] + [f'Press pad {i}' for i in (1, 2)] + [f'Cap screw {i}' for i in (1, 2, 3)],
                          axis='Y', pivot=[0, 0, zc0], angle_deg=180, translate=[38, 0, -(2 * zc0 - zc1)],
                          note='cap lifted off, flipped and set down beside the body'))


def caseRail():
    """Slab with vertical ribs, flip lid on a steel hinge, ASA foot, light bar in the side."""
    L, W = 40.0, 20.0
    z0, floor = 4.0, 8.0
    top = floor + POGO_LIFT + LTOT
    z1 = top - 8.0
    box('Rail foot', -L / 2 - 1, -W / 2 - 1, 0, L + 2, W + 2, z0, 'new', mat='fdm_asa')
    edge('Foot corners', 3, [[sx * (L / 2 + 1), sy * (W / 2 + 1), z0 / 2] for sx in (-1, 1) for sy in (-1, 1)], True)
    edge('Foot base chamfer', 0.6, [[0, -W / 2 - 1, 0]])
    box('Rail body', -L / 2, -W / 2, z0, L, W, z1 - z0, 'new', mat='alu_blast')
    edge('Body corners', 2.5, [[sx * L / 2, sy * W / 2, (z0 + z1) / 2] for sx in (-1, 1) for sy in (-1, 1)], True)
    for side, y in (('front', -W / 2 - 0.8), ('back', W / 2)):
        box(f'Rib {side}', -13.6, y, 8, 1.2, 0.8, 32, 'join', targets=['Rail body'])
        cmd('solid.pattern.rectangular', name=f'Ribs {side}', features=[f'Rib {side}'], dir1=[1, 0, 0], count1=10, spacing1=3)
    for i, x in enumerate((-8.5, 8.5)):
        cyl(f'Well {i + 1}', WELL_R, floor, z1 - floor + 1, 'cut', x, 0, targets=['Rail body'])
        pogo_set(f'Pogo {i + 1}', x, 0, floor, host='Rail body')
    box('Light slot', -L / 2 - 0.5, -1, 10, 1.5, 2, 28, 'cut', targets=['Rail body'])
    box('Light bar', -L / 2, -1, 10, 1.0, 2, 28, 'new', mat='resin_clear')
    box('USB-C', L / 2 - 3, -4.5, 12, 4, 9, 3.2, 'cut', targets=['Rail body'])
    zl0, zl1 = z1 + 0.3, z1 + 14.3
    box('Rail lid', -L / 2, -W / 2, zl0, L, W, zl1 - zl0, 'new', mat='alu_gunmetal')
    edge('Lid corners', 2.5, [[sx * L / 2, sy * W / 2, (zl0 + zl1) / 2] for sx in (-1, 1) for sy in (-1, 1)], True)
    edge('Lid top round', 2.0, [[0, -W / 2, zl1]], True)
    for i, x in enumerate((-8.5, 8.5)):
        cyl(f'Lid well {i + 1}', WELL_R, zl0 - 1, top - zl0 + 1, 'cut', x, 0, targets=['Rail lid'])
        cyl(f'Press pad {i + 1}', WELL_R - 0.3, top, 1.2, 'new', x, 0, mat='tpu')
    for i, (x, y) in enumerate([(sx * 15, sy * 6) for sx in (-1, 1) for sy in (-1, 1)]):
        button_screw(f'Lid screw {i + 1}', x, y, zl1, r=1.4, h=0.8)
    # hinge leaves and barrel on the back, latch on the front
    box('Hinge leaf low', -15, W / 2 + 0.8, z1 - 6, 30, 0.8, 6, 'new', mat='steel_black')
    box('Hinge leaf high', -15, W / 2 + 0.8, zl0, 30, 0.8, 6, 'new', mat='steel_black')
    xcyl('Hinge barrel', 1.1, -15, W / 2 + 1.2, (z1 + zl0) / 2, 30, 'new', mat='steel_bright')
    box('Latch', -4, -W / 2 - 1.6, zl0 - 5, 8, 0.8, 11, 'new', mat='steel_black')
    xcyl('Latch pivot', 0.9, -5, -W / 2 - 1.2, zl0 + 4.5, 10, 'new', mat='steel_bright')
    hz, hy = (z1 + zl0) / 2, W / 2 + 1.2
    lid_parts = ['Rail lid', 'Hinge leaf high', 'Latch', 'Latch pivot'] + [f'Press pad {i}' for i in (1, 2)] + [f'Lid screw {i}' for i in range(1, 5)]
    return dict(pillars=[dict(at=[x, 0, floor + POGO_LIFT]) for x in (-8.5, 8.5)],
                open=dict(parts=lid_parts, axis='X', pivot=[0, hy, hz], angle_deg=-110))


MODELS = dict(earwire=earwire, lever=lever, rivet=rivet, pillar=pillar, pillarSquare=pillarSquare, pillarHex=pillarHex,
              caseFuse=caseFuse, caseSilo=caseSilo, caseRail=caseRail)
FOLDERS = dict(earwire='leverback', lever='leverback', rivet='leverback', pillar='pillar',
               pillarSquare='pillar-square', pillarHex='pillar-hex',
               caseFuse='case-fuse', caseSilo='case-silo', caseRail='case-rail')


# ----------------------------------------------------------------------------- driver
def commands(fn):
    global C
    C = []; P.clear(); BODIES.clear()
    extra = fn() or {}
    used = set(re.findall(r'\b[A-Za-z_]\w*', json.dumps(C)))
    for k, v in reversed(list(P.items())):
        if k in used: used.update(re.findall(r'\b[A-Za-z_]\w*', str(v)))
    head = [dict(command='parameters.add', params=dict(name=k, expression=v if isinstance(v, str) else f'{v} mm'))
            for k, v in P.items() if k in used]
    return head + C, extra


def build(name):
    steps, extra = commands(MODELS[name])
    bodies = dict(BODIES)
    folder = ROOT / FOLDERS[name]
    (folder / 'mesh').mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / name
        script = base.with_suffix('.json')
        exports = [dict(command='file.export_stl', params=dict(path=str(folder / 'mesh' / f'{name}_{b}.stl'.replace(' ', '_')),
                                                               bodies=[b], chord=0.004)) for b in bodies]
        script.write_text(json.dumps({'commands': steps + exports}))
        r = subprocess.run([CLI, 'run', str(script), '--results', '--param-check', 'strict',
                            '--save', str(base) + '.sc', '--out', str(base) + '.step'], capture_output=True, text=True)
        if r.returncode:
            print(name, 'FAILED', r.stderr[-900:], r.stdout[-600:])
            return False
        ev = json.loads(subprocess.check_output([CLI, 'eval', str(base) + '.sc']))
        got = {b['name']: (round(b.get('volume_mm3', 0), 2), b.get('faces')) for b in ev.get('bodies', [])}
        missing = [b for b in bodies if b not in got]
        print(name, len(got), 'bodies', 'missing:' if missing else '', missing or '')
        for ext in ('.sc', '.step'):
            shutil.copyfile(str(base) + ext, folder / (name + ext))
    manifest = folder / 'bodies.json'
    allm = json.loads(manifest.read_text()) if manifest.exists() and FOLDERS[name] == 'leverback' else {}
    allm[name] = dict(bodies={b: dict(material=m, mesh=f'mesh/{name}_{b}.stl'.replace(' ', '_'),
                                      volume_mm3=got.get(b, (None,))[0]) for b, m in bodies.items()},
                      **extra, **(dict(frame=PILLAR_FRAME) if name == 'pillar' else {}))
    manifest.write_text(json.dumps(allm, indent=1))
    return True


if __name__ == '__main__':
    names = sys.argv[1:] or list(MODELS)
    ok = [build(n) for n in names]
    sys.exit(0 if all(ok) else 1)
