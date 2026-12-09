# Frankenhand R-Carpals v4

Saved Fusion document: **Frankenhand R-Carpals v4 (parametric)**, in TrueSkate AI / Frankenwrist.
Built from measurements of ORCA Hand v2 geometry. No v1 geometry or assumptions.
v3 and Podium Frankenhand v2 were saved and left intact.

The authoritative editable artifact is `Frankenhand_R-Carpals_v4.f3d` in
`$HOME/TrueSkate-evidence/CARPALS-V4-20261029/`. STEP, STL and five native views
are alongside it. `INDEX.md` maps the evidence files and reference inputs.

## Construction and editing

- 2,814 native user parameters; 351 timeline features; no base features or imported ORCA bodies.
- One solid body, one lump, one shell; no timeline errors or warnings.
- Ten driven superellipse sections preserve the v3 palm and neck. Four measured
  clevises, bearing grooves, stops and the thumb socket use native sketches,
  extrudes, moves, fillets and combines. Skin clips were never modelled.
- Original bearing interfaces and locating ribs retained. Thumb cradle wall is
  2.4 mm; cheek crown rounds are 1.5 mm. The optional broad root blend failed
  in Fusion's kernel, so the knuckle-to-palm root edges remain sharp.
- All 32 bores are native diameter-1.9 mm Pipe cuts on editable 3D fitted splines.
  Every fit-point XYZ coordinate is driven by named parameters. The vein is a
  driven diameter-5.5 mm Pipe with native spherical endcaps.
- Edit `neck_z`, `neck_length`, `cluster_x`, `cluster_y`, `cluster_pitch`,
  `channel_d`, `palm_00_*` through `palm_09_*`, joint dimensions, or
  `ch00_p00_x`-style coordinates in Fusion's Change Parameters dialog.
  The terminal leads reference the cluster and neck parameters.
- Three fixed reference datums above the hand drive spatial coordinates through
  distance expressions. A live parameter test moved a channel point across z=0
  and restored it correctly; see `parameter_edit_check.json`.
- Shape edits do not automatically re-optimise the routes. Recheck clearance,
  spacing, curvature and feature health after changing geometry.

## Verification on the final geometry

| Check | Measured | Target |
| --- | ---: | ---: |
| Thumb minimum bend radius | 2.684 mm | at least ~2.5 mm |
| Finger minimum bend radius | 4.847 mm | at least 4 mm |
| Minimum centreline spacing | 2.303 mm | at least 2.2 mm |
| Minimum centreline-to-surface clearance | 1.359 mm | at least ~1.3 mm; 1.7 preferred |
| Maximum neck tangent angle from vertical | 0 degrees | 0 degrees |
| Independent mesh passage samples | 3,066; zero blocked | zero blocked |
| Print mesh | 215,722 faces; watertight, consistent winding | closed manifold |

Spacing excludes the first 4 mm after each original joint outlet, where the
original ports are closer together. Surface clearance excludes the first 6 mm
at each open joint outlet and the last 3.5 mm above the neck face. These are
intentional openings. Surface clearance is measured from the **centreline**;
it is not remaining wall thickness. The minimum corresponds to about
0.41 mm of remaining outer wall before printing tolerances.
These are sampled geometric checks, not physical durability tests.

Native `pointContainment` checked 3,009 centreline samples
and 66 original joint-exit samples. All exits were unblocked and both ends of
all 32 bores were open to air. It retains **one INSIDE flag in channel 9** at
(-12.913046, 1.444069, -3.442488) mm. Recompute and a fresh native-spline trial
also produced that classification; the trial was rolled back. The watertight
print mesh classifies this point outside material, 0.941 mm from the bore wall.
All 3,066 independent mesh samples are unblocked. The raw native flag is retained in
`passage_audit.json`; it is not reported as a zero-flag native test.

## ORCA v2 fit and motion

AP placement is resolved from the official v2 right-hand URDF and original meshes.
AP local +Z is antiparallel to the carpal +u axis for all four fingers. Right
index uses I-AP-R, middle and ring both use M-AP, and pinky uses P-AP. I-AP-L
belongs to the left index. Thumb mating part is T-TP-R.
Thumb insertion opens toward original local (v,w)=(-0.834,0.551).
Two small native fork-disc reliefs at ring end poses clear its neighbour while
preserving the bearing seats and ridge stop.

Angles below are about carpal +u, sampled every degree. Finger signs are opposite
the URDF's ABD convention. Thumb travel is the preserved v2 78 degrees.

| Part | Range (degrees) | Poses | Overlap (mm^3) |
| --- | --- | ---: | ---: |
| Index | -30 to +25 | 56 | 0 |
| Middle | -27 to +27 | 55 | 0 |
| Ring | -27 to +27 | 55 | 0 |
| Pinky | -30 to +30 | 61 | 0 |
| Thumb | -45 to +33 | 79 | 0 |

The requested +/-32-degree diagnostic shows contact beyond the original finger
limits. Those stops were preserved as the user requested. Additional PP checks
at three ABD poses and five flexion poses per finger gave zero overlap in all
60 poses. This samples flexion; it is not a continuous swept-volume proof.
The thumb mesh had two reversed duplicate degenerate triangles removed for the
manifold checker; the measured physical geometry was unchanged.

Reference: [official ORCA v2 right-hand URDF](https://github.com/orcahand/orcahand_description/blob/main/v2/models/urdf/orcahand_right.urdf).
The downloaded URDF snapshot and repaired analysis mesh are retained in evidence.

## Source and repeat checks

F3D editing needs no Python or external files. The scripts are construction and
verification tools. `carpals_v4_paths.py` resolves portable defaults; override
`FRANKENHAND_EVIDENCE`, `FRANKENHAND_REFERENCE` or `ORCA_V2_BASE` when needed.
Install `requirements.txt` into a separate CAD-analysis environment. Fusion
provides its own `adsk` Python API.

`build_v4.py` is run inside Fusion, in bounded stages: initialise a separate
named document; build the ten sections, loft and top trim; construct each
clevis, bearing/gap cuts, crown rounds, placement and union; add the thumb,
vein, M3 holes, measured travel clearances, spherical vein ends and ring fork
reliefs; then call `channel(i)` for all 32 routes. `interfaces.json` and
`native_paths.json` are the final construction inputs. Do not rerun initial
construction stages on the completed document. Change `NAME` for a rebuild;
keep v3 open so its parent cloud folder can be found.

`export_curves`, `audit_passages` and `audit_structure` run inside Fusion.
Export a fresh high-resolution `palm_final.stl` after edits, then run
`sweep_check.py`, `pp_check.py` and `final_metrics.py` outside Fusion.
The older routing utilities produce candidates; the actual Fusion spline and
final exported mesh are the verification source. Some edited Fusion splines had tighter bends than the routing estimate.
`rebuild_channel` recreates the native sketch and Pipe from coordinate
parameters when a direct fit-point edit produces an unsuitable curve.

Recommendation: dry-fit a bearing/joint coupon in the planned PETG on the P1S
with the 0.4 mm nozzle before printing the full palm. Inspect the thin channel
webs in the slicer. This CAD pass has not tested printed fit or tendon wear.
