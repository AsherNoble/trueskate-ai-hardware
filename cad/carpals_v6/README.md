# Frankenhand R-Carpals v6

V6 keeps the fuller thumb housing accepted as an interim shape. Both thumb
supports now join a broader palm shoulder: the upper end flows toward the index
and the lower end into the wrist. Six original palm sections drive this change.
The old projecting thumb plates were first sculpted into compact lofted collars.
The finger cheeks and inter-knuckle supports also have tapered native profiles.

The saved Fusion document is `Frankenhand R-Carpals v6 (parametric)`.
The native F3D, STEP, tested STL, views and checks are in
`~/TrueSkate-evidence/CARPALS-V6-20261030/`; see its `INDEX.md`.
V3, v4, v5 and Podium remain separate. The F3D is editable without Python or
external files. It contains 2,901 user parameters, 461 native timeline features,
one solid/lump/shell, no base features, 32 channel Pipe cuts and no health errors.
No ORCA B-rep is included in the part.

## Shape controls

- `v6_thumb_shell_side_scale` and `v6_thumb_shell_palm_scale` are the main
  shoulder controls, both 1. Their native response was checked and restored:
  a 1% change moved the tested side point -0.13 mm and palm point +0.07 mm.
- Added side support in sections 03/04/05/06/07: 2/7/13/12/4 mm. Added palm-side
  support in 02/03/04/05: 4/7/6/2 mm. Smooth angular weights drive each section's
  existing 48-point spline; these remain fully constrained.
- `v6_thumb_pod_*` controls five fully constrained elliptical sections per
  bearing collar. Land half-width/radius: 6.5/6.8 mm; mid: 8/12; root: 10/18.
  Native loft intersections sculpt the original end walls before their original
  orientation, bearing cuts and assembly placement.
- The original 12 mm thumb cavity, 3.25 mm seats, 3.6 mm cradle wall, locating
  rib and release direction remain. Seat/lip cuts pass through the enlarged shell.
- Finger cheek root radius/drop/handle: 4/16/7 mm. Their original upper crowns,
  inner planes, bearing grooves and stop geometry remain. Inter-knuckle supports
  retain the measured central ridge and r9 floor while tapering the lower feet.
- Upper palm front values in sections 06/07/08: 12/9.5/7.5 mm. A shallow native
  ring-front loft, depth 4 mm, replaces its shelf; it is not an all-G2 surface.

The neck, four M3 holes, 32 routes and 6x6-minus-corners outlet cluster remain.
The broader shell covers the thumb vein without rerouting its channel.

## Checked geometry

| Check | Result |
| --- | --- |
| Native channel samples | 3,009, zero blocked/unknown |
| Kept ORCA exit samples | 66, zero blocked, both ends open |
| Independent mesh samples | 3,066, zero blocked |
| Native bend radius minimum | Thumb 2.684 mm; fingers 4.847 mm |
| Centreline spacing minimum | 2.303 mm, excluding first 4 mm from outlets |
| Centreline to unbored surface | Minimum sampled 1.359 mm |
| Neck outlet angle | 0 degrees from vertical |
| Thumb OD8 x 3 mm bearing insertion | Both seats, five offsets each, zero overlap |
| MCP seated bearing surfaces | Native samples clear at 1 micrometre radial allowance |

Surface clearance excludes the first 6 mm from each joint outlet and final
3.5 mm above the neck. Subtracting the 0.95 mm bore radius gives about 0.409 mm
at the thinnest sampled channel wall. The unbored mesh comes from a separate
native analysis clone with only the 32 channel Pipe cuts deleted. Its other
features are healthy; it is one solid/shell.

MCP mouths retain the measured r4 groove arc up to w=1.28 mm. Rigid straight
bearing insertion contacts that small overhang. The official ORCA v2 mesh also
has insertion contact. Native one-degree bearing-surface sampling confirms
seated clearance and the mouth contact; a coarse five-degree check missed the
narrow contact region and was replaced. STL faceting also gives false seated
contact at nominal OD, so mesh diagnostics record a 0.02 mm radial allowance.
These are not physical insertion, print strength or tendon-wear results.
Physical fit checks remain deferred at the user's request.

Motion checks use the preserved ORCA v2 limits, sampled every degree about
carpal +u. Ring uses M-AP, not the index mirror.

| Joint | Range, degrees | Poses |
| --- | --- | ---: |
| Index | -30 to +25 | 56 |
| Middle | -27 to +27 | 55 |
| Ring | -27 to +27 | 55 |
| Pinky | -30 to +30 | 61 |
| Thumb | -45 to +33 | 79 |

All 306 poses pass the 0.00001 mm3 collision flag threshold. Maximum finger
stop contact is below 0.000002 mm3; thumb overlap is zero. The +/-32-degree
finger diagnostic contacts the retained stops beyond their limits. All 60
additional proximal-phalanx poses have zero overlap. These are sampled checks,
not continuous swept-volume proofs.

## Source and repeat checks

`carpals_v6_paths.py` separates source inputs from evidence outputs. Override
`FRANKENHAND_EVIDENCE`, `FRANKENHAND_REFERENCE` and `ORCA_V2_BASE` as needed.
The verified F3D is authoritative. The helper modules were syntax checked;
the refactored upgrade sequence has not been replayed as a fresh whole build.

The upgrade starts from our saved native v5 archive in a separate v6 document:
remove obsolete finishes; replace eight cheek profiles and four gap supports;
rebase upper sections 07/08 and set front dimensions; add side/middle blends
and the ring-front loft; sculpt both thumb collars; rebase section 02; apply
`thumb_shell_v6.shape()` and both `relief(side)` calls. Do not rerun construction
stages on the completed document. Some earlier edge rounds were removed when
the new shell absorbed their boundaries.

Inside Fusion, use `build_v6.audit_structure`, `export_curves(range(32))`,
`audit_passages(range(32))` and `verify_native_v6.finger_bearings()`.
Outside Fusion, the analysis helpers are `sweep_check.py`, `pp_check.py`,
`bearing_check.py`, `finger_bearing_check.py` and `final_metrics.py`.
They use the exact tested `palm_final.stl` and retained evidence inputs. Wall
metrics also require `palm_unbored_final.stl` and native curve samples.

References inspected: [ORCA v2 carpal CAD](https://github.com/orcahand/orcahand_hardware/tree/main/orca_v2/base/02_Carpals)
and [official RUKA v2 palm STLs](https://ruka-2.gitbook.io/ruka-v2/cad-files).
ORCA's continuous shoulder was the main shape guide. RUKA's enclosed palm and
separate thumb hinge are less directly transferable. Reference meshes were
used for inspection and checks, not imported into the delivered palm.

Recommendation: retain this v6 checkpoint and make the next cosmetic revision
from it. Run the agreed physical fit tests before committing to a full print.
