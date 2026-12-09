// A1 encoder check on the TSAI-FOC6 v1 carrier. No driver, no motor.
//
// initFOC on A1 fails with "Failed to notice movement": the driver moves
// the shaft but the encoder reading does not change. This isolates the
// AS5048A on A1 (CS 26, SPI0: MOSI 11, MISO 12, CLK 13).
//
// Boot:
//   - A1 EN (16) driven LOW, so the A1 Mini stays off.
//   - Every other carrier CS (27, 32, 38, 39, 40) driven HIGH, so only
//     A1's encoder may drive the shared MISO.
//   - One diagnostics read (0x3FFD), bit-banged with the frame format of
//     bringup/04_spi_perm_scan: the reference that produced the true diag
//     word on the old bench. Done before SPI.begin() so the peripheral
//     never owns pins 11-13 during it. MISO is sampled once with pull-up
//     and once with pull-down: a driven line reads the same both ways, a
//     floating one follows the resistor.
// Loop:
//   - Stock MagneticSensorSPI(AS5048_SPI, 26), as in bringup/06.
//   - 10 Hz: raw 14-bit count, angle (deg), accumulated angle (deg).
//   - STUCK HIGH / STUCK LOW after 20 consecutive reads of 16383 / 0.

#include <SimpleFOC.h>

namespace {

constexpr uint8_t PIN_A1_EN = 16;
constexpr uint8_t PIN_A1_CS = 26;
constexpr uint8_t OTHER_CS[] = {27, 32, 38, 39, 40};

constexpr uint8_t PIN_MOSI = 11;
constexpr uint8_t PIN_MISO = 12;
constexpr uint8_t PIN_CLK  = 13;

// Frames from 04_spi_perm_scan, parity already correct.
constexpr uint16_t CMD_DIAG = 0x7FFD;  // read 0x3FFD
constexpr uint16_t CMD_NOP  = 0xC000;  // read 0x0000, 2nd frame

constexpr uint32_t HALF_PERIOD_US = 50;  // ~10 kHz, as in 04

constexpr uint16_t RAW_MAX = 16383;
constexpr int STUCK_READS = 20;

MagneticSensorSPI sensor(AS5048_SPI, PIN_A1_CS);

uint32_t last_print = 0;
int run_high = 0;
int run_low = 0;

bool parityOk(uint16_t w) {
  uint8_t p = 0;
  while (w) { p ^= (w & 1); w >>= 1; }
  return p == 0;
}

// Mode 1 (CPOL=0, CPHA=1), MSB first -- identical to 04.
uint16_t bbFrame(uint16_t out) {
  uint16_t in = 0;
  digitalWrite(PIN_A1_CS, LOW);
  delayMicroseconds(2);
  for (int8_t bit = 15; bit >= 0; bit--) {
    digitalWrite(PIN_MOSI, (out >> bit) & 1);
    delayMicroseconds(1);
    digitalWrite(PIN_CLK, HIGH);
    delayMicroseconds(HALF_PERIOD_US);
    digitalWrite(PIN_CLK, LOW);
    in = (in << 1) | (digitalRead(PIN_MISO) & 1);
    delayMicroseconds(HALF_PERIOD_US);
  }
  digitalWrite(PIN_A1_CS, HIGH);
  delayMicroseconds(2);
  return in;
}

uint16_t bbReadDiag(uint8_t miso_pull) {
  pinMode(PIN_MISO, miso_pull);
  delayMicroseconds(200);
  bbFrame(CMD_DIAG);
  return bbFrame(CMD_NOP);  // pipelined: answer arrives in the next frame
}

void printDiag() {
  pinMode(PIN_CLK, OUTPUT);
  digitalWrite(PIN_CLK, LOW);
  pinMode(PIN_MOSI, OUTPUT);
  digitalWrite(PIN_MOSI, LOW);

  const uint16_t pu = bbReadDiag(INPUT_PULLUP);
  const uint16_t pd = bbReadDiag(INPUT_PULLDOWN);

  // Release the bus before SimpleFOC's SPI.begin().
  pinMode(PIN_CLK, INPUT);
  pinMode(PIN_MOSI, INPUT);
  pinMode(PIN_MISO, INPUT);

  const uint16_t d = pu;
  Serial.printf("diag 0x3FFD (bit-banged): pull-up 0x%04X  pull-down 0x%04X  %s\n",
                pu, pd, pu == pd ? "same (MISO driven)" : "DIFFER: MISO floating");
  if (pu != pd) {
    Serial.println("  decode void: no encoder is driving MISO on CS 26");
    return;
  }
  Serial.printf("  parity %s  EF %s  AGC %u  OCF %u  COF %u  COMP_LOW %u  COMP_HIGH %u\n",
                parityOk(d) ? "ok" : "BAD",
                (d & 0x4000) ? "SET" : "clear",
                d & 0xFF,
                (d >> 8) & 1, (d >> 9) & 1, (d >> 10) & 1, (d >> 11) & 1);
  Serial.println("  expect: OCF 1, COF 0, COMP 0/0, AGC mid-range (old bench: 0x01A3, AGC 163)");
}

}  // namespace

void setup() {
  // Pins first, before waiting on USB.
  pinMode(PIN_A1_EN, OUTPUT);
  digitalWrite(PIN_A1_EN, LOW);
  for (uint8_t cs : OTHER_CS) {
    pinMode(cs, OUTPUT);
    digitalWrite(cs, HIGH);
  }
  pinMode(PIN_A1_CS, OUTPUT);
  digitalWrite(PIN_A1_CS, HIGH);

  Serial.begin(115200);
  const uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) {
  }

  SimpleFOCDebug::enable(&Serial);

  Serial.println("sensor_check / A1 / TSAI-FOC6 v1");
  Serial.printf("pins: EN=%u LOW  CS=%u  others HIGH: 27 32 38 39 40  SPI0 MOSI=%u MISO=%u CLK=%u\n",
                PIN_A1_EN, PIN_A1_CS, PIN_MOSI, PIN_MISO, PIN_CLK);

  printDiag();

  sensor.init();
  Serial.println("MagneticSensorSPI(AS5048_SPI, 26) init done; 10 Hz from here");
  Serial.println();
}

void loop() {
  sensor.update();

  if (millis() - last_print < 100) return;
  last_print = millis();

  const float mech = sensor.getMechanicalAngle();  // last raw read, 0..2PI
  const float full = sensor.getAngle();
  const uint16_t raw = (uint16_t)lroundf(mech / _2PI * 16384.0f) & 0x3FFF;

  run_high = (raw == RAW_MAX) ? run_high + 1 : 0;
  run_low  = (raw == 0)       ? run_low + 1  : 0;

  Serial.printf("raw %5u   %7.2f deg   total %9.2f deg%s\n",
                raw, mech * 180.0f / PI, full * 180.0f / PI,
                run_high >= STUCK_READS ? "   STUCK HIGH"
                : run_low >= STUCK_READS ? "   STUCK LOW" : "");
}
