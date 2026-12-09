// Per-axis hardware description.
//
// One AxisConfig fully describes a finger axis, so adding the middle
// finger is a new constant plus one more Axis instance -- no changes to
// Axis itself. Only INDEX_AXIS is instantiated today.

#pragma once

#include <Arduino.h>

struct AxisConfig {
  const char* name;

  // BLDCDriver3PWM: IN1, IN2, IN3, EN
  uint8_t pin_in1;
  uint8_t pin_in2;
  uint8_t pin_in3;
  uint8_t pin_enable;

  // MagneticSensorSPI chip select. Stock AS5048_SPI config (SPI_MODE1,
  // 1 MHz) is correct -- verified in bringup/06_sensor_only.
  uint8_t pin_sensor_cs;

  int   pole_pairs;
  float phase_resistance;      // ohms

  float voltage_power_supply;  // V
  float driver_voltage_limit;  // V

  // In voltage torque mode this is the ONLY current cap: current_limit is
  // inert on that path. At phase_resistance ohms, stall current is
  // motor_voltage_limit / phase_resistance.
  float motor_voltage_limit;   // V
  float current_limit;         // A, used by the current-based torque modes
  float voltage_sensor_align;  // V

  // TCA9548A channel of an AS5600 (MuxAS5600), or -1 for the SPI
  // AS5048A on pin_sensor_cs.
  int8_t mux_channel = -1;
};

// GM3506, 24N/22P -> 11 pole pairs, ~5.6 ohm phase resistance.
// Pole-pair check passed at 11 during bring-up (genuine motor, not a clone).
constexpr AxisConfig INDEX_AXIS = {
  .name                 = "index",
  .pin_in1              = 4,
  .pin_in2              = 5,
  .pin_in3              = 6,
  .pin_enable           = 16,
  .pin_sensor_cs        = 26,
  .pole_pairs           = 11,
  .phase_resistance     = 5.6f,
  .voltage_power_supply = 12.0f,
  .driver_voltage_limit = 6.0f,
  .motor_voltage_limit  = 2.0f,
  .current_limit        = 0.3f,
  .voltage_sensor_align = 1.5f,
};

// Bench only (env teensy41_bench, BENCH_AXIS=1..6): the same GM3506 on any
// carrier axis, pins from docs/pcb/nets.md, each axis on its own JST CS.
// Align 3 V: on the carrier a ~1.2 V single-phase step did not visibly
// move the shaft, ~3.6 V did; A5 passed initFOC at 3 V.
#define BENCH_AXIS_CFG(nm, a, b, c, en, cs) {                              \
    .name = nm, .pin_in1 = a, .pin_in2 = b, .pin_in3 = c,                 \
    .pin_enable = en, .pin_sensor_cs = cs, .pole_pairs = 11,              \
    .phase_resistance = 5.6f, .voltage_power_supply = 12.0f,              \
    .driver_voltage_limit = 6.0f, .motor_voltage_limit = 2.0f,            \
    .current_limit = 0.3f, .voltage_sensor_align = 3.0f }

// A4's JST (J34) is damaged; its encoder can sit on the breakout wired to
// the Teensy socket with CS on 26 (A1's CS, free while A1 is out).
#ifndef BENCH_A2_CS
#define BENCH_A2_CS 27
#endif
#ifndef BENCH_A4_CS
#define BENCH_A4_CS 38
#endif

// DFRobot 2804 (FIT1034) on a PIP axis: 7 pole pairs, AS5600 on the
// TCA9548A (ch 0 and ch 1; which axes: see the flags below). DFRobot wiki: phase resistance 2.3 ohm,
// rated 0.4 A, 1 A max. Motor limit 0.9 V -> ~0.39 A stall; align 1.0 V
// -> ~0.43 A for the second or so initFOC takes.
#define BENCH_2804_CFG(nm, a, b, c, en, ch) {                              \
    .name = nm, .pin_in1 = a, .pin_in2 = b, .pin_in3 = c,                 \
    .pin_enable = en, .pin_sensor_cs = 0, .pole_pairs = 7,                \
    .phase_resistance = 2.3f, .voltage_power_supply = 12.0f,              \
    .driver_voltage_limit = 6.0f, .motor_voltage_limit = 0.9f,            \
    .current_limit = 0.4f, .voltage_sensor_align = 1.0f,                  \
    .mux_channel = ch }

// -DBENCH_PIP_2804: A3 (mux ch 0) and A6 (mux ch 1) are 2804s with AS5600s
// on the I2C mux, not GM3506s on SPI. Those two have the bad JST ports.
// -DBENCH_A2_2804 (with BENCH_PIP_2804): A2's JST header and its 3V3/CS/MOSI
// traces are damaged, so A2 takes the mux ch 0 2804 and A3 (new header,
// CS 32) takes the GM3506.
#if defined(BENCH_A2_2804) && !defined(BENCH_PIP_2804)
#error "BENCH_A2_2804 needs BENCH_PIP_2804"
#endif
constexpr AxisConfig BENCH_AXES[6] = {
  BENCH_AXIS_CFG("A1", 4, 5, 6, 16, 26),
#if defined(BENCH_PIP_2804) && defined(BENCH_A2_2804)
  BENCH_2804_CFG("A2", 2, 22, 23, 17, 0),
  BENCH_AXIS_CFG("A3", 7, 36, 29, 20, 32),
#else
  BENCH_AXIS_CFG("A2", 2, 22, 23, 17, BENCH_A2_CS),
#endif
#if defined(BENCH_A2_2804)
#elif defined(BENCH_PIP_2804)
  BENCH_2804_CFG("A3", 7, 36, 29, 20, 0),
#else
  BENCH_AXIS_CFG("A3", 7, 36, 29, 20, 32),
#endif
  BENCH_AXIS_CFG("A4", 24, 0, 25, 21, BENCH_A4_CS),
  BENCH_AXIS_CFG("A5", 3, 33, 37, 30, 39),
#ifdef BENCH_PIP_2804
  BENCH_2804_CFG("A6", 8, 9, 28, 31, 1),
#else
  BENCH_AXIS_CFG("A6", 8, 9, 28, 31, 40),
#endif
};
