"""Blend the knuckle root chains across their connected faces."""
import math
import build_v5 as B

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

def integrate(name,side,radius=2.5):
 d=B.des();d.timeline.moveToEnd();old=B.root().features.filletFeatures.itemByName(name+' '+side+' outer edge rounds')
 if old and old.edgeSets.item(0).isTangentChain:raise RuntimeError("Prepare crowns before roots")
 edges=roots(name,side)
 if not edges:raise RuntimeError('No root curve '+name+' '+side)
 p=B.param(name+'_'+side+'_root_r',radius);q=B.root().features.filletFeatures.createInput();q.edgeSetInputs.addConstantRadiusEdgeSet(B.col([edges[0]]),B.V(p.name),True);f=B.root().features.filletFeatures.add(q);f.name=name.title()+' '+side+' integrated root';print(f.name,f.healthState)



def prepare_roots():
 d=B.des();d.timeline.moveToEnd();fs=[f for f in B.root().features.filletFeatures if f.name.endswith('outer edge rounds')]
 for f in sorted(fs,key=lambda x:x.timelineObject.index):
  f.timelineObject.rollTo(True);f.isSuppressed=False;f.edgeSets.item(0).isTangentChain=False
 d.timeline.moveToEnd();print('Prepared crown fillets',len(fs))
