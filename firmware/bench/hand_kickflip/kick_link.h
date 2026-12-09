#pragma once
// K: from the observed staging pose, approach the glass at bench speed,
// start the lateral stroke on the measured contact crossing, then lift.
static void kickLink(bool grip=false) {
  const DemoPoint start={readPos(11),readPos(12)}, target={grip?2732:2696,grip?2589:2590}, clear={2570,2615};
  DemoPoint measured=start, contact={-1,-1}, flickEnd={-1,-1};
  const char *approach="precheck",*flick="skipped",*lift="skipped";
  unsigned crossMs=0, sweepMs=0;
  bool admitted=abs(start.left-(grip?2704:2671))<=10 && abs(start.right-(grip?2595:2599))<=10 &&
      hopPointAllowed(start,start) && hopPointAllowed(start,target) && hopPointAllowed(target,clear) &&
      !Serial.available() && wristLoadOk(11) && wristLoadOk(12) &&
      wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 && wristGoals(start.left,start.right);
  if(admitted) {
    wristTorque(1);
    bool ok=wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1;
    approach=ok?"timeout":"goal/torque readback";
    unsigned begin=millis(), last=begin;
    DemoPoint prev=start, sent=start;
    const int dl=target.left-start.left,dr=target.right-start.right;
    // Ramp paired register goals rather than allowing the servos to take the
    // whole approach immediately. Keep wristGoals' existing speed register.
    const unsigned rampMs=unsigned(max(abs(dl),abs(dr)))*50;
    int peakL=start.left;
    while(ok && millis()-begin<3000) {
      delay(10);
      measured={readPos(11),readPos(12)};
      if(Serial.available() || !wristLoadOk(11) || !wristLoadOk(12) ||
         measured.left<peakL-4 || measured.left>target.left+4 ||
         measured.right<min(start.right,target.right)-4 || measured.right>max(start.right,target.right)+4) {
        approach="position/load/serial stop";ok=false;break;
      }
      peakL=max(peakL,measured.left);
      const unsigned now=millis();
      if(now-last>=100) {
        if(abs(measured.left-prev.left)>7 || abs(measured.right-prev.right)>7){
          approach="speed stop";ok=false;break;
        }
        prev=measured;last=now;
      }
      if(measured.left>=(grip?2714:2689)) {
        approach="crossed";contact=measured;crossMs=now-begin;
        DemoPoint to={contact.left-44,contact.right+22};
        if(!hopPointAllowed(contact,to) || !hopPointAllowed(to,clear)) {
          flick="range";ok=false;break;
        }
        // Replace the old forward goal before hopSweep's first count becomes due.
        if(!wristGoals(contact.left,contact.right)){flick="goal readback";ok=false;break;}
        unsigned stamp=millis();
        flick=hopSweep(contact,to,measured,grip);sweepMs=millis()-stamp;
        flickEnd=measured;ok=!strcmp(flick,"sweep complete");
        break;
      }
      const unsigned t=min(now-begin,rampMs);
      const DemoPoint goal={start.left+int(long(dl)*long(t)/long(rampMs)),
                            start.right+int(long(dr)*long(t)/long(rampMs))};
      if(goal.left!=sent.left || goal.right!=sent.right) {
        if(!wristGoals(goal.left,goal.right)){approach="goal readback";ok=false;break;}
        sent=goal;
      }
    }
    if(ok) {
      // On approach timeout omit the flick and return to the clear pose.
      lift=wristGoals(measured.left,measured.right)?hopLift(clear,measured):"goal readback";
    }
  }
  wristTorque(0);
  int l=readPos(11),r=readPos(12),tl=wristByte(11,REG_TORQUE),tr=wristByte(12,REG_TORQUE);
  Serial.printf("kick approach %s %u ms flick %s %u ms lift %s start %d %d contact %d %d flickend %d %d end %d %d torque %d %d\n",
    approach,crossMs,flick,sweepMs,lift,start.left,start.right,contact.left,contact.right,
    flickEnd.left,flickEnd.right,l,r,tl,tr);
}
