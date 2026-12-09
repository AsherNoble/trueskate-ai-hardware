"""Centre each complete ORCA clevis envelope on its fixed palm-facet mid-plane."""
import json,math,copy
import build_v7 as V
B=V.B
NAMES=['index','middle','ring','pinky']

def setup():
 data=json.loads((V.CODE/'interfaces.json').read_text())
 for name in NAMES:
  for k,v in zip('xyz',data[name]['neutral_c']):B.param(name+'_mount_datum_'+k,v)
  x,y,z=[name+'_rot_'+k for k in 'xyz']
  for k,e in zip('xyz',['cos(%s)*sin(%s)*cos(%s)+sin(%s)*sin(%s)'%(z,y,x,z,x),'sin(%s)*sin(%s)*cos(%s)-cos(%s)*sin(%s)'%(z,y,x,z,x),'cos(%s)*cos(%s)'%(y,x)]):B.param(name+'_mount_u'+k,0,'').expression=e
 # Pillar positions remain tied to their original mounting datums, not the moved joints.
 B.des().userParameters.itemByName('facet_middle_d').expression='facet_middle_nx*middle_mount_datum_x+facet_middle_ny*facet_mid_y'
 for a,b in zip(NAMES,NAMES[1:]):B.des().userParameters.itemByName('facet_'+a+'_'+b+'_seam_x').expression='('+a+'_mount_datum_x+'+b+'_mount_datum_x)/2'
 B.param('clevis_outer_mid_t',-2.4).expression='(back_outer+front_outer)/2'
 for n in NAMES:
  e='(facet_%s_d-facet_%s_nx*%s_mount_datum_x-facet_%s_ny*%s_mount_datum_y)/(facet_%s_nx*%s_mount_ux+facet_%s_ny*%s_mount_uy)-clevis_outer_mid_t'%(n,n,n,n,n,n,n,n,n)
  B.param(n+'_mount_shift',0).expression=e
  for k in 'xyz':B.des().userParameters.itemByName(n+'_axis_'+k).expression=n+'_mount_datum_'+k+'+'+n+'_mount_u'+k+'*'+n+'_mount_shift'
 for name in ['ring_fork_relief_26','ring_fork_relief_27']:
  for k,v in zip('xyz',data[name]['c']):
   B.param(name+'_mount_datum_'+k,v);B.des().userParameters.itemByName(name+'_axis_'+k).expression=name+'_mount_datum_'+k+'+ring_mount_u'+k+'*ring_mount_shift'


def audit_and_export():
 rows=[];data=json.loads((V.CODE/'interfaces.json').read_text());resolved=copy.deepcopy(data);chains=json.loads((B.DATA/'chains2.json').read_text());T=B.val('palm_normal_thickness')
 for index,n in enumerate(NAMES):
  c=[B.val(n+'_axis_'+k) for k in 'xyz'];u=[B.des().userParameters.itemByName(n+'_mount_u'+k).value for k in 'xyz'];normal=[B.des().userParameters.itemByName('facet_'+n+'_'+k).value for k in ['nx','ny']]+[0];di=B.val('facet_'+n+'_d');projection=sum(c[k]*normal[k] for k in range(3));q=sum(u[k]*normal[k] for k in range(3));back=projection+B.val('back_outer')*q-(di-T/2);front=di+T/2-(projection+B.val('front_outer')*q);delta=[B.val(n+'_mount_shift')*v for v in u]
  rows.append({'finger':n,'axial_shift_mm':B.val(n+'_mount_shift'),'translation_mm':delta,'back_margin_at_joint_axis_mm':back,'front_margin_at_joint_axis_mm':front,'centering_error_mm':abs(front-back)})
  for key in ['c','neutral_c','mating_T']:
   if key in resolved[n]:resolved[n][key]=[v+dv for v,dv in zip(resolved[n][key],delta)]
  resolved[n]['mount_translation_mm']=delta
  for i in range(8+6*index,14+6*index):chains[i]=[[v+dv for v,dv in zip(p,delta)] for p in chains[i]]
  if abs(front-back)>1e-7 or min(front,back)<0:raise RuntimeError('Clevis not centred '+n)
 ring_delta=rows[2]['translation_mm']
 for n in ['ring_fork_relief_26','ring_fork_relief_27']:resolved[n]['c']=[v+dv for v,dv in zip(resolved[n]['c'],ring_delta)]
 (V.RUN/'knuckle_centring_audit.json').write_text(json.dumps(rows,indent=2));(V.RUN/'resolved_interfaces.json').write_text(json.dumps(resolved,indent=2));(V.RUN/'resolved_chains.json').write_text(json.dumps(chains));print(json.dumps(rows));return rows


def route_weights(points):
 # Preserve the measured last 2 mm at the joint, then use a cubic Hermite
 # displacement field which reaches zero where routing enters the wrist neck.
 arc=[0.]
 for a,b in zip(points,points[1:]):arc.append(arc[-1]+math.dist(a,b))
 keep=arc[min(1,len(arc)-1)]+2.;neck=B.val('neck_z+neck_length');end=arc[-1]
 for i in range(1,len(points)):
  if points[i][2]<=neck<points[i-1][2]:
   end=arc[i-1]+(arc[i]-arc[i-1])*(points[i-1][2]-neck)/(points[i-1][2]-points[i][2]);break
 out=[]
 for s in arc:
  t=max(0,min(1,(s-keep)/(end-keep)));out.append(1-3*t*t+2*t*t*t)
 return out


def coordinate_expression(i,j,axis,points=None):
 if points is None:points=json.loads((V.CODE/'native_paths.json').read_text())[i]
 base='(%0.15g mm)'%points[j][axis]
 if i<8:return base
 n=NAMES[(i-8)//6];weight=route_weights(points)[j]
 return base+'+(%0.15g)*%s_mount_u%s*%s_mount_shift'%(weight,n,'xyz'[axis],n)


def route_points(i,points):
 if i<8:return points
 n=NAMES[(i-8)//6];u=[B.des().userParameters.itemByName(n+'_mount_u'+k).value for k in 'xyz'];shift=B.val(n+'_mount_shift');weights=route_weights(points)
 return [[v+w*shift*uk for v,uk in zip(p,u)] for p,w in zip(points,weights)]


def link_route_points(i,points):
 if i<8:return
 s=B.root().sketches.itemByName('Tendon %02d centreline'%i);s.isComputeDeferred=True
 for j in range(len(points)):
  for axis,k in enumerate('xyz'):B.des().userParameters.itemByName('ch%02d_p%02d_%s'%(i,j,k)).expression=coordinate_expression(i,j,axis,points)
 s.isComputeDeferred=False
