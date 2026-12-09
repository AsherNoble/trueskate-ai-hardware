# Bring-up notes

Verified findings from bench bring-up of the index axis. Each is tied to the
sketch in `firmware/bringup/` that established it.

## Wiring

| Signal | Teensy 4.1 pin |
|---|---|
| Driver IN1 | 4 |
| Driver IN2 | 5 |
| Driver IN3 | 6 |
| Driver EN | 8 |
| Encoder CSn | 10 |
| Encoder CLK | 13 |
| Encoder MOSI (DI) | 11 |
| Encoder MISO (DO) | 12 |
| Encoder VDD | 3.3V |
| Encoder GND | GND |

Encoder VDD is **3.3V**. A 5V test changed nothing and risks exceeding the
chip's limits if the breakout is strapped for 3.3V operation.

### Encoder harness

Connector contact order read from the JST breakout, pin 1 being the square pad
with the traces running straight from socket to header. Wire colours are from the
harness that passed phase 1.

| JST contact | Signal | Colour | Teensy pin |
|---|---|---|---|
| 1 | CLK | purple | 13 |
| 2 | MISO / DO | green | 12 |
| 3 | MOSI / DI | yellow | 11 |
| 4 | CSn | black | 10 |
| 5 | VDD 3.3V | red | 3.3V |
| 6 | GND | white | GND |

**CSn is contact 4, not contact 1.** An earlier draft of the carrier assumed CSn
first, which shifted every signal by one position.

## SimpleFOC 2.4

**`loopFOC()` must be called explicitly**, including in open loop.
`move()` does not call it. (Open-loop bench sketch, not kept in this repo.)

**`velocity_openloop` drives the phases even at a zero target.** Zero
velocity is not idle — it is a held commutation. Use `motor.disable()` when
dark phases are wanted. (Open-loop bench sketch, not kept in this repo.)

**In voltage torque mode, `T` is volts, not amps, and `current_limit` is
inert.** `BLDCMotor(pp, R)` does *not* switch the torque controller: the
constructor sets `TorqueControlType::voltage` unconditionally, and that
branch never reads `phase_resistance` —

```cpp
case TorqueControlType::voltage:
  voltage.q = _constrain(current_sp, -voltage_limit, voltage_limit) + feed_forward_voltage.q;
```

`current_limit` constrains the setpoint only in the `estimated_current`,
`dc_current` and `foc_current` branches. **`voltage_limit` is the only
current cap on this path**: at 5.6 Ω, `voltage_limit = 2` allows ~0.36 A at
stall.

**`feed_forward_voltage` and `feed_forward_current` are never initialised,
and every torque branch adds them in** (the `+ feed_forward_voltage.q`
above, and `voltage.d = feed_forward_voltage.d`). A global `BLDCMotor` sits
in zeroed `.bss`, so single-axis sketches never see it. `Axis` is built with
`new`, and reused heap gave some axes garbage: the `V` register dump in
`bench/multi_axis` showed one axis commanding `Ua ≈ 4.8e28` V, which clamps
all three phases to the same duty (zero net voltage), while another got
`Uq = 7.44` V for a 1.00 V target. Symptoms on the TSAI-FOC6 carrier:
`initFOC` passes with pole-pair check OK (alignment goes through
`setPhaseVoltage` directly and never reads the feed-forward terms), then the
axis sits still with ±1° jitter under any target. Which axis died depended
on build composition and allocation order. In the four-GM build it was A3
(0 rev, while A1/A4 did ~15); in the A3+A4 and A3+A5 pair builds it was A4
or A5. A3 alone was fine. Meter checks of the
drive path, a Mini swap and the shared-FlexPWM-submodule theory were all red
herrings. **Fix: `Axis::Axis` zeroes both terms.** After it, all six axes
align and spin alone and together at matching speeds (0.5 V for 2 s:
GM3506 2.7–2.9 rev, 2804 4.6–5.2 rev, unchanged with all six running).
Earlier per-axis speed figures from the multi-axis bench were inflated by
the garbage and are void.

**`SIMPLEFOC_TEENSY4_FORCE_CENTER_ALIGNED_3PWM` must be a build flag.** A
`#define` in the sketch never reaches the library's own `.cpp` translation
units, where the PWM setup lives. See `firmware/platformio.ini`.

## Encoder

**Stock `AS5048_SPI` is correct** — it is already `SPI_MODE1` at 1 MHz, and
SimpleFOC's `read()` shifts by `1 + data_start_bit - bit_resolution` = 0, so
it takes bits 13:0 unshifted. No custom `MagneticSensorSPIConfig_s` is
needed. (`06_sensor_only`)

**`01_encoder_check` read every word one bit shifted** — a quarter turn read
as ~180°, jitter doubled, and parity failed on 100% of frames. It used the
same `SPI_MODE1` at 1 MHz with the same framing, so **the cause is unknown**.
The sketch is kept as `01_encoder_check_BROKEN.ino`; its diagnostics output
is void.

