#define main otherA1Tests
#include "swapped_index_mcp.cpp"
#undef main
static bool jam=false,badPose=false;static int followGain=1;
static int getPos(int id){return id==11?(badPose?2722:2598):2607;}
static int sense(int pin){assert(pin==38);int raw=sampleAxis(pin);return jam?13650:(raw<0?raw:restRaw+followGain*(raw-restRaw));}
static bool wristOK(int,int){return fault!=4 || !enabled;}
struct BreakawayLog:Logger{
  template<class... Args>void printf(const char* fmt,Args...args){
    char buf[280];std::snprintf(buf,sizeof(buf),fmt,args...);if(!strncmp(fmt,"A1 breakaway %s",15))result=buf;
  }
}breakawayLog;
#define readPos getPos
#define sampleAxis sense
#define swappedWristOK wristOK
#define Serial breakawayLog
#include "../bench/hand_kickflip/swapped_breakaway.h"
static void run(const char *expected,bool follow=false){
  result.clear();swappedBreakaway(follow);assert(!enabled && result.find(expected)!=std::string::npos);
}
int main(){
  strongMode=true;shortHold=true;lift=true;centerMode=true;glass=false;localDirection=1;
  badPose=true;run("precheck");badPose=false;run("tapered");run("precheck");
  ticks+=11000;jam=true;run("no response");jam=false;
  ticks+=11000;fault=4;run("wrist stop");
  ticks+=11000;fault=1;run("encoder lost");
  fault=0;ticks+=11000;run("no progress",true);
  // Faster but still in-speed plant reaches the positive goal before timeout.
  followGain=2;ticks+=11000;run("target",true);

}
