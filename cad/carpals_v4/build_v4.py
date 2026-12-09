"""Native, parameter-driven Fusion construction. All input dimensions in mm.

Run individual stages with Fusion MCP, importing this module from its directory.
No imported ORCA B-rep, direct edit component, or base feature is used.
"""
import adsk.core as C
import adsk.fusion as F
import math,json
from pathlib import Path
from carpals_v4_paths import CODE, RUN, REFERENCE, ORCA_BASE

HERE=CODE
DATA=REFERENCE
NAME='Frankenhand R-Carpals v4 (parametric)'
NEW=F.FeatureOperations.NewBodyFeatureOperation
CUT=F.FeatureOperations.CutFeatureOperation
JOIN=F.FeatureOperations.JoinFeatureOperation
P=lambda x,y,z=0:C.Point3D.create(x/10,y/10,z/10)
V=lambda x:C.ValueInput.createByString(str(x))

def app():return C.Application.get()
def des():
    if app().activeDocument.name!=NAME:raise RuntimeError('Activate '+NAME)
    return F.Design.cast(app().activeProduct)
def root():return des().rootComponent
def col(items):
    c=C.ObjectCollection.create()
    for x in items:c.add(x)
    return c
def param(name,value,unit='mm',comment=''):
    p=des().userParameters.itemByName(name)
    if p:return p
    return des().userParameters.add(name,V(str(value)+' '+unit if unit else value),unit,comment)
def val(expr):return des().unitsManager.evaluateExpression(expr,'mm')*10
def plane(name,z):
    q=root().constructionPlanes.createInput();q.setByOffset(root().xYConstructionPlane,V(z))
    p=root().constructionPlanes.add(q);p.name=name;p.isLightBulbOn=False
    return p
def sketch(name,z):
    s=root().sketches.add(plane(name+' plane',z));s.name=name
    return s
def point_dims(s,p,x,y):
    """Drive a 2D point from the sketch origin, preserving its initial quadrant."""
    o=s.originPoint; dims=s.sketchDimensions;g=s.geometricConstraints
    # Fusion rejects independent dimensions initialised at an existing arc endpoint's Y.
    # Move the free point first, then let its driving dimensions restore the target.
    p.move(C.Vector3D.create(0.071,0.073,0))
    for expr,orient in [(x,F.DimensionOrientations.HorizontalDimensionOrientation),(y,F.DimensionOrientations.VerticalDimensionOrientation)]:
        n=val(expr)
        if abs(n)<1e-7:
            if orient==F.DimensionOrientations.HorizontalDimensionOrientation:g.addVerticalPoints(o,p)
            else:g.addHorizontalPoints(o,p)
        else:
            d=dims.addDistanceDimension(o,p,orient,P(20,20));d.parameter.expression=('('+expr+')' if n>0 else '-('+expr+')')
def polygon(s,coords):
    pts=[s.sketchPoints.add(P(val(x),val(y))) for x,y in coords]
    for p,(x,y) in zip(pts,coords):point_dims(s,p,x,y)
    for a,b in zip(pts,pts[1:]+pts[:1]):s.sketchCurves.sketchLines.addByTwoPoints(a,b)
    return pts
def extrude(s,length,name,op=NEW,bodies=None):
    ps=col([p for p in s.profiles])
    if not ps.count:raise RuntimeError('No closed profiles: '+s.name)
    q=root().features.extrudeFeatures.createInput(ps,op)
    sign=F.ExtentDirections.PositiveExtentDirection if val(length)>0 else F.ExtentDirections.NegativeExtentDirection
    q.setOneSideExtent(F.DistanceExtentDefinition.create(V('abs('+length+')')),sign)
    if bodies:q.participantBodies=bodies
    f=root().features.extrudeFeatures.add(q);f.name=name;s.isVisible=False
    return f
def init():
    for d in app().documents:
        if d.name==NAME:
            d.activate();print('Using existing v4');break
    else:
        _create_doc()
    d=des()
    _parameters()

def _create_doc():
    source=next(d for d in app().documents if d.name=='Frankenhand R-Carpals v3 (parametric)')
    folder=source.dataFile.parentFolder
    doc=app().activeDocument if app().activeDocument.name=='Untitled' and not app().activeDocument.isModified else app().documents.add(C.DocumentTypes.FusionDesignDocumentType)
    d=F.Design.cast(app().activeProduct);d.designType=F.DesignTypes.ParametricDesignType
    doc.saveAs(NAME,folder,'Clean parametric palm rebuilt from measured ORCA v2.1 interfaces','')
    print('Created',doc.name)

def _parameters():
    for n,x in [('cheek_r',8.5),('cheek_bottom',-15),('back_outer',-12.15),('back_inner',-6.8),('front_inner',2.5),('front_outer',7.35),('bearing_r',4),('bearing_slot_half',4.1),('bearing_arc_top',1.28),('bearing_depth',3.05),('cheek_round',1.5),('ridge_half',3.5),('ridge_flat_half',2.5),('ridge_top',-4.5),('ridge_round',1),('clearance_r',9),('channel_d',1.9),('neck_z',-62),('cluster_pitch',2.5),('cluster_x',5),('cluster_y',1.85),('m3_d',2.5),('m3_depth',10),('vein_d',5.5)]:param(n,x)
    print('parameters',des().userParameters.count)

SECS=[(-62,-22.2,32.2,-8.3,12.5,6),(-50,-22.2,32.2,-8.3,12.5,6),(-40,-23,34,-9.3,16.5,3.2),(-29,-24,37.5,-10.6,18,2.8),(-18,-25,40.5,-11.6,17.4,2.6),(-7,-26,43,-12.5,16.2,2.6),(4,-28,45.5,-12.8,14.8,2.6),(15,-31,46.5,-12.5,13.8,2.8),(26,-32,42,-12.2,12.8,3),(36,-30,36,-11.5,11.5,3)]
def palm_section(i):
    n='palm_%02d'%i
    if root().sketches.itemByName(n):raise RuntimeError('Section exists: '+n)
    for suffix,value in zip(['z','left','right','back','front','exponent'],SECS[i]):param(n+'_'+suffix,value,'' if suffix=='exponent' else 'mm')
    if i==0:des().userParameters.itemByName(n+'_z').expression='neck_z'
    if i==1:
        param('neck_length',12);des().userParameters.itemByName(n+'_z').expression='neck_z+neck_length'
    s=sketch(n,n+'_z');s.isComputeDeferred=True
    xy=[];pts=C.ObjectCollection.create()
    for k in range(48):
        a=math.tau*k/48;c=math.cos(a);q=math.sin(a)
        fx=('0' if abs(c)<1e-10 else '%0.12g * (%0.12g ^ (2 / %s_exponent))'%(math.copysign(1,c),abs(c),n))
        fy=('0' if abs(q)<1e-10 else '%0.12g * (%0.12g ^ (2 / %s_exponent))'%(math.copysign(1,q),abs(q),n))
        x='(%s_left + %s_right)/2 + (%s_right - %s_left)/2 * (%s)'%(n,n,n,n,fx)
        y='(%s_back + %s_front)/2 + (%s_front - %s_back)/2 * (%s)'%(n,n,n,n,fy)
        xy.append((x,y));pts.add(P(val(x),val(y)))
    sp=s.sketchCurves.sketchFittedSplines.add(pts);sp.isClosed=True
    for k,(x,y) in enumerate(xy):point_dims(s,sp.fitPoints.item(k),x,y)
    s.isComputeDeferred=False;s.isVisible=False
    print(n,'profiles',s.profiles.count,'fully constrained',s.isFullyConstrained)
