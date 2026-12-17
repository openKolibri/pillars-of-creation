# Charging case concepts: industrial

![The three concepts closed](../render/out/cases.jpg)

Revision 3: all three charge through **pogo pins** in the well floor. Each well has 3 pins: a centre
pin (CHG+) on the pillar's centre pin, and two at r = 2.7 mm (GND) on the bottom cap ring. The
contacts are concentric, so the pillar can sit at any rotation. The earring has a single magnet, in
the top cap.

- **Hold-down:** the pillar weighs only 0.06 N, far too little to compress three springs of about
  0.2 to 0.3 N each.
  - In the standing wells (B, C), a **TPU press pad** in the cap or lid pushes each pillar onto its
    pins.
  - In the lying troughs (A), a **Ø3 × 3 seating magnet** sits under the top magnet, offset 1 mm
    towards the pins. It pulls the pillar into the trough and back onto them.
- **Upside down:** the top cap shorts the centre and ring pins. Each well's current-limited switch
  reports the fault, and the case blinks instead of charging (see
  [electronics.md](electronics.md#1-top-magnet-bottom-pogo-contacts)).

Sources are in [`cad/build.py`](../cad/build.py): `caseFuse()`, `caseSilo()` and `caseRail()`. Each
writes `cad/case-*/` with a `.sc`, a `.step` and `bodies.json`, which lists every body with its
material.

| | **A · Fuse block** | **B · Silo** | **C · Rail** |
|---|---|---|---|
| Render | ![](../render/out/case_fuse.jpg) | ![](../render/out/case_silo.jpg) | ![](../render/out/case_rail.jpg) |
| Idea | The pillars lie in troughs like cartridge fuses in a fuse holder, tips against the pogo pins | A machined canister with a screw/bayonet cap, pillars standing | A ribbed extrusion-style slab with a flip lid, like an AirPods case |
| Closed size (mm) | 72 × 36 × 19 (+ hinge and latch: 72 × 41.5 × 20) | Ø34 × 64 | 42 × 24 × 59 (room to shorten by 4 mm: the pillar is now 44 mm) |
| Pillars | Lying. The pins and seating magnet are in the tray, so they **charge with the lid open** | Standing on the pins; the cap's press pads hold them down, so they charge reliably **with the cap on** | Standing on the pins; the lid's press pads hold them down, so they charge reliably **with the lid shut** |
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
| Pogo pins (6) + seating magnets (2) | Low-force pogo pins (~20 to 30 gf, e.g. Mill-Max 0906 class *verify*) pressed into the tray; Ø3 × 3 N52 under each trough | — | — |
| Board and battery carrier (internal, not modelled) | **FDM:** PETG | Same | — |

### B · Silo

| Part | Production | Prototype | Finish |
|---|---|---|---|
| Body (fluted) | **Metal:** 6061 CNC, lathe + mill for the flutes | Resin or FDM | Bead blast, clear anodise |
| Cap (fluted, 3 screws) | **Metal:** 6061 CNC | Resin | Gunmetal anodise |
| Light ring | **Resin:** clear or frosted SLA | Same | Frosted |
| Base | **FDM:** ASA. It carries the USB-C board and LiPos, and its layer lines are part of the look | Same | As printed |
| Bayonet pin | Ø1.8 stainless dowel | Same | — |
| Pogo pins (6) | Low-force, in the body floor | — | — |
| Press pads (2) | **TPU** 85A, in the cap | Same | — |

### C · Rail

| Part | Production | Prototype | Finish |
|---|---|---|---|
| Body (ribbed) | **Metal:** 6063 extrusion cut to length + CNC wells, or 6061 CNC | FDM | Bead blast, clear anodise |
| Lid | **Metal:** 6061 CNC | Resin | Gunmetal anodise |
| Foot | **FDM:** ASA (or **resin**) | Same | — |
| Hinge leaves, barrel | Stainless sheet + pin | Same | Black oxide |
| Latch | Stainless sheet | Same | Black oxide |
| Light bar | Clear resin | Same | — |
| Pogo pins (6) + press pads (2) | Low-force pins in the body floor; TPU 85A pads in the lid | Same | — |

## Case electronics (shared)

- USB-C (5 V in) → charger for the case LiPo (BQ25180 or nPM1300).
- A boost converter and a **current-limited load switch with fault reporting** per well feed 5 V to
  the centre pogo (CHG+); the ring pogos are ground. Each well's current is measured, so the case
  knows which earring is full. The switch also catches an upside-down pillar shorting the pins.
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

Suggestion: print all three in FDM/resin first (one evening). Try them with printed mock-up pillars on real pogo pins,
then send the chosen one to JLC CNC.
