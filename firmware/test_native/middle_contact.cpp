#include <algorithm>
#include <cassert>
#include <cmath>
#include <string>
using std::min;
constexpr float _2PI=6.283185307f;
enum class Mode{follow,stall,wrong,jump,overtravel,lost,abort,initFail,held};
static Mode mode;
static unsigned tick,enabledAt,expectedPulseLimit;
static int initial,goal,reportedStart,reportedEnd;
static bool powered,everEnabled;
static float maxQ,alphaAtPeak,betaAtPeak;
static std::string input,result;
static int wristL=2583,wristR=2607,torque=0,samples;
constexpr int REG_TORQUE=40, LOW=0;
int readPos(int id){return id==11?wristL:wristR;}
int wristByte(int,int){return torque;}
bool wristLoadOk(int){return true;}
unsigned millis(){return tick++;}
void delay(unsigned n){tick+=n;}
int digitalRead(int pin){assert(pin==30);return powered;}
float constrain(float v,float lo,float hi){return std::clamp(v,lo,hi);}
struct {
  int read(){if(input.empty())return -1;char c=input.front();input.erase(0,1);return c;}
  int available(){return !input.empty() || (powered && mode==Mode::abort);}
  void printf(const char*,const char* reason,int,int start,int end,int en,unsigned long){
    assert(!en && !powered);result=reason;reportedStart=start;reportedEnd=end;
  }
  void printf(const char*,const char* why,int,int from,int to,int en,unsigned ms,unsigned n){
    assert(!powered && !en && ms<190 && n<=24);result=why;reportedStart=from;reportedEnd=to;
  }
  void printf(const char*,unsigned,int,int mv){assert(!powered && unsigned(abs(mv))<=expectedPulseLimit);++samples;}
  void println(const char*){assert(!powered);}
} Serial;
struct {
  bool initialized=false;
  float voltage_power_supply=0,voltage_limit=0;
  bool init(){return initialized=mode!=Mode::initFail;}
  void enable(){powered=everEnabled=true;enabledAt=tick;}
  void disable(){powered=false;}
  void setPwm(float a,float b,float c){
    assert(powered && voltage_limit==1.8f && voltage_power_supply==12);
    for(float v:{a,b,c})assert(v>=-0.00001f && v<=1.80001f);
    const float q=hypotf(a-0.9f,(b-c)/1.7320508f);
    assert(q<=0.90001f);
    if(q>maxQ){maxQ=q;alphaAtPeak=a-0.9f;betaAtPeak=(b-c)/1.7320508f;}
  }
}middleMcp;
int sampleAxis(int pin){
  assert(pin==39);if(!powered)return initial;
  unsigned elapsed=tick-enabledAt;int sign=goal>=initial?1:-1;
  if(mode==Mode::held)return initial+std::min(38,int(elapsed*0.75f));
  if(mode==Mode::follow)return initial+sign*min(abs(goal-initial),int(elapsed*0.60f));
  if(mode==Mode::overtravel)return initial+sign*(abs(goal-initial)+100);
  if(mode==Mode::wrong)return initial-sign*43;
  if(mode==Mode::jump)return initial+sign*(elapsed>=60?60:0);
  if(mode==Mode::lost)return -1;
  return initial;
}
#include "../bench/hand_kickflip/middle_contact.h"
#include "../bench/hand_kickflip/middle_probe.h"