def palm_loft():
    q=root().features.loftFeatures.createInput(NEW)
    for i in range(len(SECS)):q.loftSections.add(root().sketches.itemByName('palm_%02d'%i).profiles.item(0))
    q.isSolid=True;f=root().features.loftFeatures.add(q);f.name='Palm envelope loft'
    f.bodies.item(0).name='Palm';print('palm volume mm3',f.bodies.item(0).volume*1000)

def d_profile(s):
    r=val('cheek_r');b=val('cheek_bottom')
    a=s.sketchCurves.sketchArcs.addByCenterStartSweep(s.originPoint,P(r,0),math.pi)
    s.geometricConstraints.addCoincident(a.centerSketchPoint,s.originPoint)
    s.geometricConstraints.addHorizontalPoints(a.startSketchPoint,a.endSketchPoint)
    s.geometricConstraints.addHorizontalPoints(s.originPoint,a.startSketchPoint)
    s.sketchDimensions.addRadialDimension(a,P(10,10)).parameter.expression='cheek_r'
    p=s.sketchPoints.add(P(-r,b));q=s.sketchPoints.add(P(r,b))
    point_dims(s,p,'-cheek_r','cheek_bottom');point_dims(s,q,'cheek_r','cheek_bottom')
    L=s.sketchCurves.sketchLines
    L.addByTwoPoints(a.endSketchPoint,p);L.addByTwoPoints(p,q);L.addByTwoPoints(q,a.startSketchPoint)

def u_slot(s,r='bearing_r',half='bearing_slot_half',top='bearing_arc_top',height='20 mm'):
    rad=val(r);yy=val(top);xx=math.sqrt(rad*rad-yy*yy)
    a=s.sketchCurves.sketchArcs.addByCenterStartSweep(s.originPoint,P(-xx,yy),math.pi+2*math.asin(yy/rad))
    s.geometricConstraints.addCoincident(a.centerSketchPoint,s.originPoint)
    s.geometricConstraints.addHorizontalPoints(a.startSketchPoint,a.endSketchPoint)
    s.sketchDimensions.addRadialDimension(a,P(5,-5)).parameter.expression=r
    for p in [a.startSketchPoint]:
        d=s.sketchDimensions.addDistanceDimension(s.originPoint,p,F.DimensionOrientations.VerticalDimensionOrientation,P(10,2))
        d.parameter.expression=top
    # arcs are stored CCW, so identify left/right explicitly
    left=min([a.startSketchPoint,a.endSketchPoint],key=lambda p:p.geometry.x)
    right=max([a.startSketchPoint,a.endSketchPoint],key=lambda p:p.geometry.x)
    coords=[(half,top),(half,height),('-('+half+')',height),('-('+half+')',top)]
    ps=[]
    for x,y in coords:
        p=s.sketchPoints.add(P(val(x),val(y)));ps.append(p)
        point_dims(s,p,x,y)
    chain=[right]+ps+[left]
    for p,q in zip(chain,chain[1:]):s.sketchCurves.sketchLines.addByTwoPoints(p,q)
    s.isComputeDeferred=False

def knuckle(name):
    bodies=[]
    for side,start,end in [('back','back_outer','back_inner'),('front','front_inner','front_outer')]:
        s=sketch(name+' '+side+' cheek',start);d_profile(s)
        f=extrude(s,end+' - '+start,name+' '+side+' cheek')
        b=f.bodies.item(0);b.name=name+' '+side;bodies.append(b)
    for side,z,d in [('back','back_inner','-bearing_depth'),('front','front_inner','bearing_depth')]:
        s=sketch(name+' '+side+' open bearing groove',z);u_slot(s)
        extrude(s,d,name+' '+side+' bearing seat',CUT,[bodies[0 if side=='back' else 1]])
    print(name,'cheeks created',[(b.name,b.volume*1000) for b in bodies])

def place(name,bodies):
    data=json.loads((HERE/'interfaces.json').read_text())[name]
    for ax,deg in zip('xyz',data.get('neutral_euler_xyz_deg',data['euler_xyz_deg'])):
        if abs(deg)<1e-8:continue
        p=param(name+'_rot_'+ax,deg,'deg','Measured joint frame orientation')
        q=root().features.moveFeatures.createInput2(col(bodies))
        q.defineAsRotate(getattr(root(),ax+'ConstructionAxis'),V(p.name))
        f=root().features.moveFeatures.add(q);f.name=name+' rotate '+ax
    names=[]
    for ax,mm in zip('xyz',data.get('neutral_c',data['c'])):names.append(param(name+'_axis_'+ax,mm,'mm','Measured abduction axis origin').name)
    q=root().features.moveFeatures.createInput2(col(bodies));q.defineAsTranslateXYZ(*[V(p) for p in names],True)
    f=root().features.moveFeatures.add(q);f.name=name+' axis location'
    print('Placed',name)

def health():
    d=des();bad=[]
    for i in range(d.timeline.count):
        t=d.timeline.item(i)
        if t.healthState!=F.FeatureHealthStates.HealthyFeatureHealthState:bad.append((i,t.name,t.errorOrWarningMessage))
    print('timeline',d.timeline.count,'user parameters',d.userParameters.count,'bodies',root().bRepBodies.count,'issues',bad)
def save():
    print('saved',app().activeDocument.save('Parametric v4 working checkpoint'))

def driven_points(s,xy):
    ps=[]
    for x,y in xy:
        p=s.sketchPoints.add(P(val(x),val(y)));point_dims(s,p,x,y);ps.append(p)
    return ps

