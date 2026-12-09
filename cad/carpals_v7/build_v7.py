"""V7 built in a new empty Fusion design: four-facet palm arc and thumb-axis support."""
import json,math
import mechanics_v7 as B
from carpals_v7_paths import CODE,RUN


def init():
 a=B.app()
 if any(d.name==B.NAME for d in a.documents):raise RuntimeError('V7 already exists; activate it and resume the next stage')
 source=next(d for d in a.documents if d.name=='Frankenhand R-Carpals v6 (parametric)');folder=source.dataFile.parentFolder;doc=a.documents.add(B.C.DocumentTypes.FusionDesignDocumentType);B.F.Design.cast(a.activeProduct).designType=B.F.DesignTypes.ParametricDesignType;doc.saveAs(B.NAME,folder,'V7 from an empty native design: four planar palm facets following the finger joints, local thumb housing','');B._parameters()
 for n,v in [('palm_front',12.5),('palm_back',-10.5),('palm_bottom',-46),('palm_edge_bevel',1.2),('neck_x_left',-22.2),('neck_x_right',32.2),('neck_back',-8.3),('neck_front',12.5),('neck_length',12),('wrist_transition_height',8),('thumb_cavity_r',12),('thumb_wall',3.6),('thumb_inner_back',-11.23),('thumb_inner_front',22.07),('thumb_seat_depth',3.25),('thumb_lip_thickness',1.8),('thumb_seat_r',4.1),('thumb_lip_r',3.5),('thumb_slot_half',4.1),('thumb_cap_half',7.5),('thumb_cap_corner',1.0),('thumb_cap_open_height',5.5),('thumb_support_corner',3.6),('thumb_rib_r',8.75),('thumb_rib_start',-5.23),('thumb_rib_end',-1.23)]:B.param(n,v)
 for n,v in [('thumb_slot_rotation',-56.565051),('thumb_cradle_a0',153.434949),('thumb_cradle_a1',243.434949),('thumb_rib_a0',193.465),('thumb_rib_a1',233.465)]:B.param(n,v,'deg')
 for n,expr in [('thumb_wall_back','thumb_inner_back-thumb_seat_depth-thumb_lip_thickness'),('thumb_wall_front','thumb_inner_front+thumb_seat_depth+thumb_lip_thickness')]:B.param(n,0).expression=expr
 facet_parameters();B.des().userParameters.itemByName('palm_bottom').expression='neck_z+neck_length+wrist_transition_height';RUN.mkdir(parents=True,exist_ok=True);print('Created empty parametric v7; no imported geometry or history')


def sketch_plane(name,axes,position):
 r=B.root();axis={'xy':2,'xz':1,'yz':0}[axes];base={'xy':r.xYConstructionPlane,'xz':r.xZConstructionPlane,'yz':r.yZConstructionPlane}[axes];normal=base.geometry.normal.asArray()[axis];q=r.constructionPlanes.createInput();q.setByOffset(base,B.V(('' if normal>0 else '-')+'('+position+')'));plane=r.constructionPlanes.add(q);plane.name=name+' plane';plane.isLightBulbOn=False;s=r.sketches.add(plane);s.name=name
 # Keep a clear mapping from requested world coordinates to native sketch axes.
 coord={'xy':(0,1),'xz':(0,2),'yz':(1,2)}[axes];origin=[0,0,0];origin[axis]=B.val(position);o=s.modelToSketchSpace(B.P(*origin));columns=[]
 for k in coord:
  p=origin.copy();p[k]+=1;t=s.modelToSketchSpace(B.P(*p));columns.append([(t.x-o.x)*10,(t.y-o.y)*10])
 matrix=[[columns[j][i] for j in range(2)] for i in range(2)];actual=s.sketchToModelSpace(B.P(0,0,1));zero=s.sketchToModelSpace(B.P(0,0,0));direction=(actual.asArray()[axis]-zero.asArray()[axis])*10
 if abs(o.x)+abs(o.y)>1e-6 or abs(abs(direction)-1)>1e-6:raise RuntimeError('Unexpected sketch origin or normal')
 return s,matrix,direction


