# Mechanical, revision 2: magnetic caps at both ends

![Exploded earring](../render/out/exploded.jpg)

Source: [`cad/build.py`](../cad/build.py) → `pillar()`, giving [`cad/pillar/pillar.sc`](../cad/pillar/) and its `.step`.

## Stack along the axis (z = 0 at the bottom tip)

| z (mm) | Part | Material | Notes |
|---|---|---|---|
| 0 to 2.0 | Bottom cap band, Ø9.0, 0.6 mm tip round | Brass, Pd + hard Au plating | **CHG−** contact face |
| 0.25 to 1.75 | Bottom magnet Ø4 × 1.5 | N52, Ni-Cu-Ni (+Au) | Behind a 0.25 mm brass floor, **S** facing out |
| 1.80 to 2.60 | Bottom board Ø7.0 × 0.8 | 6-layer FR4 | PMIC, protector, fuel gauge, mic 2, ESD |
| 2.0 to 3.5 | Bottom cap spigot Ø7.9 inside the glass | Brass | Glass bonded on with UV epoxy |
| 2.0 to 46.5 | Glass tube Ø9.0 / Ø8.0, 44.5 long | Quartz or borosilicate, frosted inside | ~1.3 g |
| 4.2 to 44.2 | Cell Ø6.8 × 40 + LED flex (0.12 mm) | — | LEDs reach out to r = 3.77 mm; the glass bore is r = 4.0 mm |
| 45.0 to 46.5 | Top cap spigot | Brass | ⚠ RF: the top board sits inside this metal cup (see recommendations) |
| 45.9 to 46.7 | Top board Ø7.0 × 0.8 | 6-layer FR4 | nRF54L15, TMAG5273, mic 1 |
| 46.5 to 48.5 | Top cap band | Brass, Pd + Au | **CHG+** contact face, **N** facing out |
| 48.5 to 50.5 | **Bail** Ø6 × 2, with a Ø4 magnet inside (S down) | Stainless or soft-magnetic steel | Stays on the ear wire. Pulls through both floors |
| 50.5 to 52.7 | Bail tab with a Ø1.0 eye (axis X) | Steel | The leverback's split ring links through it |
| ring centre z = 52.84 | **Leverback** earwire, lever and rivet | Gold-filled / 14k / Ti | Copied from halo-90 |

**Length:** 48.5 mm tip to tip, about 64 mm from the bottom tip to the top of the ear wire. **Diameter:** 9.0 mm.

## Mass (from the model's volumes)

| Part | g |
|---|---|
| 2 brass caps | 1.90 |
| 3 magnets | 0.42 |
| Glass | 1.31 |
| Boards + flex | 0.27 |
| Bail | 0.30 |
| Cell (estimate) | 2.5 to 3.0 |
| **Total, without the ear wire** | **≈ 6.7 to 7.2 g** |

This is heavy for an earring but workable for a drop on a leverback. Titanium caps would save 0.9 g,
but gold-plating titanium needs a special pre-treatment. A PMMA tube instead of glass saves about 0.7 g.

## The locking clasp, from halo-90

[`cad/leverback/`](../cad/leverback/) is halo-90's locking leverback, generated from the same traced
curves ([`archive-curves.json`](../cad/leverback/archive-curves.json)) by the same code, copied
verbatim into `build.py`. The original reference STEP and photos are in `cad/leverback/reference/`.

Its 1.85 mm split ring links through the bail's eye. The bail then holds the pillar by magnet alone,
so:

- **The lever locks the wire in the ear.** The earring cannot slip out of the piercing.
- **The magnet is the breakaway.** A snag pulls the pillar off the bail, not the wire out of the lobe.
- **To charge, pull the pillar off the bail.** The bail and wire stay in the ear.

## Glass and sealing

- The tube is frosted **inside only**, by sandblasting or acid etch. The outside stays glossy and easy to clean.
- The caps go onto the glass with UV-curing epoxy on the spigots. The glass ends sit flush against
  the cap bands (0.05 mm epoxy line).
- Mic ports: each mic needs a Ø0.4 to 0.5 mm hole through the **side of its cap band**, with an
  acoustic mesh. The end faces are taken by the magnet and the contact.
