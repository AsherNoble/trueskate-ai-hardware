#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
using std::min;
using std::max;
using std::abs;

static unsigned tick;
static bool torque, jam, jammed, trimWritten, discardWaypointTail;
static int left, right, enables, rebases, releaseSimulation;
static unsigned rebasedAt;
static uint8_t regs[16];
constexpr int REG_GOAL=42, REG_TORQUE=40, INST_SYNC_WRITE=0x83;
unsigned millis(){return tick++;}
void delay(unsigned ms){tick+=ms;}
int readPos(int id){
  if(id==11 && rebases==2 && tick-rebasedAt>=(releaseSimulation==4?10u:50u) &&
     (releaseSimulation==4 || releaseSimulation==5)) return left+5;
  return id==11?left:right;
}
bool wristLoadOk(int){return !(releaseSimulation==2 && rebases==3 && left==2656 && right==2595); }
int wristByte(int,int){return torque;}
void wristTorque(int on){torque=on;if(on)++enables;}
bool wristInLimits(int id,int a,int b){
  int low=id==11?2560:2308, high=id==11?3050:2725;
  return a>=low && a<=high && b>=low && b<=high;
}
bool wristGoals(int l,int r){++rebases;rebasedAt=tick;return l==left && r==right;}
struct {
  std::string input,output;
  int available(){return !input.empty();}
  int read(){if(input.empty())return -1;int c=input[0];input.erase(0,1);return c;}
  template<class... Args>void printf(const char *fmt,Args... args){
    char buf[300];snprintf(buf,sizeof(buf),fmt,args...);output=buf;
  }
} Serial;
static int follow(int pos,int goal){
  if(goal>pos+6)return goal-6;
  if(goal<pos-6)return goal+6;
  return pos;
}
void sendPacket(int,int,uint8_t *p,int n){
  assert(torque && n==16);
  memcpy(regs,p,16);
  int gl=p[3]+256*p[4],gr=p[10]+256*p[11];
  unsigned speed=p[7];assert(speed>=1 && speed<=120 && p[14]==speed);
  if(gl>2711){assert(gl<=2715 && speed==16);trimWritten=true;}
  if(jam && gl>2711)jammed=true;
  if(!jammed){left=follow(left,gl);right=follow(right,gr);}
  else assert(gl>=2711);
  if(releaseSimulation>=1 && releaseSimulation<=3 && rebases==3 && gl<=2655 && gr>=2598) {
    left=releaseSimulation==3?2659:2656;right=2595;
  }
   // No pop, clear, or next contact after a jam.
}
int readRegs(int id,int,int n,uint8_t *out){memcpy(out,regs+(id==11?3:10),n);return n;}

#include "../bench/hand_kickflip/demo_stroke.h"
#include "../bench/hand_kickflip/hop_stroke.h"
#include "../bench/hand_kickflip/paired_wrist.h"

int main(){
  const char *frame="2654 2600 2711 2595 2671 2561 2654 2600 2711 2595 2699 2607\n";
  auto run=[&](const char *input,bool stuck=false,bool cross=false){
    left=2654;right=2600;tick=enables=rebases=0;torque=jammed=trimWritten=discardWaypointTail=false;
    jam=stuck;Serial.input=input;pairedWrist(cross);assert(!torque);return Serial.output;
  };
  assert(run(frame).find("paired complete stage 6")!=std::string::npos);
  assert(trimWritten && abs(left-2654)<=4 && abs(right-2600)<=4);
  assert(run(frame,true).find("sweep settle timeout stage 1")!=std::string::npos);
  assert(trimWritten && jammed);
  releaseSimulation=1;
  assert(run(frame).find("paired complete stage 6")!=std::string::npos);
  releaseSimulation=2;
  assert(run(frame).find("load stop stage 3")!=std::string::npos && rebases==3);
  releaseSimulation=3;
  assert(run(frame).find("sweep settle timeout stage 3")!=std::string::npos && rebases==3);
  releaseSimulation=0;
  const char *compact="2654 2600 2702 2600 2686 2583 2654 2600 2702 2600 2677 2615\n";
  assert(run(compact).find("paired complete stage 6")!=std::string::npos);
  const unsigned ordinaryMs=tick;
  assert(run(compact,false,true).find("paired complete stage 6")!=std::string::npos);
  assert(tick<ordinaryMs);printf("simulated compact T %u ms, U %u ms\n",ordinaryMs,tick);
  assert(run(frame,false,true).find("precheck")!=std::string::npos && !enables);
  releaseSimulation=4;
  assert(run(compact,false,true).find("surface brake stop stage 1")!=std::string::npos);
  releaseSimulation=5;
  assert(run(compact,false,true).find("coast stop stage 2")!=std::string::npos);
  releaseSimulation=0;
  const DemoPoint clear={2654,2600}, observed={2656,2595};
  assert(!atHopEndpoint(HopEndpoint::settle,clear,observed));
  assert(!atHopEndpoint(HopEndpoint::trim,clear,observed));
  assert(!atHopEndpoint(HopEndpoint::pairedClear,{2655,2600},observed));
  assert(run("2654 2600 2711 2595 2671 2561 2654 2600 2711 2595 2900 2607\n").find("precheck")!=std::string::npos && !enables);
  assert(run("2654 2600 2711 2595 2671 2561\n").find("precheck")!=std::string::npos && !enables);
}
