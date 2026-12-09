#include "mux_as5600.h"

namespace {
constexpr uint8_t AS5600_ADDR = 0x36;
constexpr uint8_t REG_RAW_ANGLE = 0x0C;  // 12-bit, high byte first
int8_t selected = -1;                    // shared by every instance
bool wire_started = false;
}  // namespace

bool MuxAS5600::enabled = true;
uint8_t MuxAS5600::mux_addr = 0x70;
uint32_t MuxAS5600::settle_us = 0;

void MuxAS5600::forceReselect() { selected = -1; }

bool MuxAS5600::select() {
  if (selected == (int8_t)channel_) return true;
  Wire.beginTransmission(mux_addr);
  Wire.write(uint8_t(1u << channel_));
  if (Wire.endTransmission() != 0) {
    selected = -1;
    return false;
  }
  selected = channel_;
  return true;
}

void MuxAS5600::init() {
  if (!wire_started) {
    Wire.begin();
    Wire.setClock(400000);
    wire_started = true;
  }
  present_ = false;
  if (select()) {
    Wire.beginTransmission(AS5600_ADDR);
    present_ = Wire.endTransmission() == 0;
  }
  Sensor::init();  // takes the first readings
}

float MuxAS5600::getSensorAngle() {
  if (!enabled) return last_angle_;
  const float a = readAngle();
  if (settle_us) delayMicroseconds(settle_us);
  return a;
}

float MuxAS5600::readAngle() {
  if (select()) {
    Wire.beginTransmission(AS5600_ADDR);
    Wire.write(REG_RAW_ANGLE);
    if (Wire.endTransmission(false) == 0 &&
        Wire.requestFrom(AS5600_ADDR, (uint8_t)2) == 2) {
      const uint16_t hi = Wire.read();
      const uint16_t lo = Wire.read();
      last_raw_ = ((hi << 8) | lo) & 0x0FFF;
      last_angle_ = last_raw_ * (_2PI / 4096.0f);
      return last_angle_;
    }
  }
  // A failed read repeats the last angle: the shaft reads as stopped
  // rather than jumping to zero.
  last_raw_ = -1;
  return last_angle_;
}
