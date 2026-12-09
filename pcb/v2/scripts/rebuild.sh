#!/bin/sh
# Deterministic rebuild from frozen routes (no autorouter):
# generate -> replay design/routing/frozen-routes.json (signals, GND, stitching) -> checks -> JLC files.
# Use build.sh instead after any placement or net change (it re-routes).
cd "$(dirname "$0")/.." || exit 1
KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
step() {
  "$@" > review/step.log 2>&1; rc=$?
  grep -v -e wxApp -e "Debug:" -e "swig/python" review/step.log
  [ $rc -eq 0 ] || { echo "FAILED ($rc): $*"; exit $rc; }
}
[ -f design/routing/frozen-routes.json ] || { echo "no frozen routes; run build.sh then freeze.py"; exit 1; }
step $KP scripts/generate.py
step $KP scripts/route.py replay
scripts/check.sh final
step $KP -u scripts/gnd_islands.py
step python3 scripts/export_jlc.py
rm -f review/step.log
