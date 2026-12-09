#!/usr/bin/env python3
"""Render the populated v2 carrier: native KiCad models plus simplified plug-in bodies and
cable pigtails cut short past the board edge. Port of pcb/scripts/render_assembly.py (v1).
Run with KiCad's bundled Python. Does not modify the electrical design.
"""
import json, math, hashlib, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pcbnew as k

V2 = Path(__file__).resolve().parents[1]; V1 = V2.parent; OUT = V2 / 'renders'
PCB = V2 / 'design/tsai-foc6-v2.kicad_pcb'
source_hash = hashlib.sha256(PCB.read_bytes()).hexdigest()
b = k.LoadBoard(str(PCB)); fps = {f.GetReference(): f for f in b.GetFootprints()}
shapes = ['#VRML V2.0 utf8\n']
black = (.035, .04, .045); silver = (.65, .68, .72); gold = (.72, .51, .16); blue = (.025, .14, .32)
green = (.025, .27, .14); white = (.85, .86, .83); tan = (.55, .43, .27)
WIRE = dict(red=(.62, .05, .04), black=(.05, .05, .055), yellow=(.8, .62, .05), blue=(.05, .2, .6),
            green=(.05, .42, .12), white=(.82, .82, .8), grey=(.35, .36, .38), orange=(.8, .35, .05))
def mat(c): return 'appearance Appearance { material Material { diffuseColor %s specularColor .2 .2 .2 shininess .3 } }' % ' '.join(map(str, c))
def coords(p): return p[0] / 2.54, -p[1] / 2.54, p[2] / 2.54
def box(p, size, c):
    shapes.append('Transform { translation %s children [ Shape { %s geometry Box { size %s } } ] }\n' % (' '.join(map(str, coords(p))), mat(c), ' '.join(str(v / 2.54) for v in size)))
def cyl(p, r, h, c):
    shapes.append('Transform { translation %s rotation 1 0 0 1.57079632679 children [ Shape { %s geometry Cylinder { radius %s height %s } } ] }\n' % (' '.join(map(str, coords(p))), mat(c), r / 2.54, h / 2.54))
def mesh(pts, faces, c):
    shapes.append('Shape { %s geometry IndexedFaceSet { solid FALSE coord Coordinate { point [ %s ] } coordIndex [ %s ] } }\n' % (mat(c), ','.join(' '.join(map(str, coords(p))) for p in pts), ','.join(' '.join(map(str, f)) + ',-1' for f in faces)))
def prism(poly, z, h, color):
    # As v1: explicit ear-clipping, KiCad's VRML importer mis-renders large concave faces.
    clean = []
    for p in poly:
        if not clean or math.dist(p, clean[-1]) > 1e-7: clean.append(p)
    if math.dist(clean[0], clean[-1]) < 1e-7: clean.pop()
    poly = clean
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1])) > 0: poly.reverse()
    def cross(a, b, c): return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    ids = list(range(len(poly))); tri = []
    while len(ids) > 3:
        for j in range(len(ids)):
            ia, ib, ic = ids[j - 1], ids[j], ids[(j + 1) % len(ids)]; a, b_, c = poly[ia], poly[ib], poly[ic]
            if cross(a, b_, c) >= -1e-12: continue
            if any(cross(a, b_, poly[q]) < -1e-10 and cross(b_, c, poly[q]) < -1e-10 and cross(c, a, poly[q]) < -1e-10 for q in ids if q not in (ia, ib, ic)): continue
            tri.append([ia, ib, ic]); ids.pop(j); break
        else: raise RuntimeError('Cannot triangulate Mini outline')
    tri.append(ids); n = len(poly)
    pts = [(x, y, zz) for zz in (z, z + h) for x, y in poly]
    mesh(pts, [list(reversed(t)) for t in tri] + [[i + n for i in t] for t in tri] + [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)], color)

