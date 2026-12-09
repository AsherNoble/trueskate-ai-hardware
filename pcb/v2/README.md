# TSAI-FOC6 v2 hybrid carrier: DRAFT

Not released for fabrication. Requirements: [v2-hybrid-spec](../../docs/pcb/v2-hybrid-spec.md).
Parts and live JLC stock: [v2-parts](../../docs/pcb/v2-parts.md).

170 × 160 mm, 2 layers, 1 oz. Six plug-in SimpleFOC Minis (v1 footprint and axis pins
unchanged), TCA9548A AS5600 mux, STS3215 wrist bus, kill circuit as v1. JLC fits every SMD
part (61 placements, 8 BOM lines, 3 extended parts); the rest is hand-soldered THT.

## Build

```sh
pcb/v2/scripts/build.sh          # PASSES=100 by default
```

Uses KiCad 10's bundled Python and Freerouting 2.5.0 (see `docs/pcb/tooling.md`). Steps:

1. `generate.py`: parts, schematic, placement, locked power/phase copper, GND fanouts.
   The axis geometry is v1's `layout_3plus3` transform on a taller board.
2. `route.py export | run | import`: DSN with phase-corridor and GND-fanout keepouts and a
   0.8 mm inset boundary. Freerouting routes the signal nets only, and only their tracks come back.
3. `stitch.py`: GND vias on a 5 mm grid wherever both pours cover them, plus a via for any
   pour island it can reach.
4. `check.sh`: ERC, strict DRC with schematic parity → `review/`.
5. `export_jlc.py`: `manufacturing/jlc-bom.csv`, `jlc-cpl.csv`, `hand-solder.csv`. No upload.

## Changes from v1

- Mux + one 2.54 mm AS5600 port per column (channel = axis − 1) + spare ch6/ch7 header.
- Wrist: 74LVC2G07 open-drain half-duplex on Serial8 (TX 35 / RX 34), two Molex 5264-style
  servo ports, 1000 µF servo bulk cap, 2.5 mm 12 V feed.
- SH sockets factory-fitted (v1 hand-soldered pads failed on A2/A4).
- All 10k/100 nF become 0603 basic parts. Red 12 V LED.
- J6 kill GND has an explicit trace to a via.
- Board grown 20 mm taller and 20 mm wider; H4 moved up the left edge for the A1 AS5600 port.
