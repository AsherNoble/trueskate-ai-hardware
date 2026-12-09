#pragma once

// Encoder connector ENC4/CS38, motor A1/EN16. One signed q-axis
// pulse per command using the recorded A1 alignment (-1, 11pp, 0.3030 rad).
static BLDCDriver3PWM swappedMcp(4,5,6,16);
static bool swappedWristOK(int l,int r){
  return abs(readPos(11)-l)<=3 && abs(readPos(12)-r)<=3 &&
    wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
    wristLoadOk(11) && wristLoadOk(12);
}
static void swappedDrive(int raw,float v,float center){
  const float angle=-raw*(11.f*_2PI/16384.f)-0.3030f;
  const float a=v*sinf(angle),b=-v*cosf(angle);
  swappedMcp.setPwm(center+a,center-.5f*a+.8660254f*b,center-.5f*a-.8660254f*b);
}
static void swappedIndexProbe(int cmd){
  const int l=readPos(11),r=readPos(12),start=sampleAxis(38);
  int raw=start,peak=0,rebound=-1;
  unsigned elapsed=0;
  const char *why="precheck";
  struct Row{unsigned ms;int raw,mv;};Row trace[32];unsigned n=0;
  // Bound the raw window to the verified raised resting position. Check
  // sensor health twice before enabling. A4 and A6 always remain disabled.
  if(abs(l-2593)<=8 && abs(r-2603)<=8 && swappedWristOK(l,r) && abs(start-13538)<=16 &&
     abs(sampleAxis(38)-start)<=4 && digitalRead(16)==LOW &&
     digitalRead(21)==LOW && digitalRead(31)==LOW && !Serial.available()){
    swappedMcp.voltage_power_supply=12.f;swappedMcp.voltage_limit=.5f;
    if(swappedMcp.initialized || swappedMcp.init()){
      swappedMcp.enable();
      const unsigned begun=millis();unsigned last=begun;
      int previous=start,mv=0;
      why="complete";
      for(;;){
        elapsed=millis()-begun;raw=sampleAxis(38);
        if(n<32 && (!n || elapsed-trace[n-1].ms>=4))trace[n++]={elapsed,raw,mv};
        if(raw<0){why="encoder lost";break;}
        if(Serial.available()){why="serial stop";break;}
        peak=max(peak,abs(raw-start));
        if(peak>=18 || abs(raw-13538)>=32){why="travel stop";break;}
        const int sign=cmd=='!'?1:-1;
        if(sign*(raw-start)< -7){why="direction stop";break;}
        if(millis()-last>=16){
          if(abs(raw-previous)>8){why="speed stop";break;}
          if(!swappedWristOK(l,r)){why="wrist stop";break;}
          previous=raw;last=millis();
        }
        if(millis()-begun>=100)break;
        mv=min(250,int(elapsed)*5);
        const float v=sign*mv*.001f;
        swappedDrive(raw,v,.25f);
        delay(2);
      }
      swappedMcp.disable();delay(200);rebound=sampleAxis(38);
    }else why="driver init failed";
  }
  Serial.printf("A1 pulse %c %s start %d end %d peak %d rebound %d enable %d elapsed %u samples %u\n",
    cmd,why,start,raw,peak,rebound,digitalRead(16),elapsed,n);
  for(unsigned i=0;i<n;++i)Serial.printf("A1 sample %u %d %d\n",trace[i].ms,trace[i].raw,trace[i].mv);
  Serial.println("end A1");
}