**True encoder diagnostics word: `0x01A3`** — AGC 163, OCF ok, no COF, no
COMP faults. Read via the bit-banged reference in `04_spi_perm_scan`. The
AGC 71 / COF / magnitude 9063 figures from `01_encoder_check` were artefacts
of its bit shift.

**Root cause of the encoder failure: a damaged JST plug and breakout
socket** — one contact open, two shorted together. Not a wire-order problem.
Three permutations and two supply voltages produced only stuck-high and
stuck-low lines until the breakout was replaced. A software permutation scan
(`04_spi_perm_scan`) found the live mapping immediately afterwards.

## Motor

**`initFOC` results** (reproducible across reflashes):

```
MOT:sensor dir: CW
MOT:PP check: OK!
MOT:Zero elec. angle: 1.86
```

Pole-pair check **OK at 11**, so the motor is a genuine 24N/22P GM3506, not
a 12N/14P clone. `sensor_direction = 1` (CW) — no inversion needed.

`ERR-MOT:No current sense.` is expected and not a fault: the SimpleFOC Mini
has no current sensing, and voltage torque mode does not need it.
`MOT:Ready.` follows it.

**First closed-loop move: 720° at 60 rpm.** Travelled 718.86° in 2236 ms,
cruise velocity 59–64 rpm, `Uq` peak **0.57 V of a 2 V limit** — the
controller never saturated. Default PID values; no tuning needed at this
speed and load. The 1.14° shortfall is the arrival tolerance (0.02 rad),
not a tracking error.

## Mechanical

**The SimpleFOC Mini's power pads are 3.81 mm pitch**, off the 2.54 mm
breadboard grid. Use the supplied screw terminal; do not try to seat the
board across breadboard rows by its power pads.

## Wrist (STS3215)

Two Feetech STS3215 on a Seeed Bus Servo Driver Board, Teensy Serial8
(TX 35 → board "TX", RX 34 ← board "RX"), 1 Mbaud. Board 3V3/GND from the
mux supply, 12 V straight from the PSU, board 5 V and USB unconnected.
Bring-up sketch: `firmware/bench/sts_ping` (`pio run -e sts_ping`).

The servos arrived already configured, not at factory defaults: IDs 7 and 8,
P 16 / D 32 / I 0, max torque 500 (of 1000), and per-servo angle windows.
Now **ID 11 = left** (was 8), **ID 12 = right** (was 7), both locked to
EEPROM and confirmed across a power cycle. Other settings left as found:

| | Left (11) | Right (12) |
|---|---|---|
| Angle window (min / max) | 1428 / 3016 | 63 / 3945 |
| Rest position at bring-up | 2677 | 28 |

**The right servo rested below its own min-angle limit.** A move back to 28
clamped at 63 and stopped at 67 with load 28/1000. That looked like
friction, but it was the angle limit. Pick wrist neutrals inside both windows.

±50-count single, paired (sync write 0x83) and opposed moves each settle
within 3–7 counts and return to start.

**Direction map** (slow ±100-count ramps, observed on the assembled wrist;
"up/down" is each servo's side of the U-joint):

| Command | Left (11) | Right (12) | Wrist |
|---|---|---|---|
| Left +d | up | — | — |
| Right +d | — | down | — |
| Both +d (sync) | up | down | **roll**: tilts sideways |
| Left −d, right +d | down | down | **pitch**: bends down |

The servos are mounted mirrored: +counts is up on the left and down on the
right. So, with pitch `p` (+ = down) and roll `r` (+ = left side up, right
side down), in counts from neutral:

```
left  = neutral_L + r - p
right = neutral_R + r + p
```

**The rest pose sits at range ends.** The right servo rests at ~70, just
inside its min of 63, so from rest it can only go down (+). The left servo
rests at 2675, 341 counts below its max of 3016. Pitch-up and roll-right-up
are blocked at rest. Wrist neutrals belong mid-window, not at the rest pose.

**Wrist range and neutral** (slow 10-count steps, stopping on lag > 40 or
load > 200; normal moves read load ~30):

- **The right servo limits everything.** Above R ≈ 215 its load climbs
  steadily (−76 → −188) and it falls behind, in pitch-down and roll+ alike.
  Placed by hand at "most down" with torque off, it read R = 211. The left
  servo moved freely (load 20–40) everywhere tested. The right servo's free
  band is **74 → ~215** (rest → resistance), about 140 counts (12°). The
  low end is its saved min-angle limit of 63.
- Pitch: 0 (rest, up end) to ~132 (11.6°, hand-found). Trimming the U-joint
  bolts eased the left side (stop load 144 → 92) but not the right.
- **Neutral: L 2613, R 149** (p 66, r 5 in the frame above, with rest
  L 2671 / R 74 as p 0, r 0). This is mid-pitch and the middle of the
  right servo's free band. It holds at load ~25.
