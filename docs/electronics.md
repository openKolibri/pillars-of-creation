# Electronics, revision 2

This revision changes four things:

- Magnets at **both ends**, which double as the **charge contacts**.
- A **hall sensor**.
- Charging, protection and **coulomb counting**.
- Everything is built at **JLCPCB**: 6-layer rigid boards and their assembly service.

It replaces the bottom-tip pogo pads from revision 1.

> Parts marked *verify* have not been checked against a current datasheet or LCSC stock. Check them
> before layout.

---

## 1. Magnetic end caps as charge contacts

```
          bail on the ear wire (magnet in a steel cup, S face down)
          ─────────────────────────────
   ┌────── top cap, gold over brass  = CHG+  (N face out) ──────┐
   │ magnet behind a 0.25 mm floor │ top board │ glass tube      │
   │                         cell + LED flex wrap                │
   │ magnet behind a 0.25 mm floor │ bottom board                │
   └────── bottom cap, gold over brass = CHG−  (S face out) ─────┘
```

**Construction**

- Each end cap is turned **brass, plated gold over palladium (nickel-free)**. The cap is the
  electrical contact. A Ø4 × 1.5 mm N52 disc magnet is glued inside it, behind a 0.25 mm floor.
  Brass does not block the field, so the magnet pulls through the floor, and the only thing the skin,
  the case or the bail ever touches is the gold cap.
- Each cap is soldered to a ring pad on its board **before** the magnet goes in. N52 starts to lose
  strength at about 80 °C, so the magnet must never see reflow. If the magnet has to go in before
  soldering, use an N42SH grade, which is rated to 150 °C.
- Charging needs only tens of mA, so the resistance through brass and gold is negligible.

**Polarity keying.** The **top cap shows N** and the **bottom cap shows S**. The case presents S at
the top contact and N at the bottom contact. A pillar put in the wrong way round is pushed out by the
magnets, so it physically cannot charge reversed. The bail on the ear wire presents S, so it only
grips the top cap.

As a bonus, the top of one earring sticks to the bottom of the other, so the pair snaps together in a
pocket. That is electrically harmless: the contacts are a charger input, not the cell (see below).

**The contacts never carry the battery voltage.** This matters because the ear wire touches skin and
is connected through the bail to CHG+.

| Block | Part (example) | Why |
|---|---|---|
| ESD on each contact | 0201 TVS, 5 V working | The caps are fully exposed |
| Reverse and over-voltage blocking | Load switch with reverse blocking, or a back-to-back P-FET pair, in front of the PMIC's VBUS | No cell voltage can reach the caps, even with a fault |
| Bias when idle | ~1 MΩ pulldown, no detect pulses | 0 V between the caps while worn, so sweat cannot cause electrolysis or corrosion |
| Input filter | Ferrite + 1 µF | Contact bounce as the magnet snaps on |

**Bottom magnet trade-off.** An exposed magnet on the bottom of the earring will stick to steel (a
seat-belt buckle, a keyring), pick up iron dust, and can pull the earring off its breakaway.

- Option A (as above): magnets at both ends. Gives polarity keying and self-alignment.
- Option B: the bottom cap is gold-plated **steel** with no magnet, and the magnet lives only in the
  case. Less stray grip, but no repelling key.
- The models use option A, as you asked. Prototype both and compare.

## 2. Hall sensors

**In each earring:** a **TMAG5273A2** (3-axis linear hall sensor, I2C, wake-on-threshold, ±133/266 mT
range) at the edge of the top board.

- It reads the top magnet's own field as a fixed offset and calibrates it out. On top of that it
  sees:
  - the **bail attaching or detaching**. If the earring drops off the wire, the phone app can raise
    an "earring lost" alert.
  - the **case lid magnet** approaching. On "lid opened" the earring wakes and advertises.
  - an optional "magic wand" gesture with a magnetic ring.
- **Risk:** the Ø4 N52 magnet is about 2 to 3 mm away and could saturate the sensor. Simulate the
  field with magpylib first, then place the sensor where its own field is below about 100 mT; the
  edge of the board, off-axis, is best. The A2 range variant is chosen for this headroom.
