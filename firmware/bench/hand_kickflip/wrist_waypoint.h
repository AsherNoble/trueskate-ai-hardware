#include "wrist_waypoint_frame.h"

void wristWaypoint() {
  int x=0,y=0;
  const bool complete=readWristWaypoint(x,y);
  const int a=readPos(11),b=readPos(12);
  int l=a,r=b;
  const char *result="precheck";
  if(complete &&
     abs(x-a)<=36 && abs(y-b)<=36 && wristInLimits(11,a,x) && wristInLimits(12,b,y) &&
     wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
     wristLoadOk(11) && wristLoadOk(12) && wristGoals(a,b)){
    wristTorque(1);
    if(wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1){
      const int span=max(abs(x-a),abs(y-b));
      // One encoder count per 40 ms along the larger component. A slow
      // bus read never accumulates missed ticks into a larger goal jump.
      constexpr unsigned stepMs=40;
      const unsigned begun=millis();
      unsigned last=begun,lastGoal=begun;
      int oldL=a,oldR=b,step=0,goalL=a,goalR=b;
      result="timeout";
      while(millis()-begun<2800u+span*stepMs){
        delay(20);l=readPos(11);r=readPos(12);
        if(l<min(a,x)-4 || l>max(a,x)+4 || r<min(b,y)-4 || r>max(b,y)+4 ||
           !wristLoadOk(11) || !wristLoadOk(12)){result="position/load stop";break;}
        if(Serial.available()){result="serial stop";break;}
        if(millis()-last>=100){
          if(abs(l-oldL)>7 || abs(r-oldR)>7){result="speed stop";break;}
          last=millis();oldL=l;oldR=r;
        }
        if(step==span && abs(l-x)<=2 && abs(r-y)<=2){result="arrived";break;}
        if(step<span && millis()-lastGoal>=stepMs && abs(goalL-l)<=12 && abs(goalR-r)<=12){
          ++step;
          goalL=a+(x-a)*step/span;
          goalR=b+(y-b)*step/span;
          if(!wristGoals(goalL,goalR)){result="goal readback";break;}
          lastGoal=millis();
        }
      }
    }
  }
  wristTorque(0);
  Serial.printf("way %s start %d %d end %d %d torque %d %d\n",result,a,b,l,r,wristByte(11,REG_TORQUE),wristByte(12,REG_TORQUE));
}
