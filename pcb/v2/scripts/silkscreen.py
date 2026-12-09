#!/usr/bin/env python3
"""v2 assembly silk in the v1 style (pcb/scripts/apply_silkscreen.py); millimetres.

Runs on the routed board after stitch.py and owns every F.SilkS drawing: Mini and
Teensy outlines, pin-1 markers, per-axis labels and pin legends, title block and a
blank number box. Copper is untouched. Run with KiCad's bundled Python.
"""
from pathlib import Path
import hashlib, json, math, subprocess, sys
import pcbnew as k

V2 = Path(__file__).resolve().parents[1]; V1 = V2.parent
PCB = V2 / 'design/tsai-foc6-v2.kicad_pcb'
clean = Path('/private/tmp') / ('tsai-v2-silk-' + hashlib.sha256(str(PCB).encode()).hexdigest()[:12] + '.kicad_pcb')
if '--clean' in sys.argv:
    b = k.LoadBoard(str(PCB))
    for item in list(b.GetDrawings()):
        if item.GetLayer() == k.F_SilkS: b.Remove(item)
    k.SaveBoard(str(clean), b, True); sys.exit(0)
# Object removal changes SWIG wrapper ownership; isolate cleanup in its own process (as v1).
subprocess.run([sys.executable, str(Path(__file__).resolve()), '--clean'], check=True, stdout=subprocess.DEVNULL)

HEIGHT, MID = 160, 10
BANKS = {'upper': [2, 3, 5], 'lower': [1, 4, 6]}
def ap(axis, x, y):
    bank = 'upper' if axis in BANKS['upper'] else 'lower'
    o = 8 + 35 * BANKS[bank].index(axis)
    return (o + x, y) if bank == 'upper' else (o + 26 - x, HEIGHT - y)

b = k.LoadBoard(str(clean)); fps = {f.GetReference(): f for f in b.GetFootprints()}
xy = lambda p: k.VECTOR2I(k.FromMM(p[0]), k.FromMM(p[1]))
mm = lambda p: (k.ToMM(p.x), k.ToMM(p.y))
texts, markers = [], []
def text(label, x, y, size=1, angle=0, justify=None):
    t = k.PCB_TEXT(b); t.SetText(label); t.SetPosition(xy((x, y))); t.SetLayer(k.F_SilkS)
    t.SetTextSize(xy((size, size))); t.SetTextThickness(k.FromMM(.15)); t.SetTextAngleDegrees(angle)
    if justify == 'left': t.SetHorizJustify(k.GR_TEXT_H_ALIGN_LEFT)
    b.Add(t); texts.append(t); return t
def line(a, z):
    s = k.PCB_SHAPE(b); s.SetShape(k.SHAPE_T_SEGMENT); s.SetStart(xy(a)); s.SetEnd(xy(z))
    s.SetLayer(k.F_SilkS); s.SetWidth(k.FromMM(.15)); b.Add(s)
def poly(pts):
    for a, z in zip(pts, pts[1:] + pts[:1]): line(a, z)
def marker(ref, point, direction):
    (x, y), (dx, dy) = point, direction; px, py = -dy, dx
    poly([(x + dx * .5, y + dy * .5), (x - dx * .4 + px * .4, y - dy * .4 + py * .4), (x - dx * .4 - px * .4, y - dy * .4 - py * .4)])
    markers.append(dict(reference=ref, point=[round(x, 3), round(y, 3)]))
def pad(ref, n): return mm(next(p for p in fps[ref].Pads() if p.GetNumber() == str(n)).GetPosition())
def pin1(ref, gap=1.9):
    """Arrow beyond pad 1 on the row axis, pointing at it."""
    (x1, y1), (x2, y2) = pad(ref, 1), pad(ref, 2)
    d = math.hypot(x1 - x2, y1 - y2); ux, uy = (x1 - x2) / d, (y1 - y2) / d
    marker(ref, (x1 + ux * gap, y1 + uy * gap), (-ux, -uy))

