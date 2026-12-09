# Frankenhand R-Carpals v5

V5 reshapes the original palm loft into a shallow thumb root, absorbs the vein,
and replaces the large circular thumb end walls with compact D-shaped bearing
bosses. The four finger roots and palm crown have native edge blends. The
measured ORCA v2 bearing interfaces and locating stops remain in place. V3, v4
and Podium are separate saved documents.

The final native F3D, STEP, STL, views and raw checks live in
`~/TrueSkate-evidence/CARPALS-V5-20261030/` (see its `INDEX.md`). The F3D needs
no Python or external files to edit. It contains 2,840 user parameters and 385
native timeline features: one solid/lump/shell, no base features, 32 tendon
Pipe cuts and no feature-health errors.

## Geometry and parameter controls

- `thumb_wall`: 3.6 mm, preserving the 12 mm cavity radius.
- `thumb_lip_thickness`: 1.8 mm outside each original 3.25 mm-deep bearing seat.
- `thumb_boss_r`: 9.5 mm, `thumb_boss_drop`: 12 mm and
  `thumb_boss_foot_r`: 3 mm. `thumb_boss_foot_half` follows the boss radius.
- `thenar_03_depth/back`: 6/3.5 mm; section 04: 12/4; 05: 8/2; 06: 2.5/0.5.
  These offset the dorsal thumb corner of four original palm sections. There
  is no appended lobe. Each 48-point section remains fully constrained.
- Eight independent `*_front_root_r` / `*_back_root_r` parameters control
  knuckle root blends (middle 2.5 mm, the others 1.2 mm).
- `palm_crown_edge_r`, `knuckle_secondary_root_r` and `thumb_boss_edge_r`:
  0.8 mm. Thumb mouth and shoulder blends: 2 and 3 mm.
- The front thumb seat and lip cuts also pass through the joined palm, clearing
  a small palm intrusion found by the bearing insertion check.

No ORCA B-rep is included in the part. Reference meshes are used for analysis.
The original 32 routes, 6x6-minus-corners neck cluster, M3 holes, joint axes,
bearing grooves and v2 locating stops are retained.

## Final checks

| Check | Result |
| --- | --- |
| Native centreline samples | 3,009; zero blocked/unknown |
| Kept ORCA exit samples | 66; zero blocked; both ends open |
| Independent watertight-mesh samples | 3,066; zero blocked |
| Minimum native bend radius | Thumb 2.684 mm; fingers 4.847 mm |
| Minimum centreline spacing | 2.303 mm, excluding first 4 mm from exits |
| Minimum centreline to unbored surface | 1.455 mm |
| Neck outlet angle | 0 degrees from vertical |
| Thumb 8x3 mm bearing insertion | Both seats, five positions each; zero overlap |

Surface clearance excludes the first 6 mm from joint outlets and the final
3.5 mm above the neck, which are intentional openings. The unbored reference
is a separate analysis clone of the final native F3D with only the 32 tendon
Pipe cuts deleted; all other features remain healthy. It is not an analytic
approximation. Subtracting the 0.95 mm bore radius gives about 0.505 mm at the
thinnest sampled channel wall. The exterior revision does not thicken every
internal channel web.

Angles are about carpal +u, sampled every degree:

| Part | Preserved v2 range | Poses | Maximum overlap |
| --- | --- | ---: | ---: |
| Index | -30 to +25 degrees | 56 | 0 mm3 |
| Middle | -27 to +27 degrees | 55 | 0 mm3 |
| Ring (M-AP) | -27 to +27 degrees | 55 | 0 mm3 |
| Pinky | -30 to +30 degrees | 61 | 0 mm3 |
| Thumb (T-TP-R) | -45 to +33 degrees | 79 | 0 mm3 |

The +/-32-degree finger diagnostic contacts the preserved v2 stops beyond their
limits. An additional 60 sampled proximal-phalanx poses have zero overlap.
The mesh collision flag threshold is 0.00001 mm3. These are sampled checks,
not a continuous swept-volume proof. Bearing checks
use OD8 x 3 mm cylinders, centred with 0.125 mm axial margin in each thumb seat,
at 0/2/4/8/12 mm along the open insertion direction.

## Source and repeat checks

`carpals_v5_paths.py` resolves portable defaults. Override
`FRANKENHAND_EVIDENCE`, `FRANKENHAND_REFERENCE` and `ORCA_V2_BASE` as needed.
`build_v5.py` contains the underlying native construction and audit helpers.
`upgrade_v5.py`, `palm_envelope_v5.py` and `root_blends_v5.py` contain the final
v5 changes. They replace the earlier reinforcement-only draft implementation.

To replay the upgrade, import our saved native v4 F3D into a new document,
save it separately under `Frankenhand R-Carpals v5 (parametric)`, and run these
stages inside Fusion in separate bounded script calls:

1. `upgrade_v5.strengthen()`.
2. `upgrade_v5.make_boss(side)` once per back/front side.
3. `palm_envelope_v5.reshape_section(i)` once for each of 3, 4, 5 and 6.
4. `root_blends_v5.prepare_roots()`, then `integrate(name, side, radius)`
   once per knuckle side, middle first, then ring, index and pinky; radii above.
5. `upgrade_v5.finish_thumb()`, `finish_crown()` and `finish_secondary()`.
6. `upgrade_v5.clear_front_bearing(kind)` for `seat` and `lip`.
7. Native `audit_structure`, `export_curves(range(32))`,
   `audit_passages(range(32))`, fresh exports and save.

Do not rerun construction stages on the completed document. The delivered
F3D is the verified result; the refactored replay sequence has not been run as
one fresh end-to-end rebuild. Audit helpers run inside Fusion. With a fresh
high-resolution `palm_final.stl`, run `sweep_check.py`, `pp_check.py`,
`bearing_check.py` and `final_metrics.py` outside Fusion. The last also needs
the final native `palm_unbored_final.stl` analysis export and spline samples.

Visual references inspected: [ORCA v2](https://github.com/orcahand/orcahand_hardware/tree/main/orca_v2),
[RUKA v2](https://ruka-hand-v2.github.io/),
[LEAP v2](https://v2-adv.leaphand.com/) and
[AmazingHand](https://github.com/pollen-robotics/AmazingHand).
The design decisions drawn from that comparison were a continuous palm volume,
compact bearing bosses and rounded root transitions, rather than a separate
bulge hiding the old form.

Recommendation: dry-fit a bearing/socket coupon in PETG on the P1S with the
0.4 mm nozzle before a full print. CAD checks have not measured printed fit,
strength or tendon wear.
