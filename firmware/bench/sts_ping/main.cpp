// Wrist bring-up: two Feetech STS3215 (12 V) on a Seeed Bus Servo Driver
// Board, driven from Teensy Serial8 (TX 35 -> board "TX", RX 34 <- board
// "RX"). The board turns the UART into the servos' half-duplex bus, so our
// own bytes may echo back; replies are found by their FF FF <id> header.
//
// Boots with nothing enabled. Commands (USB serial, newline-terminated):
//   A               scan bauds x IDs 0..253, print every servo that answers
//   B<baud>         set bus baud (default 1000000)
//   P<id>           ping one ID
//   r<id>           read present position (0..4095), voltage, temp, load
//   N<old> <new>    change ID (EEPROM). Only ONE servo on the bus!
//   E<id> <0|1>     torque off/on. On: holds the current position, which
//                   becomes that servo's neutral for the move clamp.
//   m<id> <delta>   move to neutral+delta counts (|delta| <= 200, ~17.6 deg)
//   L<id> / R<id>   name the left / right servo for s
//   s<dL> <dR>      sync write: left to neutral+dL, right to neutral+dR
//   Z               torque off on L and R (and every ID seen)
//   g<id> <reg>     read 2 bytes at reg (u8 and u16 little-endian)
//   w<id> <reg> <v> write reg: v <= 255 one byte, else two bytes. RAM regs
//                   (>= 40) reset at power-off; EEPROM regs need lock 0.
//   D<id>           dump position-loop registers (P/D/I, punch, deadband, limits)

#include <Arduino.h>

