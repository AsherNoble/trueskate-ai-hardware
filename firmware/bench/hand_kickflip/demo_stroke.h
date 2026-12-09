#pragma once

// Requires the bench wrist helpers and wrist_waypoint_frame.h above this include.
// S<touch L> <touch R> <sweep L> <sweep R> <lift L> <lift R> LF.
struct DemoPoint { int left, right; };

template <unsigned N>
static bool readDemoStroke(DemoPoint (&points)[N]) {
  char line[16*N];
  unsigned n=0;
  bool valid=true;
  const unsigned started=millis();
  while (millis()-started<150) {
    int c=Serial.read();
    if (c<0) continue;
    if (c=='\n') {
      if (!valid) return false;
      line[n]=0;
      char *p=line;
      int fields[2*N];
      for (unsigned i=0;i<2*N;++i) {
        while (*p==' ' || *p=='\t' || *p=='\r') ++p;
        if (*p<'0' || *p>'9') return false;
        int v=0;
        while (*p>='0' && *p<='9') {
          v=10*v+(*p++-'0');
          if (v>4095) return false;
        }
        fields[i]=v;
      }
      while (*p==' ' || *p=='\t' || *p=='\r') ++p;
      if (*p) return false;
      for(unsigned i=0;i<N;++i) points[i]={fields[2*i],fields[2*i+1]};
      return true;
    }
    if(n+1>=sizeof(line) || c==0) valid=false;
    else line[n++]=static_cast<char>(c);
  }
  discardWaypointTail=true;
  return false;
}

static bool demoSegmentAllowed(DemoPoint a,DemoPoint b) {
  return a.left>=2560 && a.left<=2781 && a.right>=2401 && a.right<=2725 &&
         b.left>=2560 && b.left<=2781 && b.right>=2401 && b.right<=2725 &&
         abs(a.left-b.left)<=36 && abs(a.right-b.right)<=36 &&
         wristInLimits(11,a.left,b.left) && wristInLimits(12,a.right,b.right);
}

enum class DemoResult { reached, timeout, fault };

static DemoResult runDemoSegment(DemoPoint target, DemoPoint &measured, const char *&why) {
  const DemoPoint start=measured;
  if (!demoSegmentAllowed(start,target)) { why="range";return DemoResult::fault; }
  const int dl=target.left-start.left, dr=target.right-start.right;
  const int travel=max(abs(dl),abs(dr));
  if(!travel) return DemoResult::reached;
  // Integer interpolation keeps both axes on the same segment and bounds each
  // axis to 16 counts/s. The final dwell covers the measured servo deadband.
  const unsigned begin=millis(), rampMs=(unsigned(travel)*1000+15)/16;
  unsigned lastSpeed=begin;
  DemoPoint speedSample=start, sent=start;
  for (;;) {
    const unsigned now=millis(),elapsed=now-begin;
    measured={readPos(11),readPos(12)};
    if(Serial.available()) {why="serial stop";return DemoResult::fault;}
    if(measured.left<min(start.left,target.left)-4 || measured.left>max(start.left,target.left)+4 ||
       measured.right<min(start.right,target.right)-4 || measured.right>max(start.right,target.right)+4 ||
       !wristLoadOk(11) || !wristLoadOk(12)) {why="position/load stop";return DemoResult::fault;}
    if(now-lastSpeed>=100) {
      if(abs(measured.left-speedSample.left)>7 || abs(measured.right-speedSample.right)>7) {
        why="speed stop";return DemoResult::fault;
      }
      speedSample=measured;lastSpeed=now;
    }
    const unsigned pos=elapsed<rampMs?elapsed:rampMs;
    DemoPoint goal={start.left+int(long(dl)*long(pos)/long(rampMs)),
                    start.right+int(long(dr)*long(pos)/long(rampMs))};
    if(goal.left!=sent.left || goal.right!=sent.right) {
      if(!wristGoals(goal.left,goal.right)) {why="goal readback";return DemoResult::fault;}
      sent=goal;
    }
    if(elapsed>=rampMs && abs(measured.left-target.left)<=4 && abs(measured.right-target.right)<=4)
      return DemoResult::reached;
    if(elapsed>=rampMs+650) {why="settle timeout";return DemoResult::timeout;}
    delay(10);
  }
}

static void demoStroke() {
  DemoPoint points[3]={}, ends[3]={{-1,-1},{-1,-1},{-1,-1}};
  const bool complete=readDemoStroke(points);
  DemoPoint measured={readPos(11),readPos(12)};
  bool ok=complete && wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
          wristLoadOk(11) && wristLoadOk(12);
  DemoPoint previous=measured;
  for(int i=0;ok && i<3;++i) {ok=demoSegmentAllowed(previous,points[i]);previous=points[i];}
  const char *why="precheck";
  if(ok && !Serial.available() && wristGoals(measured.left,measured.right)) {
    wristTorque(1);
    ok=wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1;
    why=ok?"complete":"torque readback";
    for(int i=0;ok && i<3;++i) {
      const DemoResult outcome=runDemoSegment(points[i],measured,why);
      ends[i]=measured;
      if(outcome==DemoResult::fault) break;
      if(outcome==DemoResult::timeout && i==0) i=1; // Missed touchdown: skip sweep, lift.
    }
  }
  wristTorque(0);
  const int l=readPos(11),r=readPos(12), tl=wristByte(11,REG_TORQUE),tr=wristByte(12,REG_TORQUE);
  Serial.printf("demo %s touch %d %d sweep %d %d lift %d %d end %d %d torque %d %d\n",
                why,ends[0].left,ends[0].right,ends[1].left,ends[1].right,
                ends[2].left,ends[2].right,l,r,tl,tr);
}
