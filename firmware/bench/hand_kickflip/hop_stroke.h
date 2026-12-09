#pragma once
#include "hop_quick_profile.h"
// Include after demo_stroke.h. H<tail L> <tail R> <end L> <end R> <clear L> <clear R> LF.
// F accepts the same frame and uses the quick profile.
// Start already at calibrated tail. Only the surface sweep uses the faster limit.
static bool writeLimitedWristGoals(DemoPoint goal,unsigned speed,unsigned ceiling) {
  if(speed<1 || speed>ceiling || ceiling>240) return false;
  uint8_t p[]={REG_GOAL,6,11,uint8_t(goal.left),uint8_t(goal.left>>8),0,0,uint8_t(speed),0,
                          12,uint8_t(goal.right),uint8_t(goal.right>>8),0,0,uint8_t(speed),0};
  sendPacket(254,INST_SYNC_WRITE,p,sizeof(p));
  for(int side=0;side<2;++side) {
    uint8_t raw[6];bool matched=false;
    for(int i=0;i<3 && !matched;++i) {
      delay(2);
      matched=readRegs(11+side,REG_GOAL,6,raw)==6 && !memcmp(raw,p+3+side*7,6);
    }
    if(!matched) return false;
  }
  return true;
}

static bool writeHopGoals(DemoPoint goal,unsigned speed) {return writeLimitedWristGoals(goal,speed,120);}

static bool hopPointAllowed(DemoPoint start,DemoPoint target) {
  return target.left>=2560 && target.left<=2781 && target.right>=2401 && target.right<=2725 &&
    wristInLimits(11,start.left,target.left) && wristInLimits(12,start.right,target.right);
}

enum class HopEndpoint { immediate, settle, trim, pairedClear, soloClear, crossing };

static bool atAlternateClear(HopEndpoint mode,DemoPoint target,DemoPoint measured) {
  // XR2 released both pointers at this second measured pose on the same rig.
  if(mode==HopEndpoint::soloClear && target.left==2648 && target.right==2602)
    return abs(measured.left-2654)<=2 && abs(measured.right-2595)<=2;
  return mode==HopEndpoint::pairedClear && target.left==2654 && target.right==2600 &&
         abs(measured.left-2656)<=2 && abs(measured.right-2595)<=2;
}

static bool atHopEndpoint(HopEndpoint mode,DemoPoint target,DemoPoint measured) {
  return (abs(measured.left-target.left)<=4 && abs(measured.right-target.right)<=4) ||
         atAlternateClear(mode,target,measured);
}

static int hopTrim(int delta,int error,int trim) {
  if(abs(error)<=4 || abs(error)>8 || delta*error<=0 || abs(trim)>=4) return trim;
  return trim+(error>0?1:-1);
}

// Keep the previous crossing as the coast limit for each reversing axis.
struct HopReversal {
  DemoPoint crossing;
  int leftDirection,rightDirection;
  bool allows(DemoPoint p) const {
    return leftDirection*(p.left-crossing.left)<=4 && rightDirection*(p.right-crossing.right)<=4;
  }
};

