"""Order the root transitions before the small crown/stalk edge rounds."""
import math
import build_v6 as B

def frame(name):
 d=B.des();angles=[]
 for k in 'xyz':
  p=d.userParameters.itemByName(name+'_rot_'+k);angles.append(p.value if p else 0)
 x,y,z=angles;cx,sx,cy,sy,cz,sz=math.cos(x),math.sin(x),math.cos(y),math.sin(y),math.cos(z),math.sin(z)
 R=[[cz*cy,cz*sy*sx-sz*cx,cz*sy*cx+sz*sx],[sz*cy,sz*sy*sx+cz*cx,sz*sy*cx-cz*sx],[-sy,cy*sx,cy*cx]]
 c=[d.userParameters.itemByName(name+'_axis_'+k).value*10 for k in 'xyz'];return R,c

def local(name,p):
 R,c=frame(name);v=[p.x*10-c[0],p.y*10-c[1],p.z*10-c[2]];return [sum(R[k][j]*v[k] for k in range(3)) for j in range(3)]

def roots(name,side):
 target=B.val(side+'_outer');rows=[]
 for e in B.root().bRepBodies.itemByName('Palm').edges:
  types=[f.geometry.objectType.split('::')[-1] for f in e.faces]
  if 'Plane' not in types or 'NurbsSurface' not in types:continue
  ok,a,b=e.evaluator.getParameterExtents();ok,p=e.evaluator.getPointAtParameter((a+b)/2);q=local(name,p)
  if abs(q[2]-target)<.005 and -18<q[1]<1 and abs(q[0])<14 and e.length*10>3:rows.append(e)
 return sorted(rows,key=lambda e:-e.length)