def polygon(s,coords):
 anchor=s.sketchPoints.add(B.P(100,100));anchor.isFixed=True;s.isComputeDeferred=True;pts=[]
 for x,y in coords:
  p=s.sketchPoints.add(B.P(B.val(x),B.val(y)));p.move(B.C.Vector3D.create(.071,.073,0));pts.append(p)
  for expr,ori in [(x,B.F.DimensionOrientations.HorizontalDimensionOrientation),(y,B.F.DimensionOrientations.VerticalDimensionOrientation)]:s.sketchDimensions.addDistanceDimension(anchor,p,ori,B.P(80,80)).parameter.expression='100 mm-('+expr+')'
 for p,q in zip(pts,pts[1:]+pts[:1]):s.sketchCurves.sketchLines.addByTwoPoints(p,q)
 s.isComputeDeferred=False
 if not all(p.isFullyConstrained for p in pts):raise RuntimeError('Undriven polygon vertex '+s.name)
 s.isVisible=False


def prism(name,axes,position,coords,depth):
 s,m,direction=sketch_plane(name,axes,position);mapped=[]
 for x,y in coords:mapped.append(tuple('(%0.12g)*(%s)+(%0.12g)*(%s)'%(row[0],x,row[1],y) for row in m))
 polygon(s,mapped);desired=-1 if axes=='xz' else 1;return B.extrude(s,'(%d)*(%s)'%(round(desired*direction),depth),name+' extrusion').bodies.item(0)


def named_polygon(prefix,points,coord_names):
 out=[]
 for i,pair in enumerate(points):
  row=[]
  for k,v in zip(coord_names,pair):
   n=prefix+'_%02d_'%i+k;B.param(n,v);row.append(n)
  out.append(tuple(row))
 return out


def facet_parameters():
 data=json.loads((CODE/'interfaces.json').read_text());names=['index','middle','ring','pinky']
 B.param('palm_normal_thickness',23).expression='palm_front-palm_back'
 for n,v in [('facet_envelope_left',-80),('facet_envelope_right',80),('facet_blank_top',40),('facet_mask_half_depth',60)]:B.param(n,v)
 for name in names:
  f=data[name]
  for ax,deg in zip('xyz',f['neutral_euler_xyz_deg']):B.param(name+'_rot_'+ax,deg,'deg')
  for ax,v in zip('xyz',f['neutral_c']):B.param(name+'_axis_'+ax,v)
  x,y,z=[name+'_rot_'+a for a in 'xyz'];nx='cos(%s)*sin(%s)*cos(%s)+sin(%s)*sin(%s)'%(z,y,x,z,x);ny='sin(%s)*sin(%s)*cos(%s)-cos(%s)*sin(%s)'%(z,y,x,z,x)
  B.param('facet_'+name+'_normal_yaw',math.degrees(math.atan2(f['u'][0],f['u'][1])),'deg').expression='atan(('+nx+')/('+ny+'))'
  B.param('facet_'+name+'_nx',0,'').expression='sin(facet_'+name+'_normal_yaw)';B.param('facet_'+name+'_ny',1,'').expression='cos(facet_'+name+'_normal_yaw)'
 B.param('facet_mid_y',1).expression='(palm_front+palm_back)/2'
 B.param('facet_middle_d',1).expression='facet_middle_nx*middle_axis_x+facet_middle_ny*facet_mid_y'
 for a,b,target in [('index','middle','index'),('middle','ring','ring'),('ring','pinky','pinky')]:
  seam='facet_'+a+'_'+b+'_seam_x';B.param(seam,0).expression='('+a+'_axis_x+'+b+'_axis_x)/2'
  diff='(facet_'+a+'_nx-facet_'+b+'_nx)*'+seam+'+(facet_'+a+'_ny-facet_'+b+'_ny)*facet_mid_y'
  B.param('facet_'+target+'_d',0).expression=('facet_'+b+'_d+('+diff+')' if target==a else 'facet_'+a+'_d-('+diff+')')


def facet_section(left,right):
 names=['index','middle','ring','pinky'];rows=[]
 for sign in ['+','-']:
  distances={n:'(facet_'+n+'_d'+sign+'palm_normal_thickness/2)' for n in names}
  out=[(left,'('+distances['index']+'-facet_index_nx*('+left+'))/facet_index_ny')]
  for a,b in zip(names,names[1:]):
   ax='facet_'+a+'_nx';ay='facet_'+a+'_ny';bx='facet_'+b+'_nx';by='facet_'+b+'_ny';den='('+ax+'*'+by+'-'+ay+'*'+bx+')';da=distances[a];db=distances[b]
   out.append(('('+da+'*'+by+'-'+ay+'*'+db+')/'+den,'('+ax+'*'+db+'-'+da+'*'+bx+')/'+den))
  out.append((right,'('+distances['pinky']+'-facet_pinky_nx*('+right+'))/facet_pinky_ny'));rows.append(out)
 return rows


