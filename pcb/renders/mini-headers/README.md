# Deterministic Mini header renders

Generated with Blender 4.4.3 / Cycles CPU from explicit meshes. No generative image model is used.

Open `mini-three-angles.png`, `04-exploded-annotated.png` and `05-seated-annotated.png`.
Individual unannotated views and the editable `mini-headers.blend` are included.

## Geometry

The Mini outline and all 15 contact centres come from `pcb/sources/mini-geometry.json`. Four 2 mm mounting drills come from the pinned manufacturer PTH file via `extract_mini.drills()`. Counts asserted by the scene builder: 10 control + 3 phase + 2 power. Male long ends point underneath the Mini, solder tails and joints above. Female contacts share the identical local coordinates. Power contact spacing is 4.953 mm.

The carrier is a local substrate crop, not the entire populated carrier. Its sockets show the mechanical connection. Header body envelopes, seating heights, solder shapes and the Mini component packages are simplified. Final power receptacle/mating-part selection remains pending in the BOM; these renderings do not settle that choice. Numbered markers are camera projections of model coordinates; some components are hidden by the PCB from particular angles.

## Reproduce

Run Blender with `--background --python` and the absolute path to `pcb/scripts/render_mini_headers.py`. Then run `pcb/scripts/annotate_mini_headers.py` with Python and Pillow. Paths resolve from the scripts. Rendering does not modify the PCB or firmware. `provenance.json` records geometry and limitations.

The older AI images under `output/mini-headers` are superseded by these deterministic renders.
