# Charging case concepts: industrial

![The three concepts closed](../render/out/cases.jpg)

All three use the same idea. The pillar's two gold caps are its charge contacts, and each case
presents a **gold contact with a magnet behind it at both ends of each well**.

- **Polarity keying:** the case's top contacts show S and its bottom contacts show N. A pillar put in
  upside down is pushed back out, so it cannot be charged reversed.
- **Self-seating:** the magnets pull the pillar onto both contacts at once, with no springs to wear out.

Sources are in [`cad/build.py`](../cad/build.py): `caseFuse()`, `caseSilo()` and `caseRail()`. Each
writes `cad/case-*/` with a `.sc`, a `.step` and `bodies.json`, which lists every body with its
material.

| | **A · Fuse block** | **B · Silo** | **C · Rail** |
|---|---|---|---|
| Render | ![](../render/out/case_fuse.jpg) | ![](../render/out/case_silo.jpg) | ![](../render/out/case_rail.jpg) |
| Idea | The pillars lie between end contacts like cartridge fuses in a fuse holder | A machined canister with a screw/bayonet cap, pillars standing | A ribbed extrusion-style slab with a flip lid, like an AirPods case |
| Closed size (mm) | 72 × 36 × 19 (+ hinge and latch: 72 × 41.5 × 20) | Ø34 × 64 | 42 × 24 × 59 |
| Pillars | Lying. Both contacts are in the tray, so they **charge with the lid open** | Standing. The top contacts are in the cap, so they charge **only with the cap on** | Standing. The top contacts are in the lid, so they charge **only with the lid shut** |
| Showing the earrings | Smoked window: the earrings are visible and their LEDs show a charging animation | Pillar tops stand proud once the cap is off. Light ring at the seam shows charge | Light bar on the side |
| Latch | Stainless draw latch | Bayonet (pin + L-slot), no latch needed | Stainless lever latch |
| Room for the case battery + board | ⚠ Tight: needs +5 mm of height for a 402535 LiPo under the tray | ✓ Two flat LiPos (e.g. 602535) fit in the segments beside the wells | ✓ A 601535 LiPo fits between the wells |
| Pocketability | Flat, but large | Bulky round | Best |

## Materials and how to make each part

Each part has a production route and a prototype route. **Metal** means CNC machining (JLC CNC or a
local shop), **Resin** means SLA (JLC 3DP or Formlabs), and **FDM** means printed at home.

### A · Fuse block

| Part | Production | Prototype | Finish |
|---|---|---|---|
| Body | **Metal:** 6061-T6 CNC | FDM PETG/ASA | Bead blast + gunmetal hard anodise |
| Tray (wells, contact pockets) | **Resin:** black SLA (tight wells, smooth) | FDM | Matte |
| Lid frame | **Metal:** 6061 CNC | FDM | Anodised to match |
| Lid window | **Resin:** clear SLA polished, or cast acrylic cut by laser/CNC | Clear resin | Smoke tint |
| Hinge pin | Ø1.6 stainless dowel | Same | — |
| Draw latch | 0.8 mm stainless sheet, bent | Same | Black oxide |
| Screws | M2 × 4 ISO 7380 button head | Same | Black |
| Feet | **FDM:** TPU 95A | Same | — |
| Light pipe | Clear resin | Same | — |
| Contacts | Turned brass, Pd + Au, with a Ø4 × 1.5 magnet behind | — | — |
| Board and battery carrier (internal, not modelled) | **FDM:** PETG | Same | — |

### B · Silo

| Part | Production | Prototype | Finish |
|---|---|---|---|
| Body (fluted) | **Metal:** 6061 CNC, lathe + mill for the flutes | Resin or FDM | Bead blast, clear anodise |
| Cap (fluted, 3 screws) | **Metal:** 6061 CNC | Resin | Gunmetal anodise |
| Light ring | **Resin:** clear or frosted SLA | Same | Frosted |
| Base | **FDM:** ASA. It carries the USB-C board and LiPos, and its layer lines are part of the look | Same | As printed |
| Bayonet pin | Ø1.8 stainless dowel | Same | — |
| Contacts (4) | Brass, Pd + Au | — | — |

### C · Rail

| Part | Production | Prototype | Finish |
|---|---|---|---|
| Body (ribbed) | **Metal:** 6063 extrusion cut to length + CNC wells, or 6061 CNC | FDM | Bead blast, clear anodise |
| Lid | **Metal:** 6061 CNC | Resin | Gunmetal anodise |
| Foot | **FDM:** ASA (or **resin**) | Same | — |
| Hinge leaves, barrel | Stainless sheet + pin | Same | Black oxide |
| Latch | Stainless sheet | Same | Black oxide |
| Light bar | Clear resin | Same | — |

## Case electronics (shared)

- USB-C (5 V in) → charger for the case LiPo (BQ25180 or nPM1300).
- A boost converter or load switch per well feeds 5 V to the **top contact (CHG+)**. The bottom
  contact (CHG−) is ground. Each well's current is measured, so the case knows which earring is full.
- Lid hall switch (DRV5032-class): with the lid open, the charge rails stay on (concept A) or turn
  off (B and C), and the earrings get a wake signal.
- Optional nRF54L05 in the case: it reports both earrings' battery levels and lets firmware updates
  go through the case.
- Status LED behind the light pipe, ring or bar.

## Which one

- **A** is the most "product" of the three. It charges open, shows the LEDs, and reads clearly as an
  industrial fuse holder.
- **C** fits a pocket best.
- **B** looks the most striking, but is the least practical.

Suggestion: print all three in FDM/resin first (one evening). Try them with magnet mock-up pillars,
then send the chosen one to JLC CNC.