def wrist_points():
 from types import SimpleNamespace
 front,back=facet_section('outline_00_x','outline_01_x');upper=front+back;lower=[]
 for row,y in [(front,'neck_front'),(back,'neck_back')]:
  for x,_ in row:lower.append(('neck_x_left+(('+x+')-outline_00_x)*(neck_x_right-neck_x_left)/(outline_01_x-outline_00_x)',y,'neck_z+neck_length'))
 coords=lower+[(x,y,'palm_bottom') for x,y in upper];numeric=[tuple(B.val(v) for v in p) for p in coords];s=B.root().sketches.add(B.root().xYConstructionPlane);s.name='Faceted wrist driven vertices';pts=[s.sketchPoints.add(B.P(*p)) for p in numeric]
 class Points:
  def item(self,i):return pts[i]
 B.drive_spatial_spline(s,SimpleNamespace(fitPoints=Points()),'wrist',numeric);s.isComputeDeferred=True
 for j,p in enumerate(coords):
  for ax,expr in zip('xyz',p):B.des().userParameters.itemByName('wrist_p%02d_%s'%(j,ax)).expression=expr
 s.isComputeDeferred=False;s.isVisible=False
 if not all(p.isFullyConstrained for p in pts):raise RuntimeError('Undriven wrist vertex')
 return pts


def tetrahedron(points,indices,name):
 p=[points[i] for i in indices];q=B.root().constructionPlanes.createInput();q.setByThreePoints(*p[:3]);plane=B.root().constructionPlanes.add(q);plane.name=name+' base plane';plane.isLightBulbOn=False;s=B.root().sketches.add(plane);s.name=name+' triangle';ps=s.project2(p[:3],True)
 for i in range(3):s.sketchCurves.sketchLines.addByTwoPoints(ps[i],ps[(i+1)%3])
 q=B.root().features.loftFeatures.createInput(B.NEW);q.loftSections.add(s.profiles.item(0));q.loftSections.add(p[3]);q.isSolid=True;f=B.root().features.loftFeatures.add(q);f.name=name;s.isVisible=False
 if any(not isinstance(face.geometry,B.C.Plane) for face in f.bodies.item(0).faces):raise RuntimeError('Wrist tetrahedron has a curved face')
 return f.bodies.item(0)


def palm():
 outline=[(-25,-42),(36.5,-42),(48,0),(48,4),(34,4),(29,11),(12,11),(7,18),(-10,18),(-16,10),(-31,10),(-34,5)]
 xz=named_polygon('outline',outline,'xz')
 for i in [0,1]:B.des().userParameters.itemByName('outline_%02d_z'%i).expression='palm_bottom'
 front,back=facet_section('facet_envelope_left','facet_envelope_right');s=B.sketch('Four facet palm cross section','palm_bottom');polygon(s,front+back[::-1]);body=B.extrude(s,'facet_blank_top-palm_bottom','Four planar palm facets').bodies.item(0);body.name='Palm'
 tool=prism('Angular palm silhouette','xz','facet_mask_half_depth',xz,'2*facet_mask_half_depth');B.combine(body,[tool],B.F.FeatureOperations.IntersectFeatureOperation,'Trim four facets to hand silhouette')
 neck=prism('Rectangular wrist neck','xy','neck_z',[('neck_x_left','neck_back'),('neck_x_right','neck_back'),('neck_x_right','neck_front'),('neck_x_left','neck_front')],'neck_length');neck.name='Neck'
 pts=wrist_points();tets=[];pattern=[(0,1,2,6),(0,2,3,6),(0,3,7,6),(0,7,4,6),(0,4,5,6),(0,5,1,6)]
 for i in range(4):
  cell=[i,i+1,6+i,5+i,10+i,11+i,16+i,15+i]
  for j,t in enumerate(pattern):tets.append(tetrahedron(pts,[cell[k] for k in t],'Wrist panel %d facet %d'%(i+1,j+1)))
 B.combine(body,[neck]+tets,B.JOIN,'Unite faceted palm and angular wrist');health()


