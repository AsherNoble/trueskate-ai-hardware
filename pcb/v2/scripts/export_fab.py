#!/usr/bin/env python3
"""Export JLC fabrication files (Gerbers + Excellon drill) into one ZIP.
Refuses unless the last check (review/drc-final.json) is clean. No upload, no order."""
import json, shutil, subprocess, tempfile, zipfile
from pathlib import Path
V2 = Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PCB = V2 / "design/tsai-foc6-v2.kicad_pcb"
d = json.loads((V2 / "review/drc-final.json").read_text())
errors = [v for v in d["violations"] if v["severity"] == "error"]
assert not errors and not d["unconnected_items"] and not d["schematic_parity"], "DRC not clean: run check.sh first"
OUT = V2 / "manufacturing"; OUT.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    subprocess.run([CLI, "pcb", "export", "gerbers", "--layers", "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,Edge.Cuts",
                    "--subtract-soldermask", "--no-x2", "-o", str(td), str(PCB)], check=True, capture_output=True)
    subprocess.run([CLI, "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2",
                    "-o", str(td) + "/", str(PCB)], check=True, capture_output=True)
    files = sorted(p for p in td.iterdir() if p.is_file())
    z = OUT / "tsai-foc6-v2-gerbers.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in files: zf.write(p, p.name)
    print(f"{z.name}: {len(files)} files: " + ", ".join(p.name.replace('tsai-foc6-v2-', '') for p in files))
