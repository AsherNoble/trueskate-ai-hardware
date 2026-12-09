#pragma once

// AS5048 wraps at 16384. The measured manual window crosses zero.
static int indexUnwrapped(int raw){ return raw>=8192?raw-16384:raw; }
static bool indexWristSafe(int l,int r){
  return abs(readPos(11)-l)<=3 && abs(readPos(12)-r)<=3 &&
    wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
    wristLoadOk(11) && wristLoadOk(12);
}
static bool indexRaisedPass=false,indexStrongPass=false;
static void indexSplayHold(bool nearGlass,bool breakaway=false){
  const int l=readPos(11),r=readPos(12),start=sampleAxis(38);
  const int origin=indexUnwrapped(start);
  const char *why="precheck";
  int raw=start,peak=0,rebound=-1;
  unsigned elapsed=0,held=0;
  struct Sample { unsigned elapsed; int raw,mv; };
  Sample trace[88]; unsigned count=0;
  bool &qualified=breakaway?indexStrongPass:indexRaisedPass;
  const bool pose=nearGlass ? (qualified && abs(l-2669)<=4 && abs(r-2611)<=4)
                            : (abs(l-2593)<=8 && abs(r-2603)<=8);
  if(!nearGlass)qualified=false;
  if(pose && indexWristSafe(l,r) &&
     start>=0 && start<16384 && origin-205>=-939 && origin+36<=145 &&
     digitalRead(21)==LOW && !Serial.available()){
    indexSplay.voltage_power_supply=12.f;
    indexSplay.voltage_limit=1.f;
    if(indexSplay.initialized || indexSplay.init()){
      indexSplay.enable();
      const unsigned begun=millis();
      unsigned checked=begun,stable=0;
      int previous=origin;
      why="timeout";
      while((elapsed=millis()-begun)<4200){
        raw=sampleAxis(38);
        if(raw<0 || raw>=16384){why="encoder lost";break;}
        if(Serial.available()){why="serial stop";break;}
        const int current=indexUnwrapped(raw),travel=origin-current;
        peak=max(peak,abs(travel));
        if(current< -939 || current>145 || peak>=205){why="travel stop";break;}
        if(travel< -36){why="direction stop";break;}
        if(millis()-checked>=60){
          if(abs(current-previous)>54){why="speed stop";break;}
          if(!indexWristSafe(l,r)){why="wrist stop";break;}
          previous=current;checked=millis();
        }
        if(elapsed>=1900 && travel<23){why="stall";break;}
        if(travel>=170 && travel<=193){
          if(!stable)stable=millis();
          held=millis()-stable;
          if(held>=250){why="held";break;}
        }else{stable=0;held=0;}
        const float target=min(4.f,0.0015f*elapsed);
        const float error=travel*(360.f/16384.f)-target;
        // The first raised trial moved 0.35 degrees at 0.25 V. This separate
        // separately qualified profile builds more drive at the same target ramp rate.
        const float effort=breakaway ? constrain(0.22f*error-0.18f*(target/4.f),-0.50f,0.50f)
                                    : constrain(0.10f*error,-0.30f,0.30f);
        const float angle=-raw*(11.f*_2PI/16384.f)-0.4644f;
        const float a=effort*sinf(angle),b=-effort*cosf(angle);
        indexSplay.setPwm(.5f+a,.5f-.5f*a+.8660254f*b,.5f-.5f*a-.8660254f*b);
        if(count<88 && (!count || elapsed-trace[count-1].elapsed>=50))trace[count++]={elapsed,raw,int(effort*1000)};
        delay(2);
      }
      indexSplay.disable();
      delay(300);rebound=sampleAxis(38);
      if(!nearGlass && !strcmp(why,"held") && digitalRead(21)==LOW && rebound>=0 && rebound<16384 &&
         indexUnwrapped(rebound)>=-939 && indexUnwrapped(rebound)<=145 && indexWristSafe(l,r))qualified=true;
    }else why="driver init failed";
  }
  Serial.printf("index splay %s start %d end %d peak_counts %d held_ms %u elapsed_ms %u rebound %d enable %d raised_pass %d samples %u\n",
    why,start,raw,peak,held,elapsed,rebound,digitalRead(21),int(qualified),count);
  for(unsigned i=0;i<count;++i)Serial.printf("splay sample %u %d %d\n",trace[i].elapsed,trace[i].raw,trace[i].mv);
  Serial.println("end splay");
}
