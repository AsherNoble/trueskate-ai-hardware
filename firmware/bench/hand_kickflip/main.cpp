#include <Arduino.h>
#include <SPI.h>
#include "axis_config.h"
#include "mux_as5600.h"

constexpr int cs[] = {26,32,38,39};
constexpr int allCs[] = {26,27,32,38,39,40};
MuxAS5600 mux0(0), mux1(1);
uint16_t frame(int pin,uint16_t cmd) {
  digitalWrite(pin, LOW);
  delayMicroseconds(1);
  auto raw=SPI.transfer16(cmd);
  digitalWrite(pin,HIGH);
  delayMicroseconds(2);
  return raw;
}
int readJointCount(int pin) {
  frame(pin,0xFFFF);
  uint16_t a=frame(pin,0x4001);
  frame(pin,0x7FFD);
  uint16_t d=frame(pin,0xC000);
  if (__builtin_parity(a) || __builtin_parity(d) || (a&0x4000) || (d&0x4F00)!=0x100) return -1;
  return a&0x3FFF;
}
uint16_t bbFrame(int pin,uint16_t out) {
  uint16_t in = 0;
  digitalWrite(pin, LOW);
  delayMicroseconds(2);
  for (int8_t bit = 15; bit >= 0; bit--) {
    digitalWrite(11, (out >> bit) & 1);
    delayMicroseconds(1);
    digitalWrite(13, HIGH);
    delayMicroseconds(50);
    digitalWrite(13, LOW);
    in = (in << 1) | (digitalRead(12) & 1);
    delayMicroseconds(50);
  }
  digitalWrite(pin, HIGH);
  delayMicroseconds(2);
  return in;
}

uint16_t bbReadDiag(int pin,uint8_t miso_pull) {
  pinMode(12, miso_pull);
  delayMicroseconds(200);
  bbFrame(pin,0x7FFD);
  return bbFrame(pin,0xC000);  // pipelined: answer arrives in the next frame
}


namespace {

HardwareSerial &bus = Serial8;
uint32_t baud = 1000000;

constexpr uint8_t INST_PING = 0x01, INST_READ = 0x02, INST_WRITE = 0x03,
                  INST_SYNC_WRITE = 0x83;
constexpr uint8_t REG_ID = 5, REG_TORQUE = 40, REG_ACC = 41, REG_GOAL = 42,
                  REG_LOCK = 55, REG_POS = 56, REG_LOAD = 60, REG_VOLT = 62,
                  REG_TEMP = 63;
constexpr int MAX_DELTA = 200;
constexpr uint16_t MOVE_SPEED = 400;  // counts/s, slow

int16_t neutral[256];
bool seen[256];
int left_id = -1, right_id = -1;

void busBegin() {
  bus.end();
  bus.begin(baud);
}

void sendPacket(uint8_t id, uint8_t inst, const uint8_t *p, uint8_t n) {
  uint8_t buf[64];
  buf[0] = 0xFF; buf[1] = 0xFF; buf[2] = id; buf[3] = n + 2; buf[4] = inst;
  uint8_t sum = id + n + 2 + inst;
  for (uint8_t i = 0; i < n; i++) { buf[5 + i] = p[i]; sum += p[i]; }
  buf[5 + n] = ~sum;
  while (bus.available()) bus.read();
  bus.write(buf, n + 6);
  bus.flush();
}

// Returns params length, or -1. Skips an echo of our own packet: a reply
// carries an error byte where the request carried an instruction, so it is
// accepted only if its length matches `want` params.
int readReply(uint8_t id, uint8_t *out, uint8_t want, uint32_t timeout_us = 6000) {
  uint8_t b[64]; int n = 0;
  const uint32_t t0 = micros();
  while (micros() - t0 < timeout_us) {
    if (!bus.available()) continue;
    if (n < 64) b[n++] = bus.read();
    for (int i = 0; i + 5 <= n; i++) {
      if (b[i] != 0xFF || b[i + 1] != 0xFF || b[i + 2] != id) continue;
      const uint8_t len = b[i + 3];
      if (len != want + 2) continue;
      if (i + 4 + len > n) break;  // incomplete, keep reading
      uint8_t sum = id + len;
      for (int k = 0; k < len - 1; k++) sum += b[i + 4 + k];
      if ((uint8_t)~sum != b[i + 3 + len]) continue;
      if (b[i + 4] != 0) continue;
      for (int k = 0; k < want; k++) out[k] = b[i + 5 + k];
      return want;
    }
  }
  return -1;
}

bool ping(uint8_t id, uint32_t timeout_us = 3000) {
  sendPacket(id, INST_PING, nullptr, 0);
  uint8_t d[1];
  return readReply(id, d, 0, timeout_us) == 0;
}

int readRegs(uint8_t id, uint8_t reg, uint8_t n, uint8_t *out) {
  const uint8_t p[2] = {reg, n};
  sendPacket(id, INST_READ, p, 2);
  return readReply(id, out, n);
}

int readPos(uint8_t id) {
  uint8_t d[2];
  if (readRegs(id, REG_POS, 2, d) != 2) return -1;
  return (d[0] | (d[1] << 8)) & 0x0FFF;
}

}