def spline(P, step=.8):
    """Centripetal Catmull-Rom through P (no overshoot), sampled every ~step mm."""
    def sub(a, b): return [a[i] - b[i] for i in range(3)]
    def lin(a, wa, b, wb): return [a[i] * wa + b[i] * wb for i in range(3)]
    P = [lin(P[0], 2, P[1], -1)] + [list(p) for p in P] + [lin(P[-1], 2, P[-2], -1)]; out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1:i + 3]
        d = lambda a, b: max(math.dist(a, b), 1e-6) ** .5
        t0 = 0; t1 = d(p0, p1); t2 = t1 + d(p1, p2); t3 = t2 + d(p2, p3)
        n = max(3, int(math.dist(p1, p2) / step))
        for j in range(n):
            t = t1 + (t2 - t1) * j / n
            a1 = lin(p0, (t1 - t) / (t1 - t0), p1, (t - t0) / (t1 - t0)); a2 = lin(p1, (t2 - t) / (t2 - t1), p2, (t - t1) / (t2 - t1))
            a3 = lin(p2, (t3 - t) / (t3 - t2), p3, (t - t2) / (t3 - t2))
            b1 = lin(a1, (t2 - t) / (t2 - t0), a2, (t - t0) / (t2 - t0)); b2 = lin(a2, (t3 - t) / (t3 - t1), a3, (t - t1) / (t3 - t1))
            out.append(lin(b1, (t2 - t) / (t2 - t1), b2, (t - t1) / (t2 - t1)))
    return out + [P[-2]]
def wire(P, r, c, cut=None):
    """Insulated wire as a tube mesh; `cut` adds a short bare copper tip at the free end."""
    pts = spline(P); ring = 10; verts = []; faces = []
    up = [0, 0, 1]
    for i, p in enumerate(pts):
        q = pts[min(i + 1, len(pts) - 1)]; o = pts[max(i - 1, 0)]
        t = [q[j] - o[j] for j in range(3)]; L = math.sqrt(sum(v * v for v in t)) or 1; t = [v / L for v in t]
        ref = up if abs(t[2]) < .9 else [1, 0, 0]
        u = [t[1] * ref[2] - t[2] * ref[1], t[2] * ref[0] - t[0] * ref[2], t[0] * ref[1] - t[1] * ref[0]]
        Lu = math.sqrt(sum(v * v for v in u)); u = [v / Lu for v in u]
        w = [t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0]]
        for a in range(ring):
            ang = 2 * math.pi * a / ring
            verts.append([p[j] + r * (math.cos(ang) * u[j] + math.sin(ang) * w[j]) for j in range(3)])
    n = len(pts)
    for i in range(n - 1):
        for a in range(ring): faces.append([i * ring + a, (i + 1) * ring + a, (i + 1) * ring + (a + 1) % ring, i * ring + (a + 1) % ring])
    faces.append(list(range(ring))[::-1]); faces.append([(n - 1) * ring + a for a in range(ring)])
    mesh(verts, faces, c)
    if cut:
        e, f = pts[-1], pts[-2]; d = [e[j] - f[j] for j in range(3)]; L = math.sqrt(sum(v * v for v in d)) or 1
        wire([e, [e[j] + d[j] / L * cut for j in range(3)]], r * .45, (.78, .45, .2))

def mm(p): return k.ToMM(p.x), k.ToMM(p.y)
def transform(f, x, y):
    ox, oy = mm(f.GetPosition()); a = math.radians(f.GetOrientationDegrees())
    return ox + math.cos(a) * x + math.sin(a) * y, oy - math.sin(a) * x + math.cos(a) * y
def pad(ref, n): return mm(next(p for p in fps[ref].Pads() if p.GetNumber() == str(n)).GetPosition())