# ---- socketed modules: exact Mini silhouette + .35 mm, Teensy body + .35 mm ----
geo = json.loads((V1 / 'sources/mini-geometry.json').read_text())
outline = k.SHAPE_POLY_SET(); outline.NewOutline()
for x, y in geo['outline_polygon'][:-1]: outline.Append(k.FromMM(x), k.FromMM(y))
outline.Inflate(k.FromMM(.35), k.CORNER_STRATEGY_ROUND_ALL_CORNERS, k.FromMM(.005), True)
chain = outline.COutline(0); local = [mm(chain.CPoint(i)) for i in range(chain.PointCount())]
modules = {}
encoder = ['TODO'] + [f'{n} {s}' for n, s in enumerate(json.loads((V1 / 'design/data/design.json').read_text())['encoder_pin_order'], 1)]
for axis in range(1, 7):
    f = fps[f'J{10 + axis}']; ox, oy = mm(f.GetPosition()); a = math.radians(f.GetOrientationDegrees())
    world = lambda p: (ox + math.cos(a) * p[0] + math.sin(a) * p[1], oy - math.sin(a) * p[0] + math.cos(a) * p[1])
    body = [world(p) for p in local]; poly(body); modules[f'J{10 + axis}'] = body
    P = lambda x, y: ap(axis, x, y)
    # DRV8313 orientation icon in the gutter, pin-1 dot as on the Mini (v1 geometry).
    # A1 only: H4 sits at the v1 icon spot, so icon and A-label step up the gutter by 8 mm.
    dy = 8 if axis == 1 else 0
    poly([P(26.8, 21 + dy), P(29.2, 21 + dy), P(29.2, 25 + dy), P(26.8, 25 + dy)])
    for yy in (21.6, 22.4, 23.2, 24):
        for x0, x1 in ((26.3, 26.8), (29.2, 29.7)): line(P(x0, yy + dy), P(x1, yy + dy))
    cx, cy = P(27.25, 21.55 + dy)
    dot = k.PCB_SHAPE(b); dot.SetShape(k.SHAPE_T_CIRCLE); dot.SetCenter(xy((cx, cy))); dot.SetEnd(xy((cx + .15, cy)))
    dot.SetWidth(k.FromMM(.15)); dot.SetLayer(k.F_SilkS); b.Add(dot)
    for label, x, y, size in [(f'A{axis}', 28, 28.5 + dy, 1.5), (f'M{axis}', 5, 6.4, 1), (f'ENC{axis}', 17, 7, 1), (f'AS5600-{axis}', 28, 6.9, 1)]:
        text(label, *P(x, y), size)
    for n, label in enumerate(encoder): text(label, *P(28, 9.5 + 1.5 * n))
    sign = -1 if axis in BANKS['upper'] else 1
    marker(f'J{10 + axis}:control1', P(24.8, 23.16), (sign, 0))
    marker(f'J{10 + axis}:phase1', P(-.5, 21.636), (-sign, 0))
    for ref in (f'J{20 + axis}', f'J{30 + axis}', f'J{40 + axis}'): pin1(ref)
    # Bulk cap polarity: '+' outboard of pad 1.
    (x1, y1), (x2, y2) = pad(f'C{10 + axis}', 1), pad(f'C{10 + axis}', 2)
    text('+', x1 + (x1 - x2) * 1.25, y1 + (y1 - y2) * 1.25 - .3, 1.5)

teensy = [(.35, 60.76 + MID), (62.01, 60.76 + MID), (62.01, 79.24 + MID), (.35, 79.24 + MID)]
poly(teensy); modules['Teensy'] = teensy
text('USB →', 8.5, 81.5 + MID, 1, 180)
marker('J1', (1.97, 80.7 + MID), (0, -1)); marker('J2', (1.97, 59.3 + MID), (0, 1))
text('1', 3.8, 80.7 + MID); text('1', 3.8, 59.3 + MID)
text('Populate A1-A3 first', 31, 59.3 + MID)