// Passive at boot. Initialise only the addressed driver on an explicit jog.
BLDCDriver3PWM middleSplay(7,36,29,20), indexSplay(24,0,25,21), middleMcp(3,33,37,30);
int sampleAxis(int pin){ SPI.beginTransaction(SPISettings(500000,MSBFIRST,SPI_MODE1)); int value=readJointCount(pin); SPI.endTransaction(); return value; }
void testAxis(BLDCDriver3PWM &driver, int pin, float zero, int direction) {
  
  const int start=sampleAxis(pin);
  if(start<0){Serial.println("missing encoder");return;}
  driver.voltage_power_supply=12;
  driver.voltage_limit=1;
  if (!driver.initialized && !driver.init()) {
    // setup() already holds this enable low. Failed init has no valid PWM state.
    Serial.println("driver init failed");
    return;
  }
  // The six-axis bring-up verified 0.50 V q-axis drive on the middle MCP.
  const bool isMiddleMcp = &driver == &middleMcp;
  const float driveLimit = isMiddleMcp ? 0.50f : 0.30f;
  const float voltsPerDegree = isMiddleMcp ? 0.20f : 0.10f;
  driver.enable();
  struct Sample { uint16_t elapsed_ms; int raw; float target, travel, drive; };
  Sample trace[132];
  unsigned count = 0;
  float peak=0, displacement=0, previous=0;
  uint32_t held_since = 0;
  const char *result="timeout";
  uint32_t begin=millis(),sample=begin;
  while(millis()-begin<6500){
    const uint32_t ms=millis()-begin;
    
    const int now=sampleAxis(pin);
    if(now<0){result="encoder lost";break;}
    displacement=(((now-start+24576)%16384)-8192)*360.f/16384.f;
    peak=max(peak,fabsf(displacement));
    if(direction*displacement < -0.8f){result="direction stop";break;}
    if(peak>=3.5f){result="travel limit";break;}
    if(Serial.available()){result="serial stop";break;}
    if(millis()-sample>=60){
      if(fabsf(displacement-previous)>1.2f){result="speed stop";break;}
      previous=displacement;sample=millis();
    }
    if(ms>3500 && peak<1.f){result="no motion";break;}
    // Ramp the encoder target at 1.5 degrees/s. The last six-axis alignment
    // reported negative direction for these eleven-pole-pair motors.
    const float target=direction*min(3.f, ms*0.0015f);
    const float effort=constrain((target-displacement)*voltsPerDegree,-driveLimit,driveLimit);
    
    if (count < 132 && (count == 0 || ms - trace[count-1].elapsed_ms >= 50)) {
      trace[count++] = {static_cast<uint16_t>(ms), now, target, displacement, effort};
    }
    if (ms >= 2000 && fabsf(target-displacement) <= 0.25f) {
      if (held_since == 0) held_since = ms;
      if (ms-held_since >= 250) { result="arrived"; break; }
    } else {
      held_since = 0;
    }
    const float electrical=-now*(11.f*_2PI/16384.f)-zero;
    const float alpha=effort*sinf(electrical);
    const float beta=-effort*cosf(electrical);
    driver.setPwm(0.5f+alpha,0.5f-0.5f*alpha+0.8660254f*beta,
                  0.5f-0.5f*alpha-0.8660254f*beta);
    delay(2);
  }
  driver.disable();
  Serial.printf("disabled %s, final %.1f deg peak %.1f deg\n",result,displacement,peak);
  // Send the trace only after disabling the motor. USB backpressure must
  // never extend an energised test or interfere with its local cutoffs.
  for (unsigned i=0; i<count; ++i) {
    const Sample &r=trace[i];
    Serial.printf("sample %u %d %.3f %.3f %.3f\n",r.elapsed_ms,r.raw,r.target,r.travel,r.drive);
  }
  Serial.println("end trace");
}
int wristByte(int id, uint8_t reg) {
  uint8_t value;
  return readRegs(id, reg, 1, &value) == 1 ? value : -1;
}

