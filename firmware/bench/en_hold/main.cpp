// A1 enable-path probe on the TSAI-FOC6 v1 carrier.
//
// initFOC on A1 draws 0 A with 12 V present at the Mini, so EN or PWM never
// reaches the Mini. initFOC only enables for ~3 s; this holds the state
// static so the EN path can be metered: Teensy 16 -> U1 pin 2 (1A) ->
// U1 pin 3 (1Y) -> Mini EN.
//
// Boot: PWM 4/5/6 driven LOW (all phases at ground: no motor current),
// every carrier CS HIGH, EN 16 LOW.
// Serial: '1' -> EN 16 HIGH, '0' -> EN 16 LOW. No SimpleFOC, no PWM.

#include <Arduino.h>

namespace {

constexpr uint8_t PIN_A1_EN = 16;
constexpr uint8_t PIN_A1_PWM[] = {4, 5, 6};
constexpr uint8_t CARRIER_CS[] = {26, 27, 32, 38, 39, 40};

void printState() {
  Serial.printf("EN 16 = %s (readback %u)  PWM 4/5/6 = %u %u %u\n",
                digitalRead(PIN_A1_EN) ? "HIGH" : "LOW", digitalRead(PIN_A1_EN),
                digitalRead(4), digitalRead(5), digitalRead(6));
}

}  // namespace

void setup() {
  for (uint8_t p : PIN_A1_PWM) {
    pinMode(p, OUTPUT);
    digitalWrite(p, LOW);
  }
  for (uint8_t cs : CARRIER_CS) {
    pinMode(cs, OUTPUT);
    digitalWrite(cs, HIGH);
  }
  pinMode(PIN_A1_EN, OUTPUT);
  digitalWrite(PIN_A1_EN, LOW);

  Serial.begin(115200);
  const uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) {
  }

  Serial.println("en_hold / A1 / TSAI-FOC6 v1");
  Serial.println("PWM 4 5 6 LOW; CS 26 27 32 38 39 40 HIGH; EN 16 LOW");
  Serial.println("send '1' = EN 16 HIGH, '0' = EN 16 LOW");
  printState();
}

void loop() {
  if (!Serial.available()) return;
  const char c = Serial.read();
  if (c == '1') {
    digitalWrite(PIN_A1_EN, HIGH);
    printState();
  } else if (c == '0') {
    digitalWrite(PIN_A1_EN, LOW);
    printState();
  }
}
