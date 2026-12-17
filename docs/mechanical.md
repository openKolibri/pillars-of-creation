# Mechanical, revision 3: single top magnet, pogo contacts on the bottom tip

![Exploded earring](../render/out/exploded.jpg)

Source: [`cad/build.py`](../cad/build.py) → `pillar()`, giving [`cad/pillar/pillar.sc`](../cad/pillar/) and its `.step`.
The cell is the **HCC6538** (6.5 × 38 mm, 80 mAh, 2.8 g). The pillar shrank from 48.5 to 44.0 mm.

## Stack along the axis (z = 0 at the bottom tip)

| z (mm) | Part | Material | Notes |
|---|---|---|---|
| 0 to 2.0 | Bottom cap band, Ø9.0, 0.6 mm tip round, 0.6 mm floor | Brass, Pd + hard Au plating | The ring is the **GND** charge contact |
| 0.05 to 0.6 | **Centre pin** Ø1.4 in a Ø2.6 resin/LCP bush | Brass + hard Au; LCP | **CHG+** charge contact, soldered to the bottom board |
| 0.65 to 1.45 | Bottom board Ø7.0 × 0.8 | 6-layer FR4 | PMIC, protector, fuel gauge, mic 2, ESD, input blocking |
| 2.0 to 3.5 | Bottom cap spigot Ø7.9 inside the glass | Brass | Glass bonded on with UV epoxy |
| 2.0 to 42.0 | Glass tube Ø9.0 / Ø8.0, 40.0 long | Quartz or borosilicate, frosted inside | ~1.2 g |
| 2.4 to 40.4 | **HCC6538** Ø6.5 × 38 + LED flex (0.12 mm) | — | LEDs reach out to r = 3.62 mm; the glass bore is r = 4.0 mm |
| 40.5 to 42.0 | Top cap spigot | Brass | ⚠ RF: the top board sits inside this metal cup (see recommendations B2) |
| 41.4 to 42.2 | Top board Ø7.0 × 0.8 | 6-layer FR4 | nRF54L15, TMAG5273, mic 1 |
| 42.0 to 44.0 | Top cap band, **Ø4 × 1.5 N52** behind a 0.25 mm floor | Brass, Pd + Au | The **only** magnet in the earring: the breakaway |
| 44.0 to 46.0 | **Bail** Ø6 × 2, with a Ø4 magnet inside | Stainless or soft-magnetic steel | Stays on the ear wire |
| 46.0 to 48.2 | Bail tab with a Ø1.0 eye (axis X) | Steel | The leverback's split ring links through it |
| ring centre z = 48.34 | **Leverback** earwire, lever and rivet | Gold-filled / 14k / Ti | Copied from halo-90 |

**Length:** 44.0 mm tip to tip, about 60 mm from the bottom tip to the top of the ear wire. **Diameter:** 9.0 mm.
There is 1 mm of part clearance between each board and the cell.

## Mass (from the model's volumes)

| Part | g |
|---|---|
| 2 brass caps + centre pin | 1.67 |
| Top magnet | 0.14 |
| Glass | 1.19 |
| Boards + flex | 0.25 |
| Bail with its magnet | 0.44 |
| Cell, HCC6538 (spec) | 2.80 |
| **Total, without the ear wire** | **≈ 6.5 g** |

This is heavy for an earring but workable for a drop on a leverback. Titanium caps would save about 0.8 g,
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
  acoustic mesh. The end faces are taken by the magnet (top) and the pogo contacts (bottom).
