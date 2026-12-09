"""Check native design relationships, separately from selectable stock dimensions."""
import json,math
from pinky_envelope import B,V

def frame(name):
 a=[B.des().userParameters.itemByName(name+'_rot_'+k).value for k in 'xyz'];x,y,z=a;cx,sx,cy,sy,cz,sz=math.cos(x),math.sin(x),math.cos(y),math.sin(y),math.cos(z),math.sin(z)
 return [[cz*cy,cz*sy*sx-sz*cx,cz*sy*cx+sz*sx],[sz*cy,sz*sy*sx+cz*cx,sz*sy*cx-cz*sx],[-sy,cy*sx,cy*cx]],[B.val(name+'_axis_'+k) for k in 'xyz']


def audit():
 d=B.des();body=B.root().bRepBodies.itemByName('Palm');rows=[]
 for name in ['index','middle','ring','pinky']:
  R,c=frame(name);ux,uy=R[0][2],R[1][2];length=math.hypot(ux,uy);expected=[ux/length,uy/length];actual=[d.userParameters.itemByName('facet_'+name+'_'+k).value for k in ['nx','ny']];rows.append({'finger':name,'plan_view_normal_error':math.dist(expected,actual)})
 front,back=V.facet_section('outline_00_x','outline_01_x');residual=[];names=['index','middle','ring','pinky'];thickness=B.val('palm_normal_thickness')
 for sign,points in [(1,front),(-1,back)]:
  for i,(x,y) in enumerate(points[1:-1]):
   p=[B.val(x),B.val(y)]
   for name in names[i:i+2]:
    nx=d.userParameters.itemByName('facet_'+name+'_nx').value;ny=d.userParameters.itemByName('facet_'+name+'_ny').value;residual.append(abs(nx*p[0]+ny*p[1]-B.val('facet_'+name+'_d')-sign*thickness/2))
 s=B.root().sketches.itemByName('Faceted wrist driven vertices');wp=[p for p in s.sketchPoints if p.geometry.z<-1];R,c=frame('pinky');limit=B.val('pinky_end_side_x');heel=B.val('pinky_end_heel_w');excess=[]
 for v in body.vertices:
  p=[v.geometry.asArray()[k]*10-c[k] for k in range(3)];x=sum(R[k][0]*p[k] for k in range(3));w=sum(R[k][1]*p[k] for k in range(3))
  if w>=heel-1e-5:excess.append(max(0,limit-x))
 result={'joint_frame_derived_facet_normals':rows,'maximum_miter_plane_residual_mm':max(residual),'normal_thickness_mm':thickness,'approved_ledge_planes_mm':[B.val('palm_front'),B.val('palm_back')],'wrist_derived_vertices':len(wp),'wrist_vertices_fully_constrained':all(p.isFullyConstrained for p in wp),'wrist_vertices_fixed':sum(p.isFixed for p in wp),'pinky_end_stock_mm':B.val('palm_side_stock'),'pinky_end_maximum_envelope_excess_mm':max(excess,default=0),'pinky_return_reference':'Original palm-side plane, transformed into the measured pinky frame; lower section is outside that plane by the same stock.','stock_dimensions_are_explicit_design_inputs':True,'body_solid':body.isSolid,'body_shells':body.shells.count}
 (V.RUN/'design_constraint_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
 if max(r['plan_view_normal_error'] for r in rows)>1e-8 or max(residual)>1e-7 or len(wp)!=20 or not result['wrist_vertices_fully_constrained'] or result['wrist_vertices_fixed'] or result['pinky_end_maximum_envelope_excess_mm']>1e-4:raise RuntimeError('Native design relationship check failed')