namespace {

HardwareSerial &bus = Serial8;
uint32_t baud = 1000000;

constexpr uint8_t INST_PING = 0x01, INST_READ = 0x02, INST_WRITE = 0x03,
                  INST_SYNC_WRITE = 0x83;
constexpr uint8_t REG_ID = 5, REG_TORQUE = 40, REG_ACC = 41, REG_GOAL = 42,
                  REG_LOCK = 55, REG_POS = 56, REG_LOAD = 60, REG_VOLT = 62,
                  REG_TEMP = 63;
constexpr int MAX_DELTA = 200;
constexpr uint16_t MOVE_SPEED = 400;  // counts/s, slow

int16_t neutral[256];
bool seen[256];
int left_id = -1, right_id = -1;

void busBegin() {
  bus.end();
  bus.begin(baud);
}

void sendPacket(uint8_t id, uint8_t inst, const uint8_t *p, uint8_t n) {
  uint8_t buf[64];
  buf[0] = 0xFF; buf[1] = 0xFF; buf[2] = id; buf[3] = n + 2; buf[4] = inst;
  uint8_t sum = id + n + 2 + inst;
  for (uint8_t i = 0; i < n; i++) { buf[5 + i] = p[i]; sum += p[i]; }
  buf[5 + n] = ~sum;
  while (bus.available()) bus.read();
  bus.write(buf, n + 6);
  bus.flush();
}

// Returns params length, or -1. Skips an echo of our own packet: a reply
// carries an error byte where the request carried an instruction, so it is
// accepted only if its length matches `want` params.
int readReply(uint8_t id, uint8_t *out, uint8_t want, uint32_t timeout_us = 6000) {
  uint8_t b[64]; int n = 0;
  const uint32_t t0 = micros();
  while (micros() - t0 < timeout_us) {
    if (!bus.available()) continue;
    if (n < 64) b[n++] = bus.read();
    for (int i = 0; i + 5 <= n; i++) {
      if (b[i] != 0xFF || b[i + 1] != 0xFF || b[i + 2] != id) continue;
      const uint8_t len = b[i + 3];
      if (len != want + 2) continue;
      if (i + 4 + len > n) break;  // incomplete, keep reading
      uint8_t sum = id + len;
      for (int k = 0; k < len - 1; k++) sum += b[i + 4 + k];
      if ((uint8_t)~sum != b[i + 3 + len]) continue;
      for (int k = 0; k < want; k++) out[k] = b[i + 5 + k];
      return want;
    }
  }
  return -1;
}

bool ping(uint8_t id, uint32_t timeout_us = 3000) {
  sendPacket(id, INST_PING, nullptr, 0);
  uint8_t d[1];
  return readReply(id, d, 0, timeout_us) == 0;
}

int readRegs(uint8_t id, uint8_t reg, uint8_t n, uint8_t *out) {
  const uint8_t p[2] = {reg, n};
  sendPacket(id, INST_READ, p, 2);
  return readReply(id, out, n);
}

int readPos(uint8_t id) {
  uint8_t d[2];
  if (readRegs(id, REG_POS, 2, d) != 2) return -1;
  return (d[0] | (d[1] << 8)) & 0x0FFF;
}

void writeRegs(uint8_t id, uint8_t reg, const uint8_t *v, uint8_t n) {
  uint8_t p[16]; p[0] = reg;
  for (uint8_t i = 0; i < n; i++) p[1 + i] = v[i];
  sendPacket(id, INST_WRITE, p, n + 1);
  uint8_t d[1];
  readReply(id, d, 0);
}

void write1(uint8_t id, uint8_t reg, uint8_t v) { writeRegs(id, reg, &v, 1); }

// Goal position, time 0, speed: 6 bytes from REG_GOAL.
void goalBytes(uint16_t pos, uint8_t *o) {
  o[0] = pos & 0xFF; o[1] = pos >> 8; o[2] = 0; o[3] = 0;
  o[4] = MOVE_SPEED & 0xFF; o[5] = MOVE_SPEED >> 8;
}

bool clampTarget(int id, int delta, uint16_t *pos) {
  if (neutral[id] < 0) { Serial.printf("ID %d: torque not on (E%d 1 first)\n", id, id); return false; }
  if (delta > MAX_DELTA || delta < -MAX_DELTA) { Serial.printf("delta %d > %d\n", delta, MAX_DELTA); return false; }
  int p = neutral[id] + delta;
  if (p < 0 || p > 4095) { Serial.println("target off the end of 0..4095"); return false; }
  *pos = p;
  return true;
}

void scan() {
  const uint32_t bauds[] = {1000000, 500000, 250000, 128000, 115200, 76800, 57600, 38400};
  const uint32_t keep = baud;
  int found = 0;
  for (uint32_t b : bauds) {
    baud = b; busBegin(); delay(5);
    for (int id = 0; id <= 253; id++) {
      if (ping(id, b >= 500000 ? 1500 : 4000)) {
        const int pos = readPos(id);
        Serial.printf("  baud %7lu  ID %3d  pos %d\n", (unsigned long)b, id, pos);
        seen[id] = true; found++;
      }
    }
  }
  Serial.printf("A: %d found\n", found);
  baud = keep; busBegin();
}

void torque(int id, bool on) {
  if (on) {
    const int p = readPos(id);
    if (p < 0) { Serial.printf("ID %d: no reply\n", id); return; }
    uint8_t g[6]; goalBytes(p, g);
    write1(id, REG_ACC, 20);
    writeRegs(id, REG_GOAL, g, 6);  // goal = here, so enabling does not jump
    write1(id, REG_TORQUE, 1);
    neutral[id] = p;
    Serial.printf("ID %d torque ON, neutral %d\n", id, p);
  } else {
    write1(id, REG_TORQUE, 0);
    neutral[id] = -1;
    Serial.printf("ID %d torque off\n", id);
  }
}

void allOff() {
  for (int id = 0; id <= 253; id++)
    if (seen[id] || id == left_id || id == right_id) torque(id, false);
}

void status(int id) {
  uint8_t d[8];
  const int p = readPos(id);
  if (p < 0) { Serial.printf("ID %d: no reply\n", id); return; }
  int16_t load = 0; float v = 0; int t = 0;
  if (readRegs(id, REG_LOAD, 4, d) == 4) {
    load = d[0] | ((d[1] & 0x03) << 8);
    if (d[1] & 0x04) load = -load;
    v = d[2] / 10.0f; t = d[3];
  }
  Serial.printf("ID %d  pos %4d  (neutral %d, delta %d)  %.1f V  %d C  load %d\n",
                id, p, neutral[id], neutral[id] < 0 ? 0 : p - neutral[id], v, t, load);
}

void dumpRegs(int id) {
  uint8_t d[70];
  for (int r = 0; r < 70; r += 10)
    if (readRegs(id, r, 10, d + r) != 10) { Serial.printf("ID %d: no reply at reg %d\n", id, r); return; }
  auto u16 = [&](int r) { return d[r] | (d[r + 1] << 8); };
  Serial.printf("ID %d  P %u D %u I %u  punch(24) %u  deadband cw %u ccw %u  maxTorque(16) %u  "
                "torqueLimit(48) %u  minAng %u maxAng %u  mode(33) %u  acc(41) %u\n",
                id, d[21], d[22], d[23], d[24], d[26], d[27], u16(16), u16(48),
                u16(9), u16(11), d[33], d[41]);
}

void handle(char *c) {
  const char k = c[0];
  int a = 0, b = 0;
  int v3 = 0;
  const int n = sscanf(c + 1, "%d %d %d", &a, &b, &v3);
  switch (k) {
    case 'A': scan(); break;
    case 'B': if (n >= 1 && a > 0) { baud = a; busBegin(); } Serial.printf("baud %lu\n", (unsigned long)baud); break;
    case 'P': Serial.printf("ID %d %s\n", a, ping(a) ? "answers" : "silent"); break;
    case 'r': status(a); break;
    case 'N':
      if (n != 2 || b < 0 || b > 253) { Serial.println("N<old> <new>"); break; }
      write1(a, REG_LOCK, 0); write1(a, REG_ID, b); write1(b, REG_LOCK, 1);
      Serial.printf("ID %d -> %d: %s\n", a, b, ping(b) ? "ok" : "NO REPLY at new ID");
      seen[a] = false; seen[b] = true; break;
    case 'E': torque(a, b != 0); break;
    case 'm': {
      uint16_t p;
      if (n == 2 && clampTarget(a, b, &p)) {
        uint8_t g[6]; goalBytes(p, g); writeRegs(a, REG_GOAL, g, 6);
        Serial.printf("ID %d -> %d\n", a, p);
      }
      break;
    }
    case 'L': left_id = a; Serial.printf("left = ID %d\n", a); break;
    case 'R': right_id = a; Serial.printf("right = ID %d\n", a); break;
    case 's': {
      uint16_t pl, pr;
      if (left_id < 0 || right_id < 0) { Serial.println("set L<id> and R<id> first"); break; }
      if (n != 2 || !clampTarget(left_id, a, &pl) || !clampTarget(right_id, b, &pr)) break;
      uint8_t p[2 + 2 * 7];
      p[0] = REG_GOAL; p[1] = 6;
      p[2] = left_id;  goalBytes(pl, p + 3);
      p[9] = right_id; goalBytes(pr, p + 10);
      sendPacket(0xFE, INST_SYNC_WRITE, p, sizeof p);  // broadcast: no reply
      Serial.printf("sync: L %d -> %d, R %d -> %d\n", left_id, pl, right_id, pr);
      break;
    }
    case 'Z': allOff(); break;
    case 'g': {
      uint8_t d[2];
      if (readRegs(a, b, 2, d) == 2) Serial.printf("ID %d reg %d = %u (u16 %u)\n", a, b, d[0], d[0] | (d[1] << 8));
      else Serial.printf("ID %d reg %d: no reply\n", a, b);
      break;
    }
    case 'w': {
      if (n != 3) { Serial.println("w<id> <reg> <val>"); break; }
      if (v3 <= 255) write1(a, b, v3);
      else { const uint8_t v[2] = {(uint8_t)(v3 & 0xFF), (uint8_t)(v3 >> 8)}; writeRegs(a, b, v, 2); }
      Serial.printf("ID %d reg %d <- %d\n", a, b, v3);
      break;
    }
    case 'D': dumpRegs(a); break;
    default: Serial.println("A B P r N E m L R s Z g w D"); break;
  }
}

char line[48];
uint8_t len = 0;

}  // namespace

void setup() {
  for (auto &v : neutral) v = -1;
  Serial.begin(115200);
  const uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) {}
  busBegin();
  Serial.println("sts_ping: Serial8 TX35 RX34, 1000000 baud. Nothing enabled.");
  Serial.println("A=scan P<id>=ping r<id>=read N<old> <new>=set ID E<id> <0|1>=torque m<id> <d>=move L/R<id> s<dL> <dR>=sync Z=all off");
}

void loop() {
  while (Serial.available()) {
    const char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (len) { line[len] = 0; handle(line); len = 0; }
    } else if (len < sizeof line - 1) {
      line[len++] = ch;
    }
  }
}
