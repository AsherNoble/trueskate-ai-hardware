// Single-phase drive test on the TSAI-FOC6 v1 carrier, any axis. No SimpleFOC.
//
// A1 initFOC draws 0 A although 12 V, EN, PWM continuity and the windings
// check out statically. This drives a Mini directly to separate hardware
// from the library, on whichever axis is selected.
//
// Boot: every EN LOW, every PWM 0 %, every carrier CS HIGH. Axis A1 selected.
// Serial:
//   '1'..'6'        -> select axis (all EN LOW, all PWM 0 first).
//   'a' / 'b' / 'c' -> selected axis: EN HIGH, PWM1 / PWM2 / PWM3 at ~10 %,
//                     the other two 0 %. ~1.2 V average across ~5.5 ohm:
//                     ~0.2 A, similar to initFOC alignment. Shaft should
//                     snap and hold.
//   'h'             -> selected axis STATIC: EN HIGH, PWM1 pin digital HIGH,
//                     PWM2/PWM3 LOW, for STATIC_MS. Meterable with a DMM.
//                     Unplug the motor first: with it connected this puts
//                     12 V across a phase pair (PSU current limit applies).
//   '+' / '-'       -> a/b/c duty ~30 % / ~10 % (default ~10 %).
//   'x'             -> all off.
// Every drive auto-stops (HOLD_MS, or STATIC_MS for 'h').

#include <Arduino.h>

namespace {

struct AxisPins {
  const char* name;
  uint8_t pwm[3];
  uint8_t en;
};

// docs/pcb/nets.md fixed pin map.
constexpr AxisPins AXES[6] = {
    {"A1", {4, 5, 6}, 16},   {"A2", {2, 22, 23}, 17}, {"A3", {7, 36, 29}, 20},
    {"A4", {24, 0, 25}, 21}, {"A5", {3, 33, 37}, 30}, {"A6", {8, 9, 28}, 31},
};
constexpr uint8_t CARRIER_CS[] = {26, 27, 32, 38, 39, 40};
constexpr uint32_t PWM_HZ = 25000;
constexpr int DUTY_LOW = 26;   // of 255, ~10 %
constexpr int DUTY_HIGH = 77;  // of 255, ~30 %
int duty = DUTY_LOW;
constexpr uint32_t HOLD_MS = 3000;
constexpr uint32_t STATIC_MS = 20000;

int sel = 0;
uint32_t drive_started = 0;
uint32_t drive_ms = HOLD_MS;
bool driving = false;

void allOff() {
  for (const AxisPins& a : AXES) {
    digitalWrite(a.en, LOW);
    for (uint8_t p : a.pwm) analogWrite(p, 0);
  }
  driving = false;
}

void drive(int phase) {
  const AxisPins& a = AXES[sel];
  for (int i = 0; i < 3; i++) analogWrite(a.pwm[i], i == phase ? duty : 0);
  digitalWrite(a.en, HIGH);
  driving = true;
  drive_started = millis();
  drive_ms = HOLD_MS;
  Serial.printf("%s: EN %u HIGH, PWM%d (pin %u) at %d/255, others 0 -- %lu ms\n",
                a.name, a.en, phase + 1, a.pwm[phase], duty,
                (unsigned long)HOLD_MS);
}

void driveStatic() {
  const AxisPins& a = AXES[sel];
  analogWrite(a.pwm[1], 0);
  analogWrite(a.pwm[2], 0);
  pinMode(a.pwm[0], OUTPUT);
  digitalWrite(a.pwm[0], HIGH);
  digitalWrite(a.en, HIGH);
  driving = true;
  drive_started = millis();
  drive_ms = STATIC_MS;
  Serial.printf("%s STATIC: EN %u HIGH, PWM1 pin %u HIGH (3.3 V), pins %u %u LOW -- %lu ms\n",
                a.name, a.en, a.pwm[0], a.pwm[1], a.pwm[2],
                (unsigned long)STATIC_MS);
}

}  // namespace

void setup() {
  for (const AxisPins& a : AXES) {
    pinMode(a.en, OUTPUT);
    digitalWrite(a.en, LOW);
  }
  for (uint8_t cs : CARRIER_CS) {
    pinMode(cs, OUTPUT);
    digitalWrite(cs, HIGH);
  }
  analogWriteResolution(8);
  for (const AxisPins& a : AXES) {
    for (uint8_t p : a.pwm) {
      analogWriteFrequency(p, PWM_HZ);
      analogWrite(p, 0);
    }
  }

  Serial.begin(115200);
  const uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) {
  }

  Serial.println("phase_step / any axis / TSAI-FOC6 v1");
  Serial.println("all EN LOW, all PWM 0, CS 26 27 32 38 39 40 HIGH; A1 selected");
  Serial.println("send 1-6 = select axis, a/b/c = drive PWM1/2/3 ~10% for 3 s, h = static PWM1 HIGH 20 s, +/- = 30%/10% duty, x = off");
}

void loop() {
  if (driving && millis() - drive_started >= drive_ms) {
    allOff();
    Serial.println("auto-off: all EN LOW, PWM 0");
  }
  if (!Serial.available()) return;
  const char c = Serial.read();
  if (c >= '1' && c <= '6') {
    allOff();
    sel = c - '1';
    Serial.printf("selected %s: PWM %u %u %u, EN %u\n", AXES[sel].name,
                  AXES[sel].pwm[0], AXES[sel].pwm[1], AXES[sel].pwm[2],
                  AXES[sel].en);
  } else if (c >= 'a' && c <= 'c') {
    drive(c - 'a');
  } else if (c == '+' || c == '-') {
    duty = (c == '+') ? DUTY_HIGH : DUTY_LOW;
    Serial.printf("a/b/c duty now %d/255\n", duty);
  } else if (c == 'h') {
    driveStatic();
  } else if (c == 'x') {
    allOff();
    Serial.println("off: all EN LOW, PWM 0");
  }
}