def gap_profile(s,cap=False):
    """Exact r9 clearance, r1 ridge rounds, and 60-degree tangent flanks.

    cap=True makes the volume ABOVE the gap floor, used to clear the palm loft.
    """
    for n,v in [('gap_half_width',10),('gap_cut_top',45)]:param(n,v)
    r='clearance_r';a='ridge_half';h='ridge_flat_half';rt='ridge_top';rr='ridge_round'
    arc_y='-sqrt(clearance_r^2-ridge_half^2)'
    tangent_x='sqrt(3)*clearance_r/2';tangent_y='-clearance_r/2'
    outside='sqrt(3)*gap_half_width - 2*clearance_r'
    xy=[('-gap_half_width',outside),('-('+tangent_x+')',tangent_y),('-ridge_half',arc_y),('-ridge_half','ridge_top-ridge_round'),('-ridge_flat_half','ridge_top'),('ridge_flat_half','ridge_top'),('ridge_half','ridge_top-ridge_round'),('ridge_half',arc_y),(tangent_x,tangent_y),('gap_half_width',outside)]
    ps=driven_points(s,xy);L=s.sketchCurves.sketchLines;A=s.sketchCurves.sketchArcs
    arc_indices={1:('clearance_r',(-5.8,-6.88)),3:('ridge_round',(-3.2071,-4.7929)),5:('ridge_round',(3.2071,-4.7929)),7:('clearance_r',(5.8,-6.88))}
    for i in range(9):
        if i in arc_indices:
            radius,mid=arc_indices[i]
            a=A.addByThreePoints(ps[i],P(*mid),ps[i+1])
            # Fully dimensioned endpoints + radius choose the intended circular arc.
            s.sketchDimensions.addRadialDimension(a,P(15,-10)).parameter.expression=radius
        else:L.addByTwoPoints(ps[i],ps[i+1])
    y='gap_cut_top' if cap else 'cheek_bottom'
    ends=driven_points(s,[('gap_half_width',y),('-gap_half_width',y)])
    L.addByTwoPoints(ps[-1],ends[0]);L.addByTwoPoints(ends[0],ends[1]);L.addByTwoPoints(ends[1],ps[0])

def gap_body(name):
    s=sketch(name+' clearance floor and tendon ridge','back_inner');gap_profile(s)
    f=extrude(s,'front_inner-back_inner',name+' gap floor')
    f.bodies.item(0).name=name+' floor'
    print(name,'gap sketch fully constrained',s.isFullyConstrained)

def combine(target,tools,operation,name,keep=False):
    q=root().features.combineFeatures.createInput(target,col(tools));q.operation=operation;q.isKeepToolBodies=keep
    f=root().features.combineFeatures.add(q);f.name=name
    return f

def knuckle_rounds(name):
    # Select the outside circular crown edge, preserving the seat's inner face.
    data=json.loads((HERE/'interfaces.json').read_text())[name]
    located=des().userParameters.itemByName(name+'_axis_x') is not None
    u=data['u'] if located else [0,0,1]
    c=[x/10 for x in data['c']] if located else [0,0,0]
    for side,zexpr in [('back','back_outer'),('front','front_outer')]:
        b=root().bRepBodies.itemByName(name+' '+side);z=val(zexpr)/10
        edges=[]
        for e in b.edges:
            geom=e.geometry
            if not hasattr(geom,'radius') or abs(geom.radius-val('cheek_r')/10)>1e-5:continue
            pts=[v.geometry for v in [e.startVertex,e.endVertex] if v]
            if pts and all(abs(sum((p.asArray()[i]-c[i])*u[i] for i in range(3))-z)<1e-4 for p in pts):edges.append(e)
        if not edges:raise RuntimeError('No outer cheek edges: '+name+' '+side)
        q=root().features.filletFeatures.createInput()
        q.edgeSetInputs.addConstantRadiusEdgeSet(col(edges),V('cheek_round'),True)
        f=root().features.filletFeatures.add(q);f.name=name+' '+side+' outer edge rounds'
    print('Rounded',name)

KNUCKLE=[(-45,2),(-34,11),(-29,13.6),(-15,13.6),(-11,17),(-7.5,22.5),(6,22.5),(9.5,18.5),(12,15.6),(27,15.6),(31,10),(34,6.5),(46,6.2),(54,-3)]
def trim_top():
    s=root().sketches.add(root().xZConstructionPlane);s.name='Palm knuckle envelope trim'
    pts=C.ObjectCollection.create();xy=[]
    # XZ sketch may use -Z for sketch Y; derive its actual basis.
    sign=1 if s.modelToSketchSpace(P(0,0,10)).y>0 else -1
    for i,(x,z) in enumerate(KNUCKLE):
        param('top_%02d_x'%i,x);param('top_%02d_z'%i,z)
        xy.append(('top_%02d_x'%i,('' if sign>0 else '-')+'top_%02d_z'%i))
        pts.add(P(x,sign*z))
    sp=s.sketchCurves.sketchFittedSplines.add(pts)
    for i,(x,y) in enumerate(xy):point_dims(s,sp.fitPoints.item(i),x,y)
    ps=driven_points(s,[('54 mm',str(sign*80)+' mm'),('-45 mm',str(sign*80)+' mm')])
    L=s.sketchCurves.sketchLines
    L.addByTwoPoints(sp.endSketchPoint,ps[0]);L.addByTwoPoints(ps[0],ps[1]);L.addByTwoPoints(ps[1],sp.startSketchPoint)
    q=root().features.extrudeFeatures.createInput(s.profiles.item(0),CUT)
    q.setSymmetricExtent(V('60 mm'),True);q.participantBodies=[root().bRepBodies.itemByName('Palm')]
    f=root().features.extrudeFeatures.add(q);f.name='Trim palm below knuckle crown';s.isVisible=False

def gap_clearance(name):
    s=sketch(name+' palm clearance tool','back_inner');gap_profile(s,True)
    f=extrude(s,'front_inner-back_inner',name+' clearance tool')
    tool=f.bodies.item(0);tool.name=name+' clearance tool'
    place(name,[tool])
    combine(root().bRepBodies.itemByName('Palm'),[tool],CUT,name+' open abduction gap')

def join_knuckle(name):
    bs=[root().bRepBodies.itemByName(name+' '+side) for side in ['back','front','floor']]
    combine(root().bRepBodies.itemByName('Palm'),bs,JOIN,'Fuse '+name+' clevis to palm')

def circle(s,r):
    c=s.sketchCurves.sketchCircles.addByCenterRadius(s.originPoint,val(r)/10)
    s.sketchDimensions.addRadialDimension(c,P(20,10)).parameter.expression=r
    return c

def sector(s,inner,outer,a0,a1):
    xy=[]
    for radius,angle in [(inner,a0),(inner,a1),(outer,a1),(outer,a0)]:
        xy.append(('(%s)*cos(%s)'%(radius,angle),'(%s)*sin(%s)'%(radius,angle)))
    ps=driven_points(s,xy)
    for i,j,radius in [(0,1,inner),(2,3,outer)]:
        am=(val_angle(a0)+val_angle(a1))/2;rm=val(radius)
        a=s.sketchCurves.sketchArcs.addByThreePoints(ps[i],P(rm*math.cos(am),rm*math.sin(am)),ps[j])
        s.sketchDimensions.addRadialDimension(a,P(-20,-10)).parameter.expression=radius
    L=s.sketchCurves.sketchLines;L.addByTwoPoints(ps[1],ps[2]);L.addByTwoPoints(ps[3],ps[0])