bool wristLoadOk(int id) {
  uint8_t raw[2];
  return readRegs(id, REG_LOAD, 2, raw) == 2 &&
         ((raw[0] | (raw[1] << 8)) & 1023) <= 200;
}

void wristTorque(uint8_t enabled, bool rightOnly=false) {
  const uint8_t cmd[] = {REG_TORQUE, 1, 11, uint8_t(rightOnly ? 0 : enabled), 12, enabled};
  sendPacket(254, INST_SYNC_WRITE, cmd, sizeof(cmd));
}

bool wristInLimits(int id, int here, int goal) {
  uint8_t a[4];
  if (readRegs(id,9,4,a)!=4 || wristByte(id,33)!=0) return false;
  const int lo=a[0]+256*a[1], hi=a[2]+256*a[3];
  return here>=lo && here<=hi && goal>=lo && goal<=hi;
}

bool wristGoals(int left, int right, bool rightOnly=false) {
  // Set both goals together at 16 counts per second. Check the RAM values
  // before enabling either servo, including after a controller reset.
  uint8_t cmd[] = {REG_GOAL, 6, 11, uint8_t(left), uint8_t(left >> 8), 0, 0, 16, 0,
                                 12, uint8_t(right), uint8_t(right >> 8), 0, 0, 16, 0};
  if (rightOnly) {
    uint8_t one[9]={REG_GOAL,6,12};
    memcpy(one+3,cmd+10,6);
    sendPacket(254,INST_SYNC_WRITE,one,sizeof(one));
  } else {
    sendPacket(254, INST_SYNC_WRITE, cmd, sizeof(cmd));
  }
  for (int side = rightOnly ? 1 : 0; side < 2; ++side) {
    uint8_t raw[6];
    bool verified=false;
    for (int retry=0; retry<3 && !verified; ++retry) {
      delay(2);
      verified=readRegs(11+side, REG_GOAL, 6, raw)==6 &&
               memcmp(raw,cmd+3+side*7,6)==0;
    }
    if (!verified) return false;
  }
  return true;
}

// Measure the power-on transient at a stationary goal before commanding pitch.
void wristHoldCheck() {
  int left=readPos(11), right=readPos(12);
  struct Sample {int t,l,r,loadL,loadR;};
  Sample samples[20]; int count=0;
  if (left>=2467 && left<=2531 && right>=2601 && right<=2665 &&
      wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
      wristInLimits(11,left,left) && wristInLimits(12,right,right) && wristLoadOk(11) && wristLoadOk(12) && wristGoals(left,right)) {
    wristTorque(1);
    unsigned start=millis();
    while (count<20 && millis()-start<500) {
      uint8_t a[2],b[2];
      int l=readPos(11),r=readPos(12);
      if(readRegs(11,REG_LOAD,2,a)!=2 || readRegs(12,REG_LOAD,2,b)!=2) break;
      int loadL=(a[0]|(a[1]<<8))&1023, loadR=(b[0]|(b[1]<<8))&1023;
      samples[count++]={(int)(millis()-start),l,r,loadL,loadR};
      if(l<0 || r<0 || abs(l-left)>3 || abs(r-right)>3 || loadL>200 || loadR>200 || Serial.available()) break;
      delay(20);
    }
  }
  wristTorque(0);
  Serial.printf("hold start %d %d torque %d %d\n",left,right,wristByte(11,REG_TORQUE),wristByte(12,REG_TORQUE));
  for(int i=0;i<count;i++){auto row=samples[i];Serial.printf("%d %d %d %d %d\n",row.t,row.l,row.r,row.loadL,row.loadR);}
  Serial.println("end hold");
}

