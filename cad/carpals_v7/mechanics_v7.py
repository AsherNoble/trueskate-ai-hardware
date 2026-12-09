"""Shared native ORCA v2 measurement primitives, used in a new empty v7 design.

No carpal envelope, old timeline or B-rep is reused. All shapes are constructed
as new native sketch/extrude/loft/move/combine features.
"""
import adsk.core as C
import adsk.fusion as F
import math,json
from pathlib import Path
from carpals_v7_paths import CODE,RUN,REFERENCE
HERE=CODE
DATA=REFERENCE
NAME='Frankenhand R-Carpals v7 (parametric)'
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


def _parameters():
    for n,x in [('cheek_r',8.5),('cheek_bottom',-15),('back_outer',-12.15),('back_inner',-6.8),('front_inner',2.5),('front_outer',7.35),('bearing_r',4),('bearing_slot_half',4.1),('bearing_arc_top',1.28),('bearing_depth',3.05),('cheek_round',1.5),('ridge_half',3.5),('ridge_flat_half',2.5),('ridge_top',-4.5),('ridge_round',1),('clearance_r',9),('channel_d',1.9),('neck_z',-62),('cluster_pitch',2.5),('cluster_x',5),('cluster_y',1.85),('m3_d',2.5),('m3_depth',10)]:param(n,x)
    print('parameters',des().userParameters.count)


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


def knuckle_rounds(name,located=False):
    # Select the outside circular crown edge, preserving the seat's inner face.
    data=json.loads((HERE/'interfaces.json').read_text())[name]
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
    """XYZ construction legs drive every 3D fit point with native dimensions.

    Fixed reference axes are above the hand. Actual fit points and construction
    corners use three named Cartesian parameters. Live response is verified in
    cartesian_proof.json; no route geometry is fixed.
    """
    s.isComputeDeferred=True;anchor=s.sketchPoints.add(P(100,100,100));anchor.isFixed=True;refs=[]
    for axis in range(3):
     start=[140+20*axis,140,140];end=start.copy();end[axis]+=10
     line=s.sketchCurves.sketchLines.addByTwoPoints(P(*start),P(*end));line.isConstruction=True;line.isFixed=True;refs.append(line)
    for j,(x,y,z) in enumerate(coords):
     names=[param('%s_p%02d_%s'%(prefix,j,k),value).name for k,value in zip('xyz',(x,y,z))];a=s.sketchPoints.add(P(x,100,100));b=s.sketchPoints.add(P(x,y,100));p=sp.fitPoints.item(j)
     for first,last,axis,name in [(anchor,a,0,names[0]),(a,b,1,names[1]),(b,p,2,names[2])]:
      line=s.sketchCurves.sketchLines.addByTwoPoints(first,last);line.isConstruction=True;s.geometricConstraints.addParallel(line,refs[axis]);s.sketchDimensions.addDistanceDimension(first,last,F.DimensionOrientations.AlignedDimensionOrientation,P(80,80)).parameter.expression='100 mm-('+name+')'
    s.isComputeDeferred=False;errors=[]
    for j,xyz in enumerate(coords):errors.append(sum((a*10-b)**2 for a,b in zip(sp.fitPoints.item(j).geometry.asArray(),xyz))**.5)
    if max(errors)>1e-4:raise RuntimeError('Cartesian native point failed '+prefix+' '+str(max(errors)))
    print('Native Cartesian route',prefix,'points',len(coords),'maximum error',max(errors))

def m3_holes():
    s=sketch('Four M3 tap drills','neck_z')
    for j,(x,y) in enumerate([(-17,-3.8),(-17,8),(27,-3.8),(27,8)]):
        px=param('m3_%d_x'%j,x).name;py=param('m3_%d_y'%j,y).name
        c=s.sketchCurves.sketchCircles.addByCenterRadius(P(x,y),val('m3_d')/20)
        point_dims(s,c.centerSketchPoint,px,py)
        s.sketchDimensions.addDiameterDimension(c,P(35,20)).parameter.expression='m3_d'
    extrude(s,'m3_depth','Four M3 blind tap holes',CUT,[root().bRepBodies.itemByName('Palm')])
    print('M3 sketch fully constrained',s.isFullyConstrained)


