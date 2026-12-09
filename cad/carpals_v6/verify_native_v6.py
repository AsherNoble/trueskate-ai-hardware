from carpals_v6_paths import RUN
"""Native CAD bearing diagnostics; rigid insertion is distinct from seated fit."""
import math,json
import build_v6 as B
import root_blends_v6 as R

def finger_bearings():
 b=B.root().bRepBodies.itemByName('Palm');rows=[]
 for n in ['index','middle','ring','pinky']:
  rot,c=R.frame(n)
  for side,start in [('back',-9.825),('front',2.525)]:
   for h in [0,2,4,8,12]:
    blocked=boundary=unknown=queries=0
    for t in [start+.05,start+1.5,start+2.95]:
     for angle in range(360):
      a=math.radians(angle);local=[3.999*math.cos(a),h+3.999*math.sin(a),t];p=[c[k]+sum(rot[k][j]*local[j] for j in range(3)) for k in range(3)];cl=b.pointContainment(B.P(*p));queries+=1;blocked+=cl==B.F.PointContainment.PointInsidePointContainment;boundary+=cl==B.F.PointContainment.PointOnPointContainment;unknown+=cl==B.F.PointContainment.UnknownPointContainment
    rows.append({'finger':n,'side':side,'insertion_offset_mm':h,'queries':queries,'inside_solid':blocked,'boundary':boundary,'unknown':unknown})
 out={'method':'Native point containment on bearing outer surface at three axial planes, sampled every degree','nominal_bearing_od_mm':8,'analysis_radius_mm':3.999,'radial_boundary_allowance_mm':.001,'queries':sum(x['queries'] for x in rows),'seated_inside_solid':sum(x['inside_solid'] for x in rows if x['insertion_offset_mm']==0),'straight_insertion_inside_solid':sum(x['inside_solid'] for x in rows if x['insertion_offset_mm']>0),'unknown':sum(x['unknown'] for x in rows),'interpretation':'The seated bearing surfaces must be clear. Straight insertion contacts the retained groove arc overhang; physical insertion is deferred. ORCA v2 reference also has rigid insertion contact.','rows':rows};(RUN/'native_finger_bearing_results.json').write_text(json.dumps(out,indent=2));print({k:v for k,v in out.items() if k!='rows'})
 if out['seated_inside_solid'] or out['unknown']:raise RuntimeError('Seated bearing surface blocked or classifier unresolved')
