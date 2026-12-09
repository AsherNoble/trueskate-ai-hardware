from carpals_v6_paths import RUN
"""Shape both thumb shoulders by editing the original continuous palm loft.

The native section dimensions drive the shell. The measured bearing cutters,
CMC cavity and release direction remain independent functional geometry.
"""
import math,json
import build_v6 as B
from datetime import datetime
def progress(message):
 (RUN/'thumb_shell_progress.txt').write_text(datetime.now().isoformat()+' '+message+'\n');print(message,flush=True)
# Added support at the six sections nearest the thumb, in mm. The angular
# sin^2 windows have zero slope at both ends and leave the opposite palm alone.
SIDE={3:2,4:7,5:13,6:12,7:4}
PALM={2:4,3:7,4:6,5:2}

def shape():
 progress('Starting main shell section update');d=B.des();d.timeline.moveToEnd();B.param('v6_thumb_shell_side_scale',1,'','Scale of thumb-to-index shoulder');B.param('v6_thumb_shell_palm_scale',1,'','Scale of wrist-side thumb support')
 for i in sorted(set(SIDE)|set(PALM)):
  B.param('v6_thumb_shell_side_%02d'%i,SIDE.get(i,0),comment='Added outward X support of palm section %02d'%i)
  B.param('v6_thumb_shell_palm_%02d'%i,PALM.get(i,0),comment='Added palm-side Y support of palm section %02d'%i)
 # All section edits occur before the loft, so it recomputes once as a whole.
 B.root().features.loftFeatures.itemByName('Palm envelope loft').timelineObject.rollTo(True)
 log=[]
 for i in sorted(set(SIDE)|set(PALM)):
  s=B.root().sketches.itemByName('palm_%02d'%i)
  if s.sketchDimensions.count!=96:raise RuntimeError('Section needs anchor rebasing: '+s.name)
  if any('v6_thumb_shell' in q.parameter.expression for q in s.sketchDimensions):raise RuntimeError('Shell stage already applied to '+s.name)
  s.isComputeDeferred=True
  for j in range(48):
   deg=j*7.5;wx=math.sin(math.pi*(deg-90)/180)**2 if 90<deg<270 else 0;wy=math.sin(math.pi*(deg-45)/135)**2 if 45<deg<180 else 0
   for axis,weight,sign in [('side',wx,1),('palm',wy,-1)]:
    if not weight or not (SIDE if axis=='side' else PALM).get(i,0):continue
    p=s.sketchDimensions.item(2*j+(axis=='palm')).parameter;before=p.expression;p.expression='('+before+')%s(v6_thumb_shell_%s_%02d*v6_thumb_shell_%s_scale*%.14g)'%('+' if sign>0 else '-',axis,i,axis,weight);log.append({'section':i,'point':j,'axis':axis,'before':before,'after':p.expression})
  s.isComputeDeferred=False;progress('Updated palm section %02d'%i)
  if not s.isFullyConstrained:raise RuntimeError('Unconstrained shell section '+s.name)
 progress('Recomputing complete native solid');d.timeline.moveToEnd();removed=[]
 for _ in range(3):
  bad=[t for t in d.timeline if t.healthState!=B.F.FeatureHealthStates.HealthyFeatureHealthState];cosmetics=[t for t in bad if isinstance(t.entity,B.F.FilletFeature) and t.name.startswith('v6 ')]
  if not cosmetics:break
  for t in sorted(cosmetics,key=lambda t:t.index,reverse=True):removed.append(t.name);t.entity.deleteMe()
 bad=[(t.name,t.errorOrWarningMessage) for t in d.timeline if t.healthState!=B.F.FeatureHealthStates.HealthyFeatureHealthState]
 if bad:raise RuntimeError(str(bad))
 b=B.root().bRepBodies.itemByName('Palm')
 if B.root().bRepBodies.count!=1 or not b.isSolid or b.shells.count!=1:raise RuntimeError('Shell is not one solid')
 (RUN/'thumb_shell_dimensions.json').write_text(json.dumps({'dimensions':log,'obsolete_cosmetic_references_removed':removed},indent=2));print('Reshaped original palm shell; obsolete cosmetic references removed',removed);B.audit_structure()

def relief(side):
 """Recut the exact seat and open retaining lip through the enlarged shell."""
 progress('Opening '+side+' bearing relief');d=B.des();d.timeline.moveToEnd();B.param('v6_thumb_shell_relief_reach',55,comment='External lip relief reach through expanded thumb housing')
 inner='thumb_inner_'+side;sign=-1 if side=='back' else 1;tools=[]
 for kind,start,depth,r in [('seat',inner,'%d*thumb_seat_depth'%sign,'thumb_seat_r'),('lip',inner+'%+d*thumb_seat_depth'%sign,'%d*v6_thumb_shell_relief_reach'%sign,'thumb_lip_r')]:
  s=B.sketch('v6 thumb '+side+' shell '+kind+' relief',start);B.open_slot_tool(s,r,'thumb_slot_half','45 mm');b=B.extrude(s,depth,'v6 Thumb '+side+' shell '+kind+' relief tool').bodies.item(0);tools.append(b)
 B.combine(tools[0],[tools[1]],B.JOIN,'v6 Unite '+side+' thumb bearing relief');B.rotate_z([tools[0]],'thumb_slot_rotation','v6 '+side+' thumb release direction');B.place('thumb',[tools[0]]);B.combine(B.root().bRepBodies.itemByName('Palm'),[tools[0]],B.CUT,'v6 Open '+side+' thumb seat through shell');B.health()

def views(prefix='shell'):
 a=B.app();vp=a.activeViewport;vp.visualStyle=B.C.VisualStyles.ShadedVisualStyle
 for n,e,t,extent in [('palm',(5,230,-9),(5,0,-9),12),('back',(5,-230,-9),(5,0,-9),12),('thumb_upper',(-170,-210,75),(0,0,-10),13),('thumb_lower',(100,200,-110),(0,4,-12),13)]:
  c=vp.camera;c.cameraType=B.C.CameraTypes.OrthographicCameraType;c.isSmoothTransition=False;c.eye=B.P(*e);c.target=B.P(*t);c.upVector=B.C.Vector3D.create(0,0,1);c.isFitView=False;c.viewExtents=extent;vp.camera=c;vp.refresh();print(n,vp.saveAsImageFile(str(RUN/(prefix+'_'+n+'.png')),1500,1500))