def val_angle(expr):return des().unitsManager.evaluateExpression(expr,'rad')
def rotate_z(bodies,angle,name):
    q=root().features.moveFeatures.createInput2(col(bodies));q.defineAsRotate(root().zConstructionAxis,V(angle))
    f=root().features.moveFeatures.add(q);f.name=name

def thumb_solids():
    ps=[('thumb_cavity_r',12,'mm'),('thumb_wall',2.4,'mm'),('thumb_wall_back',-15.03,'mm'),('thumb_inner_back',-11.23,'mm'),('thumb_inner_front',22.07,'mm'),('thumb_wall_front',25.77,'mm'),('thumb_seat_depth',3.25,'mm'),('thumb_seat_r',4.1,'mm'),('thumb_lip_r',3.5,'mm'),('thumb_slot_half',4.1,'mm'),('thumb_slot_top',0,'mm'),('thumb_slot_rotation',-56.565051,'deg'),('thumb_cradle_a0',153.434949,'deg'),('thumb_cradle_a1',243.434949,'deg'),('thumb_rib_r',8.75,'mm'),('thumb_rib_start',-5.23,'mm'),('thumb_rib_end',-1.23,'mm'),('thumb_rib_a0',193.465,'deg'),('thumb_rib_a1',233.465,'deg')]
    for n,v,u in ps:param(n,v,u)
    bs=[]
    for side,start,end in [('back','thumb_wall_back','thumb_inner_back'),('front','thumb_inner_front','thumb_wall_front')]:
        s=sketch('thumb '+side+' wall',start);circle(s,'thumb_cavity_r+thumb_wall')
        b=extrude(s,end+'-'+start,'Thumb '+side+' end wall').bodies.item(0);b.name='thumb '+side;bs.append(b)
    s=sketch('Thumb cradle cross section','thumb_inner_back')
    sector(s,'thumb_cavity_r','thumb_cavity_r+thumb_wall','thumb_cradle_a0','thumb_cradle_a1')
    b=extrude(s,'thumb_inner_front-thumb_inner_back','Thumb thickened cradle').bodies.item(0);b.name='thumb cradle';bs.append(b)
    s=sketch('Thumb original locating rib','thumb_rib_start')
    sector(s,'thumb_rib_r','thumb_cavity_r','thumb_rib_a0','thumb_rib_a1')
    b=extrude(s,'thumb_rib_end-thumb_rib_start','Thumb locating rib').bodies.item(0);b.name='thumb rib';bs.append(b)
    print('Thumb solids',[(b.name,b.volume*1000) for b in bs])

def open_slot_tool(s,r,half,height='30 mm'):
    # A semicircular bottom and straight open walls, with a lip shoulder if r<half.
    rr=val(r);a=s.sketchCurves.sketchArcs.addByCenterStartSweep(s.originPoint,P(-rr,0),math.pi)
    s.geometricConstraints.addCoincident(a.centerSketchPoint,s.originPoint)
    s.geometricConstraints.addHorizontalPoints(a.startSketchPoint,a.endSketchPoint)
    s.geometricConstraints.addHorizontalPoints(a.startSketchPoint,s.originPoint)
    s.sketchDimensions.addRadialDimension(a,P(-10,-10)).parameter.expression=r
    left=min([a.startSketchPoint,a.endSketchPoint],key=lambda p:p.geometry.x)
    right=max([a.startSketchPoint,a.endSketchPoint],key=lambda p:p.geometry.x)
    xy=[]
    if abs(val(r)-val(half))>1e-6:xy.append((half,'0 mm'))
    xy.extend([(half,height),('-('+half+')',height)])
    if abs(val(r)-val(half))>1e-6:xy.append(('-('+half+')','0 mm'))
    ps=driven_points(s,xy);chain=[right]+ps+[left]
    for p,q in zip(chain,chain[1:]):s.sketchCurves.sketchLines.addByTwoPoints(p,q)

def thumb_slots():
    for side,inner,sign in [('back','thumb_inner_back',-1),('front','thumb_inner_front',1)]:
        b=root().bRepBodies.itemByName('thumb '+side)
        # Seat and outer lip are separate cuts so each dimension remains editable.
        for kind,start,depth,r in [('seat',inner,('%d*thumb_seat_depth'%sign),'thumb_seat_r'),('lip',inner+('%+d*thumb_seat_depth'%sign),('thumb_wall_back-('+inner+'-thumb_seat_depth)' if sign<0 else 'thumb_wall_front-('+inner+'+thumb_seat_depth)'),'thumb_lip_r')]:
            s=sketch('thumb '+side+' '+kind+' cutter',start);open_slot_tool(s,r,'thumb_slot_half')
            tool=extrude(s,depth,'Thumb '+side+' '+kind+' tool').bodies.item(0)
            rotate_z([tool],'thumb_slot_rotation','Thumb '+side+' '+kind+' opening direction')
            combine(b,[tool],CUT,'Thumb '+side+' open '+kind)
    print('Thumb seats and lips open')

def attach_thumb():
    bs=[root().bRepBodies.itemByName('thumb '+n) for n in ['back','front','cradle','rib']]
    # Join locally before placement to avoid interdependent component transforms.
    combine(bs[0],bs[1:],JOIN,'Fuse clean thumb socket')
    b=root().bRepBodies.itemByName('thumb back');b.name='Thumb socket'
    place('thumb',[b])
    # Clear the palm's material from the cavity and its open insertion direction.
    s=sketch('Thumb palm clearance','thumb_inner_back')
    open_slot_tool(s,'thumb_cavity_r','thumb_cavity_r','45 mm')
    tool=extrude(s,'thumb_inner_front-thumb_inner_back','Thumb cavity clearance tool').bodies.item(0)
    rotate_z([tool],'thumb_slot_rotation','Thumb cavity opening direction');place('thumb',[tool])
    combine(root().bRepBodies.itemByName('Palm'),[tool],CUT,'Clear thumb cavity from palm')
    combine(root().bRepBodies.itemByName('Palm'),[b],JOIN,'Fuse thumb socket to palm')

