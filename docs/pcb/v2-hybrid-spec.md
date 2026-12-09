# TSAI-FOC6 v2 (hybrid): requirements

Status: DRAFT, 2026-12-08. Schematic and routed layout exist in [`pcb/v2/`](../../pcb/v2/README.md):
ERC 0, strict DRC 0, unconnected 0, schematic parity 0, no stray GND groups. Not yet
quoted, ordered or physically checked.

Base: v1 carrier on `main` (`f351c73`). The `v2-integrated-drivers` branch
(on-board DRV8313) is not the base. Integrating the drivers costs roughly
A$160–190 for two assembled boards, against a ~A$100 target.

## Decisions

| Topic | Decision |
|---|---|
| Motor drivers | Keep the six plug-in SimpleFOC Mini v1.0 boards (owned). Same verified footprint and sockets as v1. |
| Assembly | JLC Economic PCBA, 2 boards assembled from 5 fabricated. Factory fits every SMD part. Hand soldering is limited to through-hole sockets, headers and terminals. |
| DoF | 8: six FOC axes A1–A6 + two wrist STS3215 servos (12 V, daisy-chained, IDs 11/12). |
| Teensy power | USB, as v1. No buck. |
| Layers | 2, 1 oz, as v1 (cheapest). |
| Board size | Not constrained. |
| Kill circuit | Keep v1 behaviour (NC loop → HC125 /OE). Fix the J6 GND fault found on the bench. |

## Teensy 4.1 allocation

Axis pins are unchanged from v1 (`docs/pcb/carrier.md`) so bench firmware ports directly.

| Function | Pins | Note |
|---|---|---|
| A1–A6 PWM/EN/CS | as v1 | |
| SPI (AS5048A) | 11 MOSI, 12 MISO, 13 SCK | |
| I2C (AS5600 via mux) | 18 SDA, 19 SCL (`Wire`) | Matches `MuxAS5600` (`Wire`, 400 kHz, mux 0x70). |
| Wrist bus | 34 RX8, 35 TX8 (`Serial8`, 1 Mbaud) | Matches `bench/sts_ping`. |

No pins conflict: 18, 19, 34 and 35 are unused by the v1 axis table.

## Per-axis encoder ports

Every column accepts either motor type, so axis assignment stays a firmware flag
(as the bench already does with `BENCH_PIP_2804` / `BENCH_A2_2804`).

- **SPI (GM3506 + AS5048A):** 6-pin JST-SH, same contact order as v1. The bench harnesses work with it, so the order is proven in use. **Factory-assembled.** The v1 hand-soldered SH pads failed on A2 and A4.
- **I2C (2804 + AS5600):** one 4-pin port per column on mux channel n−1 (A1 → ch0 … A6 → ch5). Channels 6–7 go to a spare header.
- 10k CS pull-ups as v1.

## I2C mux

TCA9548A (TSSOP-24), 3V3, address 0x70 (A0–A2 to GND). /RESET pulled up to 3V3.
Pull-ups: 4.7k to 3V3 on the upstream bus and on every downstream channel. Nobody
recorded whether the AS5600 boards carry their own pull-ups. The bench mux circuit works,
so something on it pulls up. Fitting 4.7k on the carrier works either way: in parallel
with an on-board 4.7k it gives ~2.35k, about 1.4 mA, within the 3 mA I2C limit.

## Wrist servo bus (replaces the SO-101 / Seeed board)

The Seeed board's block diagram puts its logic on 3V3 and feeds the servos raw input
voltage. Its CH343P USB bridge and 5 V buck exist only for the USB/XIAO modes and are
not needed here.

Proposed circuit (auto-direction, no firmware change, own bytes echo as on the bench):

- One 74LVC2G07 dual open-drain buffer at 3V3. Gate A drives DATA from TX8, gate B drives RX8
  from DATA. DATA and RX8 each have a 1k pull-up to 3V3 (rise time ~100 ns at ~100 pF,
  within a 1 µs bit at 1 Mbaud). Details in [v2-parts.md](v2-parts.md).
- Its inputs tolerate 5 V, so the Teensy stays protected even if a servo
  pulls DATA toward 5 V.
- Two 3-pin servo ports in parallel, so the two servos can be daisy-chained or
  home-run. Connector: **Molex 5264-compatible, 2.50 mm pitch, 3P THT header**,
  the Feetech standard (Waveshare, RPIMANIA, Armdojo). Not JST, and not RC-servo
  2.54 mm: those don't mate. Pin order per Feetech: 1 GND, 2 VCC, 3 DATA. VCC is
  the middle pin, so a reversed plug only swaps GND and DATA. 12 V cannot reach the
  logic line either way.
- 12 V from `12V_FUSED`, sized for 2 × STS3215 stall (≈2.7 A each, verify).
  A wide trace and a local bulk capacitor.

## Assembly split (target)

| Factory (SMD) | Hand (THT) |
|---|---|
| JST-SH encoder sockets, TCA9548A, 74LVC2G07, all 0603 R/C (basic parts, no fee), status LEDs | Teensy and Mini sockets, Mini power receptacles, bulk electrolytics, fuse holder, input terminal, kill header, HC125 DIPs, servo and I2C headers |

Pick JLC *basic* parts wherever possible. Each unique *extended* part adds about US$3.

## Budget estimate (2 assembled, before quote)

| Item | USD |
|---|---:|
| 5 bare boards | 16–25 |
| Setup + stencil | ~10 |
| Extended-part fees (SH socket, TCA9548A, 74LVC2G07) | ~9 |
| Parts (genuine JST SH ≈ 10.4 of it) | ~14 |
| Shipping to AU | 15–25 |
| **Total** | **~64–83 (≈ A$98–127)** |

Part selection and live stock: [v2-parts.md](v2-parts.md). Replace this with a live JLC quote once a BOM/CPL exists.

## To confirm on the bench (meter/calipers, before layout freeze)

None blocking. Resolved by design instead of measurement:

- Servo DATA idle voltage: both LVC buffers have 5 V-tolerant inputs, so any servo
  pull-up (3.3 or 5 V) is safe.
- AS5600 pull-ups: handled with carrier 4.7k pull-ups (see I2C mux).
- AS5600 header: 2.54 mm 4-pin THT header (3V3, GND, SDA, SCL). Order to be
  matched to the bench cable at schematic time.

## Design-rule changes from v1

v2 routes at KiCad's 0.2 mm copper clearance (0.22 mm in the router) so tracks pass between
2.54 mm THT pins and escape the 0.65 mm-pitch TSSOP/SOT-363. Three v1 limits were relaxed
to match, all still above JLC's standard capability:

| Rule | v1 | v2 | JLC standard minimum |
|---|---:|---:|---:|
| Hole to copper clearance | 0.45 mm | 0.30 mm | 0.254 mm (via) |
| Via diameter | 0.70 mm | 0.65 mm (signal vias 0.68) | 0.45 mm |
| Via annular ring | 0.20 mm | 0.15 mm | 0.10 mm |

GND is routed as a real net by the autorouter, with both pours on top. Pour-only ground
left the mux, the wrist buffer and one bulk capacitor isolated in sealed pockets.
