# Electronics, revision 3

Changes since revision 2:

- A **single magnet, in the top cap only**. It is the breakaway to the bail on the ear wire.
- Charging by **pogo pins in the case**, landing on a centre pin and a ring on the bottom tip. The
  bottom magnet is gone, with all its risks.
- The cell is now known: **HCC6538**, LiCoO₂, 3.7 V nominal, **80 mAh**, 6.5 × 38 mm, 2.8 g.

Unchanged: the hall sensor, charging, protection and coulomb counting, and everything is built at
**JLCPCB** (6-layer rigid boards, 2- or 4-layer FPC, and their assembly service).

> Parts marked *verify* have not been checked against a current datasheet or LCSC stock. Check them
> before layout.

---

## 1. Top magnet, bottom pogo contacts

```
          bail on the ear wire (magnet in a steel cup)
          ─────────────────────────────
   ┌────── top cap, gold over brass, magnet behind a 0.25 mm floor ──────┐
   │ top board (radio, hall, mic 1)      │ glass tube                   │
   │                         cell + LED flex wrap                       │
   │ bottom board (PMIC, protector, gauge, mic 2)                       │
   └─── bottom cap ring = GND  ◯  centre pin = CHG+ (in a resin bush) ───┘
                 ▲ pogo (GND)    ▲ pogo (CHG+)    ▲ pogo (GND)        case well floor
```

**Top cap.** Turned brass with gold over palladium (nickel-free). A Ø4 × 1.5 N52 magnet is glued
behind a 0.25 mm floor, after reflow, since N52 starts to lose strength at about 80 °C. Use N42SH
if it must go in earlier. The cap is no longer a contact, so it can be bonded to the glass with no
electrical joint.

**Bottom tip, the charge contacts.**

| Part | Detail |
|---|---|
| **Ring = GND** | The bottom cap itself: brass + Pd + hard Au. Soldered to a ring pad on the bottom board's underside |
| **Centre pin = CHG+** | Ø1.4 turned brass pin, hard gold, pressed into a Ø2.6 resin/LCP bush in the cap floor. Its head sits flush with the tip, recessed 0.05 mm. It is soldered to the centre pad on the bottom board |
| **Rotation** | Concentric, so the earring charges at any angle. The case uses **3 pogo pins per well**: one centre (CHG+) and two at r = 2.7 mm on the ring (GND, redundant) |
| **Hold-down** | Upright wells (silo, rail): gravity plus a TPU press pad in the lid. Horizontal wells (fuse block): a Ø3 × 3 seating magnet in the tray, under the top magnet and 1 mm towards the pins, so its pull has a component that seats the pillar onto them |
| **Pogo force** | Use low-force pins, about 20 to 30 gf each (Mill-Max 0906/0908 class, *verify*). Three pins come to about 0.6 to 0.9 N, which the lid pad or seating magnet must beat |

**The contacts never carry the battery voltage.** The centre pin is a charger input behind blocking,
never the cell.

| Block | Part (example) | Why |
|---|---|---|
| ESD on the centre pin | 0201 TVS, 5 V working | The pin is exposed on the tip |
| Reverse and over-voltage blocking | Load switch with reverse blocking, or a back-to-back P-FET pair, in front of the PMIC's VBUS | No cell voltage can reach the tip, even with a fault |
| Bias when idle | ~1 MΩ pulldown | 0 V between pin and ring while worn, so sweat cannot cause electrolysis between them |
| Input filter | Ferrite + 1 µF | Pogo bounce as the earring drops in |

**What dropping the bottom magnet costs.**

- **Polarity keying.** A pillar dropped in upside down lays its gold top cap across the centre and
  ring pins and **shorts the well's output**. The case must handle it: each well's 5 V comes through
  a current-limited load switch with fault reporting. The case MCU sees the short, keeps that well
  off, and blinks "flip it". Nothing reaches the earring, whose own input is blocked anyway. To
  avoid even that, the top cap's end face can carry a thin hard-anodised or DLC insulating coat. The
  bail's magnetic grip doesn't care.
- **Self-alignment.** The press pad and the well bore take over.

What you gain: nothing on the earring grabs steel, the hall sensor sees only one magnet, there is
0.4 g less mass, and the bottom board moves 1.8 mm closer to the tip.

## 2. Hall sensors

**In each earring:** a **TMAG5273A2** (3-axis linear hall sensor, I2C, wake-on-threshold, ±133/266 mT
range) at the edge of the top board.

- It reads the top magnet's own field as a fixed offset and calibrates it out. On top of that it
  sees:
  - the **bail attaching or detaching**. If the earring drops off the wire, the phone app can raise
    an "earring lost" alert.
  - the **case lid magnet** approaching. On "lid opened" the earring wakes and advertises.
  - an optional "magic wand" gesture with a magnetic ring.
- **Risk:** the single Ø4 N52 magnet is about 2 to 3 mm away and could saturate the sensor. Simulate the
  field with magpylib first, then place the sensor where its own field is below about 100 mT; the
  edge of the board, off-axis, is best. The A2 range variant is chosen for this headroom.
