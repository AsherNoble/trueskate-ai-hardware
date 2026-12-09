#pragma once

// Positive, off-glass A1 test. This command has no effect on the staged
// .75/.90 qualifications or any screen-motion gate.
static void swappedBreakaway(bool follow=false){
  static bool ran=false;static unsigned disabledAt=0;
  const int l=readPos(11),r=readPos(12);
  const bool pose=(abs(l-2598)<=5 && abs(r-2607)<=5) || (abs(l-2631)<=4 && abs(r-2637)<=4);
  auto wristSafe=[&](){
    int lt=wristByte(11,REG_TEMP),rt=wristByte(12,REG_TEMP);
    return lt>0 && lt<=50 && rt>0 && rt<=50 && swappedWristOK(l,r);
  };
  int raw=-1,origin=0,rebound=-1,peak=0,mv=0,maxMv=0,trigger=-1,restSamples[7];
  const int travelCap=follow?136:75;
  int onset=-1,progress=0;const char *taperReason="tapered";
  unsigned elapsed=0;const char *why="precheck";
  struct Row{unsigned ms;int raw,mv;};Row trace[128];unsigned n=0;
  bool ready=pose && (!ran || millis()-disabledAt>=10000) && wristSafe() &&
    digitalRead(16)==LOW && digitalRead(21)==LOW && digitalRead(31)==LOW && !Serial.available();
  if(ready){
    // A median filters encoder jitter without suppressing the live speed trip.
    for(int i=0;i<7;++i){
      raw=sampleAxis(38);if(raw<0 || Serial.available()){ready=false;break;}
      int p=swappedLiftPosition(raw),j=i;
      while(j && restSamples[j-1]>p){restSamples[j]=restSamples[j-1];--j;}
      restSamples[j]=p;delay(4);
    }
    if(ready){
      origin=restSamples[3];ready=restSamples[6]-restSamples[0]<=8 && origin>=15 &&
        origin+travelCap<=3450 && wristSafe() && !Serial.available();
    }
  }
  if(ready){
    swappedMcp.voltage_power_supply=12.f;swappedMcp.voltage_limit=1.30f;
    if(swappedMcp.initialized || swappedMcp.init()){
      swappedMcp.enable();
      const unsigned start=millis();unsigned previousAt=start,taperAt=0,aboveAt=0;
      int previous=origin,taperMv=0,rateRaw=0;
      unsigned rateAt=start,progressAt=start,followAt=0,driveAt=start;
      float rate=0.f,followMv=0.f;
      for(;;){
        elapsed=millis()-start;raw=sampleAxis(38);
        if(n<128 && (!n || elapsed-trace[n-1].ms>=(follow?24u:8u)))trace[n++]={elapsed,raw,mv};
        if(raw<0){why="encoder lost";break;}
        if(Serial.available()){why="serial stop";break;}
        const int p=swappedLiftPosition(raw),travel=p-origin;
        peak=max(peak,travel);
        if(p<8 || p>3450 || travel>=travelCap){why="travel stop";break;}
        if(travel< -7 || (!taperAt && peak-travel>12)){why="direction stop";break;}
        unsigned now=millis();
        if(now-previousAt>=16){
          if(abs(p-previous)>8){why="speed stop";break;}
          if(!wristSafe()){why="wrist stop";break;}
          previous=p;previousAt=millis();
        }
        if(now-rateAt>=32){
          const float measured=(travel-rateRaw)*1000.f/(now-rateAt);
          rate=.5f*rate+.5f*measured;rateRaw=travel;rateAt=now;
        }
        if(!taperAt && !followAt){
          if(travel>=18){if(!aboveAt)aboveAt=now;}else aboveAt=0;
          if((aboveAt && now-aboveAt>=8) || travel>=26 || elapsed>=350){
            if(peak<9){why="no response";break;}
            onset=travel;
            if(follow && travel>=18){
              followAt=now;progressAt=now;progress=travel;followMv=mv;driveAt=now;
            }else{taperAt=now;taperMv=mv;trigger=travel;}
          }
        }
        if(followAt && !taperAt){
          if(travel>=progress+5){progress=travel;progressAt=now;}
          if(travel>=120 || (travel>=105 && travel+max(0.f,rate)*.08f>=120.f))taperReason="target";
          else if(now-progressAt>=260)taperReason="no progress";
          else if(now-followAt>=1650)taperReason="time limit";
          if(strcmp(taperReason,"tapered")){taperAt=now;taperMv=mv;trigger=travel;}
          else{
            // Keep breakaway support; add torque only while movement is
            // slower than 120 counts/s. No queued reference after a stall.
            const float fraction=constrain((120.f-rate)/110.f,0.f,1.f);
            followMv=min(650.f,followMv+.55f*min(20u,now-driveAt)*fraction);
            driveAt=now;mv=int(followMv);
          }
        }
        if(taperAt){
          const unsigned duration=follow?850:600,t=now-taperAt;
          if(t>=duration){why=taperReason;break;}
          mv=int(taperMv*(duration-t)/duration);
        }else if(!followAt)mv=int(min(650u,elapsed*650u/220u));
        maxMv=max(maxMv,mv);swappedDrive(raw,mv*.001f,.65f);delay(2);
      }
      swappedMcp.disable();disabledAt=millis();ran=true;delay(250);rebound=sampleAxis(38);
    }else why="driver init failed";
  }
  Serial.printf("A1 breakaway %s rest_offset %d end %d peak %d taper_at_counts %d peak_mv %d rebound %d elapsed_ms %u enable %d samples %u\n",
    why,origin,raw,peak,trigger,maxMv,rebound,elapsed,digitalRead(16),n);
  if(follow)Serial.printf("A1 follow onset %d progress %d taper %s\n",onset,progress,taperReason);
  for(unsigned i=0;i<n;i++)Serial.printf("A1 breakaway sample %u %d %d\n",trace[i].ms,trace[i].raw,trace[i].mv);
  Serial.println("end A1");
}
