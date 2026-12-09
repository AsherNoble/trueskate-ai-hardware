#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
using std::min;using std::max;
constexpr int LOW=0,REG_TORQUE=40,REG_TEMP=63;
constexpr float _2PI=6.2831853f;
static unsigned ticks=0;static int fault=0,enabled=0,enables=0,sign=1;
static std::string result;
static bool lift=false,glass=false,shortHold=false,centerMode=false;
static float effort=0,position=0;
static bool strongMode=false,shallowStage=false;
static int localDirection=0,restRaw=13635;
template<class T>T constrain(T x,T a,T b){return std::clamp(x,a,b);}
unsigned millis(){return ticks;}
void delay(unsigned ms){ticks+=ms;
  if(shortHold)position+=(min(1.f,ms/90.f))*((enabled?(shallowStage && fault!=10?125.f:centerMode && glass?490.f:localDirection<0?190.f:localDirection?100.f:152.f)*effort:0.f)-position);}
int digitalRead(int pin){return pin==16?enabled:0;}
int readPos(int id){if(centerMode && glass)return shallowStage?(id==11?2626:2607):(id==11?2722:2596);return id==11?((fault==7 || glass)?(shortHold?2656:2669):2593):(glass?(shortHold?2608:2611):2603);}
int wristByte(int,int reg){return reg==REG_TEMP?(fault==9 && ticks>50?55:37):0;}
bool wristLoadOk(int){return fault!=4 || ticks<30;}
int sampleAxis(int pin){
  assert(pin==38);
  if(enabled && fault==1 && ticks>=20)return -1;
  if(enabled && ticks>=30 && fault==2)return 13560;
  if(enabled && ticks>=30 && fault==3)return 13528;
  if(enabled && ticks>=30 && fault==6)return 13550;
  if(shortHold)return (centerMode?restRaw:13538)+(localDirection?localDirection:1)*int(position);
  if(lift)return 13538+((enabled && fault!=8)?min(182,int(ticks*.0683f)):0);
  return 13538+(enabled?sign*int(ticks/16):0);
}
struct BLDCDriver3PWM{
  BLDCDriver3PWM(int a,int b,int c,int e){assert(a==4 && b==5 && c==6 && e==16);}
  float voltage_power_supply{},voltage_limit{};bool initialized=true;bool init(){return true;}
  void enable(){enabled=1;++enables;}
  void disable(){enabled=0;}
  void setPwm(float a,float b,float c){
    const float center=voltage_limit*.5f;
    if(shortHold)effort=sqrtf(((a-center)*(a-center)+(b-center)*(b-center)+(c-center)*(c-center))/1.5f);
    if(centerMode && glass)assert(effort<=.1601f);
    for(float x:{a,b,c})assert(x>=-.001f && x<=voltage_limit+.001f);
    assert(fabsf(a+b+c-3.f*center)<.001f);
  }
};
struct Logger{
  int available(){return fault==5 && ticks>=20;}
  template<class... A>void printf(const char* fmt,A...args){
    char buf[250];snprintf(buf,sizeof(buf),fmt,args...);if((!strncmp(buf,"A1 support ",11) && strncmp(buf,"A1 support sample",17)) || !strncmp(buf,"A1 pulse",8) || (!strncmp(buf,"A1 lift ",8) && strncmp(buf,"A1 lift sample",14)))result=buf;
  }
  void println(const char*){}
}Serial;
#include "../bench/hand_kickflip/swapped_index_mcp.h"
static void test(int f,char cmd,const char *expected){
  fault=f;ticks=0;sign=cmd=='!'?1:-1;result.clear();
  swappedIndexProbe(cmd);assert(!enabled && result.find(expected)!=std::string::npos);
}
int main(){
  test(7,'!',"precheck");assert(enables==0);
  test(0,'!',"complete");test(0,'@',"complete");test(1,'!',"encoder lost");
  test(2,'!',"travel stop");test(3,'!',"direction stop");test(4,'!',"wrist stop");
  test(5,'!',"serial stop");test(6,'!',"speed stop");
  assert(swappedLiftPosition(13532)==0 && swappedLiftPosition(651)==3503);
  lift=true;glass=true;ticks=0;fault=0;swappedIndexLift(true);assert(result.find("precheck")!=std::string::npos);
  glass=false;ticks=0;swappedIndexLift(false);assert(swappedLiftQualified && !enabled);
  glass=true;ticks=0;swappedIndexLift(true);assert(result.find("held")!=std::string::npos && !enabled);
  shortHold=true;glass=true;ticks=0;swappedIndexLift(true,true);assert(result.find("precheck")!=std::string::npos);
  glass=false;ticks=0;swappedIndexLift(false,true);assert(shortLiftQualified && result.find("held")!=std::string::npos);
  glass=true;ticks=0;swappedIndexLift(true,true);assert(result.find("held")!=std::string::npos && !enabled);
  centerMode=true;glass=true;ticks=0;swappedIndexLift(true,true,true);assert(result.find("precheck")!=std::string::npos);
  glass=false;ticks=0;swappedIndexLift(false,true,true);assert(centerLiftQualified);
  glass=true;ticks=0;swappedIndexLift(true,true,true);assert(result.find("held")!=std::string::npos && !enabled);
  ticks=0;fault=9;swappedIndexLift(true,true,true);assert(result.find("temperature stop")!=std::string::npos && !enabled);
  fault=0;glass=false;localDirection=1;position=0;ticks=0;swappedIndexLift(false,true,true,1);assert(localLiftQualified[1]);
  glass=true;ticks=0;swappedIndexLift(true,true,true,-1);assert(result.find("precheck")!=std::string::npos);
  glass=false;ticks=0;localDirection=-1;swappedIndexLift(false,true,true,-1);assert(localLiftQualified[0]);
  glass=true;ticks=0;swappedIndexLift(true,true,true,-1);assert(result.find("held")!=std::string::npos);
  restRaw=13570;ticks=0;position=0;swappedIndexLift(true,true,true,-1);assert(result.find("precheck")!=std::string::npos);
  strongMode=true;glass=false;localDirection=1;position=0;restRaw=13625;
  ticks=strongEnded+100;swappedIndexLift(false,true,true,1,true);assert(result.find("precheck")!=std::string::npos);
  ticks=strongEnded+5001;swappedIndexLift(false,true,true,1,true);assert(result.find("held")!=std::string::npos && !enabled);
  glass=true;ticks=strongEnded+5001;swappedIndexLift(true,true,true,1,true);assert(result.find("precheck")!=std::string::npos);
  strongMode=false;restRaw=13635;localDirection=1;position=0;fault=0;
  glass=true;ticks=0;swappedIndexSupport(true);assert(result.find("precheck")!=std::string::npos);
  glass=false;ticks=0;swappedIndexSupport(false);assert(supportRaisedPass && result.find("held")!=std::string::npos);
  ticks=supportEnded+10001;swappedIndexSupport(false,false,2);assert(result.find("precheck")!=std::string::npos);
  ticks=supportEnded+100;swappedIndexSupport(false,false,1);assert(result.find("precheck")!=std::string::npos);
  for(int stage=1;stage<=3;stage++){ticks=supportEnded+10001;swappedIndexSupport(false,false,stage);assert(raisedDriveStage==stage && !enabled);}
  glass=true;ticks=supportEnded+10001;swappedIndexSupport(true,false,1);assert(result.find("precheck")!=std::string::npos);
  glass=true;ticks=0;swappedIndexSupport(true);assert(result.find("held")!=std::string::npos && !enabled);
  ticks=0;swappedIndexSupport(true,true);assert(result.find("precheck")!=std::string::npos);
  shallowStage=true;ticks=0;swappedIndexSupport(true,true);assert(result.find("held")!=std::string::npos && !enabled);
  fault=10;ticks=0;swappedIndexSupport(true,true);assert(result.find("travel stop")!=std::string::npos && !enabled);
  shallowStage=false;glass=false;ticks=0;fault=9;swappedIndexSupport(false);assert(result.find("wrist stop")!=std::string::npos && !supportRaisedPass);
  centerMode=false;shortHold=false;glass=false;ticks=0;fault=8;swappedIndexLift(false);assert(!swappedLiftQualified && result.find("stall")!=std::string::npos);
  return 0;
}