def drive_spatial_spline(s,sp,prefix,coords):
    """Trilateration drives XYZ with native aligned 3D sketch dimensions.

    The three fixed points define reference datums only. Each spline point is
    controlled by three named XYZ user parameters; no path geometry is fixed.
    Fusion's isFullyConstrained flag is unreliable for spatial points, so check
    their actual response to a parameter edit as well as the solved positions.
    """
    s.isComputeDeferred=True
    az=s.sketchPoints.add(P(0,0,100));az.isFixed=True
    ax=s.sketchPoints.add(P(100,0,100));ax.isFixed=True
    ay=s.sketchPoints.add(P(0,100,100));ay.isFixed=True
    for j,xyz in enumerate(coords):
        names=[]
        for k,mm in zip('xyz',xyz):names.append(param('%s_p%02d_%s'%(prefix,j,k),mm).name)
        x,y,z=names;p=sp.fitPoints.item(j)
        p.move(C.Vector3D.create(.017,.019,.023))
        exprs=['sqrt((%s)^2+(%s)^2+(%s-100 mm)^2)'%(x,y,z),
               'sqrt((%s-100 mm)^2+(%s)^2+(%s-100 mm)^2)'%(x,y,z),
               'sqrt((%s)^2+(%s-100 mm)^2+(%s-100 mm)^2)'%(x,y,z)]
        for anchor,expr in zip([az,ax,ay],exprs):
            q=s.sketchDimensions.addDistanceDimension(anchor,p,F.DimensionOrientations.AlignedDimensionOrientation,P(60,60))
            q.parameter.expression=expr
    s.isComputeDeferred=False
    for j,xyz in enumerate(coords):
        actual=sp.fitPoints.item(j).geometry.asArray()
        err=math.sqrt(sum((actual[k]*10-xyz[k])**2 for k in range(3)))
        if err>1e-4:raise RuntimeError('Spatial point failed to solve: '+prefix+' '+str(j)+' err '+str(err))
    print('Driven spatial path',prefix,len(coords),'points')

def m3_holes():
    s=sketch('Four M3 tap drills','neck_z')
    for j,(x,y) in enumerate([(-17,-3.8),(-17,8),(27,-3.8),(27,8)]):
        px=param('m3_%d_x'%j,x).name;py=param('m3_%d_y'%j,y).name
        c=s.sketchCurves.sketchCircles.addByCenterRadius(P(x,y),val('m3_d')/20)
        point_dims(s,c.centerSketchPoint,px,py)
        s.sketchDimensions.addDiameterDimension(c,P(35,20)).parameter.expression='m3_d'
    extrude(s,'m3_depth','Four M3 blind tap holes',CUT,[root().bRepBodies.itemByName('Palm')])
    print('M3 sketch fully constrained',s.isFullyConstrained)

def channel(i):
    paths=json.loads((HERE/'native_paths.json').read_text());points=paths[i]
    s=root().sketches.add(root().xYConstructionPlane);s.name='Tendon %02d centreline'%i
    pts=col([P(*p) for p in points]);sp=s.sketchCurves.sketchFittedSplines.add(pts)
    drive_spatial_spline(s,sp,'ch%02d'%i,points)
    end=points[-1]
    ix=round((end[0]-5)/2.5+2.5);iy=round((end[1]-1.85)/2.5+2.5)
    tail_count=5 if all(abs(p[0]-end[0])+abs(p[1]-end[1])<1e-7 for p in points[-5:]) else 3
    for j in range(len(points)-tail_count,len(points)):
        des().userParameters.itemByName('ch%02d_p%02d_x'%(i,j)).expression='cluster_x+(%g)*cluster_pitch'%(ix-2.5)
        des().userParameters.itemByName('ch%02d_p%02d_y'%(i,j)).expression='cluster_y+(%g)*cluster_pitch'%(iy-2.5)
        des().userParameters.itemByName('ch%02d_p%02d_z'%(i,j)).expression='neck_z+(%0.12g mm)'%(points[j][2]+62)
    vertical_outlet(i)
    path=root().features.createPath(sp,False)
    q=root().features.pipeFeatures.createInput(path,CUT);q.sectionSize=V('channel_d')
    f=root().features.pipeFeatures.add(q);f.name='Tendon %02d smooth bore'%i;s.isVisible=False
    print('Cut channel',i,'points',len(points),'shells',root().bRepBodies.itemByName('Palm').shells.count)

def vertical_outlet(i):
    s=root().sketches.itemByName('Tendon %02d centreline'%i);sp=s.sketchCurves.sketchFittedSplines.item(0)
    if des().userParameters.itemByName('ch%02d_outlet_handle_length'%i):return
    h=sp.activateTangentHandle(sp.fitPoints.item(sp.fitPoints.count-1));length=h.length*10
    ref=s.sketchCurves.sketchLines.addByTwoPoints(P(100,100,0),P(100,100,100));ref.isConstruction=True;ref.isFixed=True
    s.geometricConstraints.addParallel(h,ref)
    p=param('ch%02d_outlet_handle_length'%i,length)
    s.sketchDimensions.addDistanceDimension(h.startSketchPoint,h.endSketchPoint,F.DimensionOrientations.AlignedDimensionOrientation,P(60,60)).parameter.expression=p.name

def measured_clearance(name):
    """Final common-body pass using the measured, asymmetric tangent planes."""
    angles={'index':(57,30),'middle':(60,60),'ring':(60,60),'pinky':(40,60)}[name]
    la=param(name+'_clearance_left_angle',angles[0],'deg').name
    ra=param(name+'_clearance_right_angle',angles[1],'deg').name
    half=param('clearance_finish_half_width',14).name
    xy=[('-'+half,'(sin(%s)*%s-clearance_r)/cos(%s)'%(la,half,la)),
        ('-clearance_r*sin('+la+')','-clearance_r*cos('+la+')'),
        ('-ridge_half','-sqrt(clearance_r^2-ridge_half^2)'),
        ('-ridge_half','ridge_top-ridge_round'),('-ridge_flat_half','ridge_top'),
        ('ridge_flat_half','ridge_top'),('ridge_half','ridge_top-ridge_round'),
        ('ridge_half','-sqrt(clearance_r^2-ridge_half^2)'),
        ('clearance_r*sin('+ra+')','-clearance_r*cos('+ra+')'),
        (half,'(sin(%s)*%s-clearance_r)/cos(%s)'%(ra,half,ra))]
    s=sketch(name+' measured final clearance','back_inner');ps=driven_points(s,xy)
    L=s.sketchCurves.sketchLines;A=s.sketchCurves.sketchArcs
    for i in range(9):
        if i in [1,7]:
            a=(math.asin(val('ridge_half')/val('clearance_r'))+val_angle(la if i==1 else ra))/2
            mid=P((-1 if i==1 else 1)*val('clearance_r')*math.sin(a),-val('clearance_r')*math.cos(a))
            arc=A.addByThreePoints(ps[i],mid,ps[i+1]);s.sketchDimensions.addRadialDimension(arc,P(15,-10)).parameter.expression='clearance_r'
        elif i in [3,5]:
            mid=P(-3.20710678 if i==3 else 3.20710678,-4.79289322)
            arc=A.addByThreePoints(ps[i],mid,ps[i+1]);s.sketchDimensions.addRadialDimension(arc,P(15,-10)).parameter.expression='ridge_round'
        else:L.addByTwoPoints(ps[i],ps[i+1])
    ends=driven_points(s,[(half,'45 mm'),('-'+half,'45 mm')])
    L.addByTwoPoints(ps[-1],ends[0]);L.addByTwoPoints(ends[0],ends[1]);L.addByTwoPoints(ends[1],ps[0])
    tool=extrude(s,'front_inner-back_inner',name+' final clearance tool').bodies.item(0)
    place(name,[tool]);combine(root().bRepBodies.itemByName('Palm'),[tool],CUT,name+' measured travel clearance')

