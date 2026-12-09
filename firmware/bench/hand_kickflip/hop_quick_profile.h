#pragma once

// Accelerate for 100 ms, then hold the peak velocity through the flick.
struct HopQuickProfile {
  static constexpr unsigned rampMs = 100;
  static constexpr unsigned speedCap = 120;
  unsigned length, duration;

  explicit HopQuickProfile(unsigned counts,unsigned rate=speedCap) : length(counts) {
    const unsigned cruiseTime = (1000 * counts + rate - 1) / rate;
    duration = cruiseTime > rampMs / 2 ? cruiseTime + rampMs / 2 : rampMs;
  }

  int offset(int axisDelta, unsigned t) const {
    if (t >= duration) return axisDelta;
    const unsigned area = t < rampMs ? t * t : rampMs * (2 * t - rampMs);
    return long(axisDelta) * long(area) / long(rampMs * (2 * duration - rampMs));
  }

  unsigned speed(unsigned t) const {
    const unsigned rampTime = t < rampMs ? t : rampMs;
    const unsigned denominator = rampMs * (2 * duration - rampMs);
    const unsigned numerator = 2000 * length * rampTime;
    const unsigned velocity = (numerator + denominator - 1) / denominator;
    return velocity ? velocity : 1; // Zero in the register means unrestricted.
  }
};
