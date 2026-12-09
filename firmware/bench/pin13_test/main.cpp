// Pin 13 (SPI0 SCK) continuity probe on the TSAI-FOC6 v1 carrier.
//
// The encoder on J34 is powered and selected but returns all ones, and
// Teensy pin 13's socket contact was intermittent. This holds pin 13 at a
// static level so it can be metered at the Teensy pin, the carrier socket
// and the encoder's CLK pad. No SPI, no SimpleFOC.
//
// Boot: A1 EN (16) LOW; every carrier CS (26, 27, 32, 38, 39, 40) HIGH so
// no encoder is selected; pin 13 output LOW.
// Serial: '1' -> pin 13 HIGH, '0' -> pin 13 LOW. Pin 13 also drives the
// onboard LED, so the LED shows the commanded state at the Teensy.

#include <Arduino.h>

namespace {

constexpr uint8_t PIN_A1_EN = 16;
constexpr uint8_t CARRIER_CS[] = {26, 27, 32, 38, 39, 40};
constexpr uint8_t PIN_SCK = 13;

void printState() {
  Serial.printf("pin 13 = %s (readback %u)\n",
                digitalRead(PIN_SCK) ? "HIGH" : "LOW", digitalRead(PIN_SCK));
}

}  // namespace

void setup() {
  pinMode(PIN_A1_EN, OUTPUT);
  digitalWrite(PIN_A1_EN, LOW);
  for (uint8_t cs : CARRIER_CS) {
    pinMode(cs, OUTPUT);
    digitalWrite(cs, HIGH);
  }
  pinMode(PIN_SCK, OUTPUT);
  digitalWrite(PIN_SCK, LOW);

  Serial.begin(115200);
  const uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) {
  }

  Serial.println("pin13_test / TSAI-FOC6 v1");
  Serial.println("EN 16 LOW; CS 26 27 32 38 39 40 HIGH; no SPI");
  Serial.println("send '1' = pin 13 HIGH, '0' = pin 13 LOW");
  printState();
}

void loop() {
  if (!Serial.available()) return;
  const char c = Serial.read();
  if (c == '1') {
    digitalWrite(PIN_SCK, HIGH);
    printState();
  } else if (c == '0') {
    digitalWrite(PIN_SCK, LOW);
    printState();
  }
}
