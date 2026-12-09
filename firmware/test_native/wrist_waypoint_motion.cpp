// Native regression. Compile with c++ -std=c++17.
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <string>

using std::min;
using std::max;

enum class Response { follow, stall, overspeed, lost, overloaded, interrupt, readback };
static Response response;
static unsigned tick, lastGoalTick;
static int left, right, goalL, goalR, updates;
static bool enabled;
static std::string input, result;
constexpr int REG_TORQUE = 40;

unsigned millis() { return tick++; }
void delay(unsigned ms) {
  tick += ms;
  if (!enabled) return;
  if (response == Response::follow) {
    left += (goalL > left) - (goalL < left);
    right += (goalR > right) - (goalR < right);
  }
  if (response == Response::overspeed) left += 2;
}

struct {
  int read() {
    if (input.empty()) return -1;
    int byte = input.front();
    input.erase(0, 1);
    return byte;
  }
  int available() { return !input.empty() || (enabled && response == Response::interrupt); }
  void printf(const char*, const char *reason, int, int, int, int, int offL, int offR) {
    assert(!enabled && !offL && !offR);
    result = reason;
  }
} Serial;

int wristByte(int, int) { return enabled; }
int readPos(int id) {
  if (enabled && response == Response::lost) return -1;
  return id == 11 ? left : right;
}
void wristTorque(bool on) { enabled = on; }
bool wristInLimits(int id, int here, int goal) {
  int lo = id == 11 ? 2560 : 2308;
  int hi = id == 11 ? 3050 : 2725;
  return here >= lo && here <= hi && goal >= lo && goal <= hi;
}
bool wristLoadOk(int) { return !enabled || response != Response::overloaded; }
bool wristGoals(int l, int r) {
  if (enabled) {
    assert(tick - lastGoalTick >= 40);
    assert(abs(l - goalL) <= 1 && abs(r - goalR) <= 1);
    ++updates;
    if (response == Response::readback) return false;
  }
  lastGoalTick = tick;
  goalL = l;
  goalR = r;
  return true;
}

#include "../bench/hand_kickflip/wrist_waypoint.h"

void check(int x, int y, Response mode, const char *expected) {
  tick = lastGoalTick = updates = 0;
  enabled = false;
  goalL = left = 2640;
  goalR = right = 2540;
  response = mode;
  result.clear();
  input = std::to_string(x) + " " + std::to_string(y) + "\n";
  wristWaypoint();
  assert(result == expected && !enabled);
  assert(tick < 4400);
  if (mode == Response::follow && result == "arrived") {
    assert(updates == max(abs(x-2640), abs(y-2540)));
    assert(abs(left-x) <= 2 && abs(right-y) <= 2);
  }
}

int main() {
  for (int dx : {-36,-12,0,12,36}) {
    for (int dy : {-36,-12,0,12,36}) {
      check(2640+dx, 2540+dy, Response::follow, "arrived");
    }
  }
  check(2677,2540,Response::follow,"precheck");
  check(2676,2548,Response::stall,"timeout");
  assert(updates <= 7);
  check(2676,2548,Response::overspeed,"speed stop");
  check(2676,2548,Response::lost,"position/load stop");
  check(2676,2548,Response::overloaded,"position/load stop");
  check(2676,2548,Response::interrupt,"serial stop");
  check(2676,2548,Response::readback,"goal readback");
}
