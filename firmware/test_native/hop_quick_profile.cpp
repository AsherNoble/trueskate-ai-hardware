#include "../bench/hand_kickflip/hop_quick_profile.h"
#include <cassert>
#include <cstdlib>

int main() {
  for (unsigned length = 1; length <= 100; ++length) {
    HopQuickProfile profile(length);
    assert(profile.duration >= profile.rampMs);
    for (int delta = -int(length); delta <= int(length); ++delta) {
      assert(profile.offset(delta, 0) == 0);
      assert(profile.offset(delta, profile.duration) == delta);
      int previous = 0;
      // Integrate the commanded velocity; position quantization allows one count.
      unsigned integrated = 0;
      for (unsigned t = 1; t <= profile.duration; ++t) {
        const unsigned speed = profile.speed(t);
        assert(speed >= 1 && speed <= 120);
        integrated += speed;
        const int pos = std::abs(profile.offset(delta, t));
        assert(pos >= previous && pos <= std::abs(delta));
        assert(unsigned(pos) * 1000 <= integrated);
        previous = pos;
        if (t >= 100) {
          // Every 100 ms window obeys the cap, including the end of the flick.
          const int distance = std::abs(profile.offset(delta,t) - profile.offset(delta,t-100));
          assert(distance <= 12);
        }
      }
    }
  }
  HopQuickProfile demo(44);
  assert(demo.duration == 417 && demo.offset(44,100) == 5);
}
