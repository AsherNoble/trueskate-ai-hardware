#!/usr/bin/env python3
"""Freeze a verified routed board: dump every unlocked track/via (router signals,
router GND, stitching) to design/routing/frozen-routes.json. `route.py replay`
re-adds them onto a freshly generated board. Usage: freeze.py [board.kicad_pcb]"""
import hashlib, json, sys
from pathlib import Path
import pcbnew as k
V2 = Path(__file__).resolve().parents[1]
src = Path(sys.argv[1]) if len(sys.argv) > 1 else V2 / "design/tsai-foc6-v2.kicad_pcb"
b = k.LoadBoard(str(src)); items = []
mm = lambda p: [round(k.ToMM(p.x), 6), round(k.ToMM(p.y), 6)]
for t in b.GetTracks():
    if t.IsLocked(): continue
    if isinstance(t, k.PCB_VIA):
        items.append(dict(kind="via", net=t.GetNetname(), at=mm(t.GetPosition()), d=round(k.ToMM(t.GetWidth(k.F_Cu)), 4), drill=round(k.ToMM(t.GetDrillValue()), 4)))
    else:
        items.append(dict(kind="track", net=t.GetNetname(), layer=b.GetLayerName(t.GetLayer()), a=mm(t.GetStart()), z=mm(t.GetEnd()), w=round(k.ToMM(t.GetWidth()), 4)))
placement = sorted((f.GetReference(), round(k.ToMM(f.GetPosition().x), 4), round(k.ToMM(f.GetPosition().y), 4), round(f.GetOrientationDegrees(), 2)) for f in b.GetFootprints())
out = dict(placement_sha256=hashlib.sha256(json.dumps(placement).encode()).hexdigest(), items=items)
(V2 / "design/routing").mkdir(exist_ok=True)
(V2 / "design/routing/frozen-routes.json").write_text(json.dumps(out, indent=0) + "\n")
print(f"Froze {len(items)} items ({sum(i['kind']=='via' for i in items)} vias).")