void wristPitch(int direction, bool rightOnly=false) {
  const int left = readPos(11), right = readPos(12);
  const int goalL = left - (rightOnly ? 0 : direction * 8);
  const int requestedR = right + direction * (rightOnly ? 24 : 8);
  const int goalR = rightOnly ? constrain(requestedR, 2601, 2665) : requestedR;
  // Local envelope around the filmed, clear pose for this bench setup.
  const char *result = "precheck";
  int l = left, r = right;
  if (goalR != right && left >= 2467 && left <= 2531 && right >= 2601 && right <= 2665 &&
      goalL >= 2467 && goalL <= 2531 && goalR >= 2601 && goalR <= 2665 &&
      wristByte(11, REG_TORQUE) == 0 && wristByte(12, REG_TORQUE) == 0 &&
      (rightOnly || wristInLimits(11,left,goalL)) && wristInLimits(12,right,goalR) &&
      wristLoadOk(11) && wristLoadOk(12) && wristGoals(left, right, rightOnly)) {
    wristTorque(1, rightOnly);
    if (wristByte(11, REG_TORQUE) == (rightOnly ? 0 : 1) && wristByte(12, REG_TORQUE) == 1 &&
        wristGoals(goalL, goalR, rightOnly)) {
      result = "timeout";
      for (unsigned started = millis(); millis() - started < (rightOnly ? 2300u : 1000u);) {
        delay(20);
        l = readPos(11); r = readPos(12);
        if (Serial.available() || l < 0 || r < 0 || !wristLoadOk(11) ||
            !wristLoadOk(12) || abs(l-left)>12 || abs(r-right)>(rightOnly ? 28 : 12) ||
            (rightOnly ? abs(l-left)>3 : direction*(l-left)>3) || direction*(r-right)<-3) {
          result = "stop"; break;
        }
        if (abs(l-goalL)<=2 && abs(r-goalR)<=2) {result = "arrived"; break;}
      }
    }
  }
  wristTorque(0);
  const int offL = wristByte(11, REG_TORQUE), offR = wristByte(12, REG_TORQUE);
  Serial.printf("pitch %s start %d %d end %d %d torque %d %d\n",result,left,right,l,r,offL,offR);
}

// Approach the first recorded manual-stroke pose in independently observed steps.
// The left servo can start below its configured minimum with torque off. In
// that case issue only an in-range goal, towards the range, at the same speed.
void approachManualPose(bool lift=false, int roll=0) {
  const int left=readPos(11), right=readPos(12);
  const int goalL=roll?left+roll:lift?max(2560,left-32):min(2643,left+32);
  const int goalR=roll?right+roll:lift?min(2658,right+32):max(2470,right-32);
  const char *result="precheck";
  int l=left, r=right;
  uint8_t limits[4];
  const bool gotLimits=readRegs(11,9,4,limits)==4;
  const int lo=gotLimits ? limits[0]+256*limits[1] : -1;
  const bool recovering=gotLimits && left<lo && lo-left<=32;
  if (left>=2528 && left<=2785 && right>=2400 && right<=2670 &&
      goalL<=2781 && goalR>=2401 && goalR<=2670 &&
      wristInLimits(11,recovering?lo:left,goalL) && wristInLimits(12,right,goalR) &&
      wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
      wristLoadOk(11) && wristLoadOk(12) && wristGoals(recovering?goalL:left,right)) {
    wristTorque(1);
    if (wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1 && wristGoals(goalL,goalR)) {
      result="timeout";
      int lastL=left,lastR=right;
      unsigned started=millis(),last=started;
      while(millis()-started<2800) {
        delay(20);
        l=readPos(11); r=readPos(12);
        if(l<min(left,goalL)-4 || l>max(left,goalL)+4 || r>max(right,goalR)+4 || r<min(right,goalR)-4 ||
           !wristLoadOk(11) || !wristLoadOk(12) || Serial.available()) {result="stop";break;}
        if (millis()-last>=100) {
          if(abs(l-lastL)>7 || abs(r-lastR)>7) {result="speed stop";break;}
          last=millis();lastL=l;lastR=r;
        }
        if(abs(l-goalL)<=2 && abs(r-goalR)<=2){result="arrived";break;}
      }
    }
  }
  wristTorque(0);
  Serial.printf("approach %s start %d %d end %d %d torque %d %d\n",result,left,right,l,r,wristByte(11,REG_TORQUE),wristByte(12,REG_TORQUE));
}

