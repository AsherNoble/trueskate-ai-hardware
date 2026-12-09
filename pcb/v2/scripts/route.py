#!/usr/bin/env python3
"""Autoroute every signal net with Freerouting; power, GND and phases stay manual.

Run with KiCad's bundled Python:  route.py export  ->  route.py run  ->  route.py import
Mirrors v1 route_signals.py: the DSN marks manual copper as a fixed class, phase
corridors are keepouts, and only signal tracks come back from the session file.
"""
import os, shutil, subprocess, sys
from pathlib import Path
import pcbnew as k
from generate import WIDTH, HEIGHT, axis_point

V2 = Path(__file__).resolve().parents[1]
PCB = V2 / "design/tsai-foc6-v2.kicad_pcb"
EX = V2 / "design/routing"
TMP = Path(os.environ.get("ROUTE_TMP", "/private/tmp/tsai-v2-route"))  # Freerouting dislikes spaces
ROUTE_GND = os.environ.get("ROUTE_GND", "1") == "1"   # route GND as a real net (pour alone strands pockets)
MANUAL = ({"GND"} if not ROUTE_GND else set()) | {"12V_FUSED", "12V_IN", "12V_PREPOL", "POL_GATE"} | {f"A{i}_PH{n}" for i in range(1, 7) for n in (1, 2, 3)}

def signals(b):
    return sorted(str(n) for n in b.GetNetsByName().keys() if str(n) and str(n) not in MANUAL and not str(n).startswith("unconnected"))

def export():
    EX.mkdir(exist_ok=True); TMP.mkdir(exist_ok=True)
    b = k.LoadBoard(str(PCB))
    assert all(t.IsLocked() for t in b.GetTracks()), "export from the freshly generated board"
    dsn = EX / "signals.dsn"; assert k.ExportSpecctraDSN(b, str(dsn))
    s = dsn.read_text()
    s = s.replace('(width 200)', '(width 250)').replace('(clearance 200)', '(clearance 250)')
    s = s.replace('Via[0-1]_600:300_um', 'Via[0-1]_700:300_um')
    s = s.replace('(circle F.Cu 600)', '(circle F.Cu 700)').replace('(circle B.Cu 600)', '(circle B.Cu 700)')
    start = s.index('    (class kicad_default '); end = s.index('\n  )\n  (wiring', start)
    manual = sorted({t.GetNetname() for t in b.GetTracks()} | (MANUAL & {str(n) for n in b.GetNetsByName().keys()}))
    sig = [n for n in signals(b) if n not in manual]
    def cls(name, nets, width=250):
        q = lambda n: f'"{n}"' if any(c in n for c in '()/ ') else n
        return f'    (class {name} ' + ' '.join(q(n) for n in nets) + f'\n      (circuit (use_via "Via[0-1]_700:300_um"))\n      (rule (width {width}) (clearance 220))\n    )'
    if ROUTE_GND:
        import re
        s = re.sub(r'\n    \(plane GND \(polygon [FB]\.Cu 0[^)]*\)\)', '', s)
        assert '(plane GND' not in s, 'DSN GND plane removal'
        manual = [n for n in manual if n != 'GND']
        start = s.index('    (class kicad_default '); end = s.index('\n  )\n  (wiring', start)   # offsets moved
    sig_cls = [n for n in sig if n not in ('3V3', 'GND')]
    s = s[:start] + cls('Signals', sig_cls) + '\n' + cls('Supply3V3', ['3V3'], 400) + '\n' + (cls('Ground', ['GND'], 300) + '\n' if ROUTE_GND else '') + cls('Manual', manual) + s[end:]
    keep = []
    for i in range(1, 7):
        a, z = axis_point(i, -2, 0), axis_point(i, 12.5, 34.75)
        x0, y0, x1, y1 = min(a[0], z[0]), min(a[1], z[1]), max(a[0], z[0]), max(a[1], z[1])
        for layer in ('F.Cu', 'B.Cu'):
            keep.append(f'    (keepout phase_guard_{i}_{layer} (rect {layer} {x0*1000:g} {-y1*1000:g} {x1*1000:g} {-y0*1000:g}))')
    # Route inside an outline inset by 0.8 mm (0.5 mm edge rule + track half-width + margin),
    # so no track needs pulling inboard afterwards.
    old = f'(path pcb 0  {WIDTH*1000:g} -{HEIGHT*1000:g}  0 -{HEIGHT*1000:g}  0 0  {WIDTH*1000:g} 0  {WIDTH*1000:g} -{HEIGHT*1000:g})'
    assert s.count(old) == 1, "DSN boundary"
    e = 800; W, H = WIDTH * 1000, HEIGHT * 1000
    s = s.replace(old, f'(path pcb 0  {W-e:g} -{H-e:g}  {e} -{H-e:g}  {e} -{e}  {W-e:g} -{e}  {W-e:g} -{H-e:g})')
    # Freerouting treats plane-net (GND) wiring as transparent, so each locked GND
    # fanout becomes keepouts: the via, and the stub only beyond its own pad
    # (neighbouring pins keep their escape room).
    import json, math
    fan = [] if ROUTE_GND else json.loads((V2 / "design/data/gnd-fanouts.json").read_text())["fanouts"]
    pads = {(f.GetReference(), p.GetNumber()): p for f in b.GetFootprints() for p in f.Pads()}
    for g, f in enumerate(fan):
        (sx, sy), (ex, ey) = f["start"], f["end"]; r = f["via"] / 2 + .05
        keep += [f'    (keepout gnd_via_{g}_{L} (rect {L} {(ex-r)*1000:.0f} {-(ey+r)*1000:.0f} {(ex+r)*1000:.0f} {-(ey-r)*1000:.0f}))' for L in ('F.Cu', 'B.Cu')]
        p = pads[(f["ref"], f["pad"])]; half = max(k.ToMM(p.GetSize().x), k.ToMM(p.GetSize().y)) / 2 + .1
        L_ = math.hypot(ex - sx, ey - sy)
        if L_ > half + r:
            u = half / L_; ax, ay = sx + (ex - sx) * u, sy + (ey - sy) * u; w = .125 + .05
            x0, x1 = sorted((ax, ex)); y0, y1 = sorted((ay, ey))
            keep.append(f'    (keepout gnd_stub_{g} (rect F.Cu {(x0-w)*1000:.0f} {-(y1+w)*1000:.0f} {(x1+w)*1000:.0f} {-(y0-w)*1000:.0f}))')
    # J6 return trace and other locked GND segments not from a fanout: exact copper + margin.
    for t in b.GetTracks():
        if not ROUTE_GND and t.GetNetname() == "GND" and not isinstance(t, k.PCB_VIA) and k.ToMM(t.GetWidth()) > .5:
            a_, z_ = t.GetStart(), t.GetEnd(); w = k.ToMM(t.GetWidth()) / 2 + .05
            x0, x1 = sorted((k.ToMM(a_.x), k.ToMM(z_.x))); y0, y1 = sorted((k.ToMM(a_.y), k.ToMM(z_.y)))
            keep.append(f'    (keepout gnd_trace_{len(keep)} (rect {b.GetLayerName(t.GetLayer())} {(x0-w)*1000:.0f} {-(y1+w)*1000:.0f} {(x1+w)*1000:.0f} {-(y0-w)*1000:.0f}))')
    anchor = '\n    (via "Via[0-1]_700:300_um" "Via'
    assert s.count(anchor) == 1, "DSN via list anchor"
    s = s.replace(anchor, '\n' + '\n'.join(keep) + anchor, 1)
    dsn.write_text(s); shutil.copy(dsn, TMP / "signals.dsn")
    print(f"Exported {len(sig)} signal nets; manual class: {len(manual)} nets.")

