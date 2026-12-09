// Compile with c++ -std=c++17. Exercise the actual Teensy loop on synthetic encoders.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <string>

using std::min;
using std::max;
constexpr float _2PI = 6.283185307f;
enum class Mode { follow, stall, wrong, jump, runaway, missing, lost, abort, initFail, returnStall };
static Mode mode;
static unsigned now;
static int sign, counts;
static bool live;
static float amplitude, outPos, endPos;
static std::string result;
unsigned millis() { return now; }
void delay(unsigned ms) { now+=ms; }
float constrain(float x,float lo,float hi){return std::clamp(x,lo,hi);}

int encoder(){
  if(mode==Mode::missing || (mode==Mode::lost && now>90)) return -1;
  float deg=0;
  if(mode==Mode::follow || mode==Mode::returnStall) {
    deg=now<=550?now*0.014f:(mode==Mode::follow?max(0.f,7.7f-(now-550)*0.014f):7.7f);
  }
  if(mode==Mode::wrong && now>=40)deg=-1.0f;
  if(mode==Mode::jump && now>=60)deg=2.0f;
  if(mode==Mode::runaway && now>=40)deg=11.f;
  const int start=sign>0 ? counts-3 : 3;
  return (start+int(lroundf(sign*deg*counts/360))+counts)%counts;
}
int sampleAxis(int pin){assert(pin==39 && counts==16384);return encoder();}
struct {void getSensorAngle(){} int lastRaw(){assert(counts==4096);return encoder();}} mux0;
struct {
  int available(){return mode==Mode::abort && now>=40;}
  void println(const char* text){result=text;}
  void printf(const char*, const char* text,int axis,int s,float outward,float,float end,unsigned long){
    assert(!live && axis==(counts==4096?2:5) && s==sign);
    result=text;outPos=outward;endPos=end;
  }
} Serial;
struct BLDCDriver3PWM {
  bool initialized=false;
  float voltage_power_supply=0,voltage_limit=0;
  bool init(){return initialized=mode!=Mode::initFail;}
  void enable(){assert(initialized);live=true;}
  void disable(){live=false;}
  void setPwm(float a,float b,float c){
    assert(live && voltage_power_supply==12.f);
    const float center=voltage_limit/2;
    assert(fabsf(center-(counts==4096?0.65f:0.9f))<1e-5f);
    for(float u:{a,b,c})assert(u>=-1e-5f && u<=voltage_limit+1e-5f);
    assert(fabsf(a+b+c-3*center)<1e-5f);
    const float q=hypotf(a-center,(b-c)/1.7320508f);
    amplitude=max(amplitude,q);
    assert(q<=center+1e-5f);
  }
} pipMiddle,middleMcp;
#include "../bench/hand_kickflip/middle_finger_stroke.h"

void run(Mode m,const char* expected){
  mode=m;now=0;live=false;amplitude=0;result="";
  pipMiddle.initialized=middleMcp.initialized=false;
  middleFingerStroke(counts==4096,sign);
  assert(!live && result==expected && now<=3600);
  if(mode==Mode::follow){assert(outPos*sign>=7.6f && fabsf(endPos)<=0.4f);}
  if(mode==Mode::stall){
    assert(now==500);
    assert(fabsf(amplitude-(counts==4096?0.65f:0.90f))<1e-4f);
  }
}
int main(){
  for(int n:{4096,16384})for(int s:{-1,1}){
    counts=n;sign=s;
    run(Mode::follow,"returned");run(Mode::stall,"stall");
    run(Mode::wrong,"direction stop");run(Mode::jump,"speed stop");
    run(Mode::runaway,"travel stop");run(Mode::missing,"missing encoder");
    run(Mode::lost,"encoder lost");run(Mode::abort,"serial stop");
    run(Mode::initFail,"driver init failed");run(Mode::returnStall,"stall");
  }
}