def palm_bevel():
 b=B.root().bRepBodies.itemByName('Palm');edges=[];zmin=B.val('palm_bottom')/10
 for e in b.edges:
  if len(e.faces)!=2 or not all(isinstance(f.geometry,B.C.Plane) for f in e.faces):continue
  normals=[f.geometry.normal for f in e.faces];panel=[abs(n.y)>.9 and abs(n.z)<1e-6 for n in normals];side=[abs(n.y)<1e-6 for n in normals]
  if ((panel[0] and side[1]) or (panel[1] and side[0])) and max(e.startVertex.geometry.z,e.endVertex.geometry.z)>zmin+1e-5:edges.append(e)
 q=B.root().features.chamferFeatures.createInput2();q.chamferEdgeSets.addEqualDistanceChamferEdgeSet(B.col(edges),B.V('palm_edge_bevel'),False);f=B.root().features.chamferFeatures.add(q);f.name='Faceted palm perimeter bevel';health();print('Perimeter bevel edges',len(edges))


def finger(name):
 B.knuckle(name);B.knuckle_rounds(name)
 # Restrict the positive support width; the measured common-body cut below
 # retains the original stop faces and bearing interfaces.
 B.param('gap_half_width',8.5);B.gap_body(name);B.place(name,[B.root().bRepBodies.itemByName(name+' '+k) for k in ['back','front','floor']]);B.join_knuckle(name);B.measured_clearance(name);health()


def thumb_coordinates(coords,a='thumb_cradle_a0'):
 # Positive Q axes bound the measured 90-degree cradle sector. Its support
 # and end blocks share this one orientation instead of intersected world cases.
 return [('(%s)*cos(%s)-(%s)*sin(%s)'%(x,a,y,a),'(%s)*sin(%s)+(%s)*cos(%s)'%(x,a,y,a)) for x,y in coords]


def thumb_cap_coordinates():
 h='thumb_cap_half';c='thumb_cap_corner';t='thumb_cap_open_height';o='thumb_cavity_r+thumb_wall';k='thumb_support_corner'
 coords=thumb_coordinates([(h,t+'-'+c),(h+'-'+c,t),('-'+h+'+'+c,t),('-'+h,t+'-'+c)],'thumb_slot_rotation')
 coords+=thumb_coordinates([(o,'0 mm'),(o,'('+o+')-'+k),('('+o+')-'+k,o),('0 mm',o)])
 # Keep a convex outer contour with its top face perpendicular to insertion.
 # The four support-side vertices exactly match the straight cradle's facets.
 pts=sorted([(B.val(x),B.val(y),x,y) for x,y in coords])
 def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
 lower=[];upper=[]
 for p in pts:
  while len(lower)>=2 and cross(lower[-2],lower[-1],p)<=1e-9:lower.pop()
  lower.append(p)
 for p in reversed(pts):
  while len(upper)>=2 and cross(upper[-2],upper[-1],p)<=1e-9:upper.pop()
  upper.append(p)
 return [(p[2],p[3]) for p in lower[:-1]+upper[:-1]]


def thumb():
 o='thumb_cavity_r+thumb_wall';corner='thumb_support_corner';coords=thumb_cap_coordinates()
 for side,start,end in [('back','thumb_wall_back','thumb_inner_back'),('front','thumb_inner_front','thumb_wall_front')]:
  s=B.sketch('Thumb '+side+' compact bearing block',start);polygon(s,coords);part=B.extrude(s,end+'-('+start+')','Thumb '+side+' bearing block').bodies.item(0);part.name='thumb '+side
 s=B.sketch('Thumb aligned support section','thumb_inner_back');ps=B.driven_points(s,thumb_coordinates([('thumb_cavity_r','0 mm'),(o,'0 mm'),(o,'('+o+')-'+corner),('('+o+')-'+corner,o),('0 mm',o),('0 mm','thumb_cavity_r')]))
 for p,q in zip(ps,ps[1:]):s.sketchCurves.sketchLines.addByTwoPoints(p,q)
 angle=B.val_angle('thumb_cradle_a0+45 deg');r=B.val('thumb_cavity_r');arc=s.sketchCurves.sketchArcs.addByThreePoints(ps[-1],B.P(r*math.cos(angle),r*math.sin(angle)),ps[0]);s.sketchDimensions.addRadialDimension(arc,B.P(-20,-20)).parameter.expression='thumb_cavity_r'
 b=B.extrude(s,'thumb_inner_front-thumb_inner_back','Thumb straight faceted support').bodies.item(0);b.name='thumb cradle'
 s=B.sketch('Thumb original locating rib','thumb_rib_start');B.sector(s,'thumb_rib_r','thumb_cavity_r','thumb_rib_a0','thumb_rib_a1');b=B.extrude(s,'thumb_rib_end-thumb_rib_start','Thumb locating rib').bodies.item(0);b.name='thumb rib'
 B.thumb_slots();B.attach_thumb();B.finish_thumb_clearance();thumb_reliefs();health()


