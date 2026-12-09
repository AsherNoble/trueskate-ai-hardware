// Two carrier axes at once: A2 and A5, each on its own JST CS, shared SPI.
// Bench only. Same rules as the controller: motors disabled at boot,
// initFOC only on command, loopFOC every iteration via Axis::update().
//
// Commands (newline-terminated, as Commander requires):
//   I        initFOC A2, then A5 (moves each shaft)
//   T<volts> torque target for BOTH axes; nonzero enables, 0 disables
//   S        stop: T0 on both

#include <SimpleFOC.h>

#include "axis.h"
#include "axis_config.h"

namespace {

Axis axes[] = {Axis(BENCH_AXES[1]), Axis(BENCH_AXES[4])};  // A2, A5
Commander commander(Serial);

void cmdInit(char*) {
  for (Axis& a : axes) {
    if (a.ready()) {
      Serial.printf("I: %s already aligned\n", a.config().name);
      continue;
    }
    Serial.printf("I: %s initFOC -- its shaft will move\n", a.config().name);
    const bool ok = a.initFOC();
    Serial.printf("I: %s %s  zero %.4f  dir %d  PP %s\n", a.config().name,
                  ok ? "OK" : "FAILED", a.zeroElectricAngle(),
                  a.sensorDirection(), a.poleCheckOk() ? "OK" : "FAIL");
  }
}

void setBoth(float v) {
  for (Axis& a : axes) a.targetSet(v);
  Serial.printf("T: both %.2f V\n", v);
}

void cmdTarget(char* cmd) {
  float v = 0;
  commander.scalar(&v, cmd);
  setBoth(v);
}

void cmdStop(char*) { setBoth(0); }

}  // namespace

void setup() {
  Serial.begin(115200);
  const uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) {
  }
  SimpleFOCDebug::enable(&Serial);

  Serial.println("dual_axis / A2 + A5 / TSAI-FOC6 v1");
  for (Axis& a : axes) {
    const AxisConfig& c = a.config();
    Serial.printf("pins %s: IN1=%u IN2=%u IN3=%u EN=%u CS=%u  align %.1f V\n",
                  c.name, c.pin_in1, c.pin_in2, c.pin_in3, c.pin_enable,
                  c.pin_sensor_cs, c.voltage_sensor_align);
    if (!a.begin()) Serial.printf("FATAL: %s begin() failed\n", c.name);
  }

  commander.add('I', cmdInit, "initFOC both");
  commander.add('T', cmdTarget, "torque volts, both");
  commander.add('S', cmdStop, "stop both");

  Serial.println("Motors DISABLED. Commands: I = align both, T<volts> = both, S = stop");
}

void loop() {
  commander.run();

  for (Axis& a : axes) {
    if (!a.ready()) {
      a.update();
      continue;
    }
    const bool want = a.targetGet() != 0.0f;
    if (want != a.enabled()) {
      if (want) a.enable(); else a.disable();
      Serial.printf("%s driver %s\n", a.config().name, want ? "ENABLED" : "disabled");
    }
    a.update();
  }
}
