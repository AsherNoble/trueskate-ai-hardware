#pragma once

// [ and ] test decreasing/increasing A2 at the raised wrist pose. The
// corresponding { or } is admitted near glass only after its sign passes.
static bool pipSignQualified[2]={false,false};
static bool pipThreeDegreeQualified[2]={false,false};
static int pipRaw(){
  mux0.getSensorAngle();
  return mux0.lastRaw();
}
static int pipOffset(int raw,int origin){return (raw-origin+6144)%4096-2048;}

// Independent, low-torque contact identification. A fixed 0.13 Vq plateau is
// below the 0.14–0.22 Vq recorded near the travel stop in the 3-degree trial.
static bool pipSupportQualified[2]={false,false};
struct PipSupport {
  unsigned stableSince=0,best=0;
  int anchor=0;
  static float volts(unsigned ms){
    const float ramp=ms<270?ms/270.f:ms<=650?1.f:max(0.f,(825.f-ms)/175.f);
    return 0.13f*ramp*ramp*(3.f-2.f*ramp);
  }
  void observe(unsigned ms,int displacement){
    if(ms<270 || ms>650)return;
    if(displacement<10 || displacement>36){stableSince=0;return;}
    if(!stableSince || abs(displacement-anchor)>6){stableSince=ms;anchor=displacement;}
    best=max(best,ms-stableSince);
  }
};

static void middlePipHold(int sign,bool nearGlass,bool threeDegrees=false,bool support=false){
  const int l=readPos(11),r=readPos(12),origin=pipRaw(),slot=sign>0?1:0;
  bool &qualified=support?pipSupportQualified[slot]:threeDegrees?pipThreeDegreeQualified[slot]:pipSignQualified[slot];
  if(threeDegrees && !nearGlass)qualified=false;
  const bool center=abs(l-2722)<=3 && abs(r-2596)<=3;
  const bool edge=abs(l-2628)<=8 && abs(r-2611)<=8;
  const bool diagnosticPose=threeDegrees?(center || edge):(abs(l-2773)<=5 && abs(r-2655)<=5);
  const bool poseOK=nearGlass ? diagnosticPose && qualified
                              : (abs(l-2593)<=8 && abs(r-2603)<=8);
  const float goalDegrees=threeDegrees?3.f:4.f;
  const int lowBand=threeDegrees?29:37,highBand=threeDegrees?39:50;
  const int travelStop=threeDegrees?42:51;
  bool ready=poseOK && origin>=2950 && origin<=3090 && digitalRead(17)==LOW &&
    wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
    wristLoadOk(11) && wristLoadOk(12) && !Serial.available();
  int raw=origin,mv=0,peak=0,rebound=origin;
  unsigned elapsed=0,held=0;
  const char *why="precheck";
  struct Row{unsigned ms;int raw,mv;};
  Row rows[80];unsigned n=0;
  if(ready){
    if(!nearGlass)qualified=false;
    pipMiddle.voltage_power_supply=12.f;
    pipMiddle.voltage_limit=1.30f;
    if(pipMiddle.initialized || pipMiddle.init()){
      pipMiddle.enable();
      const unsigned begun=millis();
      unsigned last=begun,stable=0;
      int prev=origin,velocityRaw=origin;
      unsigned velocityAt=begun;
      float velocity=0.f;
      PipSupport supportTrace;
      why="timeout";
      while((elapsed=millis()-begun)<850){
        raw=pipRaw();
        if(raw<0){why="encoder lost";break;}
        if(Serial.available()){why="serial stop";break;}
        const int delta=pipOffset(raw,origin),advance=sign*delta;
        peak=max(peak,abs(delta));
        if(peak>=travelStop){why="travel stop";break;}
        if(advance< -9){why="direction stop";break;}
        const unsigned now=millis();
        if(now-last>=60){
          if(threeDegrees && (abs(readPos(11)-l)>3 || abs(readPos(12)-r)>3 ||
               wristByte(11,REG_TORQUE)!=0 || wristByte(12,REG_TORQUE)!=0 ||
               !wristLoadOk(11) || !wristLoadOk(12))){why="wrist stop";break;}
          if(abs(pipOffset(raw,prev))>13){why="speed stop";break;}
          prev=raw;last=now;
        }
        if(elapsed>=500 && (!support || elapsed<=650) && advance<3){why="stall";break;}
        if(support){
          supportTrace.observe(elapsed,advance);held=supportTrace.best;
          if(elapsed>=825){why=held>=250?"held":"unstable";break;}
        }else if(advance>=lowBand && advance<=highBand){
          if(!stable)stable=now;
          held=now-stable;
          if(held>=250){why="held";break;}
        }else{stable=0;held=0;}
        // Each previous sign approached the 13-count/60 ms speed cutoff.
        // Advance at 95 counts/s, with at most six counts of forward error.
        const float degreesPerCount=360.f/4096.f;
        const float target=min(min(goalDegrees,elapsed*(0.095f*degreesPerCount)),
                               max(0.f,(advance+6)*degreesPerCount));
        if(now-velocityAt>=25){
          const float instantaneous=sign*pipOffset(raw,velocityRaw)*1000.f/(now-velocityAt);
          velocity=0.65f*velocity+0.35f*instantaneous;
          velocityAt=now;velocityRaw=raw;
        }
        const float desiredSpeed=target<goalDegrees?95.f:0.f;
        const float damping=constrain(0.0015f*(velocity-desiredSpeed),0.f,0.18f);
        // Measured breakaway needed at most 0.29 V before the old speed
        // stops. Ramp the hold bias gradually and damp excess measured rate.
        const float q=support?sign*PipSupport::volts(elapsed):constrain(sign*(0.32f*target/4.f+0.28f*(target-advance*degreesPerCount)-damping),-0.65f,0.65f);
        const float angle=-raw*(7.f*_2PI/4096.f)-3.0296f;
        const float alpha=q*sinf(angle),beta=-q*cosf(angle);
        pipMiddle.setPwm(0.65f+alpha,0.65f-0.5f*alpha+0.8660254f*beta,
                          0.65f-0.5f*alpha-0.8660254f*beta);
        mv=int(q*1000);
        if(n<80 && (!n || elapsed-rows[n-1].ms>=12))rows[n++]={elapsed,raw,mv};
        delay(2);
      }
      pipMiddle.disable();
      delay(350);
      rebound=pipRaw();
      if(!nearGlass && !strcmp(why,"held") && digitalRead(17)==LOW &&
          rebound>=0 && abs(pipOffset(rebound,origin))<=23)qualified=true;
    }else why="driver init failed";
  }
  Serial.printf("pip hold %s sign %d raised_pass %d start %d end %d peak_counts %d held_ms %u elapsed_ms %u rebound %d enable %d samples %u\n",
    why,sign,int(qualified),origin,raw,peak,held,elapsed,rebound,digitalRead(17),n);
  for(unsigned i=0;i<n;++i)Serial.printf("pip sample %u %d %d\n",rows[i].ms,rows[i].raw,rows[i].mv);
  Serial.println("end pip");
}