def export_curves(ids):
    rows={}
    for i in ids:
        s=root().sketches.itemByName('Tendon %02d centreline'%i)
        if not s:continue
        curve=s.sketchCurves.sketchFittedSplines.item(0).geometry;e=curve.evaluator
        ok,a,b=e.getParameterExtents()
        if not ok:raise RuntimeError('Missing parameter extents')
        tt=[a+(b-a)*j/1999 for j in range(2000)]
        ok,points=e.getPointsAtParameters(tt)
        if not ok:raise RuntimeError('Failed to sample path')
        ok,directions,curvatures=e.getCurvatures(tt)
        if not ok:raise RuntimeError('Failed to measure curvature')
        ok,derivatives=e.getFirstDerivatives([b])
        end=derivatives[0];theta=math.degrees(math.acos(max(-1,min(1,-end.z/end.length))))
        rows[str(i)]={'points':[[p.x*10,p.y*10,p.z*10] for p in points],
                      'min_radius_mm':10/max(curvatures),'outlet_angle_from_vertical_deg':theta,
                      'curvature_inv_mm':[x/10 for x in curvatures]}
        print('Native spline',i,'Rmin',rows[str(i)]['min_radius_mm'],'outlet angle',theta)
    path=RUN/'native_curve_samples.json'
    prev=json.loads(path.read_text()) if path.exists() else {};prev.update(rows);path.write_text(json.dumps(prev))

def ring_fork_clearance():
    # The real v2 M-AP fork has r10 discs, 4.2..9 mm either side of AP Y.
    # Measured cylinders at the two end poses clear an outer neighbour-cheek
    # contact without changing bearing centres, bearing seats, or the ridge stop.
    param('ap_fork_r',10);param('ap_fork_clearance',.1)
    param('ap_fork_inner',4.2);param('ap_fork_outer',9)
    for angle in [26,27]:
        name='ring_fork_relief_%d'%angle
        for side,start,end in [('back','-ap_fork_outer','-ap_fork_inner'),('front','ap_fork_inner','ap_fork_outer')]:
            s=sketch(name+' '+side+' measured fork disc',start);circle(s,'ap_fork_r+ap_fork_clearance')
            b=extrude(s,end+'-('+start+')',name+' '+side+' tool').bodies.item(0)
            place(name,[b]);combine(root().bRepBodies.itemByName('Palm'),[b],CUT,name+' '+side+' clearance')

def straighten_tail(i,count=5):
    """Remove closely spaced final knots that can create micron-scale ripples."""
    path=HERE/'native_paths.json';paths=json.loads(path.read_text());points=paths[i]
    n=len(points);a=points[-count][2];b=points[-1][2]
    x,y=points[-1][:2];ix=round((x-5)/2.5+2.5);iy=round((y-1.85)/2.5+2.5)
    s=root().sketches.itemByName('Tendon %02d centreline'%i);s.isComputeDeferred=True
    for k,j in enumerate(range(n-count,n)):
        z=a+(b-a)*k/(count-1);points[j]=[x,y,z]
        des().userParameters.itemByName('ch%02d_p%02d_x'%(i,j)).expression='cluster_x+(%g)*cluster_pitch'%(ix-2.5)
        des().userParameters.itemByName('ch%02d_p%02d_y'%(i,j)).expression='cluster_y+(%g)*cluster_pitch'%(iy-2.5)
        des().userParameters.itemByName('ch%02d_p%02d_z'%(i,j)).expression='neck_z+(%0.12g mm)'%(z+62)
    s.isComputeDeferred=False;path.write_text(json.dumps(paths))
    print('Straightened terminal lead',i,'from z',a,'to',b)

def update_channel_points(i,points):
    s=root().sketches.itemByName('Tendon %02d centreline'%i)
    if s.sketchCurves.sketchFittedSplines.item(0).fitPoints.count!=len(points):raise RuntimeError('Point count mismatch')
    s.timelineObject.rollTo(False)
    s.isComputeDeferred=True;n=len(points);end=points[-1]
    tail_count=5 if all(abs(p[0]-end[0])+abs(p[1]-end[1])<1e-7 for p in points[-5:]) else 3
    ix=round((end[0]-5)/2.5+2.5);iy=round((end[1]-1.85)/2.5+2.5)
    parameters=[];values=[]
    for j,p in enumerate(points):
        for k,x in zip('xyz',p):
            expr='%0.14g mm'%x
            if j>=n-tail_count:
                if k=='x':expr='cluster_x+(%g)*cluster_pitch'%(ix-2.5)
                if k=='y':expr='cluster_y+(%g)*cluster_pitch'%(iy-2.5)
                if k=='z':expr='neck_z+(%0.14g mm)'%(x+62)
            parameters.append(des().userParameters.itemByName('ch%02d_p%02d_%s'%(i,j,k)))
            values.append(V(expr))
    if not des().modifyParameters(parameters,values):raise RuntimeError('Bulk parameter update failed')
    s.isComputeDeferred=False
    des().timeline.moveToEnd()
    f=root().features.pipeFeatures.itemByName('Tendon %02d smooth bore'%i)
    if f.healthState!=F.FeatureHealthStates.HealthyFeatureHealthState:raise RuntimeError(f.errorOrWarningMessage)
    path=HERE/'native_paths.json';paths=json.loads(path.read_text());paths[i]=points;path.write_text(json.dumps(paths))

def rebuild_channel(i,points):
    """Recreate a revised spline to discard accumulated elastic control-net edits."""
    update_channel_points(i,points)
    if not root().features.pipeFeatures.itemByName('Tendon %02d smooth bore'%i).deleteMe():raise RuntimeError('Cannot replace channel cut')
    if not root().sketches.itemByName('Tendon %02d centreline'%i).deleteMe():raise RuntimeError('Cannot replace channel sketch')
    p=des().userParameters.itemByName('ch%02d_outlet_handle_length'%i)
    if p and not p.deleteMe():raise RuntimeError('Cannot reset outlet handle')
    channel(i)

