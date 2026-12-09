#pragma once

// A2 or A5 exclusively. The full out-and-back runs locally on the Teensy.
void middleFingerStroke(bool pip, int sign) {
  BLDCDriver3PWM &driver = pip ? pipMiddle : middleMcp;
  const int counts = pip ? 4096 : 16384;
  const float polePairs = pip ? 7.f : 11.f;
  const float electricalZero = pip ? 3.0296f : 0.4564f;
  const float maxQ = pip ? 0.65f : 0.90f;
  const auto sample = [pip]() {
    if (!pip) return sampleAxis(39);
    mux0.getSensorAngle();
    return mux0.lastRaw();
  };

  const int origin = sample();
  if (origin < 0) { Serial.println("missing encoder"); return; }
  driver.voltage_power_supply = 12.f;
  driver.voltage_limit = 2.f * maxQ;
  if (!driver.initialized && !driver.init()) { Serial.println("driver init failed"); return; }
  driver.enable();

  const unsigned begun = millis();
  float pos = 0.f, outward = 0.f, peak = 0.f;
  const char *result = "timeout";
  for (int leg = 0; leg < 2; ++leg) {
    const float from = pos;
    const float to = leg == 0 ? sign * 8.f : 0.f;
    const int direction = to >= from ? 1 : -1;
    const unsigned started = millis();
    unsigned speedTime = started, stallTime = started;
    float speedPos = pos, stallPos = pos;
    bool reached = false;
    result = "timeout";

    while (millis() - started < 1800) {
      const int raw = sample();
      if (raw < 0) { result = "encoder lost"; break; }
      const int delta = (raw-origin+counts+counts/2) % counts - counts/2;
      pos = delta * (360.f/counts);
      peak = max(peak, fabsf(pos));
      const unsigned now = millis();
      if (Serial.available()) { result = "serial stop"; break; }
      if (peak >= 9.5f) { result = "travel stop"; break; }
      if ((pos-from)*direction < -0.8f || pos*sign < -0.8f) {
        result = "direction stop"; break;
      }
      if (now-speedTime >= 60) {
        if (fabsf(pos-speedPos) > 1.2f) { result = "speed stop"; break; }
        speedTime = now; speedPos = pos;
      }
      if (now-stallTime >= 500) {
        if ((pos-stallPos)*direction < 0.25f && fabsf(to-pos)>0.8f) {
          result = "stall"; break;
        }
        stallTime = now; stallPos = pos;
      }
      if (fabsf(to-pos) <= 0.4f) { reached = true; result = "returned"; break; }
      const float travel = min(fabsf(to-from), (now-started)*0.016f);
      const float target = from + direction*travel;
      const float q = constrain((target-pos)*0.28f, -maxQ, maxQ);
      const float angle = -raw*(polePairs*_2PI/counts) - electricalZero;
      const float alpha = q*sinf(angle), beta = -q*cosf(angle);
      const float center = driver.voltage_limit*0.5f;
      driver.setPwm(center+alpha, center-0.5f*alpha+0.8660254f*beta,
                    center-0.5f*alpha-0.8660254f*beta);
      delay(2);
    }
    if (leg == 0) outward = pos;
    if (!reached) break;
  }
  driver.disable();
  Serial.printf("disabled %s A%d sign %d out %.2f peak %.2f final %.2f deg elapsed %lu ms\n",
                result,pip?2:5,sign,outward,peak,pos,(unsigned long)(millis()-begun));
}
