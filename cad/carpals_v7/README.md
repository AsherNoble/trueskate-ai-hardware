# Carpal v7, four-facet palm

Four planar facets follow the ORCA v2 finger joint axes in top view and meet at solved mitres. Palm normal thickness is 23 mm. Facet yaw is derived from the native joint rotation parameters: index 4.924 degrees, middle 0, ring -5 and pinky -10.946. The ledge under the knuckles is retained.

Each complete finger clevis is centred on its pillar mid-plane. Native expressions solve translation along its own full joint axis, allowing equal front and back stock (approximately 1.75 mm at the mounting datum). Pillar seams reference nominal mounting datums, avoiding a circular dependency. Local bearing seats, stops and angles remain the measured ORCA v2 geometry. Ring fork reliefs move with the ring joint.

The pinky end is trimmed against its measured joint side plane plus the shared perimeter stock allowance. A lower return is solved from the original palm-side plane. This removes the end flare without changing the ledge depth or main palm outline. `design_constraints.py` audits facet normals, mitres, wrist vertices and end-plane stock.

The palm is a new native polygon extrusion clipped to an angular outline. Its wrist transition uses 20 driven XYZ vertices and 24 triangle-to-point native loft solids, with planar faces checked before union. There are no imported body features or mesh conversions.

Native construction order: `build_v7.init()`, `palm()`, `palm_bevel()`, `finger(name)` for each finger, `thumb()`, then `mechanics_v7.ring_fork_clearance()`, `m3_holes()` and `build_v7.finish_joint_layout()`. Export the unbored reference before routing. Build `channel_sketch(i)` while rolled before the first body feature, restore the timeline end, then add `channel_pipe(i)` at the end. Save only with the full timeline restored.

Finger route controls follow the solved joint translation. A cubic Hermite displacement field retains the measured last 2 mm at the joint and fades to zero at the wrist neck. Neck outlets retain their shared cluster constraints. The index wall offset is applied in addition to the joint displacement. `interfaces.json` and `native_paths.json` remain nominal measured input data; the resolved poses and actual native curve samples are exported into evidence.

The faceted design is still a working checkpoint while all 32 bores are rebuilt and checked. Physical print-fit tests are deferred. The complete earlier flat draft and earlier v3-v6 models are preserved separately.

Evidence: `TrueSkate-evidence/CARPALS-V7-20261101/faceted/`. Source is copied there as well as retained here in Git.

Handover checkpoint (1 November): 361 healthy features, 2,103 parameters, one solid/shell; centreline sketches 00–21 exist, only Pipe cuts 00–04 exist. Routes 22–31 and cuts 05–31 remain. Centring and native design-relationship audits pass. A ring end-pose mesh contact at −27 degrees (0.012592 mm3) needs classification before claiming full clearance; the other nominal poses are below the numerical threshold. The full Claude handover and recovery F3D are retained in the faceted evidence folder.
