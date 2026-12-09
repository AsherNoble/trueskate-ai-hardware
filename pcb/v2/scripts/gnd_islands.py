#!/usr/bin/env python3
"""Report GND copper groups not joined to the main ground (union-find over
fill outlines, vias, pads and GND tracks). Prints each stray group's fills."""
import math
from pathlib import Path
import pcbnew as k

PCB = Path(__file__).resolve().parents[1] / "design/tsai-foc6-v2.kicad_pcb"
def groups_of(b):
    """Return (groups, fills): groups = list of node lists, largest first."""
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def union(a, c): parent[find(a)] = find(c)
    fills = []
    for z in b.Zones():
        if z.GetNetname() != "GND": continue
        L = z.GetLayer(); polys = z.GetFilledPolysList(L)
        for i in range(polys.OutlineCount()):
            one = k.SHAPE_POLY_SET(); one.AddOutline(polys.Outline(i))
            for h in range(polys.HoleCount(i)): one.AddHole(polys.Hole(i, h))
            fills.append((("fill", b.GetLayerName(L), i), L, one))
    def touch(node, pt, layers):
        for key, L, poly in fills:
            if L in layers and poly.Contains(pt): union(node, key)
    for t in b.GetTracks():
        if t.GetNetname() != "GND": continue
        if isinstance(t, k.PCB_VIA):
            node = ("via", t.m_Uuid.AsString()); find(node); touch(node, t.GetPosition(), (k.F_Cu, k.B_Cu))
        else:
            node = ("trk", t.m_Uuid.AsString()); find(node)
            for pt in (t.GetStart(), t.GetEnd()): touch(node, pt, (t.GetLayer(),))
            for o in b.GetTracks():
                if o is t or o.GetNetname() != "GND": continue
                for pt in (t.GetStart(), t.GetEnd()):
                    if isinstance(o, k.PCB_VIA) and (o.GetPosition() - pt).EuclideanNorm() < o.GetWidth(k.F_Cu) / 2:
                        union(node, ("via", o.m_Uuid.AsString()))
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() != "GND": continue
            node = ("pad", f.GetReference(), p.GetNumber()); find(node)
            layers = (k.F_Cu, k.B_Cu) if p.GetAttribute() == k.PAD_ATTRIB_PTH else (k.F_Cu,)
            touch(node, p.GetPosition(), layers)
            for t in b.GetTracks():
                if t.GetNetname() == "GND" and not isinstance(t, k.PCB_VIA):
                    if any(p.HitTest(pt) for pt in (t.GetStart(), t.GetEnd())): union(node, ("trk", t.m_Uuid.AsString()))
    groups = {}
    for n in list(parent): groups.setdefault(find(n), []).append(n)
    out = sorted(groups.values(), key=len, reverse=True)
    return out, fills

if __name__ == "__main__":
    b = k.LoadBoard(str(PCB))
    gs, fills = groups_of(b); main = gs[0]
    for g in gs:
        if g is main: continue
        desc = []
        for n in g:
            if n[0] == "fill":
                poly = next(p for key, L, p in fills if key == n); c = poly.BBox().Centre()
                desc.append(f"{n[1]} fill @({k.ToMM(c.x):.1f},{k.ToMM(c.y):.1f}) {poly.Area()/1e12:.1f}mm2")
            elif n[0] == "pad": desc.append(f"pad {n[1]}.{n[2]}")
            else: desc.append(n[0])
        print("STRAY:", "; ".join(desc))
    print(f"{len(gs) - 1} stray GND groups; main group {len(main)} items")