- The PMIC already reports VBUS, so in-case detection does not need the hall sensor.

**In the case:** a **DRV5032**-class nanopower switch (about 0.5 µA) for lid open/closed. It wakes the
case MCU, which turns the charge rails on or off and shows the charge level.

## 3. Charging, protection, coulomb counting

| Function | Baseline | Alternative |
|---|---|---|
| Charger + rails | **nPM1300** (WLCSP 3.1 × 2.4): CC/CV charger from 32 mA, 2 bucks, 2 LDO/load switches, NTC input, ship mode, VBUS current limit | **nPM1304** *verify*: made for small cells, charges from about 4 mA, a alternative for slow charging of the 80 mAh cell |
| Fuel gauge | nPM1300 ADC (V, I, T) with the **nRF Fuel Gauge** library, which integrates current through a battery model | **MAX17262** *verify*: ModelGauge m5 EZ, true coulomb counter, **internal sense resistor**, about 5 µA, WLP. Use it if the nPM gauge is not good enough at this tiny capacity |
| Secondary protection | Single-cell protector IC (over/under-voltage, over-current, short) plus a dual common-drain N-FET in CSP, placed right at the cell leads. Examples: TI BQ2970 family, ABLIC S-82xx family *verify* | — |
| Temperature | 0201 NTC on the flex, pressed against the cell can, into the PMIC's NTC pin. Charge only from 0 to 45 °C | — |

**Charge current:** HCC6538, 80 mAh LiCoO₂, so 0.5C is **40 mA**. That is above the nPM1300's 32 mA
minimum, so the nPM1300 works; the nPM1304 stays an option for a gentler 0.2C trickle. Charge to 4.20 V.
Still check the seller's spec sheet for the maximum charge current and cycle life, and run a capacity
test (CC 0.2C to 3.0 V) on a few cells from the batch.

## 4. Building at JLCPCB

| Item | Plan | Watch out |
|---|---|---|
| Top and bottom boards | **6-layer, 0.8 mm, via-in-pad (resin filled, capped)**. JLC includes via-in-pad on 6-layer and up | The nRF54L15 WLCSP ball pitch must fall within JLC's minimum BGA pitch and pad size *verify*. The QFN48 (6 × 6) does not fit a Ø7.6 mm board |
| Board size | Ø7.6 mm rounds are below JLC's minimum for assembly | Panelise: put top and bottom boards in one array with rails, tabs and mouse bites. Keep parts ≥ 0.5 mm from the breakaway tabs |
| Assembly | Two-sided assembly. JLC places 0201 parts | Large parts on one side if possible, to save the second-side fee |
| LED flex wrap | JLC FPC, 2-layer (4 if needed), ~0.11 mm, assembled at JLC (0201 or 1010). Stiffeners: FR4 0.1 to 1.6, PI 0.1 to 0.25, steel 0.1 to 0.3 mm. Use FR4 or PI near the magnet and hall sensor: JLC itself says no steel stiffener over hall sensors | Bend radius 3.25 mm over the cell: no vias or parts in the bend lines of the end tails. Dense charlieplex layout in [led-capacity.md](led-capacity.md) |
| Flex to board joint | Solder tails to edge pads (hot-bar or hand) | JLC does **not** make rigid-flex (checked); stiffened FPC + rigid boards is the route |
| Parts | Check LCSC stock: nRF54L15-CAAA, nPM1300/1304, TMAG5273A2, T5838/T5848, protector + FET, 32 MHz crystal (1.6 × 1.2) | Use JLC global sourcing or consigned parts for anything not stocked |

## Updated block diagram

```mermaid
flowchart TB
  subgraph TOPCAP["Top cap (gold brass, N52 behind floor): breakaway only"]
  end
  subgraph TOP["Top board, 6L Ø7.6"]
    NRF[nRF54L15 WLCSP]
    HALL[TMAG5273A2 3D hall]
    MIC1[PDM mic 1]
    ANT[Antenna feed → flex-wrap antenna]
  end
  subgraph WRAP["Flex wrap, 2L FPC"]
    LED[LED field, variant A or B]
    NTC[NTC]
    ANTT[Meander antenna, top 5 mm]
  end
  subgraph BOT["Bottom board, 6L Ø7.6"]
    ESD[TVS + reverse/OVP blocking]
    PMIC[nPM1300 / nPM1304<br/>charger, bucks, fuel gauge]
    GAUGE[MAX17262 option]
    PROT[Protector + dual FET]
    MIC2[PDM mic 2]
  end
  BOTCAP["Bottom tip: centre pin = CHG+, cap ring = GND (case pogo pins)"]
  CELL[(HCC6538, 80 mAh)]
  BOTCAP -- CHG+ / GND --> ESD --> PMIC
  CELL --> PROT --> PMIC
  PMIC -- VSYS, 1V8, I2C --> WRAP --> TOP
  HALL -- I2C --> NRF
  NRF --> LED
```

All the power circuitry sits on the bottom board, right behind the contacts. The top board carries
only signals and the hall sensor, and no charge current crosses the flex.
