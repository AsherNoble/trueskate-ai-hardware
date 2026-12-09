#!/usr/bin/env python3
"""Stitch the two GND pours with vias on a grid. Run after route.py import.

A candidate via is kept only if its full copper disc (plus margin) lies inside
the filled GND on BOTH layers, so it cannot approach another net; holes are
checked separately. Strict DRC re-verifies the result.
"""
import json, math
from pathlib import Path
import pcbnew as k
from generate import WIDTH, HEIGHT

V2 = Path(__file__).resolve().parents[1]
PCB = V2 / "design/tsai-foc6-v2.kicad_pcb"
VIA_D, VIA_DRILL, PITCH, MARGIN = .7, .3, 5.0, .1

b = k.LoadBoard(str(PCB))
# Idempotent: drop previous stitches only (recorded positions); router GND vias stay.
prev = Path(V2 / "design/data/ground-stitching.json")
old = {(round(p["x"], 3), round(p["y"], 3)) for p in json.loads(prev.read_text())} if prev.exists() else set()
for t in [t for t in b.GetTracks() if isinstance(t, k.PCB_VIA) and t.GetNetname() == "GND" and not t.IsLocked()
          and (round(k.ToMM(t.GetPosition().x), 3), round(k.ToMM(t.GetPosition().y), 3)) in old]:
    b.Delete(t)
k.ZONE_FILLER(b).Fill(b.Zones())
fills = {}
for z in b.Zones():
    if z.GetNetname() != "GND": continue
    poly = z.GetFilledPolysList(z.GetLayer()).CloneDropTriangulation()
    poly.Inflate(-k.FromMM(VIA_D / 2 + MARGIN), k.CORNER_STRATEGY_ROUND_ALL_CORNERS, k.FromMM(.01))
    fills[z.GetLayer()] = poly
assert set(fills) == {k.F_Cu, k.B_Cu}
holes = []
for f in b.GetFootprints():
    for p in f.Pads():
        d = max(k.ToMM(p.GetDrillSize().x), k.ToMM(p.GetDrillSize().y))
        if d: holes.append((k.ToMM(p.GetPosition().x), k.ToMM(p.GetPosition().y), d / 2, max(k.ToMM(p.GetSize().x), k.ToMM(p.GetSize().y)) / 2))
for t in b.GetTracks():
    if isinstance(t, k.PCB_VIA):
        holes.append((k.ToMM(t.GetPosition().x), k.ToMM(t.GetPosition().y), k.ToMM(t.GetDrillValue()) / 2, k.ToMM(t.GetWidth(k.F_Cu)) / 2))
gnd = b.GetNetsByName()["GND"]; added = []
# Routed GND tracks: keep stitch vias off them (avoids off-centre via/track joins).
gsegs = [(k.ToMM(t.GetStart().x), k.ToMM(t.GetStart().y), k.ToMM(t.GetEnd().x), k.ToMM(t.GetEnd().y), k.ToMM(t.GetWidth()) / 2)
         for t in b.GetTracks() if t.GetNetname() == "GND" and not isinstance(t, k.PCB_VIA)]
def off_gnd_tracks(x, y):
    for ax, ay, zx, zy, w in gsegs:
        dx, dy = zx - ax, zy - ay; L = dx * dx + dy * dy
        u = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / L)) if L else 0
        if math.hypot(x - ax - u * dx, y - ay - u * dy) < VIA_D / 2 + w + .05: return False
    return True
y = 2.5
while y < HEIGHT - 2:
    x = 2.5
    while x < WIDTH - 2:
        v = k.VECTOR2I(k.FromMM(x), k.FromMM(y))
        ok = all(poly.Contains(v) for poly in fills.values()) and off_gnd_tracks(x, y)
        # hole-to-hole >= .45 mm and via copper clear of any pad/via copper (same-net pads are fine but keep tidy)
        ok = ok and all(math.hypot(x - hx, y - hy) >= max(VIA_DRILL / 2 + hr + .45, VIA_D / 2 + cr + .2) for hx, hy, hr, cr in holes)
        ok = ok and all(math.hypot(x - ax, y - ay) >= VIA_D + .45 for ax, ay in added)
        if ok:
            via = k.PCB_VIA(b); via.SetPosition(v); via.SetWidth(k.FromMM(VIA_D)); via.SetDrill(k.FromMM(VIA_DRILL))
            via.SetLayerPair(k.F_Cu, k.B_Cu); via.SetViaType(k.VIATYPE_THROUGH); via.SetNet(gnd); b.Add(via)
            added.append((x, y))
        x += PITCH
    y += PITCH
k.ZONE_FILLER(b).Fill(b.Zones())

# Islands: a fill outline with no via and no GND THT pad inside is joined to
# nothing on the other layer. Search it on a 0.5 mm grid for a legal via spot.
def anchors():
    pts = [t.GetPosition() for t in b.GetTracks() if isinstance(t, k.PCB_VIA) and t.GetNetname() == "GND"]
    pts += [p.GetPosition() for f in b.GetFootprints() for p in f.Pads()
            if p.GetNetname() == "GND" and p.GetAttribute() == k.PAD_ATTRIB_PTH]
    return pts
