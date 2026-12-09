"""A shallow native loft replaces the ring's shelf where edge fillets cannot terminate."""
import build_v6 as B
ROWS=[(-16,8.8,6.5),(-12,8.8,9),(-9,8.5,11),(-6,8.1,11),(-3,7.35,8),(-1,7.35,5)]

def add():
 d=B.des();d.timeline.moveToEnd();B.root().sketches.itemByName('Tendon 00 centreline').timelineObject.rollTo(True);profiles=[];B.param('v6_ring_fair_depth',4)
 normal_y=B.root().xZConstructionPlane.geometry.normal.y
 for i,(w,top,a) in enumerate(ROWS):
  n='v6_ring_fair_%02d'%i
  for k,v in [('w',w),('top',top),('width',a)]:B.param(n+'_'+k,v)
  q=B.root().constructionPlanes.createInput();q.setByOffset(B.root().xZConstructionPlane,B.V(('' if normal_y>0 else '-')+n+'_w'));plane=B.root().constructionPlanes.add(q);plane.name=n+' plane';plane.isLightBulbOn=False;s=B.root().sketches.add(plane);s.name=n+' section';sgn=1 if s.modelToSketchSpace(B.P(0,w,10)).y>0 else -1;cy=sgn*(top-2);e=s.sketchCurves.sketchEllipses.add(B.P(0,cy),B.P(a,cy),B.P(0,cy+2));anchor=s.sketchPoints.add(B.P(100,100));anchor.isFixed=True
  s.sketchDimensions.addDistanceDimension(anchor,e.centerSketchPoint,B.F.DimensionOrientations.HorizontalDimensionOrientation,B.P(80,80)).parameter.expression='100 mm'
  s.sketchDimensions.addDistanceDimension(anchor,e.centerSketchPoint,B.F.DimensionOrientations.VerticalDimensionOrientation,B.P(80,80)).parameter.expression='100 mm-('+str(sgn)+'*('+n+'_top-v6_ring_fair_depth/2))'
  s.sketchDimensions.addEllipseMajorRadiusDimension(e,B.P(20,0)).parameter.expression=n+'_width';s.sketchDimensions.addEllipseMinorRadiusDimension(e,B.P(0,20)).parameter.expression='v6_ring_fair_depth/2';s.geometricConstraints.addHorizontal(e.majorAxisLine)
  if not s.isFullyConstrained:raise RuntimeError('Underconstrained fairing section')
  profiles.append(s.profiles.item(0));s.isVisible=False
 q=B.root().features.loftFeatures.createInput(B.NEW)
 for p in profiles:q.loftSections.add(p)
 q.isSolid=True;f=B.root().features.loftFeatures.add(q);f.name='v6 Ring front transition loft';tool=f.bodies.item(0);B.place('ring',[tool]);B.combine(B.root().bRepBodies.itemByName('Palm'),[tool],B.JOIN,'v6 Integrate ring front transition')
 s=B.sketch('v6 Ring front bearing access','front_inner');B.u_slot(s);tool=B.extrude(s,'bearing_depth','v6 Ring front bearing clearance tool').bodies.item(0);B.place('ring',[tool]);B.combine(B.root().bRepBodies.itemByName('Palm'),[tool],B.CUT,'v6 Preserve ring front bearing recess')
 d.timeline.moveToEnd();bad=[(t.name,t.errorOrWarningMessage) for t in d.timeline if t.healthState!=B.F.FeatureHealthStates.HealthyFeatureHealthState]
 if bad:raise RuntimeError(str(bad))
 B.audit_structure()
