#!/bin/sh
# Full v2 rebuild: generate -> export -> autoroute -> import -> stitch -> silkscreen -> checks -> JLC files.
# Every step must succeed; KiCad's wx debug chatter is filtered from the log only.
cd "$(dirname "$0")/.." || exit 1
KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
step() {
  "$@" > review/step.log 2>&1; rc=$?
  grep -v -e wxApp -e "Debug:" review/step.log
  [ $rc -eq 0 ] || { echo "FAILED ($rc): $*"; exit $rc; }
}
step $KP scripts/generate.py
step $KP scripts/route.py export
grep -q phase_guard design/routing/signals.dsn || { echo "FAILED: DSN lacks keepouts"; exit 1; }
$KP scripts/route.py run "${PASSES:-100}" > review/freerouting.log 2>&1 || { echo "FAILED: freerouting"; exit 1; }
grep "Auto-routing stage completed" review/freerouting.log | sed 's/.*final score/final score/'
step $KP scripts/route.py import
step $KP scripts/stitch.py
step $KP scripts/silkscreen.py
scripts/check.sh final
step python3 scripts/export_jlc.py
rm -f review/step.log