island_report = []
for _ in range(3):
    zones = {z.GetLayer(): z for z in b.Zones() if z.GetNetname() == "GND"}
    raw = {L: z.GetFilledPolysList(L) for L, z in zones.items()}
    pts = anchors(); fixed = 0; stuck = []
    for L, polys in raw.items():
        other = fills[k.B_Cu if L == k.F_Cu else k.F_Cu]
        for i in range(polys.OutlineCount()):
            one = k.SHAPE_POLY_SET(); one.AddOutline(polys.Outline(i))
            for h in range(polys.HoleCount(i)): one.AddHole(polys.Hole(i, h))
            if any(one.Contains(p) for p in pts): continue
            inner = one.CloneDropTriangulation()
            inner.Inflate(-k.FromMM(VIA_D / 2 + MARGIN), k.CORNER_STRATEGY_ROUND_ALL_CORNERS, k.FromMM(.01))
            box = one.BBox(); spot = None
            yy = k.ToMM(box.GetY())
            while spot is None and yy <= k.ToMM(box.GetBottom()):
                xx = k.ToMM(box.GetX())
                while xx <= k.ToMM(box.GetRight()):
                    v = k.VECTOR2I(k.FromMM(xx), k.FromMM(yy))
                    if inner.Contains(v) and other.Contains(v) and off_gnd_tracks(xx, yy) and all(
                            math.hypot(xx - hx, yy - hy) >= max(VIA_DRILL / 2 + hr + .45, VIA_D / 2 + cr + .2) for hx, hy, hr, cr in holes):
                        spot = (xx, yy); break
                    xx += .5
                yy += .5
            c = one.BBox().Centre()
            if spot:
                via = k.PCB_VIA(b); via.SetPosition(k.VECTOR2I(k.FromMM(spot[0]), k.FromMM(spot[1])))
                via.SetWidth(k.FromMM(VIA_D)); via.SetDrill(k.FromMM(VIA_DRILL)); via.SetLayerPair(k.F_Cu, k.B_Cu)
                via.SetViaType(k.VIATYPE_THROUGH); via.SetNet(gnd); b.Add(via); added.append(spot)
                holes.append((spot[0], spot[1], VIA_DRILL / 2, VIA_D / 2)); fixed += 1
            else:
                stuck.append(dict(layer=b.GetLayerName(L), centre=[round(k.ToMM(c.x), 2), round(k.ToMM(c.y), 2)],
                                  area_mm2=round(one.Area() / 1e12, 2)))
    k.ZONE_FILLER(b).Fill(b.Zones())
    island_report = stuck
    if not fixed: break
for s_ in island_report: print("UNSTITCHED ISLAND", s_)

# Bridges: a stray group (isolated on both layers) is joined by a via placed
# where one of its fills overlaps a MAIN-group fill on the other layer.
from gnd_islands import groups_of
def shrink(poly):
    q = poly.CloneDropTriangulation()
    q.Inflate(-k.FromMM(VIA_D / 2 + MARGIN), k.CORNER_STRATEGY_ROUND_ALL_CORNERS, k.FromMM(.01)); return q
stray_left = []
for _ in range(8):
    gs, gfills = groups_of(b)
    if len(gs) == 1: stray_left = []; break
    poly_of = {key: (L, poly) for key, L, poly in gfills}
    main = [poly_of[n] for n in gs[0] if n[0] == "fill"]
    bridged = 0; stray_left = []
    for g in gs[1:]:
        done = False
        for n in [n for n in g if n[0] == "fill"]:
            L, sp = poly_of[n]; sp_in = shrink(sp)
            for mL, mp in main:
                if mL == L or done: continue
                mp_in = shrink(mp); box = sp.BBox()
                yy = k.ToMM(box.GetY())
                while not done and yy <= k.ToMM(box.GetBottom()):
                    xx = k.ToMM(box.GetX())
                    while xx <= k.ToMM(box.GetRight()):
                        v = k.VECTOR2I(k.FromMM(xx), k.FromMM(yy))
                        if sp_in.Contains(v) and mp_in.Contains(v) and off_gnd_tracks(xx, yy) and all(
                                math.hypot(xx - hx, yy - hy) >= max(VIA_DRILL / 2 + hr + .45, VIA_D / 2 + cr + .2) for hx, hy, hr, cr in holes):
                            via = k.PCB_VIA(b); via.SetPosition(v); via.SetWidth(k.FromMM(VIA_D)); via.SetDrill(k.FromMM(VIA_DRILL))
                            via.SetLayerPair(k.F_Cu, k.B_Cu); via.SetViaType(k.VIATYPE_THROUGH); via.SetNet(gnd); b.Add(via)
                            added.append((xx, yy)); holes.append((xx, yy, VIA_DRILL / 2, VIA_D / 2)); done = True; break
                        xx += .25
                    yy += .25
            if done: break
        if done: bridged += 1
        else: stray_left.append([x for x in g if x[0] in ("pad",)])
    k.ZONE_FILLER(b).Fill(b.Zones())
    if not bridged: break
for g in stray_left: print("UNBRIDGED GND GROUP with pads:", g)
k.SaveBoard(str(PCB), b, True)
(V2 / "design/data/ground-stitching.json").write_text(json.dumps([dict(x=round(x, 3), y=round(y, 3)) for x, y in added], indent=1) + "\n")
print(f"Added {len(added)} GND stitching vias ({PITCH} mm grid).")
