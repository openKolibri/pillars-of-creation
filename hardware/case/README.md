# Charging case

Three industrial concepts (fuse block, silo, rail) are in docs/case-concepts.md, with CAD in cad/case-*/.

Each well has 3 pogo pins: one centre pin (CHG+) and two ring pins (GND). Upright wells use a TPU press pad in the lid to hold the pillar down; the lying troughs use a seating magnet.

Electronics: USB-C, LiPo charger, a 5 V boost plus a current-limited, fault-reporting switch per well, a DRV5032 lid hall sensor, a status LED.
