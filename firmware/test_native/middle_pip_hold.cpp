#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
using std::min;
using std::max;
constexpr float _2PI=6.28318531f;
constexpr int LOW=0,REG_TORQUE=40;
static bool powered;
static unsigned tick,start;
static int direction,mode,enables,wl,wr;
static std::string report;
unsigned millis(){return tick++;}
void delay(unsigned n){tick+=n;}
int readPos(int id){return id==11?wl:wr;}
bool wristLoadOk(int){return true;}
int wristByte(int,int){return 0;}
int digitalRead(int n){assert(n==17);return powered;}
float constrain(float v,float lo,float hi){return std::clamp(v,lo,hi);}
struct {
  void getSensorAngle(){}
  int lastRaw(){
    if(!powered)return mode==6 && enables?3070:3035;
    if(mode==1)return -1;
    if(mode==2)return 3035-direction*11;
    if(mode==3)return 3035+direction*52;
    if(mode==4)return 3035;
    if(mode==9)return 3035+direction*std::min(18u,(tick-start)/14);
    if(mode==8)return 3035+direction*std::min(34u,(tick-start)/10);
    if(mode==7)return 3035+direction*std::min(41u,(tick-start)/2);
    return 3035+direction*std::min(45u,(tick-start)/10);
  }
}mux0;
struct {
  bool initialized=true;float voltage_power_supply,voltage_limit;
  bool init(){return true;}
  void enable(){powered=true;++enables;start=tick;}
  void disable(){powered=false;}
  void setPwm(float a,float b,float c){
    assert(powered && voltage_limit==1.3f);
    for(float v:{a,b,c})assert(v>=-0.00001f && v<=1.30001f);
    assert(hypotf(a-0.65f,(b-c)/1.7320508f)<=0.65001f);
  }
}pipMiddle;
struct {
  int available(){return mode==5 && powered;}
  template<class... A>void printf(const char* fmt,A... args){
    assert(!powered);if(strncmp(fmt,"pip hold ",9))return;
    char buf[300];snprintf(buf,sizeof buf,fmt,args...);report=buf;
  }
  void println(const char*){}
}Serial;
#include "../bench/hand_kickflip/middle_pip_hold.h"
int main(){
  auto run=[](int sign,bool glass,int fault){
    mode=fault;direction=sign;wl=glass?2773:2593;wr=glass?2655:2603;
    enables=tick=0;powered=false;middlePipHold(sign,glass);assert(!powered);return report;
  };
  assert(run(-1,true,0).find("precheck")!=std::string::npos && !enables);
  for(int sign:{-1,1}){
    auto s=run(sign,false,0);assert(s.find("held")!=std::string::npos && s.find("raised_pass 1")!=std::string::npos);
    assert(run(sign,true,0).find("pip hold held")!=std::string::npos);
    assert(run(sign,false,1).find("encoder lost")!=std::string::npos);
    assert(run(sign,false,2).find("direction stop")!=std::string::npos);
    assert(run(sign,false,3).find("travel stop")!=std::string::npos);
    assert(run(sign,false,4).find("stall")!=std::string::npos);
    assert(run(sign,false,5).find("serial stop")!=std::string::npos);
    assert(run(sign,false,6).find("raised_pass 0")!=std::string::npos);
    assert(run(sign,false,7).find("speed stop")!=std::string::npos);
  }
  auto diagnostic=[](int sign,bool glass,int left,int right,int fault){
    mode=fault;direction=sign;wl=left;wr=right;enables=tick=0;powered=false;
    middlePipHold(sign,glass,true);assert(!powered);return report;
  };
  for(int sign:{-1,1}){
    assert(diagnostic(sign,true,2722,2596,8).find("precheck")!=std::string::npos && !enables);
    assert(diagnostic(sign,false,2593,2603,8).find("raised_pass 1")!=std::string::npos);
    assert(diagnostic(sign,true,2722,2596,8).find("pip hold held")!=std::string::npos);
    assert(diagnostic(sign,true,2628,2611,8).find("pip hold held")!=std::string::npos);
    assert(diagnostic(sign,true,2773,2655,8).find("precheck")!=std::string::npos && !enables);
    assert(diagnostic(sign,false,2593,2603,0).find("travel stop")!=std::string::npos);
    assert(diagnostic(sign,true,2722,2596,8).find("precheck")!=std::string::npos && !enables);
  }
  for(unsigned t=0;t<=850;++t){
    float v=PipSupport::volts(t); assert(v>=0 && v<=0.13001f);
    if(t<270)assert(v<=PipSupport::volts(t+1));
    if(t>650)assert(v>=PipSupport::volts(t+1));
  }
  assert(PipSupport::volts(0)==0 && PipSupport::volts(825)==0);
  auto support=[](int sign,bool glass,int fault){
    mode=fault;direction=sign;wl=glass?2722:2593;wr=glass?2596:2603;
    enables=tick=0;powered=false;middlePipHold(sign,glass,true,true);assert(!powered);return report;
  };
  for(int sign:{-1,1}){
    assert(support(sign,true,9).find("precheck")!=std::string::npos && !enables);
    assert(support(sign,false,9).find("raised_pass 1")!=std::string::npos);
    assert(support(sign,true,9).find("pip hold held")!=std::string::npos);
    assert(support(sign,false,3).find("travel stop")!=std::string::npos);
    assert(support(sign,true,9).find("precheck")!=std::string::npos && !enables);
  }
}