def vein_endcaps():
    for j in [0,29]:
        s=root().sketches.add(root().xYConstructionPlane);s.name='Vein %02d spherical end profile'%j
        r=val('vein_d')/2
        a=s.sketchCurves.sketchArcs.addByCenterStartSweep(s.originPoint,P(0,-r),math.pi)
        s.geometricConstraints.addCoincident(a.centerSketchPoint,s.originPoint)
        s.geometricConstraints.addVerticalPoints(a.startSketchPoint,s.originPoint)
        s.geometricConstraints.addVerticalPoints(a.endSketchPoint,s.originPoint)
        s.sketchDimensions.addRadialDimension(a,P(5,5)).parameter.expression='vein_d/2'
        axis=s.sketchCurves.sketchLines.addByTwoPoints(a.startSketchPoint,a.endSketchPoint)
        q=root().features.revolveFeatures.createInput(s.profiles.item(0),axis,NEW);q.setAngleExtent(False,V('360 deg'))
        f=root().features.revolveFeatures.add(q);f.name='Vein %02d spherical end'%j;s.isVisible=False
        b=f.bodies.item(0)
        q=root().features.moveFeatures.createInput2(col([b]));q.defineAsTranslateXYZ(*[V('vein_p%02d_%s'%(j,k)) for k in 'xyz'],True)
        f=root().features.moveFeatures.add(q);f.name='Vein %02d end position'%j
        if j==29:
            # Trim the added cap, rather than the palm, so the original locating
            # rib stays intact and the rounded cap cannot intrude into the CMC.
            sk=sketch('Vein cap thumb clearance','thumb_inner_back');circle(sk,'thumb_cavity_r')
            tool=extrude(sk,'thumb_inner_front-thumb_inner_back','Vein cap cavity tool').bodies.item(0)
            place('thumb',[tool]);combine(b,[tool],CUT,'Keep vein cap outside thumb cavity')
        combine(root().bRepBodies.itemByName('Palm'),[b],JOIN,'Blend vein %02d end'%j)

def rebase_spatial(prefix,points=None,restore_timeline=True,sketch_ref=None):
    """Put the three distance-reference datums above the complete design.

    Three coplanar distance constraints have a mirrored solution. The entire
    hand stays below z=100, so changing sign at world z=0 no longer flips a point.
    Roll after the sketch while editing, as Fusion's deferred-compute API requires.
    """
    i=int(prefix[2:]) if prefix.startswith('ch') else None
    s=sketch_ref or root().sketches.itemByName('Tendon %02d centreline'%i if i is not None else 'Thumb vein path')
    s.timelineObject.rollTo(False)
    sp=s.sketchCurves.sketchFittedSplines.item(0);N=sp.fitPoints.count
    if points is None:points=[[des().userParameters.itemByName('%s_p%02d_%s'%(prefix,j,k)).value*10 for k in 'xyz'] for j in range(N)]
    if len(points)!=N:raise RuntimeError('Point count mismatch')
    if any(p.geometry.z>9.99 and abs(p.geometry.x)<1e-6 and abs(p.geometry.y)<1e-6 and p.isFixed for p in s.sketchPoints):raise RuntimeError('Already rebased: '+prefix)
    s.timelineObject.rollTo(False);s.isComputeDeferred=True
    datums=[s.originPoint]
    for target in [(10,0,0),(0,10,0)]:
        p=next(p for p in s.sketchPoints if p.isFixed and sum((a-b)**2 for a,b in zip(p.geometry.asArray(),target))<1e-10)
        datums.append(p)
    dims=[d for d in s.sketchDimensions if any(d.entityOne==a for a in datums)]
    if len(dims)!=3*N:raise RuntimeError('Unexpected spatial dimension count '+str(len(dims)))
    for d in dims:d.deleteMe()
    for p in datums[1:]:p.isFixed=False;p.move(C.Vector3D.create(0,0,10));p.isFixed=True
    az=s.sketchPoints.add(P(0,0,100));az.isFixed=True;anchors=[az]+datums[1:]
    tail_count=5 if all(abs(p[0]-points[-1][0])+abs(p[1]-points[-1][1])<1e-7 for p in points[-5:]) else 3
    parameters=[];values=[]
    for j,xyz in enumerate(points):
        for k,v in zip('xyz',xyz):
            p=des().userParameters.itemByName('%s_p%02d_%s'%(prefix,j,k));expr='%0.14g mm'%v
            if i is not None and j>=N-tail_count:
                end=points[-1];ix=round((end[0]-5)/2.5+2.5);iy=round((end[1]-1.85)/2.5+2.5)
                if k=='x':expr='cluster_x+(%g)*cluster_pitch'%(ix-2.5)
                if k=='y':expr='cluster_y+(%g)*cluster_pitch'%(iy-2.5)
                if k=='z':expr='neck_z+(%0.14g mm)'%(v+62)
            parameters.append(p);values.append(V(expr))
    if not des().modifyParameters(parameters,values):raise RuntimeError('Parameter update failed')
    for j,xyz in enumerate(points):
        p=sp.fitPoints.item(j);pos=p.geometry.asArray();p.move(C.Vector3D.create(*[xyz[k]/10-pos[k] for k in range(3)]))
        x,y,z=['%s_p%02d_%s'%(prefix,j,k) for k in 'xyz']
        expressions=['sqrt((%s)^2+(%s)^2+(%s-100 mm)^2)'%(x,y,z),
                     'sqrt((%s-100 mm)^2+(%s)^2+(%s-100 mm)^2)'%(x,y,z),
                     'sqrt((%s)^2+(%s-100 mm)^2+(%s-100 mm)^2)'%(x,y,z)]
        for anchor,expr in zip(anchors,expressions):
            d=s.sketchDimensions.addDistanceDimension(anchor,p,F.DimensionOrientations.AlignedDimensionOrientation,P(60,60));d.parameter.expression=expr
    s.isComputeDeferred=False
    err=max(math.sqrt(sum((p*10-q)**2 for p,q in zip(sp.fitPoints.item(j).geometry.asArray(),xyz))) for j,xyz in enumerate(points))
    if err>1e-4:raise RuntimeError('Point did not solve '+prefix+' '+str(err))
    if restore_timeline:des().timeline.moveToEnd()
    if i is not None and restore_timeline:
        f=root().features.pipeFeatures.itemByName('Tendon %02d smooth bore'%i)
        if f.healthState!=F.FeatureHealthStates.HealthyFeatureHealthState:raise RuntimeError(f.errorOrWarningMessage)
    if i is not None:
        p=HERE/'native_paths.json';paths=json.loads(p.read_text());paths[i]=points;p.write_text(json.dumps(paths))
    print('Rebased',prefix,N,'points; max position error mm',err)

def vein():
    points=json.loads((DATA/'rib.json').read_text())
    s=root().sketches.add(root().xYConstructionPlane);s.name='Thumb vein path'
    sp=s.sketchCurves.sketchFittedSplines.add(col([P(*p) for p in points]))
    drive_spatial_spline(s,sp,'vein',points)
    path=root().features.createPath(sp,False)
    q=root().features.pipeFeatures.createInput(path,JOIN);q.sectionSize=V('vein_d')
    f=root().features.pipeFeatures.add(q);f.name='Thumb vein';s.isVisible=False

