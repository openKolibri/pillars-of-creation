#!/usr/bin/env python3
"""Dense charlieplexed 0201 LED layouts for the round, square and hex pillars.

Every one of the N GPIOs owns one axial *line* (top copper, LED anodes) and one circumferential
*ring* (bottom copper, LED cathodes). LED (i, j), i != j, sits where line i crosses ring j:
anode on line i, cathode through a via to ring j. That fills all N(N-1) charlieplex pairs on a
2-layer flex with one via per LED. The N diagonal cells, where line i meets its own ring i, hold
the via that ties the two halves of net Pi together. They show up as a helix of empty sites.

Geometry comes from cad/<design>/bodies.json (written by cad/build.py), so the layouts follow the
pillar parameters. Writes, for each layout, to hardware/flex-led/layouts/:
  <name>.json      every LED and tie via: line, ring, nets, face, flat (x, y) and 3D placement data
  <name>_cpl.csv   JLC pick-and-place style (flat flex coordinates, mm, origin at the bottom left)
  <name>_nets.csv  designator -> anode net, cathode net
  <name>.svg       the flat flex, lines, rings, LEDs and tie vias

    python3 hardware/flex-led/charlieplex.py
"""
import csv
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'hardware', 'flex-led', 'layouts')
LED_L, LED_W = 0.6, 0.3          # 0201 body; long axis along the line (Z)

DESIGNS = {'round': ('pillar', 'pillar'), 'square': ('pillar-square', 'pillarSquare'), 'hex': ('pillar-hex', 'pillarHex')}

# (layout name, design, pins). 24 = what the nRF54L15 WLCSP has left after I2C, PDM, two IRQs and
# the 32 kHz crystal; 30 = a dedicated LED co-processor in the same WLCSP (32 GPIO - 2 for the link).
LAYOUTS = [('round_n24', 'round', 24), ('square_n24', 'square', 24), ('hex_n24', 'hex', 24), ('round_n30', 'round', 30)]


def frame(design):
    folder, key = DESIGNS[design]
    with open(os.path.join(ROOT, 'cad', folder, 'bodies.json')) as f:
        return json.load(f)[key]['frame']