- The PMIC already reports VBUS, so in-case detection does not need the hall sensor.

**In the case:** a **DRV5032**-class nanopower switch (about 0.5 µA) for lid open/closed. It wakes the
case MCU, which turns the charge rails on or off and shows the charge level.

## 3. Charging, protection, coulomb counting

| Function | Baseline | Alternative |
|---|---|---|
| Charger + rails | **nPM1300** (WLCSP 3.1 × 2.4): CC/CV charger from 32 mA, 2 bucks, 2 LDO/load switches, NTC input, ship mode, VBUS current limit | **nPM1304** *verify*: made for small cells, charges from about 4 mA, a better match for a 30 to 80 mAh cell |
| Fuel gauge | nPM1300 ADC (V, I, T) with the **nRF Fuel Gauge** library, which integrates current through a battery model | **MAX17262** *verify*: ModelGauge m5 EZ, true coulomb counter, **internal sense resistor**, about 5 µA, WLP. Use it if the nPM gauge is not good enough at this tiny capacity |
| Secondary protection | Single-cell protector IC (over/under-voltage, over-current, short) plus a dual common-drain N-FET in CSP, placed right at the cell leads. Examples: TI BQ2970 family, ABLIC S-82xx family *verify* | — |
| Temperature | 0201 NTC on the flex, pressed against the cell can, into the PMIC's NTC pin. Charge only from 0 to 45 °C | — |

**Charge current:** start at 0.5C, about 25 mA for a 50 mAh cell. That is below the nPM1300's 32 mA
minimum, which is another reason to prefer the nPM1304.

**Before choosing:** run a capacity test and find the datasheet for the HCC cell, including whether it
is graphite or LTO, its maximum charge voltage and its maximum charge current.

## 4. Building at JLCPCB

| Item | Plan | Watch out |
|---|---|---|
| Top and bottom boards | **6-layer, 0.8 mm, via-in-pad (resin filled, capped)**. JLC includes via-in-pad on 6-layer and up | The nRF54L15 WLCSP ball pitch must fall within JLC's minimum BGA pitch and pad size *verify*. The QFN48 (6 × 6) does not fit a Ø7.6 mm board |
| Board size | Ø7.6 mm rounds are below JLC's minimum for assembly | Panelise: put top and bottom boards in one array with rails, tabs and mouse bites. Keep parts ≥ 0.5 mm from the breakaway tabs |
| Assembly | Two-sided assembly. JLC places 0201 parts | Large parts on one side if possible, to save the second-side fee |
| LED flex wrap | JLC FPC, 2-layer, ~0.11 mm, assembled at JLC (0201 or 1010), PI stiffener under the end tails | Bend radius 3.4 mm over the cell: no vias or parts in the bend lines of the end tails |
| Flex to board joint | First spin: solder tails to edge pads (hot-bar or hand). Later: rigid-flex | Check that JLC offers rigid-flex in this stack-up *verify* |
| Parts | Check LCSC stock: nRF54L15-CAAA, nPM1300/1304, TMAG5273A2, T5838/T5848, protector + FET, 32 MHz crystal (1.6 × 1.2) | Use JLC global sourcing or consigned parts for anything not stocked |

## Updated block diagram

```mermaid
flowchart TB
  subgraph TOPCAP["Top cap = CHG+ (gold brass, N52 behind floor, N out)"]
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
  BOTCAP["Bottom cap = CHG− (gold brass, N52 behind floor, S out)"]
  CELL[(HCC cell)]
  TOPCAP -- CHG+ via flex --> ESD
  BOTCAP -- CHG− --> ESD --> PMIC
  CELL --> PROT --> PMIC
  PMIC -- VSYS, 1V8, I2C --> WRAP --> TOP
  HALL -- I2C --> NRF
  NRF --> LED
```

The top cap's CHG+ line runs down the flex to the bottom board, where all the power circuitry sits.
The top board carries only signals and the hall sensor.
