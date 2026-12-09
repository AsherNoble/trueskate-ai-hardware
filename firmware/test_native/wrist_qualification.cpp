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
static bool torque,discardWaypointTail;
static int left,right,enables;
static uint8_t regs[16];
static int qualFault=0,temp=35,load=0;
static unsigned commandedMax=0,limitWrites=0;
static int slowL,slowR,requestedSpeed;
static float leftover=0;
constexpr int REG_POS=56,REG_GOAL=42, REG_TORQUE=40,REG_TEMP=63, INST_SYNC_WRITE=0x83;
unsigned millis(){return tick++;}
void delay(unsigned ms){
  tick+=ms;
  if(qualFault!=5 || !torque)return;
  leftover+=(requestedSpeed*0.88f)*ms/1000.f;
  int steps=int(leftover);leftover-=steps;
  while(steps-->0){left+=(slowL>left)-(slowL<left);right+=(slowR>right)-(slowR<right);}
}
int readPos(int id){return id==11?left:right;}
bool wristLoadOk(int){return load<=200;}
int wristByte(int,int reg){return reg==REG_TEMP?temp:int(torque);}
void wristTorque(int on){torque=on;if(on)++enables;}
bool wristInLimits(int id,int a,int b){
  int low=id==11?2560:2308, high=id==11?3050:2725;
  return a>=low && a<=high && b>=low && b<=high;
}
bool wristGoals(int l,int r){
  if(torque){left=l;right=r;return true;}
  return l==left && r==right;
}
struct {
  std::string input,output;
  int available(){return !input.empty();}
  int read(){if(input.empty())return -1;int c=input[0];input.erase(0,1);return c;}
  template<class... Args>void printf(const char *fmt,Args... args){
    if(std::string(fmt).find("qual sample")==0)return;
    char buf[300];snprintf(buf,sizeof(buf),fmt,args...);output=buf;
  }
  void println(const char*){}
} Serial;
void sendPacket(int,int,uint8_t *p,int n){
  assert(torque && n==16);
  memcpy(regs,p,16);
  unsigned speed=p[7];assert(speed>=1 && speed<=240 && p[14]==speed);
  commandedMax=std::max(commandedMax,speed);
  slowL=p[3]+256*p[4];slowR=p[10]+256*p[11];requestedSpeed=speed;
  if(qualFault==5){
    assert(abs(slowL-left)<=16 && abs(slowR-right)<=16);
    if(abs(slowL-left)==16 || abs(slowR-right)==16)++limitWrites;
  } else if(qualFault!=1){left=slowL;right=slowR;}
  if(qualFault==6 && slowL<=2656 && slowR>=2596){left=2654;right=2595;}
  if(qualFault==7 && slowL<=2656 && slowR>=2596){temp=55;}
  if(qualFault==2 && commandedMax>=80)load=201;
  if(qualFault==3 && commandedMax>=80)Serial.input="!";
  if(qualFault==4 && commandedMax>=80)left+=25;
}
int readRegs(int id,int addr,int n,uint8_t *out){
  if(addr==REG_POS){
    std::memset(out,0,n);int pos=id==11?left:right;out[0]=pos;out[1]=pos>>8;
    out[4]=load;out[5]=load>>8;out[6]=117;out[7]=temp;return n;
  }
  memcpy(out,regs+(id==11?3:10),n);return n;
}
#include "../bench/hand_kickflip/demo_stroke.h"
#include "../bench/hand_kickflip/hop_stroke.h"
#include "../bench/hand_kickflip/paired_wrist.h"
#include "../bench/hand_kickflip/wrist_qualification.h"

int main(){
 auto run=[](int key,int x=2669,int y=2684,const char *frame=""){
  left=slowL=x;right=slowR=y;enables=0;commandedMax=limitWrites=requestedSpeed=0;leftover=0;torque=discardWaypointTail=false;Serial.input=frame;Serial.output="";
  wristQualification(key);assert(!torque);return Serial.output;
 };
 const char *path="2722 2670 2684 2572 2654 2600\n";
 assert(run('G',2722,2670,path).find("precheck")!=std::string::npos && !enables);
 assert(run('8').find("precheck")!=std::string::npos && !enables);
 assert(run('6').find("precheck")!=std::string::npos && !enables);
 assert(run('1',2680,2684).find("precheck")!=std::string::npos && !enables);
 for(auto key : {'1','6','8'}){
   auto s=run(key);puts(s.c_str());unsigned expected=key=='1'?120:(key=='6'?180:240);
   assert(qualifiedRate==expected && commandedMax<=expected && enables==1);
 }
 assert(run('G',2722,2670,path).find("lift released")!=std::string::npos && commandedMax==240);
 assert(run('G',2722,2670,"2722 2670 2728 2572 2654 2600\n").find("precheck")!=std::string::npos && !enables);
 assert(run('G',2669,2684).find("precheck")!=std::string::npos && !enables);
 qualifiedRate=120;qualFault=5;
 auto lagged=run('6');puts(lagged.c_str());
 assert(lagged.find("arrived")!=std::string::npos && limitWrites>0);
 const char *solo="2775 2650 2693 2572 2648 2602\n";
 qualifiedRate=180;qualFault=0;
 auto released=run('Z',2775,2650,solo);
 assert(released.find("tail crossed")!=std::string::npos && released.find("lift released")!=std::string::npos);
 assert(abs(left-2648)<=4 && abs(right-2602)<=4);
 qualFault=6;released=run('Z',2775,2650,solo);
 assert(released.find("lift released")!=std::string::npos && left==2654 && right==2595);
 qualFault=7;assert(run('Z',2775,2650,solo).find("temperature stop")!=std::string::npos);
 qualFault=0;temp=35;
 assert(run('Z',2722,2670,path).find("precheck")!=std::string::npos && !enables);
 qualifiedRate=120;assert(run('Z',2775,2650,solo).find("precheck")!=std::string::npos && !enables);
 qualifiedRate=0;qualFault=1;
 assert(run('1').find("reference timeout")!=std::string::npos && !qualifiedRate);
 qualFault=2;assert(run('1').find("feedback/load/temperature stop")!=std::string::npos && !qualifiedRate);load=0;
 qualFault=3;assert(run('1').find("serial stop")!=std::string::npos && !qualifiedRate);
 qualFault=4;assert(run('1').find("direction/travel stop")!=std::string::npos && !qualifiedRate);
 qualFault=0;temp=55;assert(run('1').find("precheck")!=std::string::npos && !enables);
 temp=35;load=201;assert(run('1').find("precheck")!=std::string::npos && !enables);
}
