// Several carrier axes at once, chosen at build time:
//   build_flags = -DBENCH_AXIS_LIST=2,3,4,5
// Bench only. Same rules as the controller: motors disabled at boot,
// initFOC only on command, loopFOC every iteration via Axis::update().
//
// Commands (newline-terminated, as Commander requires):
//   I        initFOC every listed axis in turn (moves each shaft); an axis
//            that fails stays disabled and the others carry on
//   T<volts> torque target for every aligned axis; nonzero enables, 0 disables
//   S        stop: T0 on all
//   R        toggle a 5 Hz angle stream of every axis (deg, accumulated),
//            plus the raw AS5600 count on mux axes -- turn shafts by hand
//   U<n> <v> torque target on axis n only, 0 on the rest
//   G[hz]    AS5048A angle/error/diag frames on every SPI axis
//   V        FlexPWM registers behind each axis's pins + commanded Ua/Ub/Uc
//   P / Q    LPSPI4 registers / SPI end+begin;  S  I2C scan
//   M D W X  mux reads on/off, settle us, loop delay us, mux address
//   L        loop rate (loops/s) over the next second

#include <SimpleFOC.h>

#include "axis.h"
#include "axis_config.h"

#ifndef BENCH_AXIS_LIST
#error "set -DBENCH_AXIS_LIST=..., e.g. 2,3,4,5"
#endif

namespace {

constexpr uint8_t LIST[] = {BENCH_AXIS_LIST};
constexpr size_t N = sizeof(LIST) / sizeof(LIST[0]);
static_assert(N >= 1 && N <= 6, "1..6 axes");

Axis* axes[N] = {};
Commander commander(Serial);

void cmdInit(char*) {
  for (Axis* a : axes) {
    if (a->ready()) {
      Serial.printf("I: %s already aligned\n", a->config().name);
      continue;
    }
    Serial.printf("I: %s initFOC -- its shaft will move\n", a->config().name);
    const bool ok = a->initFOC();
    Serial.printf("I: %s %s  zero %.4f  dir %d  PP %s\n", a->config().name,
                  ok ? "OK" : "FAILED", a->zeroElectricAngle(),
                  a->sensorDirection(), a->poleCheckOk() ? "OK" : "FAIL");
  }
}

void setAll(float v) {
  for (Axis* a : axes) a->targetSet(v);
  Serial.printf("T: all %.2f V\n", v);
}

void cmdTarget(char* cmd) {
  float v = 0;
  commander.scalar(&v, cmd);
  setAll(v);
}

void cmdStop(char*) { setAll(0); }

bool streaming = false;
uint32_t last_stream = 0;

void cmdStream(char*) {
  streaming = !streaming;
  Serial.printf("R: stream %s\n", streaming ? "on" : "off");
}

void cmdMux(char*) {
  MuxAS5600::enabled = !MuxAS5600::enabled;
  Serial.printf("M: mux reads %s\n", MuxAS5600::enabled ? "on" : "off");
}

void cmdSettle(char* a) {
  MuxAS5600::settle_us = atoi(a);
  Serial.printf("D: settle %lu us\n", (unsigned long)MuxAS5600::settle_us);
}

uint32_t loop_delay_us = 0;
void cmdLoopDelay(char* a) {
  loop_delay_us = atoi(a);
  Serial.printf("W: loop delay %lu us\n", (unsigned long)loop_delay_us);
}

void cmdMuxAddr(char* a) {
  MuxAS5600::mux_addr = (uint8_t)atoi(a);
  Serial.printf("X: mux addr 0x%02X\n", MuxAS5600::mux_addr);
}

// AS5048A raw diagnostics, SPI axes only. Pipelined: each frame returns the
// answer to the previous command. Reading the error register clears it.
uint32_t diag_hz = 1000000;

uint16_t as5048Frame(uint8_t cs, uint16_t cmd) {
  SPI.beginTransaction(SPISettings(diag_hz, MSBFIRST, SPI_MODE1));
  digitalWrite(cs, LOW);
  const uint16_t r = SPI.transfer16(cmd);
  digitalWrite(cs, HIGH);
  SPI.endTransaction();
  delayMicroseconds(2);
  return r;
}

bool parityEven(uint16_t w) {
  uint8_t p = 0;
  while (w) { p ^= (w & 1); w >>= 1; }
  return p == 0;
}

void cmdDiag(char* arg) {
  if (arg && atoi(arg) > 0) diag_hz = atoi(arg);
  Serial.printf("G: %lu Hz\n", (unsigned long)diag_hz);
  for (Axis* a : axes) {
    const AxisConfig& c = a->config();
    if (c.mux_channel >= 0) continue;
    as5048Frame(c.pin_sensor_cs, 0xFFFF);                   // read angle
    const uint16_t ang = as5048Frame(c.pin_sensor_cs, 0x4001);  // read error reg
    const uint16_t err = as5048Frame(c.pin_sensor_cs, 0x7FFD);  // read diag/AGC
    const uint16_t dia = as5048Frame(c.pin_sensor_cs, 0xC000);  // NOP
    Serial.printf("%s CS%u  angle 0x%04X (EF %d, par %s, %5u)  err 0x%04X (fram %d cmd %d par %d)  diag 0x%04X (AGC %u OCF %d COF %d lo %d hi %d)\n",
                  c.name, c.pin_sensor_cs,
                  ang, (ang >> 14) & 1, parityEven(ang) ? "ok" : "BAD", ang & 0x3FFF,
                  err, err & 1, (err >> 1) & 1, (err >> 2) & 1,
                  dia, dia & 0xFF, (dia >> 8) & 1, (dia >> 9) & 1, (dia >> 10) & 1, (dia >> 11) & 1);
  }
}

// Teensy-side SPI state: pin mux/pad config for 11 (B0_02), 12 (B0_01),
// 13 (B0_03), LPSPI4 input selects and core registers.
void printSpiRegs(const char* tag) {
  Serial.printf("[%s] mux 11=%lx 12=%lx 13=%lx  pad 11=%lx 12=%lx 13=%lx  sel sdi=%lx sck=%lx sdo=%lx\n", tag,
    IOMUXC_SW_MUX_CTL_PAD_GPIO_B0_02, IOMUXC_SW_MUX_CTL_PAD_GPIO_B0_01, IOMUXC_SW_MUX_CTL_PAD_GPIO_B0_03,
    IOMUXC_SW_PAD_CTL_PAD_GPIO_B0_02, IOMUXC_SW_PAD_CTL_PAD_GPIO_B0_01, IOMUXC_SW_PAD_CTL_PAD_GPIO_B0_03,
    IOMUXC_LPSPI4_SDI_SELECT_INPUT, IOMUXC_LPSPI4_SCK_SELECT_INPUT, IOMUXC_LPSPI4_SDO_SELECT_INPUT);
  Serial.printf("[%s] LPSPI4 CR=%lx SR=%lx CFGR1=%lx TCR=%lx CCR=%lx  CCM CBCMR=%lx CCGR1=%lx\n", tag,
    LPSPI4_CR, LPSPI4_SR, LPSPI4_CFGR1, LPSPI4_TCR, LPSPI4_CCR, CCM_CBCMR, CCM_CCGR1);
}

void cmdRegs(char*) { printSpiRegs("now"); }

void cmdSpiReinit(char*) {
  SPI.end();
  SPI.begin();
  Serial.println("Q: SPI re-initialised");
  printSpiRegs("after Q");
}

// I2C scan: bare bus (mux deselected), then each mux channel 0-7.
void scanLine(const char* label) {
  Serial.printf("  %s:", label);
  int n = 0;
  for (uint8_t a = 1; a < 127; a++) {
    if (a == 0x70) continue;
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) { Serial.printf(" 0x%02X", a); n++; }
  }
  Serial.println(n ? "" : " nothing");
}

