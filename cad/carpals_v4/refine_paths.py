"""Refine tight or shallow routes using dense spline curvature and surface checks."""
from pathlib import Path
from carpals_v4_paths import CODE, RUN, REFERENCE, ORCA_BASE
import json,numpy as np
from scipy.interpolate import CubicSpline,RegularGridInterpolator
from scipy.spatial import cKDTree
from scipy.optimize import minimize
P=RUN;Q=np.array(json.load(open(P/'routed_paths.json')))
z=np.load(P/'solid_sdf.npz');G=z['G'];o=z['origin'];h=float(z['pitch']);sdf=RegularGridInterpolator([o[i]+h*np.arange(G.shape[i]) for i in range(3)],G,bounds_error=False,fill_value=-20)
def spline(q):
 s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))];t=(q[1]-q[0]);t/=np.linalg.norm(t)
 return s,CubicSpline(s,q,bc_type=((1,t),(1,[0,0,-1])))
for i in [3,18,19,20,2,16]:
 other=[]
 for j,q in enumerate(Q):
  if j==i:continue
  ss,c=spline(q);other.append(c(np.linspace(0,ss[-1],500)))
 tree=cKDTree(np.concatenate(other))
 ss,c=spline(Q[i]);L=ss[-1];n=22;knots=np.unique(np.r_[np.linspace(0,L,n),ss[:2],ss[-3:]])
 base=c(knots);tin=(base[1]-base[0]);tin/=np.linalg.norm(tin)
 free=np.arange(2,len(knots)-3);tt=np.linspace(0,L,450)
 rmin=3.0 if i<8 else 4.5
 def make(x):
  pp=base.copy();pp[free]=x.reshape(-1,3)
  return CubicSpline(knots,pp,bc_type=((1,tin),(1,[0,0,-1])))
 def energy(x,report=False):
  cc=make(x);p=cc(tt);a=cc(tt,1);b=cc(tt,2);speed=np.linalg.norm(a,axis=1)
  kappa=np.linalg.norm(np.cross(a,b),axis=1)/np.maximum(speed**3,1e-8)
  curvature=np.maximum(kappa-1/rmin,0)
  active=(tt>3)&(p[:,2]>-59);wall=sdf(p[active])-.25
  w=np.maximum(1.8-wall,0)
  dd=tree.query(p[tt>3])[0];sep=np.maximum(2.32-dd,0)
  dist=np.sum(np.square(x-base[free].ravel()))
  E=50000*np.square(curvature).sum()+10000*np.square(w).sum()+3000*np.square(sep).sum()+.005*dist
  E+=10*np.maximum(.3-speed,0).sum()
  if report:return float(E),float(1/kappa.max()),float(wall.min()),float(dd.min())
  return float(E)
 x=base[free].ravel();print('before',i,energy(x,True),flush=True)
 res=minimize(energy,x,method='L-BFGS-B',options={'maxiter':650,'ftol':1e-11,'maxls':35})
 cc=make(res.x);p=cc(np.linspace(0,L,80));Q[i]=p
 json.dump(Q.tolist(),open(P/'routed_paths.json','w'))
 print('after',i,res.message,'iterations',res.nit,energy(res.x,True),flush=True)