# ---- six Minis (v1 geometry and seating) ----
geo = json.loads((V1 / 'sources/mini-geometry.json').read_text())
for i in range(1, 7):
    f = fps[f'J{10 + i}']; prism([transform(f, *p) for p in geo['outline_polygon'][:-1]], 9.0, 1.6, blue)
    for p in f.Pads():
        x, y = mm(p.GetPosition()); box((x, y, 8.2), (.64, .64, 5.0), gold); cyl((x, y, 10.66), .85, .12, silver)
        if p.GetNumber() in ('VIN', 'GND'): cyl((x, y, 3.9), 1.05, 7.8, gold); cyl((x, y, 7.9), .65, .15, black)
    x, y = transform(f, 6, 8.2); box((x, y, 11.35), (6, 7, .95), black)
    for dx in (-3.6, 3.6):
        for q in range(6): box((x + dx, y - 2.5 + q, 10.95), (.7, .45, .25), silver)
    x, y = transform(f, 15, 13); cyl((x, y, 13.2), 2.8, 5.2, black); cyl((x, y, 15.84), 2.65, .12, silver)
    x, y = transform(f, 14, 3); box((x, y, 11.1), (3, 4, 1), black)
    for q in range(5):
        x, y = transform(f, 3 + q * 2.3, 13.4); box((x, y, 10.95), (1.1, .65, .55), tan)

# ---- Teensy 4.1 (v1 geometry, corridor moved down 10 mm) ----
TY = 80
box((31.18, TY, 9.8), (60.96, 17.78, 1.6), green)
for ref in ('J1', 'J2'):
    for p in fps[ref].Pads(): x, y = mm(p.GetPosition()); box((x, y, 8.4), (.64, .64, 4), gold); cyl((x, y, 10.65), .85, .12, silver)
box((33, TY, 11.4), (9, 9, 1.6), black); box((56.66, TY, 11.6), (10, 12, 2), silver); box((56.66, TY, 12.64), (7, 10, .1), black)
box((2.8, TY, 12), (5.6, 7.5, 2.8), silver); box((-.02, TY, 12), (.12, 5.8, 1.6), black); box((12, TY + 4, 11.1), (4, 2.8, 1), black)
for q in range(8): box((22 + q * 3, TY - 4.5, 10.95), (.6, 1, .55), tan)
# micro-USB plug in the shell, lead cut 25 mm past the board edge
box((-4.6, TY, 12), (7, 8.5, 5.2), black)
wire([(-8, TY, 12), (-16, TY, 12), (-24, TY + 3, 10)], 1.6, WIRE['black'])

# ---- F1 holder + unmarked ATO fuse (v1 envelopes) ----
f = fps['F1']; cx, cy = transform(f, 6.735, 1.7)
box((cx, cy, 1.0), (6.73, 19.81, 2), black)
for dx in (-6.735, 6.735):
    x, y = transform(f, 6.735 + dx, 1.7)
    box((x, y, 4.3), (5.7, 3.6, 5.4), silver); box((x, y, 6.9), (1.6, 2.5, 1.0), black); box((x, y, 7.7), (.8, 1.0, 6), silver)
box((cx, cy, 12.2), (5.1, 19.1, 9.2), (.65, .68, .7)); box((cx, cy, 17), (5.1, 19.1, .6), black)

# ---- cable pigtails: plugged in, cut short past the board edge ----
TOP = 1.6; HDR = TOP + 2.5 + 6      # male-header pin tips (2.54 mm vertical)
def dupont(pins, colours, out, tail=24):
    """Dupont housing on a vertical male header; wires leave the top and run out past the edge."""
    xs, ys = [p[0] for p in pins], [p[1] for p in pins]
    cxp, cyp = sum(xs) / len(xs), sum(ys) / len(ys)
    box((cxp, cyp, TOP + 2.5 + 7), (max(xs) - min(xs) + 2.54, max(ys) - min(ys) + 2.54, 14), black)
    ox, oy = out
    for p, c in zip(pins, colours):
        top = TOP + 2.5 + 14
        wire([(p[0], p[1], top), (p[0], p[1], top + 5), (p[0] + ox * 6, p[1] + oy * 6, top + 6),
              (p[0] + ox * tail, p[1] + oy * tail, top + 1)], .6, WIRE[c], cut=1.6)
