"""Reshape the original palm envelope directly; no appended thenar body."""
import math,json
import build_v5 as B
AMOUNTS={3:(6,3.5),4:(12,4),5:(8,2),6:(2.5,.5)}


def reshape_section(i):
 d=B.des();d.timeline.moveToEnd();n='palm_%02d'%i;s=B.root().sketches.itemByName(n);s.timelineObject.rollTo(False);sp=s.sketchCurves.sketchFittedSplines.item(0)
 a,b=AMOUNTS[i];dx=B.param('thenar_%02d_depth'%i,a).name;dy=B.param('thenar_%02d_back'%i,b).name
 xy=[]
 for k in range(48):
  angle=math.tau*k/48;c=math.cos(angle);q=math.sin(angle)
  fx='0' if abs(c)<1e-10 else '%0.12g*(%0.12g^(2/%s_exponent))'%(math.copysign(1,c),abs(c),n)
  fy='0' if abs(q)<1e-10 else '%0.12g*(%0.12g^(2/%s_exponent))'%(math.copysign(1,q),abs(q),n)
  x='(%s_left+%s_right)/2+(%s_right-%s_left)/2*(%s)'%(n,n,n,n,fx)
  y='(%s_back+%s_front)/2+(%s_front-%s_back)/2*(%s)'%(n,n,n,n,fy)
  deg=360*k/48;wx=math.sin(math.pi*(deg-150)/120)**2 if 150<deg<270 else 0;wy=math.sin(math.pi*(deg-180)/90)**2 if 180<deg<270 else 0
  xy.append((x+'-%s*%0.14g'%(dx,wx),y+'-%s*%0.14g'%(dy,wy)))
 s.isComputeDeferred=True
 dims=[x for x in s.sketchDimensions]
 if len(dims)!=96:raise RuntimeError('Unexpected palm dimension layout '+str(len(dims)))
 for x in dims:x.deleteMe()
 s.isComputeDeferred=False;s.isComputeDeferred=True
 anchor=s.sketchPoints.add(B.P(100,100));anchor.isFixed=True
 for j,(x,y) in enumerate(xy):
  p=sp.fitPoints.item(j)
  p.move(B.C.Vector3D.create(.071,.073,0))
  for expr,orient in [(x,B.F.DimensionOrientations.HorizontalDimensionOrientation),(y,B.F.DimensionOrientations.VerticalDimensionOrientation)]:
   s.sketchDimensions.addDistanceDimension(anchor,p,orient,B.P(80,80)).parameter.expression='100 mm-('+expr+')'
 s.isComputeDeferred=False;d.timeline.moveToEnd();s.isVisible=False
 errors=[]
 for j,(x,y) in enumerate(xy):
  p=sp.fitPoints.item(j).geometry;errors.append(math.hypot(p.x*10-B.val(x),p.y*10-B.val(y)))
 print('Reshaped',i,'maximum coordinate error',max(errors),'fully constrained',s.isFullyConstrained)
 if max(errors)>1e-4:raise RuntimeError('Outline coordinate mismatch')
