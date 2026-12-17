# LED flex

`charlieplex.py` generates dense charlieplexed 0201 layouts from the pillar geometry (run cad/build.py first):

- round_n24, square_n24, hex_n24: 552 LEDs from 24 nRF54L15 GPIOs.
- round_n30: 870 LEDs from an LED co-processor.

Each layout writes a JSON file, a JLC-style CPL, a netlist and an SVG to `layouts/`. Pin i owns axial line i (top copper, anodes) and ring i (bottom copper, cathodes); one via per LED. See docs/led-capacity.md.

Variant B (addressable 1010 RGB) shares the outline: KiCad still to come.