UPPER = {2, 3, 5}
for axis in range(1, 7):
    s = -1 if axis in UPPER else 1
    dupont([pad(f'J{20 + axis}', n) for n in (1, 2, 3)], ['red', 'yellow', 'blue'], (0, s))
    dupont([pad(f'J{40 + axis}', n) for n in (1, 2, 3, 4)], ['black', 'red', 'green', 'yellow'], (0, s))
    # JST SH plug in the edge-facing socket, six 28 AWG leads
    sh = [pad(f'J{30 + axis}', n) for n in range(1, 7)]; sx = sum(p[0] for p in sh) / 6
    edge = 0 if s < 0 else 160; py = edge + s * 1.8
    box((sx, py, TOP + 1.45), (7.2, 4.5, 2.7), white)
    for p, c in zip(sh, ['black'] * 6):
        wire([(p[0], py + s * 2.2, TOP + 1.45), (p[0], edge + s * 9, TOP + 2), (p[0] + (p[0] - sx) * .6, edge + s * 22, TOP + 3)], .3, WIRE[c], cut=1)

# wrist ports J7/J8: SPOX header (no library model) + plug, servo lead out the right edge
for ref in ('J7', 'J8'):
    P = [pad(ref, n) for n in (1, 2, 3)]; cx, cy = P[1]
    box((cx, cy, TOP + 3), (4.9, 8.2, 6), white); box((cx, cy, TOP + 6 + 3.5), (5.6, 8.8, 7), white)
    for p, c in zip(P, ['black', 'red', 'white']):
        wire([(cx, p[1], TOP + 13), (cx, p[1], TOP + 17), (cx + 6, p[1], TOP + 17), (190, p[1], TOP + 15)], .55, WIRE[c], cut=1.4)
# 12 V input into J5 (opening faces +x)
for n, c in ((1, 'red'), (2, 'black')):
    x, y = pad('J5', n); wire([(x + 3, y, TOP + 4.2), (176, y, TOP + 4.2), (194, y, TOP + 3)], 1.15, WIRE[c], cut=2.5)
# NC kill switch on J6
dupont([pad('J6', 1), pad('J6', 2)], ['white', 'grey'], (1, 0), tail=26)

(OUT / '.cache').mkdir(parents=True, exist_ok=True); (OUT / 'models').mkdir(exist_ok=True)
(OUT / '.gitignore').write_text('.cache/\n')
model = OUT / 'models/populated-components.wrl'; model.write_text(''.join(shapes))
f = k.FOOTPRINT(b); f.SetReference('ASSEMBLY_VISUAL_ONLY'); f.SetPosition(k.VECTOR2I(0, 0)); f.Reference().SetVisible(False); f.Value().SetVisible(False)
m = k.FP_3DMODEL(); m.m_Filename = str(model); f.Add3DModel(m); b.Add(f)
share = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels'
for fp in b.GetFootprints():
    for md in fp.Models(): md.m_Filename = md.m_Filename.replace('${KICAD10_3DMODEL_DIR}', share)
review = OUT / '.cache/populated-review.kicad_pcb'; k.SaveBoard(str(review), b, True)
cli = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
def render(spec):
    name, side, rot, zoom = spec
    cmd = [cli, 'pcb', 'render', '--width', '2000', '--height', '1600', '--quality', 'high', '--background', 'opaque', '--side', side, '--zoom', zoom, '--output', str(OUT / (name + '.png'))]
    if rot: cmd += ['--rotate', rot, '--perspective']
    cmd.append(str(review)); r = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (OUT / '.cache' / (name + '.log')).write_bytes(r.stdout)
with ThreadPoolExecutor(max_workers=3) as ex:
    list(ex.map(render, [('populated-top', 'top', None, '.82'), ('populated-bottom', 'bottom', None, '.82'), ('populated-perspective', 'top', '-35,0,25', '.68')]))
assert hashlib.sha256(PCB.read_bytes()).hexdigest() == source_hash
(OUT / 'provenance.json').write_text(json.dumps(dict(
    source_pcb_sha256=source_hash, geometry='v2 carrier; exact tagged Mini outline/contact placement (v1 geometry)',
    simplifications=['Mini component bodies and locations illustrative', 'Teensy PCB and header placement dimensioned; card illustrative',
                     'module seating heights illustrative', 'holder and unmarked fuse simplified envelopes',
                     'cables are pigtails cut short past the board edge; colours and routing illustrative',
                     'SPOX servo header modelled as a box (library model missing)']), indent=2) + '\n')
print('Rendered 3 populated views. Source PCB unchanged.')
