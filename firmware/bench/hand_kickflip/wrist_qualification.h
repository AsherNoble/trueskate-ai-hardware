#pragma once

// 1,6,8 qualify 120,180,240 counts/s on the measured raised diagonal.
// G replays one high-deck stroke only at an earned speed. Gates reset at boot.
static unsigned qualifiedRate=0;
struct QualFeedback {int pos,load,temp,decivolts;};
static bool qualRead(int id,QualFeedback &f) {
  uint8_t v[8];
  if(readRegs(id,REG_POS,8,v)!=8)return false;
  f={v[0]+256*(v[1]&15),v[4]+256*(v[5]&3),v[7],v[6]};
  return f.load<=200 && f.temp>0 && f.temp<=50;
}

static bool releaseTemperatureOK(){
  const int l=wristByte(11,REG_TEMP),r=wristByte(12,REG_TEMP);
  return l>0 && l<=50 && r>0 && r<=50;
}

static const char *qualifiedQuickRelease(DemoPoint tail,DemoPoint clear,DemoPoint &measured){
  const DemoPoint gate=measured;
  if(!wristGoals(gate.left,gate.right))return "brake readback";
  // G left and right were decreasing. Right reverses on the lift. Keep its
  // prior measured crossing as the coast boundary throughout the new leg.
  const HopReversal reversal={gate,0,-1};
  const unsigned began=millis();
  do{
    if(Serial.available())return "serial stop";
    QualFeedback l={},r={};
    if(!qualRead(11,l) || !qualRead(12,r))return "brake feedback stop";
    measured={l.pos,r.pos};
    if(pairedDistance(measured,gate)>4 || measured.left<tail.left-4 ||
       measured.right<tail.right-4)return "brake coast stop";
    delay(3);
  }while(millis()-began<35);
  if(!hopPointAllowed(measured,clear))return "release range";
  const char *result=hopSweep(measured,clear,measured,true,HopEndpoint::soloClear,&reversal,releaseTemperatureOK);
  return !strcmp(result,"sweep complete")?"released":result;
}

