"""Native seated-bearing and archive checks for the newly built V7 solid."""
import math,json
import mechanics_v7 as B
from carpals_v7_paths import RUN

def frame(name):
 d=B.des();a=[]
 for k in 'xyz':
  p=d.userParameters.itemByName(name+'_rot_'+k);a.append(p.value if p else 0)
 x,y,z=a;cx,sx,cy,sy,cz,sz=math.cos(x),math.sin(x),math.cos(y),math.sin(y),math.cos(z),math.sin(z)
 R=[[cz*cy,cz*sy*sx-sz*cx,cz*sy*cx+sz*sx],[sz*cy,sz*sy*sx+cz*cx,sz*sy*cx-cz*sx],[-sy,cy*sx,cy*cx]]
 return R,[d.userParameters.itemByName(name+'_axis_'+k).value*10 for k in 'xyz']

def seated_finger_bearings():
 body=B.root().bRepBodies.itemByName('Palm');rows=[]
 for name in ['index','middle','ring','pinky']:
  R,c=frame(name)
  for side,start in [('back',-9.825),('front',2.525)]:
   blocked=boundary=unknown=0
   for t in [start+.05,start+1.5,start+2.95]:
    for angle in range(360):
     a=math.radians(angle);q=[3.999*math.cos(a),3.999*math.sin(a),t];p=[c[k]+sum(R[k][j]*q[j] for j in range(3)) for k in range(3)];state=body.pointContainment(B.P(*p));blocked+=state==B.F.PointContainment.PointInsidePointContainment;boundary+=state==B.F.PointContainment.PointOnPointContainment;unknown+=state==B.F.PointContainment.UnknownPointContainment
   rows.append({'finger':name,'side':side,'queries':1080,'inside':blocked,'boundary':boundary,'unknown':unknown})
 result={'method':'Native bearing outer surface at three axial planes and 1 degree increments, nominal OD8 with 0.001 mm radial boundary allowance','rows':rows,'queries':8640,'inside':sum(r['inside'] for r in rows),'unknown':sum(r['unknown'] for r in rows),'physical_insertion':'Deferred. Original ORCA v2 MCP slot undercut remains; rigid straight insertion is distinct from seated fit.'};(RUN/'native_seated_bearing_check.json').write_text(json.dumps(result,indent=2));print({k:v for k,v in result.items() if k!='rows'})
 if result['inside'] or result['unknown']:raise RuntimeError('Seated bearing surface classification failed')