// Probe near the glass and release to the measured starting pose.
void probeManualPose() {
  const int l0=readPos(11),r0=readPos(12);
  const int homeL=max(2560,l0),goL=homeL+12,goR=r0-12;
  const char *result="precheck";
  int l=l0,r=r0,lowestR=r0,highestL=l0;
  if(l0>=2558 && l0<=2643 && r0>=2470 && r0<=2665 &&
     wristInLimits(11,homeL,goL) && wristInLimits(12,r0,goR) &&
     wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 &&
     wristLoadOk(11) && wristLoadOk(12) && wristGoals(homeL,r0)) {
    wristTorque(1);
    bool ok=wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1;
    for(int phase=0;ok && phase<2;++phase){
      int targetL=phase?homeL:goL,targetR=phase?r0:goR;
      ok=wristGoals(targetL,targetR);
      result=ok?(phase?"release timeout":"probe timeout"):"goal readback failed";
      for(unsigned t=millis();ok && millis()-t<1500;){
        delay(20);l=readPos(11);r=readPos(12);
        highestL=max(highestL,l);lowestR=min(lowestR,r);
        if(l<l0-3 || l>goL+3 || r<goR-3 || r>r0+3 ||
           !wristLoadOk(11) || !wristLoadOk(12) || Serial.available()){
          result="stop";ok=false;break;
        }
        if(abs(l-targetL)<=2 && abs(r-targetR)<=2){
          result=phase?"released":"reached";break;
        }
      }
    }
  }
  wristTorque(0);
  Serial.printf("probe %s start %d %d peak %d %d end %d %d torque %d %d\n",
    result,l0,r0,highestL,lowestR,l,r,wristByte(11,REG_TORQUE),wristByte(12,REG_TORQUE));
}

// First surface stroke: measured touch, small wrist roll, then measured lift.
void workshopStroke() {
  const int left=readPos(11),right=readPos(12);
  int l=left,r=right,ends[3][2]={};
  int stages=0;
  const char *result="precheck";
  bool ok=abs(left-2570)<=8 && abs(right-2615)<=8 &&
          wristInLimits(11,left,2624) && wristInLimits(12,right,2584) &&
          wristLoadOk(11) && wristLoadOk(12) &&
          wristByte(11,REG_TORQUE)==0 && wristByte(12,REG_TORQUE)==0 && wristGoals(left,right);
  const int goals[][2]={{2600,2584},{2624,2608},{2570,2615}};
  if(ok){wristTorque(1);ok=wristByte(11,REG_TORQUE)==1 && wristByte(12,REG_TORQUE)==1;}
  for(int i=0;ok && i<3;++i){
    int x=goals[i][0],y=goals[i][1];
    ok=wristGoals(x,y);result="goal verification";
    if(!ok)break;
    int prevL=l,prevR=r;
    unsigned start=millis(),last=start;
    result="timeout";
    while(millis()-start<3200) {
      delay(20);l=readPos(11);r=readPos(12);
      if(l<2558 || l>2628 || r<2580 || r>2628 || !wristLoadOk(11) || !wristLoadOk(12) || Serial.available()){ok=false;result="stop";break;}
      if(millis()-last>=100){
        if(abs(l-prevL)>7 || abs(r-prevR)>7){ok=false;result="speed stop";break;}
        prevL=l;prevR=r;last=millis();
      }
      if(abs(l-x)<=4 && abs(r-y)<=4){result="settled";break;}
    }
    ends[i][0]=l;ends[i][1]=r;stages=i+1;
    if(i==0 && (abs(l-x)>6 || abs(r-y)>6)) ++i; // lift after a missed approach
  }
  wristTorque(0);
  Serial.printf("stroke %s phases %d positions %d %d / %d %d / %d %d torque %d %d\n",result,stages,ends[0][0],ends[0][1],ends[1][0],ends[1][1],ends[2][0],ends[2][1],wristByte(11,REG_TORQUE),wristByte(12,REG_TORQUE));
}

