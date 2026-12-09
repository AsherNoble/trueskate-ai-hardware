#pragma once

// T<staging L R> <tail L R> <pop end L R> <clear L R> <second touch L R>
//  <flick end L R> LF. The final release returns to the same clear pose.
static int pairedDistance(DemoPoint a,DemoPoint b) {
  return max(abs(a.left-b.left),abs(a.right-b.right));
}

static bool compactSurfaceFrame(const DemoPoint (&pose)[6]) {
  const DemoPoint compact[]={{2702,2600},{2686,2583},{2654,2600},{2702,2600},{2677,2615}};
  for(unsigned i=0;i<5;++i) if(pairedDistance(pose[i+1],compact[i])!=0)return false;
  return atHopEndpoint(HopEndpoint::pairedClear,compact[2],pose[0]);
}

static int reversingDirection(int previous,int next) {
  return previous*next<0 ? (previous>0?1:-1) : 0;
}

// U uses measured crossings on the calibrated compact surface strokes.
static void pairedWrist(bool compactCrossings=false) {
  DemoPoint pose[6]={};
  const bool parsed=readDemoStroke(pose);
  DemoPoint measured={readPos(11),readPos(12)};
  const DemoPoint start=measured;
  const char *why="precheck";
  unsigned ended[6]={};
  int stage=0;
  bool ok=parsed && (!compactCrossings || compactSurfaceFrame(pose)) && pairedDistance(start,pose[0])<=4 &&
    hopPointAllowed(start,start) && wristByte(11,REG_TORQUE)==0 &&
    wristByte(12,REG_TORQUE)==0 && wristLoadOk(11) && wristLoadOk(12) && !Serial.available();
  for(int i=0;ok && i<6;++i) {
    const DemoPoint from=i==0?start:pose[i];
    const DemoPoint to=i==5?pose[3]:pose[i+1];
    const int distance=pairedDistance(from,to);
    ok=hopPointAllowed(from,to) && distance>=8 && distance<=100;
  }
  if(ok && wristGoals(start.left,start.right)) {
    wristTorque(1);
    ok=wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1;
    why="torque readback";
    const unsigned begun=millis();
    HopReversal reversal={};
    for(int i=0;ok && i<6;++i) {
      stage=i+1;
      const DemoPoint target=i==5?pose[3]:pose[i+1];
      const int distance=pairedDistance(measured,target);
      if(distance<1 || distance>100 || !hopPointAllowed(measured,target)){why="measured range";break;}
      if(i==3) {
        // Count the physical reapproach as part of the intended 359 ms gap.
        // Actual pointer-up/down timing is only measurable on the phone.
        const unsigned transit=HopQuickProfile(distance).duration;
        const unsigned holdMs=transit<359?359-transit:0;
        const unsigned beganHold=millis();
        const DemoPoint holding=measured;
        while(millis()-beganHold<holdMs) {
          measured={readPos(11),readPos(12)};
          if(Serial.available() || !wristLoadOk(11) || !wristLoadOk(12) ||
             pairedDistance(measured,holding)>4 || !atHopEndpoint(HopEndpoint::pairedClear,pose[3],measured)) {
            ok=false;why="clear hold stop";break;
          }
          delay(5);
        }
        if(!ok) break;
      }
      const bool release=i==2 || i==5;
      const bool cross=compactCrossings && !release;
      const DemoPoint from=measured;
      const HopEndpoint endpoint=release?HopEndpoint::pairedClear:(cross?HopEndpoint::crossing:HopEndpoint::trim);
      why=hopSweep(from,target,measured,true,endpoint,compactCrossings?&reversal:nullptr);
      ok=!strcmp(why,cross?"surface crossed":"sweep complete");
      ended[i]=millis()-begun;
      if(ok && !wristGoals(measured.left,measured.right)) {
        ok=false;why="rebase readback";
      }
      reversal={};
      if(ok && cross) {
        const DemoPoint gate=measured,next=i==4?pose[3]:pose[i+2];
        reversal={gate,reversingDirection(target.left-from.left,next.left-gate.left),
                        reversingDirection(target.right-from.right,next.right-gate.right)};
        // Goal is now a verified 16 counts/s hold at feedback. Observe
        // residual travel before starting another leg from a fresh sample.
        const unsigned brake=millis();
        while(millis()-brake<35) {
          measured={readPos(11),readPos(12)};
          if(Serial.available() || !wristLoadOk(11) || !wristLoadOk(12) ||
             !hopPointAllowed(gate,measured) || pairedDistance(measured,gate)>4 ||
             measured.left<min(from.left,target.left)-4 || measured.left>max(from.left,target.left)+4 ||
             measured.right<min(from.right,target.right)-4 || measured.right>max(from.right,target.right)+4) {
            ok=false;why="surface brake stop";break;
          }
          delay(5);
        }
      }
    }
    if(ok && stage==6 && !strcmp(why,"sweep complete")) why="complete";
  }
  wristTorque(0);
  Serial.printf("paired %s stage %d ends_ms %u %u %u %u %u %u pos %d %d torque %d %d\n",
    why,stage,ended[0],ended[1],ended[2],ended[3],ended[4],ended[5],
    readPos(11),readPos(12),wristByte(11,REG_TORQUE),wristByte(12,REG_TORQUE));
}