void cmdScan(char*) {
  Wire.beginTransmission(0x70);
  Wire.write(0);
  const int e = Wire.endTransmission();
  Serial.printf("S: mux 0x70 %s\n", e == 0 ? "ACK" : "NO ACK");
  scanLine("no channel");
  for (uint8_t ch = 0; ch < 8; ch++) {
    Wire.beginTransmission(0x70);
    Wire.write(uint8_t(1u << ch));
    Wire.endTransmission();
    char l[8]; snprintf(l, sizeof l, "ch %u", ch);
    scanLine(l);
  }
  Wire.beginTransmission(0x70);
  Wire.write(0);
  Wire.endTransmission();
  MuxAS5600::forceReselect();
}

// U<axis> <volts>: torque target for one axis (by carrier number), others 0.
// V: FlexPWM state behind every axis's PWM pins, plus what SimpleFOC is
// commanding. For finding axes that share a FlexPWM submodule.
struct PwmPin { uint8_t pin, mod, sm, ch; };  // ch 0 = X, 1 = A, 2 = B
const PwmPin PWM_PINS[] = {
  {0,1,1,0},{2,4,2,1},{3,4,2,2},{4,2,0,1},{5,2,1,1},{6,2,2,1},{7,1,3,2},{8,1,3,1},
  {9,2,2,2},{22,4,0,1},{23,4,1,1},{24,1,2,0},{25,1,3,0},{28,3,1,2},{29,3,1,1},
  {33,2,0,2},{36,2,3,1},{37,2,3,2},
};
IMXRT_FLEXPWM_t* flexMod(uint8_t m) {
  switch (m) { case 1: return &IMXRT_FLEXPWM1; case 2: return &IMXRT_FLEXPWM2;
               case 3: return &IMXRT_FLEXPWM3; default: return &IMXRT_FLEXPWM4; }
}
void printPwmPin(uint8_t pin) {
  for (const PwmPin& q : PWM_PINS) {
    if (q.pin != pin) continue;
    IMXRT_FLEXPWM_t* p = flexMod(q.mod);
    const auto& m = p->SM[q.sm];
    Serial.printf("   pin %2u PWM%u.%u%c mux=%lx CTRL=%04x CTRL2=%04x INIT=%04x V0=%u V1=%u V2=%u V3=%u V4=%u V5=%u OUTEN=%04x MCTRL=%04x\n",
                  pin, q.mod, q.sm, "XAB"[q.ch], (unsigned long)*portConfigRegister(pin),
                  m.CTRL, m.CTRL2, m.INIT, m.VAL0, m.VAL1, m.VAL2, m.VAL3, m.VAL4, m.VAL5,
                  p->OUTEN, p->MCTRL);
    return;
  }
  Serial.printf("   pin %2u: not a FlexPWM pin\n", pin);
}
void cmdPwm(char*) {
  for (Axis* a : axes) {
    const BLDCMotor& m = a->motor();
    const AxisConfig& c = a->config();
    Serial.printf("%s en=%d tgt=%.2f Uq=%.2f eang=%.2f Ua=%.2f Ub=%.2f Uc=%.2f\n", c.name,
                  (int)m.enabled, m.target, m.voltage.q, m.electrical_angle, m.Ua, m.Ub, m.Uc);
    printPwmPin(c.pin_in1); printPwmPin(c.pin_in2); printPwmPin(c.pin_in3);
  }
}