BLDCDriver3PWM pipMiddle(2,22,23,17);
void middlePipJog(int direction) {
  auto &driver=pipMiddle;
  auto &sensor=mux0;
  sensor.getSensorAngle();
  const int start=sensor.lastRaw();
  if(start<0){Serial.println("missing encoder");return;}
  driver.voltage_power_supply=12;
  driver.voltage_limit=1;
  if(!driver.initialized && !driver.init()){Serial.println("driver init failed");return;}
  driver.enable();
  float peak=0, displacement=0, previous=0;
  const char *result="timeout";
  uint32_t begin=millis(),sample=begin;
  while(millis()-begin<2200){
    const uint32_t ms=millis()-begin;
    sensor.getSensorAngle();
    const int now=sensor.lastRaw();
    if(now<0){result="encoder lost";break;}
    displacement=(((now-start+6144)%4096)-2048)*360.f/4096.f;
    peak=max(peak,fabsf(displacement));
    if(direction*displacement < -1.1f){result="direction stop";break;}
    if(peak>=14.5f){result="travel limit";break;}
    if(Serial.available()){result="serial stop";break;}
    if(millis()-sample>=60){
      if(fabsf(displacement-previous)>1.2f){result="speed stop";break;}
      previous=displacement;sample=millis();
    }
    if(ms>1200 && peak<1.f){result="no motion";break;}
    const float target=direction*min(10.f, ms*0.012f);
    if(ms>=834 && fabsf(target-displacement)<0.4f){result="arrived";break;}
    const float effort=constrain((target-displacement)*0.075f,-0.50f,0.50f);
    const float zero=3.0296f;
    const float electrical=-now*(7.f*_2PI/4096.f)-zero;
    const float alpha=effort*sinf(electrical);
    const float beta=-effort*cosf(electrical);
    driver.setPwm(0.5f+alpha,0.5f-0.5f*alpha+0.8660254f*beta,
                  0.5f-0.5f*alpha-0.8660254f*beta);
    delay(2);
  }
  driver.disable();
  Serial.printf("disabled %s, final %.1f deg peak %.1f deg elapsed %lu ms\n",result,displacement,peak,millis()-begin);
}

#include "middle_finger_stroke.h"
#include "middle_pip_hold.h"
#ifdef HAND_A1_ON_ENC4
#include "swapped_index_mcp.h"
#else
#include "index_splay_hold.h"
#endif
#include "wrist_waypoint.h"
#include "demo_stroke.h"
#include "hop_stroke.h"
#include "kick_link.h"
#include "paired_wrist.h"
#include "wrist_qualification.h"
#include "middle_contact.h"
#include "middle_probe.h"
#ifdef HAND_A1_ON_ENC4
#include "swapped_touch_approach.h"
#include "swapped_breakaway.h"
#endif