def channel_sketch(i):
    import knuckle_centring as K
    paths=json.loads((HERE/'native_paths.json').read_text());original=paths[i];points=K.route_points(i,original)
    s=root().sketches.add(root().xYConstructionPlane);s.name='Tendon %02d centreline'%i
    pts=col([P(*p) for p in points]);sp=s.sketchCurves.sketchFittedSplines.add(pts)
    drive_spatial_spline(s,sp,'ch%02d'%i,points)
    K.link_route_points(i,original)
    end=points[-1]
    ix=round((end[0]-5)/2.5+2.5);iy=round((end[1]-1.85)/2.5+2.5)
    tail_count=5 if all(abs(p[0]-end[0])+abs(p[1]-end[1])<1e-7 for p in points[-5:]) else 3
    for j in range(len(points)-tail_count,len(points)):
        des().userParameters.itemByName('ch%02d_p%02d_x'%(i,j)).expression='cluster_x+(%g)*cluster_pitch'%(ix-2.5)
        des().userParameters.itemByName('ch%02d_p%02d_y'%(i,j)).expression='cluster_y+(%g)*cluster_pitch'%(iy-2.5)
        des().userParameters.itemByName('ch%02d_p%02d_z'%(i,j)).expression='neck_z+(%0.12g mm)'%(points[j][2]+62)
    vertical_outlet(i)
    if i==8:refine_index_route()
    s.isVisible=False
    print('Created editable centreline',i)


def channel_pipe(i):
    s=root().sketches.itemByName('Tendon %02d centreline'%i);sp=s.sketchCurves.sketchFittedSplines.item(0)
    path=root().features.createPath(sp,False)
    q=root().features.pipeFeatures.createInput(path,CUT);q.sectionSize=V('channel_d')
    f=root().features.pipeFeatures.add(q);f.name='Tendon %02d smooth bore'%i;s.isVisible=False
    print('Cut channel',i,'points',sp.fitPoints.count,'shells',root().bRepBodies.itemByName('Palm').shells.count)


def channel(i):
    channel_sketch(i);channel_pipe(i)


def refine_index_route():
    """Keep the original exit, and move the deep route off the thumb lip relief."""
    param('index_route_wall_offset',.9)
    import knuckle_centring as K
    points=json.loads((HERE/'native_paths.json').read_text())[8]
    sketch=root().sketches.itemByName('Tendon 08 centreline');sketch.isComputeDeferred=True
    for j,weight in [(4,.25),(5,1),(6,.9),(7,.4),(8,.1)]:
        for axis,direction in [(0,.5),(1,-math.sqrt(3)/2)]:
            des().userParameters.itemByName('ch08_p%02d_%s'%(j,'xyz'[axis])).expression=K.coordinate_expression(8,j,axis,points)+'+(%0.15g)*index_route_wall_offset'%(weight*direction)
    sketch.isComputeDeferred=False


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


def finish_thumb_clearance():
    param('thumb_opening_half_width',24);param('thumb_clearance_outer_r',16.5)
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
    chains=json.loads(((RUN/'resolved_chains.json') if (RUN/'resolved_chains.json').exists() else (DATA/'chains2.json')).read_text());body=root().bRepBodies.itemByName('Palm')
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
        datum_ok.append(any(p.isFixed and abs(p.geometry.x-10)<1e-6 and abs(p.geometry.y-10)<1e-6 and abs(p.geometry.z-10)<1e-6 for p in s.sketchPoints))
    result={'document':app().activeDocument.name,'parametric_design':d.designType==F.DesignTypes.ParametricDesignType,'user_parameters':d.userParameters.count,'timeline_features':d.timeline.count,'timeline_issues':bad,'bodies':root().bRepBodies.count,'solid':body.isSolid,'lumps':body.lumps.count,'shells':body.shells.count,'base_features':root().features.baseFeatures.count,'channel_pipe_features':len(pipes),'all_spatial_datums_above_hand':all(datum_ok),'all_route_fit_points_fully_constrained':all(p.isFullyConstrained for i in range(32) for p in root().sketches.itemByName('Tendon %02d centreline'%i).sketchCurves.sketchFittedSplines.item(0).fitPoints),'no_fixed_route_fit_points':all(not p.isFixed for i in range(32) for p in root().sketches.itemByName('Tendon %02d centreline'%i).sketchCurves.sketchFittedSplines.item(0).fitPoints),'neck_outlets_mm':ends,'channel_diameter_mm':val('channel_d'),'volume_mm3':body.volume*1000}
    (RUN/'structure_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='neck_outlets_mm'}))


def render_views():
    vp=app().activeViewport;b=root().bRepBodies.itemByName('Palm')
    for s in root().sketches:s.isVisible=False
    for p in root().constructionPlanes:p.isLightBulbOn=False
    if hasattr(root(),'isOriginFolderLightBulbOn'):root().isOriginFolderLightBulbOn=False
    def camera(eye,target,up,extent):
        c=vp.camera;c.cameraType=C.CameraTypes.OrthographicCameraType;c.isSmoothTransition=False;c.eye=P(*eye);c.target=P(*target);c.upVector=C.Vector3D.create(*up);c.isFitView=False;c.viewExtents=extent;vp.camera=c;vp.refresh()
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