void cmdOne(char* a) {
  int n = 0;
  float v = 0;
  if (sscanf(a, "%d %f", &n, &v) != 2) { Serial.println("U: usage U<axis> <volts>"); return; }
  bool found = false;
  for (size_t i = 0; i < N; i++) {
    const bool me = LIST[i] == n;
    found |= me;
    axes[i]->targetSet(me ? v : 0.0f);
  }
  Serial.printf("U: A%d %.2f V, others 0%s\n", n, v, found ? "" : "  (axis not in build)");
}

void printAngles() {
  for (Axis* a : axes) {
    Serial.printf("%s %8.1f", a->config().name, a->sensorAngle() * 180.0f / PI);
    if (a->config().mux_channel >= 0) Serial.printf(" (raw %4d)", a->sensorRaw());
    Serial.print("   ");
  }
  Serial.println();
}

}  // namespace

void setup() {
  Serial.begin(115200);
  const uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) {
  }
  SimpleFOCDebug::enable(&Serial);

  Serial.printf("multi_axis / %u axes / TSAI-FOC6 v1\n", (unsigned)N);
  for (size_t i = 0; i < N; i++) {
    axes[i] = new Axis(BENCH_AXES[LIST[i] - 1]);
    const AxisConfig& c = axes[i]->config();
    Serial.printf("pins %s: IN1=%u IN2=%u IN3=%u EN=%u CS=%u  align %.1f V\n",
                  c.name, c.pin_in1, c.pin_in2, c.pin_in3, c.pin_enable,
                  c.pin_sensor_cs, c.voltage_sensor_align);
    if (c.mux_channel >= 0)
      Serial.printf("  %s: AS5600 on mux ch %d\n", c.name, c.mux_channel);
    if (!axes[i]->begin()) Serial.printf("FATAL: %s begin() failed\n", c.name);
    if (!axes[i]->sensorPresent())
      Serial.printf("  %s: NO ACK from mux 0x70 / AS5600 0x36 on ch %d\n", c.name, c.mux_channel);
  }

  commander.add('I', cmdInit, "initFOC all");
  commander.add('T', cmdTarget, "torque volts, all");
  commander.add('Z', cmdStop, "stop all");
  commander.add('R', cmdStream, "angle stream on/off");
  commander.add('M', cmdMux, "mux reads on/off");
  commander.add('D', cmdSettle, "settle us after mux read");
  commander.add('W', cmdLoopDelay, "delay us per loop");
  commander.add('X', cmdMuxAddr, "mux I2C address (decimal)");
  commander.add('G', cmdDiag, "AS5048A raw diagnostics");
  commander.add('P', cmdRegs, "Teensy SPI registers");
  commander.add('Q', cmdSpiReinit, "SPI end + begin");
  commander.add('S', cmdScan, "I2C scan");
  commander.add('V', cmdPwm, "FlexPWM registers per axis");
  commander.add('U', cmdOne, "torque one axis: U<axis> <volts>");

  printSpiRegs("after setup");
  Serial.println("Motors DISABLED. Commands: I = align all, T<volts> = all, Z = stop, R = angles, S = I2C scan");
}

void loop() {
  static uint32_t rate_t0 = micros(), rate_n = 0;
  static bool rate_req = false;
  rate_n++;
  if (micros() - rate_t0 >= 1000000) {
    if (rate_req) { Serial.printf("L: %lu loops/s\n", (unsigned long)rate_n); rate_req = false; }
    rate_t0 = micros();
    rate_n = 0;
  }
  if (Serial.peek() == 'L') { Serial.read(); rate_req = true; }
  commander.run();
  if (loop_delay_us) delayMicroseconds(loop_delay_us);

  for (Axis* a : axes) {
    if (!a->ready()) {
      a->update();
      continue;
    }
    const bool want = a->targetGet() != 0.0f;
    if (want != a->enabled()) {
      if (want) a->enable(); else a->disable();
      Serial.printf("%s driver %s\n", a->config().name, want ? "ENABLED" : "disabled");
    }
    a->update();
  }

  if (streaming && millis() - last_stream >= 200) {
    last_stream = millis();
    printAngles();
  }
}
