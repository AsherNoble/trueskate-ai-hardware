"""Taper non-contact web material while retaining the measured ridge and r9 floor."""
import math
import build_v6 as B

def profile(s):
 for n,v in [('v6_gap_floor_half_width',8),('v6_gap_root_drop',13),('v6_gap_root_r',4),('v6_gap_root_handle',4)]:B.param(n,v)
 H='v6_gap_floor_half_width';outside='sqrt(3)*'+H+'-2*clearance_r';arc_y='-sqrt(clearance_r^2-ridge_half^2)';tx='sqrt(3)*clearance_r/2';ty='-clearance_r/2'
 xy=[('-'+H,outside),('-('+tx+')',ty),('-ridge_half',arc_y),('-ridge_half','ridge_top-ridge_round'),('-ridge_flat_half','ridge_top'),('ridge_flat_half','ridge_top'),('ridge_half','ridge_top-ridge_round'),('ridge_half',arc_y),(tx,ty),(H,outside)]
 ps=B.driven_points(s,xy);L=s.sketchCurves.sketchLines;A=s.sketchCurves.sketchArcs
 arcs={1:('clearance_r',(-5.8,-6.88)),3:('ridge_round',(-3.2071,-4.7929)),5:('ridge_round',(3.2071,-4.7929)),7:('clearance_r',(5.8,-6.88))}
 for i in range(9):
  if i in arcs:
   radius,mid=arcs[i];a=A.addByThreePoints(ps[i],B.P(*mid),ps[i+1]);s.sketchDimensions.addRadialDimension(a,B.P(15,-10)).parameter.expression=radius
  else:L.addByTwoPoints(ps[i],ps[i+1])
 left,right=ps[0],ps[-1];rr=B.val('v6_gap_root_r');h=B.val('v6_gap_root_drop');a=A.addByCenterStartSweep(B.P(0,-h),B.P(-rr,-h),math.pi);B.point_dims(s,a.centerSketchPoint,'0 mm','-v6_gap_root_drop');g=s.geometricConstraints;g.addHorizontalPoints(a.startSketchPoint,a.endSketchPoint);g.addHorizontalPoints(a.startSketchPoint,a.centerSketchPoint);s.sketchDimensions.addRadialDimension(a,B.P(10,-15)).parameter.expression='v6_gap_root_r'
 top='sqrt(3)*v6_gap_floor_half_width-2*clearance_r'
 for first,last,xy in [(left,a.startSketchPoint,[('-v6_gap_floor_half_width',top+'-v6_gap_root_handle'),('-v6_gap_root_r','-v6_gap_root_drop+v6_gap_root_handle')]),(a.endSketchPoint,right,[('v6_gap_root_r','-v6_gap_root_drop+v6_gap_root_handle'),('v6_gap_floor_half_width',top+'-v6_gap_root_handle')])]:
  sp=s.sketchCurves.sketchControlPointSplines.add([first]+[B.P(B.val(x),B.val(y)) for x,y in xy]+[last],B.F.SplineDegrees.SplineDegreeThree)
  if sp.startSketchPoint!=first:g.addCoincident(sp.startSketchPoint,first)
  if sp.endSketchPoint!=last:g.addCoincident(sp.endSketchPoint,last)
  for p,(x,y) in zip(sp.controlPoints[1:3],xy):B.point_dims(s,p,x,y)
 if s.profiles.count!=1 or not s.isFullyConstrained:raise RuntimeError('Gap profile invalid or underconstrained')

def replace(n):
 d=B.des();d.timeline.moveToEnd();f=B.root().features.extrudeFeatures.itemByName(n+' gap floor');f.timelineObject.rollTo(True);plane=B.root().constructionPlanes.itemByName(n+' clearance floor and tendon ridge plane');s=B.root().sketches.add(plane);s.name='v6 '+n+' tapered web support';profile(s);s.isVisible=False;f.profile=s.profiles.item(0);d.timeline.moveToEnd();bad=[(t.name,t.errorOrWarningMessage) for t in d.timeline if t.healthState!=B.F.FeatureHealthStates.HealthyFeatureHealthState]
 if bad:raise RuntimeError(str(bad))
 print('Rebuilt tapered web',n)
