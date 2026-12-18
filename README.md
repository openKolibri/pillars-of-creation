# Pillars of Creation

Light-up earrings built around a tiny cylindrical Li-ion cell. The cell is wrapped in a flex PCB
covered in LEDs and sealed inside a frosted glass tube, so each earring is a small glowing pillar.
Each earring has its own radio (nRF54), microphones, hall sensor, charger and fuel gauge.

A **single magnet in the top cap** is the breakaway to a locking leverback (copied from halo-90).
The earring charges through **pogo pins in the case**, which land on a centre pin and a gold ring on
the bottom tip. The cell is the **HCC6538**: 6.5 × 38 mm, 80 mAh, LiCoO₂, 2.8 g.

> Status: **concept / revision 3**. The cell, the earring (round, plus square and hex variants), the
> leverback, three case concepts, and dense charlieplex LED layouts with pick-and-place files are
> modelled and rendered. **Read [docs/recommendations.md](docs/recommendations.md) before designing
> the boards.** It covers three open blockers: the RF window, WLCSP assembly at JLC, and the mic
> ports.

| The pair, 552 charlieplexed 0201s each | Exploded: one top magnet, pogo contacts at the tip |
|---|---|
| ![earring](render/out/earring.jpg) | ![exploded](render/out/exploded.jpg) |

![Round, square and hex pillars on a sparse "wave" frame](render/out/lineup.jpg)

![870 charlieplexed 0201s on a flat flex](render/out/macro.jpg)

| Case A · Fuse block | Case B · Silo | Case C · Rail |
|---|---|---|
| ![fuse](render/out/case_fuse.jpg) | ![silo](render/out/case_silo.jpg) | ![rail](render/out/case_rail.jpg) |

![The three case concepts](render/out/cases.jpg)

**Design docs:**

- [docs/electronics.md](docs/electronics.md): top magnet and bottom pogo contacts, hall sensing,
  charging, protection and fuel gauge, the JLC plan.
- [docs/led-capacity.md](docs/led-capacity.md): **how many charlieplexed 0201s each IC can drive**,
  the line/ring layout, and brightness and power.
- [docs/mechanical.md](docs/mechanical.md): the stack, mass and clasp.
- [docs/case-concepts.md](docs/case-concepts.md): the three cases, with metal, resin or FDM for each part.
- [docs/recommendations.md](docs/recommendations.md): blockers, risks, next steps.
- [docs/faceted-pillars.md](docs/faceted-pillars.md): design idea, a stiffened flex folded into 4 or 6 faces.

<details><summary>The cell renders</summary>

![HCC cell, hero render](render/out/battery_hero.jpg)

| Upright | Vent end macro | SolidCraft model |
|---|---|---|
| ![pillar](render/out/battery_pillar.jpg) | ![ends](render/out/battery_ends.jpg) | ![solidcraft](cad/battery/solidcraft_preview.png) |

*Cycles renders of the parametric cell model, made on Chimera (RTX 3070, OptiX, 512 samples). The
sleeve print is a procedural stand-in, not a copy of the real label.*
</details>

---

## Contents