void setup() {
  for(auto &a:BENCH_AXES) {pinMode(a.pin_enable,OUTPUT); digitalWrite(a.pin_enable,LOW);}
  for(int p:allCs) {pinMode(p,OUTPUT); digitalWrite(p,HIGH);}
  Serial.begin(115200);
  SPI.begin();
  busBegin(); wristTorque(0); mux0.init(); mux1.init();
}
void loop() {
  int cmd=readHandCommand();
#ifdef HAND_A1_ON_ENC4
  if(cmd=='I' || cmd=='E' || cmd=='O' || cmd=='e' || cmd=='4'){
    Serial.println("A4 disabled: ENC4 carries A1");return;
  }
  if(cmd=='0' || cmd=='\\'){swappedBreakaway(cmd!='0');return;}
  if(cmd=='w'){swappedIndexSupport(false,false,0,true);return;}
  if(cmd=='|' || cmd=='+'){swappedTouchApproach(cmd=='+');return;}
  if(cmd=='d' || cmd=='f' || cmd=='o'){
    swappedIndexSupport(false,false,cmd=='d'?1:cmd=='f'?2:3);return;
  }
  if(cmd=='='){swappedIndexSupport(true,true);return;}
  if(cmd=='~' || cmd=='/'){swappedIndexSupport(cmd=='/');return;}
  if(cmd=='^'){swappedIndexLift(false,true,true,1,true);return;}
  if(cmd=='(' || cmd==')' || cmd=='-' || cmd=='_'){
    const bool negative=cmd=='-' || cmd=='_';
    swappedIndexLift(cmd==')' || cmd=='_',true,true,negative?-1:1);return;
  }
  if(cmd=='7' || cmd=='9'){swappedIndexLift(cmd=='9',true,true);return;}
  if(cmd=='M' || cmd=='z' || cmd=='Q' || cmd=='X'){swappedIndexLift(cmd=='z' || cmd=='X',cmd=='Q' || cmd=='X');return;}
  if(cmd=='!' || cmd=='@'){swappedIndexProbe(cmd);return;}
  if(cmd=='?'){Serial.println("A1_ENC4_A4_OFF");return;}
#else
  if(cmd=='I' || cmd=='E' || cmd=='O' || cmd=='e'){indexSplayHold(cmd=='E' || cmd=='e',cmd=='O' || cmd=='e');return;}
  if(cmd=='?'){Serial.println("SPLAY_MCP_IDLE");return;}
#endif
  // A2 smooth support: raised negative/positive, then fixed-wrist equivalents.
  if(cmd=='$' || cmd=='%' || cmd=='#' || cmd=='&'){middlePipHold(cmd=='%' || cmd=='&'?1:-1,cmd=='#' || cmd=='&',true,true);return;}
  // Three-degree A2 contact identification: raised negative/positive, then fixed-wrist equivalents.
  if(cmd==':' || cmd==';' || cmd==',' || cmd=='.'){middlePipHold(cmd==';' || cmd=='.'?1:-1,cmd==',' || cmd=='.',true);return;}
  if(cmd=='[' || cmd==']' || cmd=='{' || cmd=='}'){middlePipHold(cmd==']' || cmd=='}'?1:-1,cmd=='{' || cmd=='}');return;}
  if(cmd=='2' || cmd=='b'){middlePipJog(cmd=='2'?1:-1);return;}
  if(cmd=='L'){middlePulse(-1,0,500,MiddlePulsePose::shallowLift);return;}
  if(cmd=='C' || cmd=='c'){middlePulse(1,0,900,MiddlePulsePose::shallowContact,cmd=='c');return;}
  if(cmd=='V'){middlePulse(1,0,900);return;}
  if(cmd=='<' || cmd=='>'){middlePulse(1,cmd=='>'?60:-60);return;}
  if(cmd=='A' || cmd=='a'){middlePulse(cmd=='A'?1:-1);return;}
  if(cmd=='y'){middleContact();return;}
  if(cmd=='Y'){middleContact(adjustedMiddleWindow);return;}
  if(cmd=='K' || cmd=='J'){kickLink(cmd=='J');return;}
  if(cmd=='1' || cmd=='6' || cmd=='8' || cmd=='G' || cmd=='Z'){wristQualification(cmd);return;}
  if(cmd=='T' || cmd=='U'){pairedWrist(cmd=='U');return;}
  if(cmd=='H' || cmd=='F'){hopStroke(cmd=='F');return;}
  if(cmd=='S'){demoStroke();return;}
  if(cmd=='N' || cmd=='n'){middleFingerStroke(false,cmd=='N'?1:-1);return;}
  if(cmd=='P' || cmd=='q'){middleFingerStroke(true,cmd=='P'?1:-1);return;}
  if(cmd=='x'){wristWaypoint();return;}
  if(cmd=='s'){workshopStroke();return;}
  if(cmd=='t'){probeManualPose();return;}
  if(cmd=='l' || cmd=='r'){approachManualPose(false,cmd=='l'?24:-24);return;}
  if(cmd=='g' || cmd=='k'){approachManualPose(cmd=='k');return;}
  if(cmd=='m'){
    for (uint8_t channel=0; channel<8; ++channel) {
      Wire.beginTransmission(MuxAS5600::mux_addr);
      Wire.write(uint8_t(1u << channel));
      int muxError=Wire.endTransmission();
      delayMicroseconds(100);
      int raw=-1, sensorError=-1;
      if (!muxError) {
        Wire.beginTransmission(0x36);
        Wire.write(uint8_t(0x0c));
        sensorError=Wire.endTransmission(false);
        if (!sensorError && Wire.requestFrom(uint8_t(0x36),uint8_t(2))==2) {
          int high=Wire.read();
          raw=((high<<8)|Wire.read()) & 4095;
        }
      }
      Serial.printf("mux %d select %d sensor %d raw %d\n",channel,muxError,sensorError,raw);
    }
    MuxAS5600::forceReselect();
    return;
  }
  if(cmd=='i'){
    for(int id=11;id<=12;++id){
      uint8_t g[6]={},a[4]={},v[8]={};
      int valid=readRegs(id,REG_GOAL,6,g)==6 && readRegs(id,9,4,a)==4 && readRegs(id,REG_POS,8,v)==8;
      Serial.printf("id %d valid %d mode %d torque %d limits %d %d goal %d speed %d pos %d load %d voltage %d temp %d\n",id,valid,wristByte(id,33),wristByte(id,40),a[0]+256*a[1],a[2]+256*a[3],g[0]+256*g[1],g[4]+256*g[5],v[0]+256*v[1],v[4]+256*v[5],v[6],v[7]);
    }
    return;
  }
  if(cmd=='j'){wristPitch(1,true);return;}
  if(cmd=='h'){wristHoldCheck();return;}
  if(cmd=='v'){Serial.println("WRIST_PITCH_1");return;}
  if(cmd=='p' || cmd=='u'){wristPitch(cmd=='p' ? 1 : -1);return;}
  if(cmd=='3'){testAxis(middleSplay,32,0.2416f,1);return;}
#ifndef HAND_A1_ON_ENC4
  if(cmd=='4'){testAxis(indexSplay,38,0.4644f,1);return;}
#endif
  if(cmd=='5'){testAxis(middleMcp,39,0.4564f,-1);return;}
  if(cmd=='B'){
    SPI.end();
    pinMode(11,OUTPUT); pinMode(13,OUTPUT); digitalWrite(13,LOW);
    for(int pin:allCs){
      unsigned up=bbReadDiag(pin,INPUT_PULLUP);
      unsigned down=bbReadDiag(pin,INPUT_PULLDOWN);
      Serial.printf("CS%d up=%04X down=%04X\n",pin,up,down);
    }
    pinMode(12,INPUT); SPI.begin(); return;
  }
  if(cmd=='D'){
    SPI.beginTransaction(SPISettings(500000,MSBFIRST,SPI_MODE1));
#ifdef HAND_A1_ON_ENC4
    const int pin=38;
#else
    const int pin=26;
#endif
    frame(pin,0xFFFF);
    unsigned a=frame(pin,0x4001), e=frame(pin,0x7FFD), d=frame(pin,0xC000);
    SPI.endTransaction();
    Serial.printf("angle=%04X error=%04X diag=%04X\n",a,e,d);
    return;
  }
  if(cmd=='W'){
    uint8_t t11=255,t12=255;
    readRegs(11,40,1,&t11); readRegs(12,40,1,&t12);
    Serial.printf("torque %u %u\n",t11,t12); return;
  }
  if(cmd!='R') return;
  SPI.beginTransaction(SPISettings(500000,MSBFIRST,SPI_MODE1));
  int v[4]; for(int i=0;i<4;i++) v[i]=readJointCount(cs[i]);
#ifdef HAND_A1_ON_ENC4
  v[0]=v[2];v[2]=-1;
#endif
  SPI.endTransaction();
  mux0.getSensorAngle(); mux1.getSensorAngle();
  const int left=readPos(11),right=readPos(12);
  Serial.printf("%lu %d %d %d %d %d %d %d %d\n",micros(),left,right,v[0],mux0.lastRaw(),v[1],v[2],v[3],mux1.lastRaw());
}