void check(std::string packet,int from,int to,Mode behavior,const char* expected,bool active,const MiddleContactWindow &window=originalMiddleWindow){
  tick=0;powered=everEnabled=false;middleMcp.initialized=false;
  initial=from;goal=to;mode=behavior;input=packet;result.clear();maxQ=0;
  middleContact(window);
  assert(result==expected && !powered && everEnabled==active && reportedStart==from);
  assert(tick<2100);
  if(result=="arrived") assert(abs(reportedEnd-goal)<=window.tolerance && (reportedEnd-from)*(goal-from)>0);
  if(result=="stall") assert(tick<600 && fabs(maxQ-0.9f)<0.0001f);
}
int main(){
  for(int sign:{-1,1}){
    int g=12800+sign*364;auto cmd=std::to_string(g)+"\n";
    check(cmd,12800,g,Mode::follow,"arrived",true);
    check(cmd,12800,g,Mode::stall,"stall",true);
    check(cmd,12800,g,Mode::jump,"speed stop",true);
    check(cmd,12800,g,Mode::wrong,"direction stop",true);
    check(cmd,12800,g,Mode::lost,"encoder lost",true);
    check(cmd,12800,g,Mode::overtravel,"travel stop",true);
    check(cmd,12800,g,Mode::abort,"serial stop",true);
    check(cmd,12800,g,Mode::initFail,"driver init failed",false);
  }
  check("12400\r\n",12520,12400,Mode::follow,"arrived",true);
  check("13200\n",13080,13200,Mode::follow,"arrived",true);
  check("12811\n",12800,12811,Mode::follow,"already at target",false);
  check("12800\n",12435,12800,Mode::follow,"precheck",false);
  check("12400\n",12399,12400,Mode::follow,"precheck",false);
  check("13201\n",13100,13201,Mode::follow,"precheck",false);
  for(const char* s:{"12400n\n","2560\n","123451\n","12800\r2\n"})check(s,12800,0,Mode::stall,"precheck",false);
  check("15090\n",14766,15090,Mode::follow,"arrived",true,adjustedMiddleWindow);
  check("14768\n",15093,14768,Mode::follow,"arrived",true,adjustedMiddleWindow);
  check("15090\n",14759,15090,Mode::follow,"precheck",false,adjustedMiddleWindow);
  check("15091\n",15080,15091,Mode::follow,"precheck",false,adjustedMiddleWindow);
  check("15090\n",14768,15090,Mode::stall,"stall",true,adjustedMiddleWindow);
  check("15090\n",14768,15090,Mode::overtravel,"travel stop",true,adjustedMiddleWindow);
  check("1280",12800,0,Mode::stall,"precheck",false);
  auto pulse=[&](Mode behavior,int from,int sign,const char *expected,int offset=0,unsigned limit=500,bool shallow=false,bool hold=false,bool lift=false){
    powered=everEnabled=false;tick=samples=0;maxQ=0;input="";initial=from;goal=from+sign*90;
    middleMcp.initialized=false;mode=behavior;expectedPulseLimit=limit;middlePulse(sign,offset,limit,lift?MiddlePulsePose::shallowLift:(shallow?MiddlePulsePose::shallowContact:MiddlePulsePose::raised),hold);
    assert(!powered && maxQ<=limit/1000.f+0.00001f && result==expected);
    if(result=="pulse complete" && !hold && !lift)assert(samples>=(shallow?10:11) && maxQ>limit/1000.f-0.001f);
    if(result=="precheck")assert(!everEnabled && !samples);
  };
  for(int sign:{-1,1}){
    pulse(Mode::stall,14880,sign,"pulse complete");
    pulse(Mode::abort,14880,sign,"serial stop");
    pulse(Mode::lost,14880,sign,"encoder lost");
    pulse(Mode::wrong,14880,sign,"direction stop");
    pulse(Mode::jump,14880,sign,"speed stop");
    pulse(Mode::overtravel,14880,sign,"travel limit");
  }
  for(int phase:{-60,0,60}){
    pulse(Mode::stall,14784,1,"pulse complete",phase);
    const float angle=-14784*(11.f*_2PI/16384.f)-0.4564f+phase*_2PI/360.f;
    assert(fabsf(alphaAtPeak-0.5f*sinf(angle))<0.001f);
    assert(fabsf(betaAtPeak+0.5f*cosf(angle))<0.001f);
    pulse(Mode::lost,14784,1,"encoder lost",phase);
  }
  pulse(Mode::wrong,14784,1,"travel limit",60);
  pulse(Mode::stall,14784,-1,"precheck",60);
  pulse(Mode::stall,14784,1,"precheck",90);
  pulse(Mode::stall,14784,1,"pulse complete",0,900);
  pulse(Mode::stall,14784,-1,"precheck",0,900);
  pulse(Mode::stall,14784,1,"precheck",60,900);
  wristL=2701;wristR=2599;
  pulse(Mode::stall,14790,-1,"pulse complete",0,500,false,false,true);
  assert(tick<65 && maxQ>0.499f);
  pulse(Mode::stall,14781,-1,"precheck",0,500,false,false,true);
  pulse(Mode::overtravel,14790,-1,"travel limit",0,500,false,false,true);
  pulse(Mode::abort,14790,-1,"serial stop",0,500,false,false,true);
  pulse(Mode::wrong,14790,-1,"direction stop",0,500,false,false,true);
  wristL=2583;wristR=2607;
  pulse(Mode::stall,14790,-1,"precheck",0,500,false,false,true);
  pulse(Mode::stall,14784,1,"precheck",0,900,true);
  wristL=2695;
  pulse(Mode::stall,14784,1,"pulse complete",0,900,true);assert(tick<130);
  pulse(Mode::held,14784,1,"pulse complete",0,900,true,true);
  assert(reportedEnd-reportedStart==38 && tick>=99 && tick<=120 && samples>=9);
  pulse(Mode::follow,14784,1,"travel limit",0,900,true,true);
  assert(reportedEnd-reportedStart>=52 && tick<115);
  pulse(Mode::abort,14784,1,"serial stop",0,900,true,true);
  pulse(Mode::follow,14784,1,"travel limit",0,900,true);assert(reportedEnd-reportedStart>=52 && reportedEnd-reportedStart<59);
  pulse(Mode::abort,14784,1,"serial stop",0,900,true);
  pulse(Mode::lost,14784,1,"encoder lost",0,900,true);
  pulse(Mode::stall,15050,1,"precheck",0,900,true);
  pulse(Mode::stall,14784,1,"precheck",60,900,true);
  pulse(Mode::stall,14780,1,"precheck");wristL=2583;
  torque=1;pulse(Mode::stall,14780,1,"precheck");torque=0;
  pulse(Mode::stall,14774,-1,"precheck");
  input="5g\n?";assert(readHandCommand()==-1 && readHandCommand()=='?');
}
