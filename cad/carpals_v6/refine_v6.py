"""Native broad transitions from the v5 bearing interfaces into the palm."""
import math,json
import build_v6 as B
import root_blends_v6 as R

def fillet(edges,parameter,radius,name,g2=False):
 if not edges:raise RuntimeError('No edges for '+name)
 p=B.param(parameter,radius);p.expression=str(radius)+' mm';q=B.root().features.filletFeatures.createInput();s=q.edgeSetInputs.addConstantRadiusEdgeSet(B.col(edges),B.V(p.name),True)
 if g2:s.continuity=B.F.SurfaceContinuityTypes.CurvatureSurfaceContinuityType
 f=B.root().features.filletFeatures.add(q);f.name=name
 if f.healthState!=B.F.FeatureHealthStates.HealthyFeatureHealthState:raise RuntimeError(f.errorOrWarningMessage)
 print(name,'edges',len(edges),'radius',B.val(parameter),'volume',B.root().bRepBodies.itemByName('Palm').volume*1000)






def pod_roots(n):
 r=B.root();ls={f.tempId for f in r.features.loftFeatures.itemByName('Palm envelope loft').faces};excluded={f.tempId for f in r.features.extrudeFeatures.itemByName('Trim palm below knuckle crown').faces}
 for p in r.features.pipeFeatures:excluded|={f.tempId for f in p.faces}
 es=[]
 for e in r.bRepBodies.itemByName('Palm').edges:
  ids={f.tempId for f in e.faces}
  if len(ids)!=2 or not ids&ls or (ids-ls)&excluded:continue
  ok,a,z=e.evaluator.getParameterExtents();ok,p=e.evaluator.getPointAtParameter((a+z)/2);q=R.local(n,p)
  if abs(q[0])<9.5 and -21<q[1]<-2 and -12.16<q[2]<7.36 and (q[2]<-6.79 or q[2]>2.49 or q[1]<-10):es.append(e)
 return es

def side_root(n,side,radius=1.5):
 es=[];sign=1 if n=='index' else -1;excluded=set()
 for f in B.root().features.filletFeatures:
  if f.name.startswith('v6 Thumb'):excluded|={x.tempId for x in f.faces}
 for e in pod_roots(n):
  if any(f.tempId in excluded for f in e.faces):continue
  if not all(isinstance(f.geometry,B.C.NurbsSurface) for f in e.faces):continue
  ok,a,z=e.evaluator.getParameterExtents();ok,p=e.evaluator.getPointAtParameter((a+z)/2);q=R.local(n,p)
  if sign*q[0]>3 and ((side=='front' and q[2]>2.6) or (side=='back' and q[2]<-6.9)):es.append(e)
 if not es:raise RuntimeError('No side transition')
 e=max(es,key=lambda e:e.length);fillet([e],'v6_'+n+'_'+side+'_side_r',radius,'v6 '+n.title()+' '+side+' side blend')


