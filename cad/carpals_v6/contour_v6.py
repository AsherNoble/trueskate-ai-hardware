"""Constrained tapered bearing-pod roots and an upper palm matching their faces."""
import math
import build_v6 as B

def pod_profile(s):
 for n,v in [('v6_pod_root_r',4),('v6_pod_root_drop',16),('v6_pod_handle',7)]:B.param(n,v)
 g=s.geometricConstraints;A=s.sketchCurves.sketchArcs;r=B.val('cheek_r');rr=B.val('v6_pod_root_r');h=B.val('v6_pod_root_drop')
 cap=A.addByCenterStartSweep(s.originPoint,B.P(r,0),math.pi);g.addCoincident(cap.centerSketchPoint,s.originPoint);g.addHorizontalPoints(cap.startSketchPoint,cap.endSketchPoint);g.addHorizontalPoints(cap.startSketchPoint,s.originPoint);s.sketchDimensions.addRadialDimension(cap,B.P(10,10)).parameter.expression='cheek_r'
 foot=A.addByCenterStartSweep(B.P(0,-h),B.P(-rr,-h),math.pi);B.point_dims(s,foot.centerSketchPoint,'0 mm','-v6_pod_root_drop');g.addHorizontalPoints(foot.startSketchPoint,foot.endSketchPoint);g.addHorizontalPoints(foot.startSketchPoint,foot.centerSketchPoint);s.sketchDimensions.addRadialDimension(foot,B.P(10,-20)).parameter.expression='v6_pod_root_r'
 for first,last,xy in [(cap.endSketchPoint,foot.startSketchPoint,[('-cheek_r','-v6_pod_handle'),('-v6_pod_root_r','-v6_pod_root_drop+v6_pod_handle')]),(foot.endSketchPoint,cap.startSketchPoint,[('v6_pod_root_r','-v6_pod_root_drop+v6_pod_handle'),('cheek_r','-v6_pod_handle')])]:
  sp=s.sketchCurves.sketchControlPointSplines.add([first]+[B.P(B.val(x),B.val(y)) for x,y in xy]+[last],B.F.SplineDegrees.SplineDegreeThree)
  if sp.startSketchPoint!=first:g.addCoincident(sp.startSketchPoint,first)
  if sp.endSketchPoint!=last:g.addCoincident(sp.endSketchPoint,last)
  for p,(x,y) in zip(sp.controlPoints[1:3],xy):B.point_dims(s,p,x,y)
 print('Curve states',[(c.objectType,c.isFullyConstrained) for c in s.sketchCurves])
 print('Pod profile',s.profiles.count,'constrained',s.isFullyConstrained)
 if s.profiles.count!=1 or not s.isFullyConstrained:raise RuntimeError('Invalid pod profile')

def pod(n,side):
 d=B.des();d.timeline.moveToEnd();old=B.root().features.filletFeatures.itemByName(n+' '+side+' outer edge rounds')
 if old:old.deleteMe()
 f=B.root().features.extrudeFeatures.itemByName(n+' '+side+' cheek (1)');f.timelineObject.rollTo(True);plane=B.root().constructionPlanes.itemByName(n+' '+side+' cheek plane');s=B.root().sketches.add(plane);s.name='v6 '+n+' '+side+' tapered pod';pod_profile(s);s.isVisible=False;f.profile=s.profiles.item(0);f.timelineObject.rollTo(False)
 target=B.val(side+'_outer');es=[e for e in f.bodies.item(0).edges if isinstance(e.geometry,B.C.Arc3D) and abs(e.geometry.radius*10-B.val('cheek_r'))<.001 and abs(e.geometry.center.z*10-target)<.001]
 q=B.root().features.filletFeatures.createInput();q.edgeSetInputs.addConstantRadiusEdgeSet(B.col(es),B.V('cheek_round'),True);rounding=B.root().features.filletFeatures.add(q);rounding.name=n+' '+side+' outer edge rounds';d.timeline.moveToEnd()

 bad=[(t.name,t.errorOrWarningMessage) for t in d.timeline if t.healthState!=B.F.FeatureHealthStates.HealthyFeatureHealthState]
 if bad:raise RuntimeError(str(bad))
 print('Replaced root',n,side)
