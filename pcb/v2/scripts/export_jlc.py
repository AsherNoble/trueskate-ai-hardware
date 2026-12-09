#!/usr/bin/env python3
"""Write JLC Economic PCBA files (BOM + CPL) for the parts marked assembly=JLC,
plus a hand-solder list. Uses kicad-cli for positions. No upload, no order.

Rotations are KiCad's plus ROT_FIX, the per-part offsets JLC's placement
viewer showed were needed (checked 2026-12-08): their TSSOP-24 and SOT-363
models lie 90 deg from KiCad's, pin 1 bottom-left vs KiCad top-left.
D2 polarity and the SH sockets matched with no offset.
"""
import csv, json, subprocess, tempfile
from collections import defaultdict
from pathlib import Path

V2 = Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
OUT = V2 / "manufacturing"; OUT.mkdir(exist_ok=True)
parts = json.loads((V2 / "design/data/circuit.json").read_text())
jlc = {p["ref"]: p for p in parts if p["assembly"] == "JLC"}
with tempfile.TemporaryDirectory() as td:
    pos = Path(td) / "pos.csv"
    subprocess.run([CLI, "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
                    "-o", str(pos), str(V2 / "design/tsai-foc6-v2.kicad_pcb")], check=True, capture_output=True)
    rows = list(csv.DictReader(pos.open()))
placed = {r["Ref"]: r for r in rows}
ROT_FIX = {"U3": 270, "U4": 270}  # degrees CCW, added to KiCad's rotation
missing = sorted(set(jlc) - set(placed)); assert not missing, missing
with (OUT / "jlc-cpl.csv").open("w", newline="") as f:
    w = csv.writer(f); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for ref in sorted(jlc, key=lambda r: (r[0], int(''.join(c for c in r if c.isdigit())))):
        r = placed[ref]
        w.writerow([ref, r["PosX"] + "mm", r["PosY"] + "mm", "Top" if r["Side"] == "top" else "Bottom",
                    f'{(float(r["Rot"]) + ROT_FIX.get(ref, 0)) % 360:.6f}'])
groups = defaultdict(list)
for p in jlc.values(): groups[(p["value"], p["fp"].split(":")[1], p["lcsc"])].append(p["ref"])
with (OUT / "jlc-bom.csv").open("w", newline="") as f:
    w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for (value, fp, lcsc), refs in sorted(groups.items()): w.writerow([value, ",".join(sorted(refs)), fp, lcsc])
with (OUT / "hand-solder.csv").open("w", newline="") as f:
    w = csv.writer(f); w.writerow(["Reference", "Value", "Footprint", "Example LCSC", "Note"])
    for p in parts:
        if p["assembly"] != "JLC": w.writerow([p["ref"], p["value"], p["fp"].split(":")[1], p["lcsc"], p["note"]])
print(f"JLC: {len(jlc)} placements, {len(groups)} BOM lines; hand: {len(parts) - len(jlc)} parts.")