def layout(name, design, n):
    fr = frame(design)
    z0, z1 = fr['led_z']
    rings = [z0 + (z1 - z0) * j / (n - 1) for j in range(n)]
    if design == 'round':
        r = fr['led_radius']
        width = 2 * math.pi * r                      # flat flex width = circumference at the flex
        lines = [(None, (i + 0.5) * width / n) for i in range(n)]
        faces = 0
    else:
        faces = fr['sides']
        per = n // faces
        assert per * faces == n, f'{n} lines do not split evenly over {faces} faces'
        fw = fr['flex_w']
        usable = fr['board_w'] - 0.4                 # keep LEDs off the bends
        width = faces * fw
        lines = []
        for i in range(n):
            k, m = divmod(i, per)
            u = (m + 0.5) * usable / per - usable / 2    # across the face, 0 = face centre
            lines.append((k, k * fw + fw / 2 + u))
    leds, vias = [], []
    for i, (face, x) in enumerate(lines):
        for j, z in enumerate(rings):
            u = x - (face * fr['flex_w'] + fr['flex_w'] / 2) if face is not None else None
            cell = dict(line=i, ring=j, face=face, x=round(x, 4), y=round(z, 4), u=None if u is None else round(u, 4))
            if i == j:
                vias.append(dict(cell, net=f'P{i}', kind='tie'))
            else:
                leds.append(dict(cell, ref=f'D{len(leds) + 1}', anode=f'P{i}', cathode=f'P{j}'))
    line_pitch = width / n if design == 'round' else (fr['board_w'] - 0.4) / (n // faces)
    data = dict(name=name, design=design, pins=n, leds_total=len(leds), flex_width=round(width, 3),
                field_z=[z0, z1], line_pitch=round(line_pitch, 3), ring_pitch=round(rings[1] - rings[0], 3),
                faces=faces, frame=fr, leds=leds, vias=vias)
    return data


def write(d):
    os.makedirs(OUT, exist_ok=True)
    base = os.path.join(OUT, d['name'])
    with open(base + '.json', 'w') as f:
        json.dump(d, f, indent=1)
    with open(base + '_cpl.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for e in d['leds']:
            w.writerow([e['ref'], f"{e['x']:.4f}mm", f"{e['y']:.4f}mm", 'Top', 90])
    with open(base + '_nets.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Anode', 'Cathode', 'Line', 'Ring'])
        for e in d['leds']:
            w.writerow([e['ref'], e['anode'], e['cathode'], e['line'], e['ring']])
    svg(d, base + '.svg')


def svg(d, path, s=22.0):
    """Flat flex: lines (top copper, amber), rings (bottom copper, teal dashed), LEDs, tie vias (gold)."""
    W, (z0, z1) = d['flex_width'], d['field_z']
    pad = 2.0
    H = z1 - z0 + 2 * pad
    X = lambda x: (x + pad) * s
    Y = lambda z: (z1 + pad - z) * s
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{(W + 2 * pad) * s:.0f}" height="{H * s + 60:.0f}" '
         f'font-family="Helvetica, Arial, sans-serif">',
         f'<rect width="100%" height="100%" fill="#14110d"/>',
         f'<rect x="{X(0):.1f}" y="{Y(z1 + pad * 0.6):.1f}" width="{W * s:.1f}" height="{(z1 - z0 + pad * 1.2) * s:.1f}" '
         f'fill="#b8781f" fill-opacity="0.28" stroke="#d99a3a" stroke-width="1"/>']
    if d['faces']:
        fw = d['frame']['flex_w']
        for k in range(1, d['faces']):
            o.append(f'<line x1="{X(k * fw):.1f}" y1="{Y(z1 + pad * 0.6):.1f}" x2="{X(k * fw):.1f}" y2="{Y(z0 - pad * 0.6):.1f}" '
                     f'stroke="#ffffff" stroke-opacity="0.35" stroke-dasharray="6 5"/>')
    rings = sorted({e['y'] for e in d['leds']} | {v['y'] for v in d['vias']})
    for z in rings:
        o.append(f'<line x1="{X(0):.1f}" y1="{Y(z):.1f}" x2="{X(W):.1f}" y2="{Y(z):.1f}" stroke="#3fb7a5" '
                 f'stroke-width="2" stroke-dasharray="4 3" stroke-opacity="0.8"/>')
    xs = sorted({e['x'] for e in d['leds']} | {v['x'] for v in d['vias']})
    for x in xs:
        o.append(f'<line x1="{X(x):.1f}" y1="{Y(z1 + 0.6):.1f}" x2="{X(x):.1f}" y2="{Y(z0 - 0.6):.1f}" stroke="#e0a040" stroke-width="2"/>')
    for e in d['leds']:
        o.append(f'<rect x="{X(e["x"] - LED_W / 2):.1f}" y="{Y(e["y"] + LED_L / 2):.1f}" width="{LED_W * s:.1f}" '
                 f'height="{LED_L * s:.1f}" fill="#f4f1ea" stroke="#000" stroke-width="0.5"/>')
        o.append(f'<circle cx="{X(e["x"] + 0.32):.1f}" cy="{Y(e["y"] - 0.2):.1f}" r="{0.12 * s:.1f}" fill="#1b1b1b" stroke="#e6c35c" stroke-width="1.2"/>')
    for v in d['vias']:
        o.append(f'<circle cx="{X(v["x"]):.1f}" cy="{Y(v["y"]):.1f}" r="{0.22 * s:.1f}" fill="#e6c35c"/>')
    o.append(f'<text x="{X(0):.1f}" y="{H * s + 38:.0f}" fill="#ddd" font-size="20">{d["name"]}: {d["pins"]} pins, '
             f'{d["leds_total"]} LEDs, flex {W:.1f} x {z1 - z0:.1f} mm field, line pitch {d["line_pitch"]:.2f} mm, '
             f'ring pitch {d["ring_pitch"]:.2f} mm</text>')
    o.append('</svg>')
    with open(path, 'w') as f:
        f.write('\n'.join(o))


if __name__ == '__main__':
    for name, design, n in LAYOUTS:
        d = layout(name, design, n)
        write(d)
        print(f"{name:11s} {n} pins -> {d['leds_total']} LEDs, line pitch {d['line_pitch']:.2f} mm, "
              f"ring pitch {d['ring_pitch']:.2f} mm, flex {d['flex_width']:.1f} mm wide")
