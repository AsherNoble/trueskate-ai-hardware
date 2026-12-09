"""Sculpt thumb end walls into lofted bearing pods, eliminating the flat shelves."""
import build_v6 as B

def prepare():
 d=B.des();d.timeline.moveToEnd()
 names=['v6 Thumb back continuous root','v6 Thumb front continuous root','Thumb back compact boss edge finish','Thumb front compact boss edge finish']
 for n in names:
  f=B.root().features.filletFeatures.itemByName(n)
  if f:f.deleteMe()
 for k,v in [('land_a',6.5),('land_b',6.8),('land_cy',-.3),('mid_a',8),('mid_b',12),('mid_cy',-5),('root_a',10),('root_b',18),('root_cy',-10),('overlap',.1)]:B.param('v6_thumb_pod_'+k,v)

def sculpt(side):
 d=B.des();d.timeline.moveToEnd();extrude=B.root().features.extrudeFeatures.itemByName('Thumb '+side+' end wall');extrude.timelineObject.rollTo(False);target=extrude.bodies.item(0);outer='thumb_wall_'+side;inner='thumb_inner_'+side;mid='('+outer+'+'+inner+')/2';eps='v6_thumb_pod_overlap'
 if side=='back':rows=[(outer+'-'+eps,'land'),(outer,'land'),(mid,'mid'),(inner,'root'),(inner+'+'+eps,'root')]
 else:rows=[(inner+'-'+eps,'root'),(inner,'root'),(mid,'mid'),(outer,'land'),(outer+'+'+eps,'land')]
 profiles=[]
 for i,(z,shape) in enumerate(rows):
  n='v6_thumb_'+side+'_pod_%02d'%i;s=B.sketch(n,z);a='v6_thumb_pod_'+shape+'_a';b='v6_thumb_pod_'+shape+'_b';cy='v6_thumb_pod_'+shape+'_cy';av,bv,y=B.val(a),B.val(b),B.val(cy);e=s.sketchCurves.sketchEllipses.add(B.P(0,y),B.P(0,y+bv),B.P(av,y));anchor=s.sketchPoints.add(B.P(100,100));anchor.isFixed=True
  s.sketchDimensions.addDistanceDimension(anchor,e.centerSketchPoint,B.F.DimensionOrientations.HorizontalDimensionOrientation,B.P(80,80)).parameter.expression='100 mm'
  s.sketchDimensions.addDistanceDimension(anchor,e.centerSketchPoint,B.F.DimensionOrientations.VerticalDimensionOrientation,B.P(80,80)).parameter.expression='100 mm-('+cy+')'
  s.sketchDimensions.addEllipseMajorRadiusDimension(e,B.P(0,30)).parameter.expression=b;s.sketchDimensions.addEllipseMinorRadiusDimension(e,B.P(30,0)).parameter.expression=a;s.geometricConstraints.addVertical(e.majorAxisLine)
  if not s.isFullyConstrained:raise RuntimeError('Thumb pod section is not constrained')
  profiles.append(s.profiles.item(0));s.isVisible=False
 q=B.root().features.loftFeatures.createInput(B.NEW)
 for p in profiles:q.loftSections.add(p)
 q.isSolid=True;f=B.root().features.loftFeatures.add(q);f.name='v6 '+side+' thumb bearing pod envelope';tool=f.bodies.item(0);B.combine(target,[tool],B.F.FeatureOperations.IntersectFeatureOperation,'v6 Sculpt '+side+' thumb bearing pod');d.timeline.moveToEnd()
 # Late edge rounds belonged to the superseded plate silhouette. Drop only
 # obsolete cosmetic references; functional features must remain healthy.
 removed=[]
 for _ in range(3):
  bad=[t for t in d.timeline if t.healthState!=B.F.FeatureHealthStates.HealthyFeatureHealthState]
  cosmetic=[t for t in bad if isinstance(t.entity,B.F.FilletFeature) and t.name.startswith('v6 ')]
  if not cosmetic:break
  for t in sorted(cosmetic,key=lambda t:t.index,reverse=True):removed.append(t.name);t.entity.deleteMe()
 bad=[(t.name,t.errorOrWarningMessage) for t in d.timeline if t.healthState!=B.F.FeatureHealthStates.HealthyFeatureHealthState]
 if bad:raise RuntimeError(str(bad))
 body=B.root().bRepBodies.itemByName('Palm')
 if B.root().bRepBodies.count!=1 or not body.isSolid or body.shells.count!=1:raise RuntimeError('Thumb pod broke the single solid')
 print('Sculpted',side,'bearing pod; obsolete cosmetic references removed',removed)
 B.audit_structure()