static const char *hopSweep(DemoPoint start,DemoPoint end,DemoPoint &measured,bool quick=false,HopEndpoint endpoint=HopEndpoint::immediate,const HopReversal *reversal=nullptr,bool (*temperatureOK)()=nullptr) {
  const bool allowTrim=endpoint==HopEndpoint::trim || endpoint==HopEndpoint::pairedClear || endpoint==HopEndpoint::soloClear;
  const int dl=end.left-start.left,dr=end.right-start.right;
  const unsigned length=max(abs(dl),abs(dr));
  // A constant acceleration from rest reaches 2*length/duration. Stretch
  // longer strokes so instantaneous goal velocity remains <=120 counts/s.
  const HopQuickProfile quickProfile(length);
  const unsigned duration=quick ? quickProfile.duration : max(800u,(2000*length+119)/120);
  const unsigned startMs=millis();
  unsigned speedMs=startMs;
  DemoPoint speedSample=start,sent=start;
  unsigned stableSince=startMs;
  DemoPoint stablePoint=start;
  bool settling=false;
  unsigned lastTrim=0;
  DemoPoint trim={0,0};
  int peakL=0,peakR=0;
  for(;;) {
    const unsigned now=millis(),t=min(now-startMs,duration);
    measured={readPos(11),readPos(12)};
    if(temperatureOK && !temperatureOK())return "temperature stop";
    if(reversal && !reversal->allows(measured)) return "coast stop";
    if(Serial.available()) return "serial stop";
    if(!wristLoadOk(11) || !wristLoadOk(12)) return "load stop";
    int progL=(dl<0?-1:1)*(measured.left-start.left);
    int progR=(dr<0?-1:1)*(measured.right-start.right);
    if(measured.left<min(start.left,end.left)-4 || measured.left>max(start.left,end.left)+4 ||
       measured.right<min(start.right,end.right)-4 || measured.right>max(start.right,end.right)+4 ||
       progL<peakL-4 || progR<peakR-4) return "direction/travel stop";
    peakL=max(peakL,progL);peakR=max(peakR,progR);
    if(now-speedMs>=80) {
      const unsigned allowed=(120*(now-speedMs)+999)/1000+2; // encoder quantization
      if(unsigned(abs(measured.left-speedSample.left))>allowed ||
         unsigned(abs(measured.right-speedSample.right))>allowed) return "speed stop";
      speedMs=now;speedSample=measured;
    }
    const long den=long(duration)*duration;
    const long square=long(t)*t;
    DemoPoint goal={start.left+int(long(dl)*square/den),start.right+int(long(dr)*square/den)};
    if(quick) goal={start.left+quickProfile.offset(dl,t),start.right+quickProfile.offset(dr,t)};
    if(t==duration && allowTrim && now-startMs-duration>=100) {
      // At low speed the wrist can stop 5-6 counts short. Only advance the
      // drive goal through the existing four-count guarded endpoint envelope.
      if(!atAlternateClear(endpoint,end,measured) && now-lastTrim>=80) {
        trim={hopTrim(dl,end.left-measured.left,trim.left),
              hopTrim(dr,end.right-measured.right,trim.right)};
        lastTrim=now;
      }
      goal={end.left+trim.left,end.right+trim.right};
      if(!hopPointAllowed(measured,goal)) return "trim range";
    }
    if(abs(measured.left-sent.left)>16 || abs(measured.right-sent.right)>16) return "tracking stop";
    // The compact trajectory has six counts of observed servo deadband.
    // End the approach on feedback from both axes and require real travel.
    if(endpoint==HopEndpoint::crossing && max(progL,progR)>=6 &&
       abs(measured.left-end.left)<=6 && abs(measured.right-end.right)<=6)
      return "surface crossed";
    if(goal.left!=sent.left || goal.right!=sent.right) {
      const unsigned speed=(trim.left || trim.right) ? 16u : quick ? quickProfile.speed(t) : max(1u,unsigned((2000L*length*t+den-1)/den));
      if(!writeHopGoals(goal,speed)) return "goal readback";
      sent=goal;
    }
    if(t==duration) {
      if(endpoint==HopEndpoint::immediate) return "sweep complete";
      if(endpoint==HopEndpoint::crossing && now-startMs-duration>=400) return "crossing timeout";
      // The last encoder sample precedes the final goal write. Keep the sweep
      // guards active while the shaft catches up, before reversing for lift.
      if(now-startMs-duration>=(allowTrim?650u:400u)) return "sweep settle timeout";
      if(endpoint==HopEndpoint::crossing || !atHopEndpoint(endpoint,end,measured)) {
        settling=false;
      } else if(!settling || abs(measured.left-stablePoint.left)>1 ||
                            abs(measured.right-stablePoint.right)>1) {
        settling=true;
        stablePoint=measured;
        stableSince=now;
      } else if(now-stableSince>=60) {
        return "sweep complete";
      }
    }
    delay(10);
  }
}

// Divide a long release into adjacent collinear legs under the established
// slow primitive's 36-count limit. Do not make another move after a fault.
static const char *hopLift(DemoPoint lift,DemoPoint &measured) {
  for(unsigned leg=0;leg<12;++leg) {
    const int dl=lift.left-measured.left, dr=lift.right-measured.right;
    const int distance=max(abs(dl),abs(dr));
    if(distance<=4) return "released";
    const int step=min(32,distance);
    DemoPoint next={measured.left+dl*step/distance,measured.right+dr*step/distance};
    const char *why="lift";
    DemoPoint was=measured;
    const DemoResult result=runDemoSegment(next,measured,why);
    if(result==DemoResult::fault) return why;
    if(result==DemoResult::timeout && max(abs(measured.left-was.left),abs(measured.right-was.right))<3)
      return "lift timeout";
  }
  return "lift timeout";
}

static void hopStroke(bool quick) {
  DemoPoint p[3]={};
  const bool parsed=readDemoStroke(p);
  DemoPoint here={readPos(11),readPos(12)},land=here,finish={-1,-1};
  const int travel=max(abs(p[1].left-p[0].left),abs(p[1].right-p[0].right));
  const char *why="precheck", *release="skipped";
  if(parsed && abs(here.left-p[0].left)<=4 && abs(here.right-p[0].right)<=4 &&
     travel>=8 && travel<=100 && hopPointAllowed(here,here) && hopPointAllowed(here,p[0]) &&
     hopPointAllowed(here,p[1]) && hopPointAllowed(p[1],p[2]) &&
     wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
     wristLoadOk(11) && wristLoadOk(12) && !Serial.available() && wristGoals(here.left,here.right)) {
    wristTorque(1);
    if(wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1) {
      why=hopSweep(here,p[1],land,quick,quick?HopEndpoint::settle:HopEndpoint::immediate);
      if(!strcmp(why,"sweep complete")) {
        finish=land;
        // Immediately replace any outstanding fast goal with the measured
        // current position at the normal release speed, before stepping away.
        release=wristGoals(finish.left,finish.right)?hopLift(p[2],finish):"lift readback";
      }
    } else why="torque readback";
  }
  wristTorque(0);
  int l=readPos(11),r=readPos(12),tl=wristByte(11,REG_TORQUE),tr=wristByte(12,REG_TORQUE);
  Serial.printf("hop %s lift %s start %d %d sweep %d %d end %d %d torque %d %d\n",
                why,release,here.left,here.right,land.left,land.right,l,r,tl,tr);
}