def finish_thumb_clearance():
    param('thumb_opening_half_width',24);param('thumb_clearance_outer_r',18)
    s=sketch('Full thumb insertion opening','thumb_inner_back')
    open_slot_tool(s,'thumb_cavity_r','thumb_opening_half_width','45 mm')
    tool=extrude(s,'thumb_inner_front-thumb_inner_back','Thumb full opening tool').bodies.item(0)
    rotate_z([tool],'thumb_slot_rotation','Thumb full opening direction');place('thumb',[tool])
    combine(root().bRepBodies.itemByName('Palm'),[tool],CUT,'Clear thumb insertion and travel')
    s=sketch('Thumb open sector clearance','thumb_inner_back')
    sector(s,'thumb_cavity_r','thumb_clearance_outer_r','thumb_cradle_a1','thumb_cradle_a0+360 deg')
    tool=extrude(s,'thumb_inner_front-thumb_inner_back','Thumb open sector tool').bodies.item(0)
    place('thumb',[tool]);combine(root().bRepBodies.itemByName('Palm'),[tool],CUT,'Clear outside the thumb cradle')

def audit_passages(ids):
    curves=json.loads((RUN/'native_curve_samples.json').read_text())
    chains=json.loads((DATA/'chains2.json').read_text());body=root().bRepBodies.itemByName('Palm')
    rows={}
    for i in ids:
        points=curves[str(i)]['points'];selected=[points[0]];acc=0.0
        for a,b in zip(points,points[1:]):
            acc+=math.dist(a,b)
            if acc>=.8:selected.append(b);acc=0.0
        selected.append(points[-1]);blocked=[];on=0;unknown=0
        for p in selected:
            state=body.pointContainment(P(*p))
            if state==F.PointContainment.PointInsidePointContainment:blocked.append(p)
            elif state==F.PointContainment.PointOnPointContainment:on+=1
            elif state==F.PointContainment.UnknownPointContainment:unknown+=1
        exit_blocked=[];kept=0;acc=0.0;prev=None
        for p in reversed(chains[i]):
            if prev is not None:acc+=math.dist(prev,p)
            if acc>2:break
            prev=p;kept+=1
            if body.pointContainment(P(*p))==F.PointContainment.PointInsidePointContainment:exit_blocked.append(p)
        air=[]
        for a,b in [(points[0],points[1]),(points[-1],points[-2])]:
            d=[a[k]-b[k] for k in range(3)];L=math.sqrt(sum(x*x for x in d));p=[a[k]+.2*d[k]/L for k in range(3)]
            air.append(body.pointContainment(P(*p))==F.PointContainment.PointOutsidePointContainment)
        rows[str(i)]={'centreline_checks':len(selected),'blocked':len(blocked),'on_boundary':on,'unknown':unknown,'source_exit_checks':kept,'source_exit_blocked':len(exit_blocked),'both_ends_open_to_air':all(air)}
        if blocked:rows[str(i)]['blocked_points']=blocked
        if exit_blocked:rows[str(i)]['blocked_source_points']=exit_blocked
        print('Passage',i,rows[str(i)])
    file=RUN/'passage_audit.json';old=json.loads(file.read_text()) if file.exists() else {};old.update(rows);file.write_text(json.dumps(old,indent=2))

def audit_structure():
    d=des();body=root().bRepBodies.itemByName('Palm');bad=[]
    for j in range(d.timeline.count):
        t=d.timeline.item(j)
        if t.healthState!=F.FeatureHealthStates.HealthyFeatureHealthState:bad.append([t.name,t.errorOrWarningMessage])
    pipes=[f for f in root().features.pipeFeatures if f.name.startswith('Tendon ')]
    ends=[];datum_ok=[]
    for i in range(32):
        s=root().sketches.itemByName('Tendon %02d centreline'%i);sp=s.sketchCurves.sketchFittedSplines.item(0)
        p=sp.fitPoints.item(sp.fitPoints.count-1).geometry;ends.append([p.x*10,p.y*10,p.z*10])
        datum_ok.append(any(p.isFixed and abs(p.geometry.x)<1e-6 and abs(p.geometry.y)<1e-6 and abs(p.geometry.z-10)<1e-6 for p in s.sketchPoints))
    result={'document':app().activeDocument.name,'parametric_design':d.designType==F.DesignTypes.ParametricDesignType,'user_parameters':d.userParameters.count,'timeline_features':d.timeline.count,'timeline_issues':bad,'bodies':root().bRepBodies.count,'solid':body.isSolid,'lumps':body.lumps.count,'shells':body.shells.count,'base_features':root().features.baseFeatures.count,'channel_pipe_features':len(pipes),'all_spatial_datums_above_hand':all(datum_ok),'neck_outlets_mm':ends,'channel_diameter_mm':val('channel_d'),'volume_mm3':body.volume*1000}
    (RUN/'structure_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='neck_outlets_mm'}))

def render_views():
    vp=app().activeViewport;b=root().bRepBodies.itemByName('Palm')
    for s in root().sketches:s.isVisible=False
    for p in root().constructionPlanes:p.isLightBulbOn=False
    if hasattr(root(),'isOriginFolderLightBulbOn'):root().isOriginFolderLightBulbOn=False
    def camera(eye,target,up,extent):
        c=vp.camera;c.cameraType=C.CameraTypes.OrthographicCameraType;c.eye=P(*eye);c.target=P(*target);c.upVector=C.Vector3D.create(*up);c.isFitView=False;c.viewExtents=extent;vp.camera=c;vp.refresh()
    old_style=vp.visualStyle;old_opacity=b.opacity
    try:
        vp.visualStyle=C.VisualStyles.ShadedWithVisibleEdgesOnlyVisualStyle
        for name,eye,target,up,extent in [('front',(5,230,-12),(5,0,-12),(0,0,1),13),('back',(5,-230,-12),(5,0,-12),(0,0,1),13),('bottom',(5,1.85,-250),(5,1.85,-62),(0,1,0),7),('iso',(170,-210,100),(5,0,-12),(0,0,1),14)]:
            camera(eye,target,up,extent);print(name,vp.saveAsImageFile(str(RUN/(name+'.png')),1500,1500))
        b.opacity=.15;vp.visualStyle=C.VisualStyles.ShadedWithHiddenEdgesVisualStyle
        camera((170,-210,100),(5,0,-12),(0,0,1),14);print('xray',vp.saveAsImageFile(str(RUN/'xray.png'),1500,1500))
    finally:
        b.opacity=old_opacity;vp.visualStyle=old_style
    camera((170,-210,100),(5,0,-12),(0,0,1),14)
