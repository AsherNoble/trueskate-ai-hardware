#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <string>
using std::min;using std::max;
constexpr float _2PI=6.2831853f;
constexpr int LOW=0,REG_TORQUE=40;
template<class T>T constrain(T v,T a,T b){return std::clamp(v,a,b);}
static unsigned clockMs=0;
static int l=2593,r=2603,fault=0,origin=75,enabled=0,energizations=0;
static std::string result;
static bool stronger=false;
struct Driver{
  float voltage_power_supply{},voltage_limit{}; bool initialized=true;
  bool init(){return true;}
  void enable(){enabled=1;++energizations;}
  void disable(){enabled=0;}
  void setPwm(float a,float b,float c){for(float phase:{a,b,c})assert(phase>=(stronger?-.001f:.199f) && phase<=(stronger?1.001f:.801f));}
}indexSplay;
struct SerialMock{
  int available(){return fault==5 && clockMs>=70;}
  template<typename... A>void printf(const char *fmt,A...args){char buf[256];std::snprintf(buf,sizeof(buf),fmt,args...);if(!strncmp(buf,"index splay ",12))result=buf;}
  void println(const char*){}
}Serial;
unsigned millis(){return clockMs;}
void delay(unsigned n){clockMs+=n;}
int digitalRead(int pin){assert(pin==21);return enabled;}
int readPos(int id){return id==11?l:r;}
bool wristLoadOk(int){return fault!=4 || clockMs<100;}
int wristByte(int,int){return 0;}
int sampleAxis(int pin){
  assert(pin==38);
  int travel=enabled?min(182,int(clockMs*.068f)):0;
  if(enabled && fault==1 && clockMs>=50)return -1;
  if(fault==2)travel=0;
  if(fault==3)travel=-travel;
  if(fault==6 && enabled && clockMs>=59)travel=70;
  return (origin-travel+16384)%16384;
}
#include "../bench/hand_kickflip/index_splay_hold.h"
void run(bool edge,int problem,const char *expect){
  clockMs=0;fault=problem;result.clear();
  indexSplayHold(edge,stronger);
  assert(!enabled && result.find(expect)!=std::string::npos);
}
int main(){
  l=2669;r=2611;run(true,0,"precheck");assert(!energizations);
  l=2593;r=2603;run(false,0,"held");assert(indexRaisedPass);
  l=2669;r=2611;run(true,0,"held");
  l=2593;r=2603;
  run(false,1,"encoder lost");assert(!indexRaisedPass);
  run(false,2,"stall");run(false,3,"direction stop");run(false,4,"wrist stop");
  run(false,5,"serial stop");run(false,6,"speed stop");
  stronger=true;l=2669;r=2611;run(true,0,"precheck");l=2593;r=2603;
  run(false,0,"held");assert(indexStrongPass && !indexRaisedPass);
  l=2669;r=2611;run(true,0,"held");l=2593;r=2603;
  origin=-900;run(false,0,"precheck");
}
