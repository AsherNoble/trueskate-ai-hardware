// Native regression for USB framing. Compile with c++ -std=c++17.
#include <cassert>
#include <string>

unsigned now = 0;
unsigned millis() { return now++; }

struct SerialInput {
  std::string bytes;
  int available() const { return !bytes.empty(); }
  int read() {
    if (bytes.empty()) return -1;
    unsigned char c = bytes.front();
    bytes.erase(0, 1);
    return c;
  }
} Serial;

#include "../bench/hand_kickflip/wrist_waypoint_frame.h"

int main() {
  int x = 0, y = 0;
  Serial.bytes = "2560 2725\r\n?";
  assert(readWristWaypoint(x, y) && x == 2560 && y == 2725);
  assert(readHandCommand() == '?');

  // A complete oversized frame can contain valid single-byte motor commands.
  Serial.bytes = std::string(30, ' ') + "25gr\nx";
  assert(!readWristWaypoint(x, y));
  assert(readHandCommand() == 'x');

  // A late fragment must not become a fresh motor command after timeout.
  Serial.bytes = "2590 250";
  assert(!readWristWaypoint(x, y));
  Serial.bytes = "25gr";
  assert(readHandCommand() == -1 && Serial.bytes.empty());
  Serial.bytes = "5\nx";
  assert(readHandCommand() == -1);
  assert(readHandCommand() == 'x');

  // An embedded NUL must not hide extra input from the numeric parser.
  Serial.bytes = std::string("2590 2500") + '\0' + "5\n?";
  assert(!readWristWaypoint(x, y));
  assert(readHandCommand() == '?');
  for (auto invalid : {"2590 2500 5\n", "2590-2500\n", "2560 2726\n",
                       "2782 2401\n", "9999999999999999 2401\n"}) {
    Serial.bytes = invalid;
    assert(!readWristWaypoint(x, y));
  }
}