- [Design decisions so far](#design-decisions-so-far)
- [The cell](#the-cell)
- [System architecture](#system-architecture)
- [Mechanical stack-up](#mechanical-stack-up)
- [Electronics](#electronics)
  - [Radio / MCU: nRF54L15](#radio--mcu-nrf54l15)
  - [Power: charger, PMIC, protection](#power-charger-pmic-protection)
  - [Microphones](#microphones)
  - [LED flex wrap: two variants](#led-flex-wrap-two-variants)
  - [Interconnect: rigid-flex vs. board-to-board mezzanine](#interconnect-rigid-flex-vs-board-to-board-mezzanine)
  - [Antenna](#antenna)
- [Magnetic breakaway](#magnetic-breakaway)
- [Charging case](#charging-case)
- [Design ideas: faceted pillars](#design-ideas-faceted-pillars)
- [Power budget](#power-budget)
- [Safety](#safety)
- [Repository layout](#repository-layout)
- [Toolchain and workflow](#toolchain-and-workflow)
- [Roadmap](#roadmap)
- [Open questions](#open-questions)

---

## Design decisions so far

| Topic | Decision | Notes |
|---|---|---|
| Cell (rev 3) | **HCC6538**, Hunan Huahui, LiCoO₂ 3.7 V, **80 mAh**, radial leads | **Ø6.5 × 38 mm, 2.8 g** ([listing](https://www.alibaba.com/product-detail/Li-ion-6538-3-7v-80mAh_1601578153419.html)); the model is parametric |
| LEDs | **Lay out both** variants on the same flex outline | A: charlieplexed 0201 single colour, now **552 LEDs** from 24 nRF pins (870 with a co-processor). B: addressable 1010 RGB. [Details](docs/led-capacity.md) |
| Layout | **Split top / bottom** | Top cap: nRF54 + antenna + mic 1 + hall sensor. Bottom cap: PMIC, protector, fuel gauge, mic 2 |
| Charging (rev 3) | **Single top magnet; pogo pins in the case** | Centre pin = CHG+, cap ring = GND, concentric so any rotation works. 3 pogo pins per well, held by a lid press pad or seating magnet. Replaces rev 2's magnetic contacts at both ends. [Details](docs/electronics.md#1-top-magnet-bottom-pogo-contacts) |
| Sensing (rev 2) | **TMAG5273A2 3D hall sensor** in each earring, DRV5032 in the case | Earring-lost alert when the bail detaches, wake on lid open |
| Power (rev 2) | **nPM1300 / nPM1304** + separate protector + optional **MAX17262** coulomb counter | [Details](docs/electronics.md#3-charging-protection-coulomb-counting) |
| PCBs (rev 2) | **JLCPCB 6-layer, via-in-pad, JLC assembly**; 2-layer FPC LED wrap with stiffeners (JLC does not make rigid-flex) | [Details](docs/electronics.md#4-building-at-jlcpcb) |
| Shell | **Frosted glass / quartz tube**, 9 × 0.5 mm | Frosted inside only; gold-plated brass end caps |
| Clasp (rev 2) | **Locking leverback from halo-90** + magnetic bail | The lever stops the wire slipping out of the ear; the magnet is the breakaway |
| Case (rev 2) | **Three industrial concepts:** fuse block, silo, rail | Each part specified as metal, resin or FDM. [Details](docs/case-concepts.md) |

## The cell

Reference photos: [`references/battery-photos/`](references/battery-photos/). These are the original
HEIC live photos with their `.mov` clips, plus JPEG previews in `preview/`.

| Photo | What it shows |
|---|---|
| ![](references/battery-photos/preview/IMG_4203.jpg) | Side view against the mm ruler; used for length |
| ![](references/battery-photos/preview/IMG_4202.jpg) | Lead end: radial leads and rubber seal |
| ![](references/battery-photos/preview/IMG_4201.jpg) | Closed end: flat can bottom, sleeve rolled over the edge |
| ![](references/battery-photos/preview/IMG_4199.jpg) | Sleeve print: "HCC series Li-ion Battery 3.7V", www.huahuienergy.com, Patent ZL 201510839177.5 |
| ![](references/battery-photos/preview/IMG_4200.jpg) | Sleeve warning print |

What the label says: Huahui New Energy, *HCC series Li-ion Battery 3.7V*. It is built like a radial
electrolytic capacitor: an aluminium can in a printed PVC sleeve, with a black stripe of "+" marks on
the sleeve. In this build the stripe marks the **positive** lead.

**Part number: HCC6538** (Hunan Huahui New Energy), LiCoO₂, 3.7 V nominal, **80 mAh**, about
6.5 × 38 mm, 2.8 g. Source: the seller's
[Li-ion 6538 3.7 V 80 mAh listing](https://www.alibaba.com/product-detail/Li-ion-6538-3-7v-80mAh_1601578153419.html),
which a public HCC6538 spec page agrees with. "6538" follows the usual Ø × L naming (6.5 × 38).

### Dimensions (all parameters in the CAD model)

| Parameter | Value | Source |
|---|---|---|
| Body diameter `D` | **6.5 mm** | HCC6538 spec. The photo estimate was 6.8 |
| Body length `L` | **38.0 mm** | HCC6538 spec. The photo estimate was 40 |
| Lead pitch `P` | 2.5 mm | Usual pitch for Ø6.3 radial parts |
| Lead diameter `d` | 0.5 mm | Photo estimate |
| Lead length (as photographed, trimmed) | ~6 mm | Photo estimate |
| Seal recess / sleeve roll-over | 0.3 mm | Visual |
| Capacity | **80 mAh** | HCC6538 spec. Confirm with a capacity test (CC 0.2C to 3.0 V) |
| Mass | **2.8 g** | HCC6538 spec |
| Chemistry | LiCoO₂, charge to 4.20 V | HCC6538 spec |

Still to measure with calipers: the lead pitch and lead diameter.

## System architecture

```mermaid
flowchart TB
  subgraph TOP["Top cap (Ø~7.6 mm round PCB)"]
    MAG[N52 disc magnet<br/>breakaway to ear wire]
    NRF[nRF54L15 WLCSP<br/>BLE 6 / 2.4 GHz]
    XO[32 MHz xtal]
    ANT[Chip / flex antenna]
    MIC1[MEMS mic 1<br/>PDM, port up]
  end
  subgraph WRAP["Flex wrap around the cell (inside glass tube)"]
    LEDA[Variant A: charlieplexed 0201 matrix]
    LEDB[Variant B: addressable 1010 RGB chain]
    NTC[0201 NTC on the cell]
  end
  subgraph BOT["Bottom cap (Ø~7.6 mm round PCB)"]
    PMIC[nPM1300 / nPM1304 PMIC<br/>charger + buck + LDO + fuel gauge]
    PROT[Cell protector + FETs]
    MIC2[MEMS mic 2<br/>PDM, port down]
    POGO[Concentric charge pads<br/>centre = VBUS, ring = GND]
  end
  CELL[(HCC6538 Li-ion<br/>Ø6.5 × 38, 80 mAh)]
  CELL -- radial leads --> PROT --> PMIC
  POGO --> PMIC
  PMIC -- VSYS / 1V8 / GND / TWI / IRQ --> WRAP
  WRAP --> NRF
  NRF -- LED lines / DIN --> WRAP
  MIC1 --> NRF
  MIC2 -- PDM via flex --> NRF
  NRF --- ANT
  NRF --- XO
```

The cell's leads come out of one end, so that end is the **bottom**. The cell connects straight to
the bottom board, next to the charger and the charge contacts. The flex wrap carries power and
signals the 38 mm up to the top cap. The radio sits at the top, close to the ear and away from the
case contacts, and the magnet sits on top of it.

With one mic at each end, the two mics are about 45 mm apart along the pillar's axis. They form an
**end-fire pair** that can tell sound arriving from above (the wearer's voice) from sound arriving
from below or the side.

## Mechanical stack-up

Radial budget (from the centre out):

| Layer | Thickness (mm) | Radius after (mm) |
|---|---|---|
| Cell (Ø6.5, HCC6538) | — | 3.25 |
| PSA + 2-layer polyimide flex with coverlay | 0.12 | 3.37 |
| 0201 LED (variant A) / 1010 RGB (variant B) | 0.25 / 0.45 | 3.62 / 3.82 |
| Clearance | 0.10 | 3.72 / 3.92 |
| **Glass tube ID needed** | | **≈ 7.4 / 7.8 mm** |
| Glass wall (quartz or borosilicate, sandblasted inside) | 0.5 | |
| **Glass tube OD** | | **≈ 8.4 / 8.8 → keep the 9 × 0.5 mm tube** (0.38 mm of extra gap helps the diffusion) |

Axial budget (top to bottom, first pass):

| Part | Height (mm) |
|---|---|
| Top cap: Ø4 × 1.5 N52 behind a 0.25 mm floor | 1.75 |
| Top board + parts (nRF54, mic 1, hall) | 1.85 |
| Cell + flex wrap | 38.0 |
| Lead bend + bottom board (PMIC, protector, mic 2) | 1.8 |
| Bottom floor with centre pin + ring contacts | 0.6 |
| **Total (rev 3 model)** | **44.0 mm**, Ø 9.0 mm. See [docs/mechanical.md](docs/mechanical.md) |

## Electronics

### Radio / MCU: nRF54L15

- **nRF54L15** (WLCSP ~2.4 × 2.2 mm): Cortex-M33 at 128 MHz, BLE 6, 1.5 MB RRAM, PDM input, I2S,
  and GPIO enough for the charlieplex lines. The nRF54L05/L10 are drop-in alternatives if memory allows.
- Needs a 32 MHz crystal (1.6 × 1.2 mm). The 32 kHz clock can come from the internal RC to save space.
- Pair sync: the left and right earrings keep their animations in step over BLE (periodic advertising
  or a connection with a shared timebase). The phone app connects to one or both.

### Power: charger, PMIC, protection

- **Nordic nPM1300** (WLCSP 3.1 × 2.4 mm): Li-ion charger (from 32 mA), 2 bucks, 2 LDO/load switches,
  fuel gauge in software via nrfxlib, ship mode, and an I2C interface that pairs natively with the nRF54.
  - **nPM1304** is Nordic's newer part aimed at very small cells (charge current down to a few mA).
    With the 80 mAh HCC6538, the nPM1300's 32 mA minimum is 0.4C, so the nPM1300 is fine. The nPM1304 stays an option for gentle charging. *Check availability and package.*
- Load switch on the LED rail, so the LEDs draw zero quiescent current when off. This matters most
  for variant B.
- **Separate cell protector** (BQ2970 class + dual N-FET) on the bottom board. It sits right at the
  cell leads, as a second layer of protection under the PMIC.
- 0201 NTC on the flex, pressed against the cell can, wired to the PMIC's NTC input.

### Microphones

- 2 × PDM MEMS mics, e.g. **TDK T5838 / T5848** (3.5 × 2.65 × 0.98 mm, with acoustic activity detect
  for wake-on-sound) or a Knowles SPH0641-class part.
- Mic 1 on the top board, ported up through the top cap. Mic 2 on the bottom board, ported out at the
  bottom between the charge contacts.
- Uses: sound-reactive light, beat detection, and possibly voice-activity cues. All processing runs
  on-device; no audio is sent off the earring by default.

### LED flex wrap: two variants

The flex wraps once around the cell, about 21.2 mm around (2π × 3.37 at the flex) by 38 mm long. A tab at each end
folds over as, or plugs into, the top and bottom boards. **Both variants share this outline and the
same end connections**, so either can be fitted.

**Variant A: charlieplexed 0201 single colour**

- `n` GPIO lines drive `n(n−1)` LEDs. Baseline (rev 3): **24 lines → 552 LEDs** in a 24 × 24
  line/ring grid, pitch 0.88 × 1.56 mm, on 2 copper layers with one via per LED. 870 is possible with
  an LED co-processor. Layouts, CPL and netlists: [docs/led-capacity.md](docs/led-capacity.md).
- One LED, or a small group, is lit at a time with fast scanning. nRF54 GPIO drive limits peak
  current, so the brightness target is ~1 to 2 mA peak per LED.
  If that is too dim, use a dedicated charlieplex driver such as IS31FL3731 (144 LEDs, QFN 4 × 4). It
  may only fit on a second stacked board.
- Pros: thinnest (0.2 mm LEDs), cheapest, highest pixel count, no quiescent current.
  Cons: one colour per build, firmware has to scan continuously, and the 16 lines need 16 traces on
  the flex.

**Variant B: addressable RGB 1010**

- 1.0 × 1.0 mm addressable RGB LEDs (e.g. XINGLIGHT XL-1010RGBC-WS2812B class), one data line.
  Baseline: **48 LEDs** = 6 around × 8 along.
- Each LED draws roughly 0.3 to 1 mA **quiescent**, so 48 LEDs idle can draw ~15 to 50 mA. The rail
  **must be power-gated**, and a full-colour animation could drain the cell in about an hour.
- Pros: full colour, only 3 conductors (VLED, GND, DIN), simple firmware.
  Cons: thicker, power hungry, fewer pixels, needs a 3.3 to 5 V rail. WS2812-class parts are often
  marginal at Li-ion voltages, so check a 3.0 to 4.2 V supply against the datasheet.

### Interconnect: rigid-flex vs. board-to-board mezzanine

Two options, both kept open:

1. **Rigid-flex (preferred for space):** the LED wrap, top board and bottom board are one rigid-flex
   panel. The round end boards are rigid islands that fold over the ends of the cell. There are no
   connectors, so it is the thinnest stack, but every revision is a new rigid-flex panel.
2. **Mezzanine B2B (preferred for modularity):** round boards stack inside each cap with 0.35 mm pitch
   board-to-board connectors (Hirose BM28 / Molex SlimStack class, ~0.6 to 0.8 mm mated height). The
   LED flex ends in a matching receptacle. The radio board, PMIC board and LED wrap can each be
   revised separately, and variant A and variant B wraps can be swapped. Cost: about 1 mm of height
   per joint, and the connector footprint (~4 × 1.5 mm) takes a big share of a Ø7.6 mm board.

A sensible path is to prototype with B2B connectors, then merge into rigid-flex once the design is settled.

### Antenna

The top board is only Ø7.6 mm, so the antenna is the main RF risk. Glass is transparent at 2.4 GHz.
Metal caps and the magnet are not.

- Option 1: small chip antenna on the top board, at the edge just below the metal cap.
- Option 2: **trace antenna on the flex wrap**, a meander or loop around the top 4 to 5 mm of the
  pillar, kept out from the LED field.
- Pair it with a matching network. Test early with a VNA, with the earring on a head phantom.

## Magnetic breakaway

*Revision 3; see [docs/mechanical.md](docs/mechanical.md#the-locking-clasp-from-halo-90).*

- The halo-90 locking leverback links through a steel **bail** with a magnet inside. The bail grips
  the top cap's magnet, the only magnet in the earring, through two 0.25 mm floors.
- **Target pull-off force ≈ 1 to 2 N.** That holds the ~6.5 g pillar (~0.065 N) securely through normal
  movement, but lets go before an earlobe is hurt when the pillar snags on hair, clothing or a seat
  belt. A Ø4 N52 pair is probably too strong: test it (risk R1).
- The top cap carries no current, so the bail and ear wire are never part of a circuit.

## Charging case

*Revision 3: pogo pins. See [docs/case-concepts.md](docs/case-concepts.md).*

- Each well floor has **3 pogo pins**: one centre pin for CHG+ and two at r = 2.7 mm on the ring for
  GND.
  - The standing wells (silo, rail) hold the pillars down with a TPU press pad in the lid.
  - The lying troughs (fuse block) use a seating magnet under the top cap.
- Case electronics: 300 to 500 mAh LiPo, USB-C, charger, and a boost converter plus a current-limited
  switch per well, which also catches an upside-down pillar shorting the pins. There is a lid hall
  sensor (DRV5032 class) and a status LED.
- Optional: an nRF in the case so the phone can see the pair's battery levels and firmware updates
  can go through the case.

## Design ideas: faceted pillars

The cell can also sit in a **square or hexagonal prism of stiffened flex**: one JLC FPC with an FR4
stiffener under each face, folded at the bare bends, inside a machined frame with a frosted window in
every face. The radio moves to a zone above the cell, so its antenna radiates through a pane instead
of from inside a metal cap. Power stays on an end board at the cell leads. Full write-up and
trade-offs: [docs/faceted-pillars.md](docs/faceted-pillars.md).

| | Round flex | Square, 4 faces | Hex, 6 faces |
|---|---|---|---|
| Section | Ø9.0 | 9.7 flats / 13.7 corners | 9.7 flats / 11.2 corners |
| Length | 44.0 | 49.5 | 49.5 |
| LEDs (charlieplex, 24 pins) | 552 | 552 | 552 |
| Mass with cell (no bail) | 6.1 g | 8.2 g | 7.6 g |
| Antenna | inside the top cap (B2) | behind a pane | behind a pane |

![Flex panels unfolded: square outer face, hex inner face with stiffeners](render/out/unfold.jpg)

| Square pair | Hex pair |
|---|---|
| ![square](render/out/earring_square.jpg) | ![hex](render/out/earring_hex.jpg) |

## Power budget

**80 mAh** (HCC6538). Charge at 0.5C = 40 mA, so the nPM1300 is fine.

| Mode | Est. average current | Runtime on 80 mAh |
|---|---|---|
| Shelf / ship mode | < 1 µA | years |
| Idle, BLE advertising 1 s, mics in wake-on-sound | ~20 to 40 µA | ~3 months |
| Variant A, sparse sparkle / waves | ~4 mA | ~20 h |
| Variant A, bright streaks (16 mA scan) | ~17 mA | ~4.5 h |
| Variant B, 48 RGB at low brightness | ~25 to 60 mA | ~1.5 to 3 h |

Variant A is the realistic all-evening option. See [docs/led-capacity.md](docs/led-capacity.md#power).

## Safety

- This is a Li-ion cell worn on the body. It gets **two independent layers of protection** (PMIC
  charge control plus a dedicated protector with FETs), an NTC on the cell, a conservative charge
  current (≤ 0.5C), and a 0 to 45 °C charge window.
- Glass: a thin quartz or borosilicate tube can break. Fit it on silicone gaskets in the end caps, and
  consider a thin PET or PU film on the inside as a shatter liner. Drop-test it.
- The magnetic breakaway (above) protects the ear from tearing.
- Skin-contact metals are titanium, niobium or 316L; no nickel-plated parts at the ear.
- Sealing: end caps bonded with UV adhesive to the glass, aiming for IP54. Mic ports need membranes.

## Repository layout

```
.
├── README.md
├── references/
│   └── battery-photos/      # original HEIC + MOV live photos, JPEG previews
├── docs/                    # electronics, mechanical, case concepts, recommendations
├── cad/
│   ├── build.py             # generates pillar, leverback and the three cases (SolidCraft CLI)
│   ├── pillar-square/ pillar-hex/   # design idea: 4 / 6 rigid boards, metal frame + panes
│   ├── pillar/              # earring: caps, magnets, boards, glass, cell, flex, bail (.sc, .step, bodies.json)
│   ├── leverback/           # earwire, lever, rivet from halo-90 + archive curves + reference STEP
│   ├── case-fuse/ case-silo/ case-rail/    # case concepts (.sc, .step, bodies.json)
│   │                        # mesh/ folders are generated by build.py and ignored by git
│   └── battery/
│       ├── hcc_cell.sc          # SolidCraft design (parametric)
│       ├── hcc_cell.step        # all 5 bodies, for KiCad / mechanical CAD
│       ├── hcc_cell.json        # the build as a SolidCraft command script (replayable)
│       ├── export_meshes.json   # per-body STL export steps used by rebuild.sh
│       ├── rebuild.sh           # change parameters, re-export STEP + meshes
│       ├── solidcraft_preview.png
│       └── mesh/                # Sleeve, Can, Seal, LeadPos, LeadNeg (.stl, 2 µm chord)
├── render/
│   ├── battery_scene.py     # Blender (Cycles) scene: materials, label texture, lighting, 3 shots
│   ├── assembly_scene.py    # earring + case scenes: material library, LED field, 6 shots
│   ├── chimera.sh           # any scene script on Chimera: tar over ssh, OptiX render, fetch
│   ├── chimera_render.sh    # battery shots only (older helper)
│   ├── film.py              # 5-minute captioned design-review film (frames + MP4)
│   ├── chimera_film.sh      # run the film on Chimera detached: probe / start / status / fetch
│   ├── run_film.bat         # the unattended Windows job (retries, then encodes)
│   ├── reel.py              # 10 s vertical (1080×1920) Instagram Stories reel from the film's scenes
│   ├── run_reel.bat         # the unattended Windows job for the reel
│   └── out/                 # rendered JPEGs
├── hardware/
│   ├── flex-led/            # charlieplex.py → layouts/: 552/870-LED line/ring layouts, CPL, nets, SVG
│   ├── top-board/           # nRF54 + mic + antenna
│   ├── bottom-board/        # PMIC + protector + mic + contacts
│   └── case/                # charging case electronics and enclosure
└── firmware/                # nRF Connect SDK / Zephyr app (coming)
```

## Toolchain and workflow

### CAD: SolidCraft

The cell is built from primitives, and every dimension is a parameter:

| Parameter | Default | Meaning |
|---|---|---|
| `D` | 6.5 mm | sleeve outer diameter |
| `L` | 38 mm | body length |
| `lip` | 0.6 mm | how far the sleeve rolls over each end |
| `recess` | 0.3 mm | depth of the rubber seal below the lead-end rim |
| `seal_h` | 1.0 mm | rubber seal thickness |
| `P` | 2.5 mm | lead pitch |
| `dl` | 0.5 mm | lead diameter |
| `lead_len` | 6 mm | lead length below the rim |

Bodies: `Sleeve` (printed PVC, with the rolled lips), `Can` (aluminium, with a scored cross vent on the
closed end), `Seal` (rubber), `LeadPos` (+X side, under the "+" stripe) and `LeadNeg`. Z is the cell
axis, and the lead-end rim is at z = 0.

The model was built and checked with the SolidCraft MCP. It was first built at the photo estimate
of Ø6.8 × 40, giving 1443.77 mm³, which matched the hand calculation. It has since been rebuilt to the
HCC6538 spec, Ø6.5 × 38, giving 1260.96 mm³ (1261.0 by hand). When caliper numbers arrive for the
leads:

```bash
cad/battery/rebuild.sh D=6.5 L=38 P=2.5 dl=0.5
```

This rewrites `hcc_cell.sc`, `hcc_cell.step` and `mesh/*.stl`. Re-render afterwards. The render
script reads the cell's size from the mesh, so the label texture and the framing follow it.

### Rendering: Blender (Cycles)

`render/battery_scene.py` imports the meshes, scales them to metres and shades them smooth by angle,
then assigns materials:

- **Sleeve:** a satin PVC with a clear coat and a procedural label image. The image is generated with
  numpy and mapped cylindrically, so it fits any `D` and `L`.
- **Can:** anisotropic aluminium with a micro-bump.
- **Seal:** black rubber with sheen.
- **Leads:** tinned wire.

There are three shots: `hero` (lying on a textured dark mat, like the reference photos), `pillar`
(upright over glossy black, the earring orientation) and `ends` (a macro of the vent end).

Quick local preview (Apple M3, Metal):

```bash
blender -b -P render/battery_scene.py -- --shot hero --samples 32 --gpu --res 960x540 --out /tmp/hero.jpg
```

Final renders go to **Chimera**: Windows, RTX 3070, Blender 5.1 at
`C:\Program Files\Blender Foundation\Blender 5.1\`, reachable as `ssh chimera`. The helper script
copies the meshes and the scene script over with `scp`, renders each shot with OptiX and copies the
JPEGs back into `render/out/`. All three shots at 512 samples take about 2 minutes:

```bash
render/chimera_render.sh 512 hero pillar ends
```

Add `--save-blend some.blend` to a `battery_scene.py` run to get a `.blend` to tweak by hand.

### Earring and cases

```bash
python3 cad/build.py
```

This rebuilds all 9 designs (the round, square and hex pillars, earwire, lever, rivet and the three cases) in about 15 seconds.
For each one it writes the `.sc`, the `.step`, the STL meshes and `bodies.json` (body → material tag
→ mesh). Change sizes in the constants at the top of the pillar section (`OD`, `LTOT`, the cell
numbers, `WELL_R`). The cases follow `LTOT`.

`render/assembly_scene.py` reads the `bodies.json` files and assembles each shot:

- **Placement:** pillars go into the wells, and lids open about their hinge axes, all from the
  manifest.
- **Materials:** the tags map to anodised aluminium, black-oxide steel, gold, SLA resin (clear,
  smoke, black), FDM ASA with 0.2 mm layer lines, TPU, frosted glass and polyimide flex.
- **LEDs:** every 0201 is placed from the charlieplex layout JSON (the same positions as the CPL), as
  emissive geometry. The frame is either "glow" (all on) or "wave" (sparse: a helical band plus
  sparks). The nebula palette is artistic licence; the charlieplex build is single-colour.

Generate the LED layouts, then render all eleven shots on Chimera (about 10 minutes):

```bash
python3 hardware/flex-led/charlieplex.py      # LED layouts, after build.py (reads the pillar frames)
render/chimera.sh assembly_scene.py 512 lineup macro unfold earring_square earring_hex earring exploded case_fuse case_silo case_rail cases
```

**Design-review film.** `render/film.py` is a five-minute, captioned walk through the design.
It covers the cell, the assembly, the breakaway, LED patterns, the charlieplex macro, the hex
flex folding, blocker B2 (RF), pogo charging in the cases, and next steps. It reuses the
assembly scene's parts and lights. Frames are rendered one at a time and can resume.
Blender's sequencer then adds the captions and writes the H.264 MP4, so ffmpeg isn't needed.
On Chimera it takes about 9–10 h: 7,296 frames at 1080p, 128 spp, GPU OIDN, 3.5–8 s a frame.
Denoising on the CPU cost about 10 s a frame by itself. The job runs detached, so this Mac
can be off:

```bash
render/chimera_film.sh probe     # time one frame per section
render/chimera_film.sh start     # launch frames + encode on Chimera (detached, resumable)
render/chimera_film.sh status    # last frames and ETA
render/chimera_film.sh fetch     # copy render/out/film/pillars_design_review.mp4 back
```

**Stories reel.** `render/reel.py` cuts the same scenes into a 10-second, 1080×1920, 30 fps
action reel: 12 shots with fast cuts, punch-in zooms, sped-up section time and big titles.
The titles stay out of the top 13 % and bottom 18 %, where Instagram draws its own UI.
It's 300 frames, about 35–40 min on Chimera:

```bash
render/chimera_film.sh reel-start   # launch frames + encode on Chimera (detached)
render/chimera_film.sh reel-status
render/chimera_film.sh reel-fetch   # render/out/reel/pillars_reel_story.mp4 + check stills
```

- **Electronics:** KiCad (planned). It needs a flex stack-up, and a rigid-flex stack-up for the
  merged version.
- **Firmware:** nRF Connect SDK (Zephyr) on the nRF54L15 (planned).

## Roadmap

1. ~~Reference photos and README~~
2. ~~Parametric cell model and first renders~~
3. ~~Full earring assembly model: cell, flex wrap, magnetic contact caps, glass, bail, halo-90 leverback~~
4. ~~Three industrial case concepts with a material for each part~~
5. Caliper measurements and a capacity test → update the cell parameters (blocker B1)
6. RF window mock-up and antenna test (B2); breakaway magnet test (R1)
7. Glass tube sourcing (9 × 0.5 quartz/borosilicate) and a frosting test with an LED test strip
8. Flex wrap variants A and B (KiCad), with a shared outline and connectors
9. Top and bottom boards, JLC 6-layer, panelised with a breakout test board
10. Print the three cases in FDM/resin, choose one → JLC CNC + SLA; case electronics
11. Firmware: LED engine, PDM audio-reactive mode, BLE pair sync, PMIC / fuel gauge, earring-lost alert
12. Rigid-flex merge and miniaturisation pass

## Open questions

- ~~Exact cell part number, dimensions, capacity~~: HCC6538, 6.5 × 38, 80 mAh. Still needed: maximum charge current, cycle life, lead pitch (calipers), and UN38.3.
- Is the "+" stripe really positive on this cell? Check with a meter.
- Variant A brightness: is a 552-LED charlieplex at 2 mA peak / 1:72 all-on duty visible through frosted glass? Build the round_n24 test coupon.
- Can a 1010 RGB part run straight from the cell (3.0 to 4.2 V), or does it need a boost converter?
- Antenna: chip antenna or flex trace? Measure the detuning caused by the magnet and metal cap.
- Breakaway force: test magnet sizes against the 1 to 2 N target.
- Pogo hold-down: does the fuse block's seating magnet beat three pogo springs?
