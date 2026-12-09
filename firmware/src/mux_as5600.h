// AS5600 behind a TCA9548A I2C mux (Adafruit 2717, address 0x70).
//
// Both PIP encoders are AS5600s, which have one fixed address (0x36), so
// each read first selects its mux channel. The last selected channel is
// shared across instances and the select write is skipped when it is
// already current.
//
// Wire (SDA 18, SCL 19) at 400 kHz.

#pragma once

#include <SimpleFOC.h>
#include <Wire.h>

class MuxAS5600 : public Sensor {
 public:
  // Bench: false pauses all mux I2C traffic (reads repeat the last angle).
  static bool enabled;
  // Bench: microseconds to wait after each mux read.
  static uint32_t settle_us;
  // Bench: mux I2C address (0x70; an empty address makes all traffic NACK).
  static uint8_t mux_addr;
  // Forget the cached channel so the next read re-selects it.
  static void forceReselect();

  explicit MuxAS5600(uint8_t channel) : channel_(channel) {}

  void init() override;
  float getSensorAngle() override;

  // Raw 12-bit count from the last read, or -1 if it failed.
  int lastRaw() const { return last_raw_; }
  // True if the mux and the AS5600 both ACKed during init().
  bool present() const { return present_; }

 private:
  bool select();
  float readAngle();

  uint8_t channel_;
  int last_raw_ = -1;
  bool present_ = false;
  float last_angle_ = 0;
};