// Rest is about 13532; hand lifting added 3505 counts across raw zero.
// Use only a small interior excursion, with the brake margin at the far end.
static int swappedLiftPosition(int raw){return (raw-13532+24576)%16384-8192;}
static bool swappedLiftQualified=false,shortLiftQualified=false,centerLiftQualified=false;
static bool localLiftQualified[2]={false,false};
static bool strongHasRun=false,strongQualification=false;
static unsigned strongEnded=0;
static void swappedIndexLift(bool glass,bool shortHold=false,bool center=false,int localSign=0,bool stronger=false){
  const int l=readPos(11),r=readPos(12),start=sampleAxis(38);
  const int origin=swappedLiftPosition(start);
  const bool local=localSign!=0;
  const int sign=local?localSign:1;
  bool &qualified=stronger?strongQualification:local?localLiftQualified[sign>0]:center?centerLiftQualified:shortHold?shortLiftQualified:swappedLiftQualified;
  const bool shallow=shortHold && abs(l-2656)<=8 && abs(r-2608)<=8;
  const int targetCounts=stronger?62:local?40:shortHold?55:182,band=local?5:shortHold?6:13,travelCap=stronger?76:local?56:shortHold?76:206;
  const bool centered=center && glass;
  const bool centerPose=abs(l-2722)<=3 && abs(r-2596)<=3;
  // Reserve 8 counts above the recorded lower rest and retain 62
  // below the hand-lifted high endpoint; reserve the full local stop too.
  const bool originOK=local?(origin>=8 && origin<=3450 && origin+sign*travelCap>=8 && origin+sign*travelCap<=3450):
                       center && (centered || origin>70) ? abs(start-13635)<=16 : origin>=-8 && origin<=70;
  auto temperaturesOK=[&](){
    if(!center)return true;
    const int lt=wristByte(11,REG_TEMP),rt=wristByte(12,REG_TEMP);
    return lt>0 && rt>0 && lt<=50 && rt<=50;
  };
  const bool pose=glass?(qualified && (center?centerPose:(shallow || (abs(l-2669)<=4 && abs(r-2611)<=4))))
                       :(abs(l-2593)<=8 && abs(r-2603)<=8);
  if(!glass)qualified=false;
  int raw=start,rebound=-1,peak=0;
  unsigned elapsed=0,held=0;
  const char *why="precheck";
  struct Row{unsigned ms;int raw,mv;};Row trace[140];unsigned n=0;
  const int second=sampleAxis(38);
  // The 0.65 Vq stage earns no on-glass privileges. Its preceding +40
  // test must pass at 0.50 Vq, with a rest before every stronger trial.
  const bool strongReady=!stronger || (!glass && sign==1 && localLiftQualified[1] &&
    (!strongHasRun || millis()-strongEnded>=5000));
  if(pose && strongReady && temperaturesOK() && swappedWristOK(l,r) && start>=0 && second>=0 &&
     abs(swappedLiftPosition(second)-origin)<=4 && originOK &&
     digitalRead(16)==LOW && digitalRead(21)==LOW && digitalRead(31)==LOW && !Serial.available()){
    swappedMcp.voltage_power_supply=12.f;swappedMcp.voltage_limit=stronger?1.30f:1.f;
    if(swappedMcp.initialized || swappedMcp.init()){
      swappedMcp.enable();
      const unsigned began=millis();
      unsigned last=began,previousTick=began,stable=0,progressAt=began;
      int previous=origin,lastProgress=0,mv=0;
      float integral=0.f,filteredRate=0.f,previousDrive=0.f;
      unsigned rateTime=began;int rateTravel=0;
      why="timeout";
      while((elapsed=millis()-began)<(stronger?2200u:3900u)){
        raw=sampleAxis(38);
        if(raw<0){why="encoder lost";break;}
        const int pos=swappedLiftPosition(raw),travel=sign*(pos-origin);
        peak=max(peak,travel);
        if(n<140 && (!n || elapsed-trace[n-1].ms>=30))trace[n++]={elapsed,raw,mv};
        if(Serial.available()){why="serial stop";break;}
        if(pos<(local?8:-8) || pos>3450 || travel>=travelCap){why="travel stop";break;}
        if(travel< -7){why="direction stop";break;}
        const unsigned now=millis();
        if(now-last>=16){
          if(abs(pos-previous)>8){why="speed stop";break;}
          if(!swappedWristOK(l,r)){why="wrist stop";break;}
          if(!temperaturesOK()){why="temperature stop";break;}
          previous=pos;last=millis();
        }
        if(travel>=lastProgress+4){lastProgress=travel;progressAt=now;}
        if(now-progressAt>=650 && abs(mv)>=(stronger?590:centered?150:local && sign<0?270:450) && travel<targetCounts-band){why="stall";break;}
        if(travel>=targetCounts-band && travel<=targetCounts+band){
          if(!stable)stable=now;
          held=now-stable;
          if(held>=250){why="held";break;}
        }else{stable=0;held=0;}
        const bool governed=local && !glass;
        if(governed && now-rateTime>=32){
          const float rate=(travel-rateTravel)*1000.f/(now-rateTime);
          filteredRate=.50f*filteredRate+.50f*rate;rateTime=now;rateTravel=travel;
        }
        float target=min(float(targetCounts),elapsed*(centered?.045f:.0683f));
        if(governed)target=min(float(targetCounts),min(elapsed*(stronger?.045f:.035f),float(max(0,travel+6))));
        const float error=target-travel;
        const float dt=min(30u,now-previousTick)*.001f;
        previousTick=now;
        // Actual raised equilibrium was 75-77 counts at 0.50 Vq. The
        // short target starts from that measured slope and adapts its
        // holding voltage in both directions as the tendon unloads.
        const float feed=shortHold?target*(.50f/(local?50.f:76.f)):0.f;
        integral=constrain(integral+error*(governed?.022f:shortHold?.008f:.0025f)*dt,shortHold?-.22f:0.f,shortHold?.20f:.38f);
        const float q=constrain(feed+.0048f*error+integral,0.f,stronger?.65f:.50f);
        float applied=q;
        if(centered){
          // Loaded X exceeded its target while its raised feedforward still
          // applied 0.15 V. Coast whenever measured travel leads the ramp.
          // A slowly adapting hold bias supports the tip only when needed.
          applied=error<=-1.f?0.f:constrain(.0055f*error+integral,0.f,.16f);
        }
        if(governed){
          // Release breakaway torque promptly once the shaft begins moving.
          // Negative travel previously accelerated at just 0.145 V, so its
          // output ramp and bias are smaller than for positive travel.
          const float bias=target*(stronger?.0090f:sign>0?.0070f:.0035f);
          const float damping=max(0.f,filteredRate-30.f)*.0012f;
          const float effort=constrain(bias+.012f*error+integral-damping,0.f,stronger?.65f:sign>0?.50f:.30f);
          applied=min(effort,previousDrive+(stronger?.32f:sign>0?.23f:.11f)*dt);
        }
        if(local && error<=-1.f)applied=0.f;
        previousDrive=applied;
        mv=int(sign*applied*1000);swappedDrive(raw,sign*applied,stronger?.65f:.5f);delay(2);
      }
      swappedMcp.disable();
      if(stronger || (local && !glass && sign==1)){strongEnded=millis();strongHasRun=true;}
      delay(250);rebound=sampleAxis(38);
      if(!glass && !strcmp(why,"held") && digitalRead(16)==LOW && rebound>=0 &&
        swappedLiftPosition(rebound)>=(local?8:-8) && swappedLiftPosition(rebound)<=3450 &&
        (local?abs(swappedLiftPosition(rebound)-origin):swappedLiftPosition(rebound)-origin)<travelCap &&
        swappedWristOK(l,r))qualified=true;
    }else why="driver init failed";
  }
  Serial.printf("A1 lift %s start %d end %d peak %d held_ms %u elapsed_ms %u rebound %d enable %d raised_pass %d samples %u\n",
    why,start,raw,peak,held,elapsed,rebound,digitalRead(16),int(qualified),n);
  for(unsigned i=0;i<n;++i)Serial.printf("A1 lift sample %u %d %d\n",trace[i].ms,trace[i].raw,trace[i].mv);
  Serial.println("end A1");
}

