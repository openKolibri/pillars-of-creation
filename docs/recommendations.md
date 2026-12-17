# Blockers, risks and recommendations

These are ordered by how badly each would hurt if found late. **B** = blocker (must be solved before
the boards are designed), **R** = risk (needs a test), **S** = suggestion.

## Blockers

| # | Issue | Why it blocks | What to do |
|---|---|---|---|
| B1 | **The cell is unknown.** No datasheet: capacity, chemistry, max charge voltage and current, cycle life, and whether Huahui will sell small quantities. | Sets the charger choice (nPM1300 at 32 mA minimum vs nPM1304), runtime, protection thresholds and the whole length of the pillar | Ask Huahui for the HCC datasheet and a quote. Run a capacity test (CC 0.2C to 3.0 V) and measure with calipers, then run `cad/battery/rebuild.sh` |
| B2 | **The radio sits inside a metal cup.** The top board is enclosed by the brass cap, the magnet and the cell can. 2.4 GHz will not get out. | No BLE means no product | Leave an **RF window**. Make each cap a short metal contact disc on a **zirconia or resin collar**, giving 4 to 5 mm of glass-only zone at the top. Put a meander antenna on the flex wrap there, fed from the top board. Alternatively, drive the top cap itself as the radiator (it is DC CHG+, so it needs RF/DC separation). **Mock it up and measure** with an nRF54L15 DK feeding a test antenna before layout |
| B3 | **nRF54L15 WLCSP at JLC.** The QFN48 (6 × 6) does not fit a Ø7.6 board, so the chip must be the WLCSP. | If JLC cannot place or fan out its ball pitch, there is no assembly route | Check the ball pitch against JLC's minimum BGA pitch and pad size, and get JLC's DFM review on a test panel. Fallbacks: an assembler that handles 0.35 mm WLCSP, or a slightly larger top board (Ø8.6 with the cap redesigned) |
| B4 | **Mic ports.** Both mics sit in sealed metal caps. | Mics would hear nothing | Ø0.4 to 0.5 mm side ports through the cap bands with acoustic mesh, lined up with bottom-ported mics. Design them now, not after the caps are turned |

## Risks to test early

| # | Risk | Test |
|---|---|---|
| R1 | **Breakaway force.** Two Ø4 × 1.5 N52 magnets through 2 × 0.25 mm floors probably pull 3 to 4 N, above the 1 to 2 N target | Print a bail and caps, use real magnets and a luggage scale. Try a Ø3 × 1 magnet, or a plain steel bail (one magnet) |
| R2 | **Hall sensor saturation** from the top magnet a few mm away | Simulate with magpylib. TMAG5273**A2** range, sensor at the board edge, off-axis |
| R3 | **Exposed contacts while worn:** sweat, corrosion, nickel allergy | Pd + ≥ 0.5 µm hard Au, nickel-free. 0 V across the caps unless charging (no detect pulses). Sweat soak test |
| R4 | **Exposed bottom magnet** grabs steel and pulls the earring off | Wear test. Fallback: a steel bottom cap with the magnet only in the case (option B in [electronics.md](electronics.md)) |
| R5 | **Weight, 6.7 to 7.2 g** | Titanium caps (−0.9 g) or a PMMA tube (−0.7 g). Wear test a dummy of the right mass |
| R6 | **Pixel look.** 16 × 15 LEDs at 1.4 × 2.7 mm pitch behind 0.5 mm frosted glass shows dots (see the render) | Decide whether dots are the aesthetic. If not, add a diffuser film or increase the gap, or pick a frost grit after an LED test strip |
| R7 | **Glass breakage** on drops | Drop-test quartz vs borosilicate vs PMMA. Silicone/epoxy at the spigots takes up the shock |
| R8 | **Flex to board joints by hand** | Design solder-finger tails with stiffeners. Later move to rigid-flex (check JLC's offer) |
| R9 | **Charge current vs a tiny cell:** the nPM1300's 32 mA minimum is about 0.6C at 50 mAh | nPM1304, or measure cell heating at 32 mA |
| R10 | **N52 heat:** loses strength above about 80 °C | Glue magnets after reflow, or use SH grade |

## Not technical, but blocking a sale

- **Radio certification.** A chip-down nRF54 design needs its own FCC/CE (RED) intentional-radiator
  certification. Pre-certified modules do not fit in a Ø9 mm pillar. Budget for a lab, and keep the
  antenna design fixed once it is certified.
- **Li-ion shipping:** the cells need UN38.3 test reports to ship. Ask Huahui for them.
- **The cell is not replaceable.** Product life equals the cell's cycle life (roughly 300 to 500
  cycles, about 2 to 3 years of normal use). Say so, or design the caps to unscrew.

## Recommendations

1. **De-risk in this order:**
   1. Cell datasheet and capacity test.
   2. nRF54L15 DK + nPM1300 EK running the real cell's fuel gauge.
   3. **RF mock-up** of the capped tube.
   4. Magnet and breakaway mock-up.
   5. LED test strip in a frosted tube.
   6. Only then the 6-layer boards.
2. **Build a "dev pillar":** the same electronics on a larger Ø12 flat board on the bench, so firmware
   starts before the miniature boards exist.
3. **One JLC panel for the first spin:** top board, bottom board, and a breakout test board that brings
   every net of the top and bottom boards out to pads, all in one 6-layer order.
4. **Case:** FDM-print all three concepts tonight, choose one, then JLC CNC + SLA.
5. **Firmware features the hardware now supports:**
   - "Earring lost": the hall sensor sees the bail come off, and the phone raises an alert.
   - Wake on lid open.
   - Per-earring fuel gauge in the app.
   - A charging animation on the LEDs while in case A.
6. **Keep everything parametric.** `cad/build.py` rebuilds the pillar, cases and leverback in about
   15 seconds. Change `OD`, `LTOT` and the cell numbers there, and the cases' wells follow `LTOT`
   and `WELL_R`.