def thumb_reliefs():
 # Clear exact seats and the external lip through all of our new housing.
 for side,inner,sign in [('back','thumb_inner_back',-1),('front','thumb_inner_front',1)]:
  tools=[]
  for kind,start,length,r in [('seat',inner,'%d*thumb_seat_depth'%sign,'thumb_seat_r'),('lip',inner+'%+d*thumb_seat_depth'%sign,'%d*55 mm'%sign,'thumb_lip_r')]:
   s=B.sketch('Thumb '+side+' housing '+kind+' relief',start);B.open_slot_tool(s,r,'thumb_slot_half','45 mm');tools.append(B.extrude(s,length,'Thumb '+side+' housing '+kind+' tool').bodies.item(0))
  B.combine(tools[0],[tools[1]],B.JOIN,'Unite '+side+' bearing relief');B.rotate_z([tools[0]],'thumb_slot_rotation','Thumb '+side+' housing release direction');B.place('thumb',[tools[0]]);B.combine(B.root().bRepBodies.itemByName('Palm'),[tools[0]],B.CUT,'Open '+side+' bearing through thumb case')


def health():
 d=B.des();bad=[(t.name,t.errorOrWarningMessage) for t in d.timeline if t.healthState!=B.F.FeatureHealthStates.HealthyFeatureHealthState];bodies=B.root().bRepBodies;print('V7',d.timeline.count,'features',d.userParameters.count,'parameters','bodies',bodies.count,'issues',bad)
 if bad:raise RuntimeError(str(bad))
 if bodies.count==1 and (not bodies.item(0).isSolid or bodies.item(0).shells.count!=1):raise RuntimeError('Palm not a single solid shell')


def save():print('Saved',B.app().activeDocument.save('V7 four-facet palm working checkpoint'))


def export_unbored():
 d=B.des();b=B.root().bRepBodies.itemByName('Palm');b.isVisible=True;op=d.exportManager.createSTLExportOptions(b,str(RUN/'palm_unbored_final.stl'));op.meshRefinement=B.F.MeshRefinementSettings.MeshRefinementHigh;print('Unbored STL',d.exportManager.execute(op));print('Native archive',d.exportManager.execute(d.exportManager.createFusionArchiveExportOptions(str(RUN/'unbored_checkpoint.f3d'))))


def views(prefix='preview'):
 a=B.app();a.userInterface.activeSelections.clear();vp=a.activeViewport;vp.visualStyle=B.C.VisualStyles.ShadedWithVisibleEdgesOnlyVisualStyle
 for n,eye in [('front',(5,230,-10)),('back',(5,-230,-10)),('thumb',(-155,180,65)),('side',(-210,-130,40))]:
  c=vp.camera;c.cameraType=B.C.CameraTypes.OrthographicCameraType;c.isSmoothTransition=False;c.eye=B.P(*eye);c.target=B.P(3,0,-12);c.upVector=B.C.Vector3D.create(0,0,1);c.isFitView=False;c.viewExtents=13;vp.camera=c;vp.refresh();print(n,vp.saveAsImageFile(str(RUN/(prefix+'_'+n+'.png')),1500,1500))



def finish_joint_layout():
 """After all joint reliefs, constrain end stock and centre the native joints."""
 import pinky_envelope as E
 import knuckle_centring as K
 E.build();d=B.des();d.timeline.item(0).rollTo(True)
 try:K.setup()
 finally:d.timeline.moveToEnd()
 health();K.audit_and_export()
