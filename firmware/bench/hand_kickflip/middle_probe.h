#pragma once

// A/a: one positive/negative encoder-direction pulse with the wrist raised.
// Sample locally. USB backpressure must never prolong an energised pulse.
// Positive probes < and > rotate only this pulse by -60/+60 electrical degrees.
// V compares the baseline at the existing 0.90 V q-axis contact cap.
// C is the positive baseline pulse at the measured shallow-contact wrist pose.
enum class MiddlePulsePose { raised, shallowContact, shallowLift };
static void middlePulse(int sign,int phaseDegrees=0,unsigned limitMv=500,
                        MiddlePulsePose pose=MiddlePulsePose::raised,bool hold=false) {
  const bool shallow=pose==MiddlePulsePose::shallowContact;
  const bool lift=pose==MiddlePulsePose::shallowLift;
  const int l=readPos(11),r=readPos(12),origin=sampleAxis(39);
  const int edge=sign>0?adjustedMiddleWindow.targetMax:adjustedMiddleWindow.targetMin;
  int raw=origin;
  struct Sample { unsigned ms; int raw,appliedMv; };
  Sample trace[24];
  unsigned count=0,elapsed=0;
  const char *why="precheck";
  const bool rotated=phaseDegrees!=0;
  const bool validLimit=limitMv==500 || (limitMv==900 && sign==1 && !rotated);
  const bool inWristWindow=lift ? (abs(l-2701)<=1 && abs(r-2599)<=1) : shallow ? (l>=2692 && l<=2705 && r>=2596 && r<=2608)
                                   : (l>=2572 && l<=2588 && r>=2604 && r<=2620);
  const bool shallowReady=!shallow || (sign==1 && !rotated && limitMv==900 &&
      origin>=adjustedMiddleWindow.targetMin && origin+59<=adjustedMiddleWindow.targetMax);
  // L starts on two touches near the lower calibrated A5 boundary. Preserve
  // eight counts for coast and reject a pulse with <8 usable counts.
  const int liftTravel=min(12,origin-adjustedMiddleWindow.targetMin-8);
  const bool liftReady=!lift || (sign==-1 && !rotated && limitMv==500 && !hold && liftTravel>=8);
  const int travelLimit=lift?liftTravel:(shallow?52:91);
  const unsigned timeLimit=lift?50:(shallow?115:180);
  const bool ready=(!hold || shallow) && validLimit && shallowReady && liftReady && (!rotated || (sign==1 && abs(phaseDegrees)==60 &&
      origin>=adjustedMiddleWindow.targetMin && origin<=adjustedMiddleWindow.targetMax)) &&
    inWristWindow &&
    wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
    wristLoadOk(11) && wristLoadOk(12) && digitalRead(30)==LOW && !Serial.available() &&
    origin>=adjustedMiddleWindow.observedMin && origin<=adjustedMiddleWindow.observedMax &&
    sign*(edge-origin)>=10;
  if(ready) {
    middleMcp.voltage_power_supply=12.f;
    middleMcp.voltage_limit=1.8f;
    if(middleMcp.initialized || middleMcp.init()) {
      middleMcp.enable();
      const unsigned start=millis();
      unsigned lastSpeed=start,holdSince=0;
      bool holding=false;
      int prev=origin,mv=0;
      why="pulse complete";
      for(;;) {
        raw=sampleAxis(39);
        const unsigned now=millis();
        elapsed=now-start;
        if(count<24 && (count==0 || elapsed-trace[count-1].ms>=10))
          trace[count++]={elapsed,raw,mv};
        if(raw<0){why="encoder lost";break;}
        if(Serial.available()){why="serial stop";break;}
        const int travel=sign*(raw-origin);
        if(raw<adjustedMiddleWindow.observedMin || raw>adjustedMiddleWindow.observedMax ||
           travel>=travelLimit || sign*(raw-edge)>=0 ||
           (rotated && (raw<=adjustedMiddleWindow.targetMin || raw>=adjustedMiddleWindow.targetMax))){why="travel limit";break;}
        if(travel < (lift?-6:-18)){why="direction stop";break;}
        if(now-lastSpeed>=(lift?20u:60u)) {
          if(abs(raw-prev)>(lift?8:54)){why="speed stop";break;}
          prev=raw;lastSpeed=now;
        }
        if(hold && !holding && travel>=30){holding=true;holdSince=now;}
        if(elapsed>=timeLimit || (holding && now-holdSince>=60))break;
        if(holding){
          // The 0.50 V pulse barely moved the spool; 0.90 V overcame its
          // load. Use a positive bias plus feedback around +38 counts.
          mv=int(constrain(750.f+9.f*(38-travel),0.f,900.f));
        } else {
          mv=sign*int(min(limitMv,elapsed*limitMv/(lift?25:50)));
        }
        driveMiddleMcp(raw,mv*0.001f,phaseDegrees*(_2PI/360.f));
        delay(2);
      }
      middleMcp.disable();
    } else why="driver init failed";
  }
  Serial.printf("middle pulse %s sign %d start %d end %d enable %d elapsed %u ms samples %u\n",
                why,sign,origin,raw,digitalRead(30),elapsed,count);
  for(unsigned i=0;i<count;++i)
    Serial.printf("pulse sample %u %d %d\n",trace[i].ms,trace[i].raw,trace[i].appliedMv);
  Serial.println("end pulse");
}
