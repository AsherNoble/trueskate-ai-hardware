#define main otherA1Tests
#include "swapped_index_mcp.cpp"
#undef main

static int leftW=2593,rightW=2607,leftBegin=2593,goalCalls=0,torque=0;
static int getPos(int id){return id==11?leftW:rightW;}
static bool wristInLimits(int,int,int){return true;}
static bool wristGoals(int l,int r){
  ++goalCalls;
  if(fault==11 && goalCalls>4)return false;
  if(torque){leftW=max(leftBegin,l-4);rightW=r;}
  return true;
}
static void wristTorque(int t){torque=t;}
static int readWristReg(int,int reg){return reg==REG_TEMP?37:torque;}
struct ApproachLog:Logger{
  template<class... Args>void printf(const char* fmt,Args...args){
    char buf[300];std::snprintf(buf,sizeof(buf),fmt,args...);if(!strncmp(fmt,"approach %s",11))result=buf;
  }
}ApproachSerial;
#define readPos getPos
#define wristByte readWristReg
#define Serial ApproachSerial
#include "../bench/hand_kickflip/swapped_touch_approach.h"

static void approach(bool held,int error,const char *expected){
  fault=error;ticks=0;goalCalls=0;leftBegin=leftW=2593;rightW=2607;restRaw=13625;position=0;
  swappedTouchApproach(held);
  if(result.find(expected)==std::string::npos)std::fprintf(stderr,"wanted %s got %s",expected,result.c_str());
  assert(result.find(expected)!=std::string::npos && !enabled && !torque);
}
int main(){
  lift=true;shortHold=true;localDirection=1;centerMode=true;
  supportRaisedPass=false;glass=false;restRaw=13651;ticks=0;position=0;
  swappedIndexSupport(false,false,0,true);assert(matchedSupportPass && !supportRaisedPass);
  fault=1;ticks=0;swappedIndexSupport(false,false,0,true);assert(!matchedSupportPass);
  fault=0;ticks=0;position=0;swappedIndexSupport(false,false,0,true);assert(matchedSupportPass);
  approach(true,0,"precheck");
  approach(false,0,"complete");assert(approachControlReady);
  approach(true,0,"complete");assert(!approachControlReady);
  approach(false,11,"goal readback");assert(!approachControlReady);
  approach(false,0,"complete");approach(true,5,"serial stop");
}
