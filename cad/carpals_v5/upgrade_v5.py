"""Native v5 contour and bearing-boss upgrade to a separately saved v4 history.

Run the named stages separately in Fusion; do not run the whole rebuild in one
MCP transaction. The delivered F3D already contains these native features.
"""
import math
import build_v5 as B
import root_blends_v5 as R

def strengthen():
 d=B.des();B.param('thumb_lip_thickness',1.8,comment='Axial retaining lip outside the original seat')
 expressions={'thumb_wall':'3.6 mm','thumb_wall_back':'thumb_inner_back-thumb_seat_depth-thumb_lip_thickness','thumb_wall_front':'thumb_inner_front+thumb_seat_depth+thumb_lip_thickness','thumb_opening_half_width':'20 mm','vein_d':'6.4 mm'}
 if not d.modifyParameters([d.userParameters.itemByName(n) for n in expressions],[B.V(x) for x in expressions.values()]):raise RuntimeError('Section update failed')

def compact_profile(s):
 R='thumb_boss_r';W='thumb_boss_foot_half';H='thumb_boss_drop';F='thumb_boss_foot_r'
 r,w,h,f=[B.val(n) for n in [R,W,H,F]];g=s.geometricConstraints;A=s.sketchCurves.sketchArcs;L=s.sketchCurves.sketchLines
 a=A.addByCenterStartSweep(s.originPoint,B.P(r,0),math.pi);g.addCoincident(a.centerSketchPoint,s.originPoint);g.addHorizontalPoints(a.startSketchPoint,a.endSketchPoint);g.addHorizontalPoints(a.startSketchPoint,s.originPoint);s.sketchDimensions.addRadialDimension(a,B.P(12,12)).parameter.expression=R
 p=B.driven_points(s,[('-'+W,'-'+H),('-'+W+'+'+F,'-'+H+'-'+F),(W+'-'+F,'-'+H+'-'+F),(W,'-'+H)])
 L.addByTwoPoints(a.endSketchPoint,p[0]);L.addByTwoPoints(p[1],p[2]);L.addByTwoPoints(p[3],a.startSketchPoint)
 for sign,first,last in [(-1,p[0],p[1]),(1,p[2],p[3])]:
  mid=B.P(sign*(w-f+f/math.sqrt(2)),-h-f/math.sqrt(2));arc=A.addByThreePoints(first,mid,last);s.sketchDimensions.addRadialDimension(arc,B.P(20,-20)).parameter.expression=F
 if not s.isFullyConstrained:raise RuntimeError('Boss profile is underconstrained')

def make_boss(side):
 d=B.des();d.timeline.moveToEnd()
 for n,v in [('thumb_boss_r',9.5),('thumb_boss_foot_half',9.5),('thumb_boss_drop',12),('thumb_boss_foot_r',3),('thumb_boss_edge_r',.8)]:
  B.param(n,v)
 B.des().userParameters.itemByName('thumb_boss_foot_half').expression='thumb_boss_r'
 f=B.root().features.extrudeFeatures.itemByName('Thumb '+side+' end wall');f.timelineObject.rollTo(True)
 s=B.root().sketches.add(B.root().constructionPlanes.itemByName('thumb '+side+' wall plane'));s.name='v5 '+side+' compact thumb bearing boss';compact_profile(s);s.isVisible=False;f.profile=s.profiles.item(0);f.timelineObject.rollTo(False)
 b=f.bodies.item(0);B.rotate_z([b],'thumb_slot_rotation','v5 '+side+' thumb boss orientation');outer='thumb_wall_'+side;es=[e for e in b.edges if isinstance(e.geometry,B.C.Arc3D) and abs(e.geometry.radius*10-B.val('thumb_boss_r'))<1e-4 and abs(e.geometry.center.z*10-B.val(outer))<1e-4]
 q=B.root().features.filletFeatures.createInput();q.edgeSetInputs.addConstantRadiusEdgeSet(B.col(es),B.V('thumb_boss_edge_r'),True);f=B.root().features.filletFeatures.add(q);f.name='Thumb '+side+' compact boss edge finish';d.timeline.moveToEnd()

def edge_blend(target,parameter,radius,name):
 es=[]
 for e in B.root().bRepBodies.itemByName('Palm').edges:
  ok,a,z=e.evaluator.getParameterExtents();ok,v=e.evaluator.getPointAtParameter((a+z)/2);q=R.local('thumb',v)
  if sum((v-t)**2 for v,t in zip(q,target))<.001:es.append(e)
 if len(es)!=1:raise RuntimeError('Ambiguous edge for '+name)
 p=B.param(parameter,radius);q=B.root().features.filletFeatures.createInput();q.edgeSetInputs.addConstantRadiusEdgeSet(B.col(es),B.V(p.name),True);f=B.root().features.filletFeatures.add(q);f.name=name

def finish_thumb():
 edge_blend([-10.7331263,5.3665631,5.42],'thumb_mouth_blend_r',2,'Thumb cavity mouth lead-in')
 edge_blend([-16.0996895,8.0498447,5.42],'thumb_shoulder_blend_r',3,'Thumb shoulder transition')

def palm_face_ids():
 r=B.root();return ({f.tempId for f in r.features.loftFeatures.itemByName('Palm envelope loft').faces},{f.tempId for f in r.features.extrudeFeatures.itemByName('Trim palm below knuckle crown').faces})

def finish_crown():
 ls,ts=palm_face_ids();r=B.root();es=[e for e in r.bRepBodies.itemByName('Palm').edges if {f.tempId for f in e.faces}&ls and {f.tempId for f in e.faces}&ts];p=B.param('palm_crown_edge_r',.8);q=r.features.filletFeatures.createInput();q.edgeSetInputs.addConstantRadiusEdgeSet(B.col(es),B.V(p.name),True);f=r.features.filletFeatures.add(q);f.name='Palm crown perimeter edge finish'

def finish_secondary():
 ls,ts=palm_face_ids();ids=ls|ts;r=B.root();es=[]
 for n in ['index','middle','ring','pinky']:
  for side in ['front','back']:es.extend(e for e in R.roots(n,side) if any(f.tempId in ids for f in e.faces))
 p=B.param('knuckle_secondary_root_r',.8);q=r.features.filletFeatures.createInput();q.edgeSetInputs.addConstantRadiusEdgeSet(B.col(es),B.V(p.name),True);f=r.features.filletFeatures.add(q);f.name='Secondary knuckle shoulder finish'

def clear_front_bearing(kind):
 seat=kind=='seat';start='thumb_inner_front' if seat else 'thumb_inner_front+thumb_seat_depth';s=B.sketch('Front thumb bearing '+kind+' through palm',start);B.open_slot_tool(s,'thumb_seat_r' if seat else 'thumb_lip_r','thumb_slot_half');tool=B.extrude(s,'thumb_seat_depth' if seat else 'thumb_lip_thickness','Front thumb bearing '+kind+' clearing tool').bodies.item(0);B.rotate_z([tool],'thumb_slot_rotation','Front bearing '+kind+' opening direction');B.place('thumb',[tool]);B.combine(B.root().bRepBodies.itemByName('Palm'),[tool],B.CUT,'Clear front thumb '+('bearing seat' if seat else 'lip')+' through palm')