# ---- mux, wrist, power, kill ----
text('I2C MUX 0x70 · ch = axis-1', 91, 87.6)
text('SPARE ch6/ch7', 90.35, 99.6); text('GND 3V3 SD6 SC6 SD7 SC7', 90.35, 101.6); pin1('J9')
text('WRIST STS3215', 161, 108.6)
for ref in ('J7', 'J8'): pin1(ref)
text('GND 12V DATA', 168.3, 120.5, 1, 270)
text('12V', 163, 103.4)
text('+12 V', 153.5, 56); text('GND', 154, 50.92); marker('J5', (158.3, 56), (1, 0))
text('F1 ATO · rate to supply', 143.5, 35, 1, 90)
text('KILL (NC) · open = motors off', 161.5, 78, 1, 90); marker('J6', (163.5, 92), (1, 0))
text('Q1 PMOS', 131, 18.5); text('G', 129.4, 26.6)

# ---- title block + blank number box (v1: 15 x 6 white, clear of every hole) ----
# Upper-bank gutter between the A2/A3 bulk caps and the Teensy: the only via-free 15 x 6.
text('TSAI-FOC6 v2 · 2026-12', 38, 51.8, 1.2)
text('Asher Noble · CC BY-NC', 38, 53.8)
text('github.com/AsherNoble/trueskate-ai-hardware', 38, 55.8)
holes = []
for f in b.GetFootprints():
    for p in f.Pads():
        r = p.GetBoundingBox()
        holes.append((*mm(p.GetPosition()), max(k.ToMM(r.GetWidth()), k.ToMM(r.GetHeight())) / 2 + .3))
    if f.GetReference().startswith('C1'):  # bulk-cap bodies (12.5 mm cans)
        holes.append((*mm(f.GetPosition()), 6.6))
for t in b.GetTracks():
    if isinstance(t, k.PCB_VIA): holes.append((*mm(t.GetPosition()), k.ToMM(t.GetDrillValue()) / 2 + .3))
def free(r): return all(math.hypot(max(r[0] - x, x - r[2], 0), max(r[1] - y, y - r[3], 0)) > rad for x, y, rad in holes)
box = next(r for y in [41.5 + d / 4 for d in range(9)] for x in [31 + d / 4 for d in range(13)]
           for r in [(x, y, x + 15, y + 6)] if free(r))
white = k.PCB_SHAPE(b); white.SetShape(k.SHAPE_T_RECT); white.SetStart(xy(box[:2])); white.SetEnd(xy(box[2:]))
white.SetWidth(k.FromMM(.15)); white.SetFilled(True); white.SetLayer(k.F_SilkS); b.Add(white)

# ---- independent audit: text off module bodies, >=1 mm / .15 mm ----
def inside(pt, pg):
    x, y = pt; c = False
    for (ax, ay), (bx, by) in zip(pg, pg[1:] + pg[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay): c = not c
    return c
record = []
for t in texts:
    r = t.GetBoundingBox(); (x0, y0), (x1, y1) = mm(r.GetPosition()), mm(r.GetEnd())
    pts = [(x0 + (x1 - x0) * i / 8, y0 + (y1 - y0) * j / 4) for i in range(9) for j in range(5)]
    for name, body in modules.items():
        hit = [p for p in pts if inside(p, body)] + [q for q in body if x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
        assert not hit, (t.GetText(), name, (x0, y0, x1, y1), hit[:3])
    assert k.ToMM(t.GetTextSize().y) >= 1 and k.ToMM(t.GetTextThickness()) >= .15
    record.append(dict(text=t.GetText(), box_mm=[round(v, 3) for v in (x0, y0, x1, y1)]))
k.SaveBoard(str(PCB), b, True)
(V2 / 'review/silkscreen.json').write_text(json.dumps(dict(texts=record, pin1_markers=markers, white_box_mm=box, white_box_clear_of_holes=True), indent=1) + '\n')
print('silk:', len(texts), 'labels,', len(markers), 'pin-1 markers, number box', box)
