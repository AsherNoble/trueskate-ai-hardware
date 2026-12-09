#pragma once

// The host independently verifies zero XR contacts at entry and correlates
// pointerdown with this trace. A successful control admits one matched trial.
static bool approachControlReady=false;
static int controlStartL,controlStartR;
static void swappedTouchApproach(bool support){
  const int l0=readPos(11),r0=readPos(12),a0=sampleAxis(38);
  const int origin=swappedLiftPosition(a0);
  const bool matched=!support || ((matchedSupportPass || supportRaisedPass) && approachControlReady &&
                            abs(l0-controlStartL)<=2 && abs(r0-controlStartR)<=2);
  approachControlReady=false;
  int l=l0,r=r0,raw=a0,goal=l0,early=0,peak=0,mv=0;
  unsigned elapsed=0;
  const char *why="precheck";
  struct Row{unsigned ms;int left,right,raw,goal,mv;};
  Row trace[150];unsigned n=0;
  auto wristSafe=[](){
    int lt=wristByte(11,REG_TEMP),rt=wristByte(12,REG_TEMP);
    return lt>0 && lt<=50 && rt>0 && rt<=50 && wristLoadOk(11) && wristLoadOk(12);
  };
  const int again=sampleAxis(38);
  if(matched && abs(l0-2593)<=3 && abs(r0-2607)<=3 && wristSafe() &&
     wristInLimits(11,l0,2632) && wristInLimits(12,r0,r0) &&
     a0>=0 && again>=0 && abs(swappedLiftPosition(again)-origin)<=4 &&
     origin>=8 && origin+37<=3450 && !Serial.available() &&
     digitalRead(16)==LOW && digitalRead(21)==LOW && digitalRead(31)==LOW &&
     wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 && wristGoals(l0,r0)){
    swappedMcp.voltage_power_supply=12.f;swappedMcp.voltage_limit=1.f;
    if(!support || swappedMcp.initialized || swappedMcp.init()){
      wristTorque(1);
      if(wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1){
        if(support)swappedMcp.enable();
        const unsigned begun=millis();
        const unsigned stepMs=40,approachEnd=1000u+stepMs*(2632-l0),taper=approachEnd+450;
        unsigned lastFinger=begun,lastWrist=begun,lastBus=begun,lastWrite=begun;
        int oldRaw=origin,oldL=l0,oldR=r0;
        why="complete";
        for(;;){
          unsigned now=millis();elapsed=now-begun;
          raw=sampleAxis(38);
          if(raw<0){why="encoder lost";break;}
          if(Serial.available()){why="serial stop";break;}
          int pos=swappedLiftPosition(raw),delta=pos-origin;
          peak=max(peak,delta);
          if(pos<8 || pos>3450 || delta>=37 || delta< -7){why="finger travel";break;}
          if(now-lastFinger>=16){
            if(abs(pos-oldRaw)>8){why="finger speed";break;}
            oldRaw=pos;lastFinger=now;
          }
          if(now-lastBus>=20){
            l=readPos(11);r=readPos(12);
            if(l<l0-4 || l>2636 || abs(r-r0)>4 || abs(l-goal)>12 || !wristSafe()){
              why="wrist feedback/load";break;
            }
            if(now-lastWrist>=100){
              if(abs(l-oldL)>7 || abs(r-oldR)>7){why="wrist speed";break;}
              lastWrist=now;oldL=l;oldR=r;
            }
            lastBus=now;
          }
          if(elapsed>=1000 && goal<2632 && now-lastWrite>=stepMs){
            if(!wristGoals(++goal,r0)){why="goal readback";break;}
            lastWrite=now;
          }
          if(elapsed>=taper && !early){
            if(goal!=2632 || abs(l-2628)>6 || abs(r-2607)>4){why="endpoint miss";break;}
            early=l;
          }
          if(elapsed>=taper+1000)break;
          mv=support?int(min(1000u,min(elapsed,taper+1000-elapsed))/10):0;
          if(support)swappedDrive(raw,mv*.001f,.5f);
          if(n<150 && (!n || elapsed-trace[n-1].ms>=30))trace[n++]={elapsed,l,r,raw,goal,mv};
          delay(2);
        }
        if(support)swappedMcp.disable();
      }else why="enable failed";
      wristTorque(0);
    }else why="driver init failed";
  }
  int tl=wristByte(11,REG_TORQUE),tr=wristByte(12,REG_TORQUE);
  if(!support && !strcmp(why,"complete") && tl==0 && tr==0 && digitalRead(16)==LOW){
    approachControlReady=true;controlStartL=l0;controlStartR=r0;
  }
  Serial.printf("approach %s mode %s start %d %d endpoint %d end %d %d elapsed %u peak %d torque %d %d enable %d samples %u\n",
      why,support?"support":"control",l0,r0,early,l,r,elapsed,peak,tl,tr,digitalRead(16),n);
  for(unsigned i=0;i<n;i++)Serial.printf("approach sample %u %d %d %d %d %d\n",trace[i].ms,trace[i].left,trace[i].right,trace[i].raw,trace[i].goal,trace[i].mv);
  Serial.println("end approach");
}