def run(passes="100"):
    cmd = ["freerouting", "-de", str(TMP / "signals.dsn"), "-do", str(TMP / "signals.ses"), "-mp", passes,
           "--gui.enabled=false", "--api_server.enabled=false", "--usage_and_diagnostic_data.disable_analytics=true",
           "-inc", "Manual"]
    subprocess.run(cmd, check=True)
    shutil.copy(TMP / "signals.ses", EX / "signals.ses")

def imp():
    routed = k.LoadBoard(str(PCB)); assert k.ImportSpecctraSES(routed, str(EX / "signals.ses"))
    b = k.LoadBoard(str(PCB)); nets = b.GetNetsByName(); sig = set(signals(b)); n = 0
    for t in routed.GetTracks():
        if t.GetNetname() not in sig or t.IsLocked(): continue
        c = t.Duplicate(); c.SetNet(nets[t.GetNetname()]); c.SetLocked(False)
        if isinstance(c, k.PCB_VIA) and k.ToMM(c.GetWidth(k.F_Cu)) <= .71:
            c.SetWidth(k.FromMM(.68))      # +10 um over the router's rounding; annulus .19 (rule .15)
        if not isinstance(c, k.PCB_VIA):
            c.SetWidth(max(c.GetWidth(), k.FromMM(.2)))
        b.Add(c); n += 1
    k.ZONE_FILLER(b).Fill(b.Zones()); k.SaveBoard(str(PCB), b, True)
    print(f"Imported {n} signal items; manual copper untouched.")

def replay():
    """Re-add frozen routed copper (freeze.py) onto the freshly generated board."""
    import hashlib, json
    fr = json.loads((EX / "frozen-routes.json").read_text())
    b = k.LoadBoard(str(PCB)); nets = b.GetNetsByName()
    placement = sorted((f.GetReference(), round(k.ToMM(f.GetPosition().x), 4), round(k.ToMM(f.GetPosition().y), 4), round(f.GetOrientationDegrees(), 2)) for f in b.GetFootprints())
    assert hashlib.sha256(json.dumps(placement).encode()).hexdigest() == fr["placement_sha256"], \
        "placement changed since the routes were frozen: re-route with build.sh"
    xy = lambda p: k.VECTOR2I(k.FromMM(p[0]), k.FromMM(p[1]))
    for it in fr["items"]:
        if it["kind"] == "via":
            v = k.PCB_VIA(b); v.SetPosition(xy(it["at"])); v.SetWidth(k.FromMM(it["d"])); v.SetDrill(k.FromMM(it["drill"]))
            v.SetLayerPair(k.F_Cu, k.B_Cu); v.SetViaType(k.VIATYPE_THROUGH); v.SetNet(nets[it["net"]]); b.Add(v)
        else:
            t = k.PCB_TRACK(b); t.SetStart(xy(it["a"])); t.SetEnd(xy(it["z"])); t.SetWidth(k.FromMM(it["w"]))
            t.SetLayer(b.GetLayerID(it["layer"])); t.SetNet(nets[it["net"]]); b.Add(t)
    k.ZONE_FILLER(b).Fill(b.Zones()); k.SaveBoard(str(PCB), b, True)
    print(f"Replayed {len(fr['items'])} frozen items.")

if __name__ == "__main__":
    {"export": export, "run": lambda: run(*sys.argv[2:]), "import": imp, "replay": replay}[sys.argv[1]]()