// Identify the touching tip from its response to a sustained positive bias.
// A previous correction cut 0.373 V to zero and the tendon rebounded in 30 ms.
static bool supportRaisedPass=false,matchedSupportPass=false;
static unsigned supportEnded=0;
static int raisedDriveStage=0,raisedDrivePeak=0;
static void swappedIndexSupport(bool glass,bool shallowStage=false,int stage=0,bool matchedOnly=false){
  const int l=readPos(11),r=readPos(12),start=sampleAxis(38);
  const int origin=swappedLiftPosition(start);
  const bool center=abs(l-2722)<=3 && abs(r-2596)<=3;
  const bool shallow=abs(l-2628)<=8 && abs(r-2611)<=8;
  const bool pose=glass?(supportRaisedPass && (shallowStage?(shallow && abs(l-2626)<=4 && abs(r-2607)<=4):(center || shallow))):(abs(l-2593)<=8 && abs(r-2603)<=8);
  const bool expanded=stage!=0;
  const int priorPeak=raisedDrivePeak;
  const bool stageReady=!expanded || (!glass && !shallowStage && stage>=1 && stage<=3 &&
    supportRaisedPass && stage==raisedDriveStage+1 && priorPeak<155 && millis()-supportEnded>=10000);
  if(matchedOnly)matchedSupportPass=false;
  if(!glass && !expanded && !matchedOnly){supportRaisedPass=false;raisedDriveStage=0;raisedDrivePeak=0;}
  // Loaded X produced 73 counts at 0.159 V; 0.10 V leaves travel margin.
  const int capMv=matchedOnly?100:expanded?(stage==1?650:stage==2?750:900):shallowStage?160:glass?100:300;
  // The center trial measured +33; allow four raw counts of sensor noise.
  const int travelCap=matchedOnly?37:expanded?185:shallowStage?37:56;
  const int minimumHold=matchedOnly?9:expanded?max(35,priorPeak+5):12;
  const float pwmCenter=expanded?capMv*.001f:.5f;
  const unsigned rampMs=matchedOnly?1000:expanded?2400:shallowStage?1600:glass?1000:1500;
  // Same timing as the 2593-to-2632 matched wrist approach.
  const unsigned plateauMs=matchedOnly?39*40+450:550;
  int raw=start,peak=0,rebound=-1,mv=0;
  unsigned held=0,elapsed=0;
  bool achieved=false;
  const char *why="precheck";
  struct Row{unsigned ms;int raw,mv;};Row trace[128];unsigned n=0;
  auto wristSafe=[&](){
    const int lt=wristByte(11,REG_TEMP),rt=wristByte(12,REG_TEMP);
    return lt>0 && rt>0 && lt<=50 && rt<=50 && swappedWristOK(l,r);
  };
  int second=sampleAxis(38);
  if((!matchedOnly || (!glass && !expanded && !shallowStage)) && stageReady && (!shallowStage || glass) && pose && start>=0 && second>=0 && abs(swappedLiftPosition(second)-origin)<=4 &&
     origin>=8 && origin+travelCap<=3450 && wristSafe() && digitalRead(16)==LOW &&
     digitalRead(21)==LOW && digitalRead(31)==LOW && !Serial.available()){
    swappedMcp.voltage_power_supply=12.f;swappedMcp.voltage_limit=2.f*pwmCenter;
    if(swappedMcp.initialized || swappedMcp.init()){
      swappedMcp.enable();const unsigned begun=millis();
      unsigned last=begun,stable=0;
      int previous=origin,lo=0,hi=0,earlyMv=0;
      unsigned earlyMs=0;
      while(true){
        elapsed=millis()-begun;raw=sampleAxis(38);
        if(n<128 && (!n || elapsed-trace[n-1].ms>=(expanded?45u:30u)))trace[n++]={elapsed,raw,mv};
        if(raw<0){why="encoder lost";break;}
        if(Serial.available()){why="serial stop";break;}
        const int pos=swappedLiftPosition(raw),travel=pos-origin;
        peak=max(peak,travel);
        if(pos<8 || pos>3450 || travel>=travelCap){why="travel stop";break;}
        if(travel< -7){why="direction stop";break;}
        const unsigned now=millis();
        if(now-last>=16){
          if(abs(pos-previous)>8){why="speed stop";break;}
          if(!wristSafe()){why="wrist stop";break;}
          previous=pos;last=millis();
        }
        if(elapsed>=rampMs && elapsed<rampMs+plateauMs && travel>=minimumHold){
          if(!stable){stable=now;lo=hi=travel;}
          lo=min(lo,travel);hi=max(hi,travel);
          if(hi-lo>8){stable=now;lo=hi=travel;}
          held=max(held,now-stable);
          if(held>=200)achieved=true;
        }else stable=0;
        if(elapsed>=2*rampMs+plateauMs){why=achieved?"held":"no stable hold";break;}
        // Reaching 3.4 degrees starts a taper early; the independent
        // hard limit is 185 counts (4.1 degrees).
        if(expanded && travel>=155 && !earlyMs){earlyMs=elapsed;earlyMv=mv;}
        if(earlyMs && elapsed-earlyMs>=rampMs){why="target reached";break;}
        const unsigned phase=elapsed<rampMs?elapsed:elapsed<rampMs+plateauMs?rampMs:2*rampMs+plateauMs-elapsed;
        mv=int(capMv*phase/rampMs);
        if(earlyMs)mv=min(mv,int(earlyMv*(rampMs-(elapsed-earlyMs))/rampMs));
        swappedDrive(raw,mv*.001f,pwmCenter);delay(2);
      }
      swappedMcp.disable();supportEnded=millis();delay(250);rebound=sampleAxis(38);
      const bool clean=!glass && !strcmp(why,"held") && digitalRead(16)==LOW && rebound>=0 &&
        swappedLiftPosition(rebound)>=8 && abs(swappedLiftPosition(rebound)-origin)<travelCap && wristSafe();
      if(clean && matchedOnly)matchedSupportPass=true;
      if(clean && !expanded && !matchedOnly){supportRaisedPass=true;raisedDrivePeak=peak;}
      if(expanded){
        if(clean){raisedDriveStage=stage;raisedDrivePeak=peak;}
        else {raisedDriveStage=0;supportRaisedPass=false;}
      }
    }else why="driver init failed";
  }
  Serial.printf("A1 support %s start %d end %d peak %d held_ms %u elapsed_ms %u rebound %d enable %d raised_pass %d samples %u\n",
    why,start,raw,peak,held,elapsed,rebound,digitalRead(16),int(matchedOnly?matchedSupportPass:supportRaisedPass),n);
  if(expanded)Serial.printf("A1 raised stage %d earned %d peak %d cap_mv %d\n",stage,raisedDriveStage,peak,capMv);
  for(unsigned i=0;i<n;i++)Serial.printf("A1 support sample %u %d %d\n",trace[i].ms,trace[i].raw,trace[i].mv);
  Serial.println("end A1");
}
