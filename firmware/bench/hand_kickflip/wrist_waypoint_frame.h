#pragma once
#include <ctype.h>
#include <stdlib.h>

// A timed-out waypoint owns the serial stream through its terminating LF.
// Discard its remainder before the single-byte command dispatcher runs.
static bool discardWaypointTail = false;
int readHandCommand() {
  if (!discardWaypointTail) return Serial.read();
  while (Serial.available()) {
    if (Serial.read() == '\n') {
      discardWaypointTail = false;
      break;
    }
  }
  return -1;
}

bool readWristWaypoint(int &x, int &y) {
  char line[24];
  unsigned used=0;
  bool valid=true;
  const unsigned start=millis();
  while (millis()-start<150) {
    const int c=Serial.read();
    if (c<0) continue;
    if (c=='\n') {
      if (!valid) return false;
      line[used]=0;
      char *afterX=nullptr,*afterY=nullptr;
      const long left=strtol(line,&afterX,10);
      if(afterX==line || !isspace(static_cast<unsigned char>(*afterX))) return false;
      const long right=strtol(afterX,&afterY,10);
      if(afterY==afterX) return false;
      while(isspace(static_cast<unsigned char>(*afterY))) ++afterY;
      if(*afterY || left<2560 || left>2781 || right<2401 || right>2725) return false;
      x=static_cast<int>(left);y=static_cast<int>(right);
      return true;
    }
    if (used+1 >= sizeof(line) || c==0) valid=false;
    else line[used++]=static_cast<char>(c);
  }
  discardWaypointTail=true;
  return false;
}

