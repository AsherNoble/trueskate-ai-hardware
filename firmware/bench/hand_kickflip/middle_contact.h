#pragma once

#include "wrist_waypoint_frame.h"

// y<absolute A5 encoder count> followed by LF. Positive error raises the
// encoder count. Parse the whole frame before enabling the driver's EN pin.
struct MiddleContactWindow {
  int targetMin, targetMax, observedMin, observedMax, tolerance;
};
constexpr MiddleContactWindow originalMiddleWindow={12400,13200,12400,13200,12};
// Operator measured the rewound pad with wrist L2683/R2597. The extra
// observed counts accommodate encoder noise without expanding target travel.
constexpr MiddleContactWindow adjustedMiddleWindow={14768,15090,14760,15098,3};
bool readMiddleContactTarget(int &target, const MiddleContactWindow &window) {
  unsigned value=0, digits=0;
  bool valid=true, cr=false;
  const unsigned start=millis();
  while(millis()-start<150) {
    int c=Serial.read();
    if(c<0) continue;
    if(c=='\n') {
      if(!valid || digits!=5 || int(value)<window.targetMin || int(value)>window.targetMax) return false;
      target=static_cast<int>(value);
      return true;
    }
    if(c=='\r' && !cr){cr=true;continue;}
    if(c<'0' || c>'9' || cr || digits>=5){valid=false;continue;}
    value=value*10u+static_cast<unsigned>(c-'0');
    ++digits;
  }
  discardWaypointTail=true;
  return false;
}

static void driveMiddleMcp(int raw,float q,float phaseOffset=0.f) {
  const float angle=-raw*(11.f*_2PI/16384.f)-0.4564f+phaseOffset;
  const float alpha=q*sinf(angle),beta=-q*cosf(angle);
  middleMcp.setPwm(0.9f+alpha,0.9f-0.5f*alpha+0.8660254f*beta,
                   0.9f-0.5f*alpha-0.8660254f*beta);
}

void middleContact(const MiddleContactWindow &window=originalMiddleWindow) {
  int target=-1;
  const bool valid=readMiddleContactTarget(target,window);
  const int origin=sampleAxis(39);
  int raw=origin;
  const unsigned begun=millis();
  const char *result="precheck";
  const float degreesPerCount=360.f/16384.f;
  const int distance=target-origin;
  const int sign=distance>=0?1:-1;
  // 364 counts are 7.998 degrees on this AS5048A. This window does not wrap.
  if(valid && origin>=window.observedMin && origin<=window.observedMax && abs(distance)<=364) {
    if(abs(distance)<=window.tolerance) {
      result="already at target";
    } else {
      middleMcp.voltage_power_supply=12.f;
      middleMcp.voltage_limit=1.8f;
      if(middleMcp.initialized || middleMcp.init()) {
        middleMcp.enable();
        unsigned speedAt=begun, stallAt=begun;
        int speedRaw=origin,stallRaw=origin;
        result="timeout";
        while(millis()-begun<1800) {
          raw=sampleAxis(39);
          unsigned now=millis();
          if(raw<0){result="encoder lost";break;}
          if(Serial.available()){result="serial stop";break;}
          int travelled=raw-origin;
          if(raw<window.observedMin || raw>window.observedMax || abs(travelled)>364 ||
             sign*(raw-target)*degreesPerCount>0.4f){result="travel stop";break;}
          if(sign*travelled*degreesPerCount < -0.8f){result="direction stop";break;}
          if(now-speedAt>=60) {
            if(abs(raw-speedRaw)*degreesPerCount>1.2f){result="speed stop";break;}
            speedRaw=raw;speedAt=now;
          }
          if(abs(target-raw)<=window.tolerance){result="arrived";break;}
          if(now-stallAt>=500) {
            if(sign*(raw-stallRaw)*degreesPerCount<0.25f &&
               abs(target-raw)*degreesPerCount>0.8f){result="stall";break;}
            stallAt=now;stallRaw=raw;
          }
          const float reference=sign*min(abs(distance)*degreesPerCount,(now-begun)*0.016f);
          const float q=constrain((reference-travelled*degreesPerCount)*0.28f,-0.9f,0.9f);
          driveMiddleMcp(raw,q);
          delay(2);
        }
        middleMcp.disable();
      } else {
        result="driver init failed";
      }
    }
  }
  // Read the carrier's A5 enable output after disable. This is an EN-pin
  // readback; the finger drive has no measured winding-current feedback.
  Serial.printf("middle contact %s target %d start %d end %d enable %d elapsed %lu ms\n",
    result,target,origin,raw,digitalRead(30),(unsigned long)(millis()-begun));
}