static void wristQualification(int key) {
  const bool quickRelease=key=='Z';
  const bool game=key=='G' || quickRelease;
  const unsigned level=game?qualifiedRate:(key=='1'?120u:(key=='6'?180u:240u));
  const unsigned required=game?180u:(level==120?0u:(level==180?120u:180u));
  DemoPoint stroke[3]={{2669,2684},{2589,2605},{2654,2600}};
  const bool framed=!game || readDemoStroke(stroke);
  const DemoPoint expected=stroke[0],target=stroke[1],clear=stroke[2];
  // G is manually requested only after verifying a single-contact route on
  // XR2. The MCU can check servo geometry and earned speed, not touch IDs.
  const bool gameRoute=!game || (expected.left>=2670 && expected.left<=2781 &&
    expected.right>=2590 && expected.right<=2675 && target.left>=2650 && target.left<=2730 &&
    target.right>=2550 && target.right<=2640 &&
    (quickRelease ? (pairedDistance(expected,{2775,2650})<=4 && target.left==2693 && target.right==2572 &&
                     clear.left==2648 && clear.right==2602)
                  : (clear.left==2654 && clear.right==2600)));
  QualFeedback left={},right={};
  const bool sensed=qualRead(11,left) && qualRead(12,right);
  const DemoPoint start={left.pos,right.pos};
  DemoPoint p=start,sent=start,trim={},stable=start,sample=start;
  const int dl=start.left-target.left,dr=start.right-target.right;
  const unsigned length=max(abs(dl),abs(dr));
  // Qualify the two decreasing axes together over an 80-count diagonal.
  const unsigned rate=level;
  const bool admitted=framed && gameRoute && sensed && qualifiedRate>=required && level && rate &&
    pairedDistance(start,expected)<=4 && dl>=8 && dr>=8 && length<=100 &&
    hopPointAllowed(start,target) && (!game || hopPointAllowed(target,clear)) &&
    !Serial.available() && wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0;
  struct Sample {unsigned t; DemoPoint actual,goal; int lLoad,rLoad,lTemp,rTemp,lVoltage,rVoltage; unsigned sentSpeed;};
  Sample trace[180];unsigned n=0,peakL=0,peakR=0,bestWindow=0;
  const char *why="precheck",*lift="skipped";
  bool arrived=false;
  if(admitted && wristGoals(start.left,start.right)) {
    wristTorque(1);
    bool on=wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1;
    why=on?"timeout":"enable readback";
    const HopQuickProfile profile(length,rate);
    const unsigned began=millis();
    unsigned last=began,lastTrim=0,stableAt=0,goodMs=0;
    unsigned virtualMs=0,previousTick=began,atEnd=0,sentSpeed=16;
    // 120 passed with 14. At 180 this held actual left travel to 12–13
    // counts of lead and <144 counts/s; use the existing hard budget.
    const int leadBudget=level>120?16:14;
    DemoPoint furthest=start;
    while(on) {
      const unsigned now=millis(),elapsed=now-began;
      if(Serial.available()){why="serial stop";break;}
      if(!qualRead(11,left) || !qualRead(12,right)){why="feedback/load/temperature stop";break;}
      p={left.pos,right.pos};
      if(n<180 && (!n || elapsed-trace[n-1].t>=10))
        trace[n++]={elapsed,p,sent,left.load,right.load,left.temp,right.temp,left.decivolts,right.decivolts,sentSpeed};
      if(p.left<target.left-4 || p.right<target.right-4 ||
         p.left>furthest.left+4 || p.right>furthest.right+4){why="direction/travel stop";break;}
      furthest={min(furthest.left,p.left),min(furthest.right,p.right)};
      if(pairedDistance(p,sent)>16){why="tracking stop";break;}
      if(now-last>=80) {
        const unsigned dt=now-last;
        const int movedL=sample.left-p.left,movedR=sample.right-p.right;
        const unsigned limitL=(rate*unsigned(dl)*dt+length*1000-1)/(length*1000)+2;
        const unsigned limitR=(rate*unsigned(dr)*dt+length*1000-1)/(length*1000)+2;
        if(unsigned(abs(movedL))>limitL || unsigned(abs(movedR))>limitR){why="speed stop";break;}
        const unsigned vl=1000u*unsigned(max(0,movedL))/dt,vr=1000u*unsigned(max(0,movedR))/dt;
        peakL=max(peakL,vl);peakR=max(peakR,vr);
        // Both shafts must actually deliver >=80% of their full nominal
        // test rates in the same windows, for at least 150 contiguous ms.
        if(vl*100>=level*80 && vr*100>=level*80)goodMs+=dt;else goodMs=0;
        bestWindow=max(bestWindow,goodMs);last=now;sample=p;
      }
      if(quickRelease && pairedDistance(p,target)<=5){
        // The filmed G crossed this gate at the end of the mapped sole-pointer
        // tail path. Replace its goal before issuing any further surface step.
        why="tail crossed";arrived=true;break;
      }
      // Never queue missed reference time or issue a goal beyond the measured tracking budget.
      const unsigned step=min(now-previousTick,16u);
      previousTick=now;
      unsigned lo=virtualMs,hi=min(profile.duration,virtualMs+step);
      auto goalAt=[&](unsigned t){return DemoPoint{start.left+profile.offset(-dl,t),start.right+profile.offset(-dr,t)};};
      while(lo<hi){
        const unsigned mid=(lo+hi+1)/2;
        if(pairedDistance(goalAt(mid),p)<=leadBudget)lo=mid;else hi=mid-1;
      }
      virtualMs=lo;
      if(virtualMs==profile.duration && !atEnd)atEnd=now;
      if(!atEnd && elapsed>profile.duration+800){why="reference timeout";break;}
      DemoPoint goal=goalAt(virtualMs);
      unsigned speed=profile.speed(virtualMs);
      if(atEnd && now-atEnd>=100) {
        if(now-lastTrim>=80) {
          trim={hopTrim(-dl,target.left-p.left,trim.left),hopTrim(-dr,target.right-p.right,trim.right)};
          lastTrim=now;
        }
        goal={target.left+trim.left,target.right+trim.right};speed=16;
        if(!hopPointAllowed(p,goal)){why="trim range";break;}
      }
      if(pairedDistance(sent,goal)>0) {
        if(!writeLimitedWristGoals(goal,speed,rate)){why="goal readback";break;}
        sent=goal;sentSpeed=speed;
      }
      if(atEnd) {
        if(pairedDistance(p,target)>4)stableAt=0;
        else if(!stableAt || pairedDistance(p,stable)>1){stable=p;stableAt=now;}
        else if(now-stableAt>=60){arrived=true;why="arrived";break;}
        if(now-atEnd>=650){why="settle timeout";break;}
      }
      delay(5);
    }
    if(game && arrived){
      lift=quickRelease?qualifiedQuickRelease(target,clear,p):
                        (wristGoals(p.left,p.right)?hopLift(clear,p):"rebase readback");
    }
  }
  wristTorque(0);
  const int tl=wristByte(11,REG_TORQUE),tr=wristByte(12,REG_TORQUE);
  if(!game && admitted){
    const bool pass=arrived && bestWindow>=150 && tl==0 && tr==0;
    qualifiedRate=pass?level:required;
  }
  Serial.printf("qual %s requested %u rate %u earned %u peak %u %u good_ms %u lift %s end %d %d torque %d %d samples %u\n",
    why,level,rate,qualifiedRate,peakL,peakR,bestWindow,lift,p.left,p.right,tl,tr,n);
  for(unsigned i=0;i<n;++i){const Sample &s=trace[i];
    Serial.printf("qual sample %u %d %d %d %d %d %d %d %d %d %d %u\n",s.t,s.actual.left,s.actual.right,s.goal.left,s.goal.right,s.lLoad,s.rLoad,s.lTemp,s.rTemp,s.lVoltage,s.rVoltage,s.sentSpeed);}
  Serial.println("end qual");
}
