# TSAI-FOC6 v2 (hybrid): part selection

Live JLC parts-library query, 2026-12-08. Stock and prices move, so re-check at order time.
BASIC = no loading fee. EXT = ~US$3 fee per unique part on Economic PCBA.
Prices are JLC unit prices at qty 1–9, in USD.

## Factory-assembled (SMD)

| Function | Part | LCSC | Class | Stock | Unit | Qty/board | KiCad footprint |
|---|---|---|---|---:|---:|---:|---|
| I2C mux | TI TCA9548APWR | C130026 | EXT | 14,670 | 0.853 | 1 | Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm |
| Wrist half-duplex (TX drive + RX buffer) | Nexperia 74LVC2G07GW, dual open-drain, 5 V-tolerant inputs | C52140489 | EXT | 4,161 | 0.058 | 1 | Package_TO_SOT_SMD:SOT-363_SC-70-6 |
| SPI encoder socket | JST SM06B-SRSS-TB(LF)(SN), genuine | C160405 | EXT | 13,151 | 0.870 | 6 | Connector_JST:JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal |
| 10k (CS/EN/OE/kill pulls, /RESET) | 0603WAF1002T5E | C25804 | BASIC | 46M | 0.002 | ~22 | R_0603_1608Metric |
| 4.7k (I2C pull-ups, 7 pairs) | 0603WAF4701T5E | C23162 | BASIC | 19.9M | 0.002 | 14 | R_0603_1608Metric |
| 1k (servo DATA and RX8 pull-ups) | 0603WAF1001T5E | C21190 | BASIC | 28.5M | 0.002 | 2–3 | R_0603_1608Metric |
| 100 nF decoupling | CC0603KRX7R9BB104, 50 V | C14663 | BASIC | 33M | 0.005 | ~10 | C_0603_1608Metric |
| 10 µF local bulk (3V3) | CL21A106KAYNNNE, 25 V | C15850 | BASIC | 9M | 0.022 | 2 | C_0805_2012Metric |
| 12 V present LED | KT-0603R (red) | C2286 | BASIC | 10M | 0.008 | 1 | LED_0603_1608Metric |

Three unique extended parts, so ~US$9 in fees.

Alternatives considered:
- **Clone SH socket** XY-SM06B-SRSS-TB (C56123098, EXT, $0.069) saves ~US$10 over 12 sockets. Default stays the genuine JST. v1's SH failures were ripped pads from hand soldering, and the genuine part is the known mate for the existing harnesses.
- **74LVC1G07 + 74LVC1G17** would be two extended fees. The dual 2G07 does both jobs: gate A drives DATA from TX8, and gate B pulls RX8 low from DATA, with RX8 pulled up to 3V3.
- **SN74HC125 in SOIC** (C42322, EXT) would add a fee. The kill buffers stay as hand-soldered DIP-14, the same as v1.
- The v1 genuine SH (C7588156) is now out of stock at JLC.

## Hand-soldered (THT), bought separately

| Function | Part | Example LCSC | Qty/board | KiCad footprint |
|---|---|---|---:|---|
| Wrist servo ports | Molex 5264-compatible (Mini-SPOX) 3P vertical header, 2.50 mm | C146133 (5264-3A) or C48579978 (A2501WV-3P) | 2 | Connector_Molex:Molex_SPOX_5267-03A_1x03_P2.50mm_Vertical |
| AS5600 ports | 2.54 mm 1×4 header | any | 6 | PinHeader_1x04_P2.54mm_Vertical |
| Spare mux channels 6–7 | 2.54 mm 1×6 header (SDA6/SCL6/SDA7/SCL7/3V3/GND) | any | 1 | PinHeader_1x06_P2.54mm_Vertical |
| Teensy, Mini sockets, Mini power receptacles, 1000 µF, fuse holder, input terminal, kill header, 2× SN74HC125N | as v1 BOM | as v1 | — | as v1 |

## Wrist circuit (as selected)

```
TX8 (35) ──► 2G07 gate A ──(open drain)──┬── DATA ── servo ports pin 3
                                          │
                              1k to 3V3 ──┘
DATA ──► 2G07 gate B ──(open drain)── RX8 (34), 1k to 3V3
2G07 VCC = 3V3, 100 nF.  Servo ports pin 1 GND, pin 2 12V_FUSED.
```

Gate A sinks DATA when TX is low and releases it when TX is high: auto-direction
with no direction pin. Gate B echoes the bus, including our own bytes, onto RX8,
exactly as `bench/sts_ping` already expects. Both gates' inputs tolerate 5 V
regardless of what the servos do to DATA.

## Cost for 2 assembled boards (estimate)

| Item | USD |
|---|---:|
| 5 bare boards (~150 × 150 mm, 2-layer) | 16–25 |
| Economic setup + stencil | ~10 |
| Extended fees (3) | ~9 |
| SMD parts for 2 boards | ~14 (SH sockets ~10.4 of it) |
| Shipping to AU | 15–25 |
| **Total** | **~64–83 (≈ A$98–127)** |

Hand-soldered THT parts are extra, but most are v1 spares or cheap headers.
