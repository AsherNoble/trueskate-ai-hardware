"""Refine the two final shallow paths against the actual unbored body."""
from pathlib import Path
from carpals_v4_paths import CODE, RUN, REFERENCE, ORCA_BASE
import json,numpy as np,trimesh
from scipy.interpolate import CubicSpline,RegularGridInterpolator
from scipy.spatial import cKDTree
from scipy.optimize import minimize
P=RUN;allpoints=json.load(open(CODE/'native_paths.json'));curves=json.load(open(P/'native_curve_samples.json'))
z=np.load(P/'final_sdf.npz');G=z['G'];o=z['origin'];h=float(z['pitch']);sdf=RegularGridInterpolator([o[i]+h*np.arange(G.shape[i]) for i in range(3)],G,bounds_error=False,fill_value=-20)
blank=trimesh.load(P/'palm_unbored_final.stl')
chains=json.load(open(REFERENCE/'chains2.json'))
for i,stop in [(19,23)]:
 base=np.array(allpoints[i]);ss=np.r_[0,np.cumsum(np.linalg.norm(np.diff(base,axis=0),axis=1))];tin=base[1]-base[0];tin/=np.linalg.norm(tin)
 free=np.arange(2,stop);tt=np.linspace(0,ss[-1],1500);port=np.array(chains[i][-1]);offset=ss[np.linalg.norm(base-port,axis=1).argmin()]
 other=[]
 for j in range(32):
  if j==i:continue
  q=np.array(curves[str(j)]['points']);s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))];a=s[np.linalg.norm(q-np.array(chains[j][-1]),axis=1).argmin()];other.append(q[s>a+4])
 tree=cKDTree(np.concatenate(other))
 def make(x):
  pp=base.copy();pp[free]=x.reshape(-1,3);ns=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pp,axis=0),axis=1))];return CubicSpline(ns/ns[-1]*ss[-1],pp,bc_type=((1,tin),(1,[0,0,-1])))
 def energy(x,report=False):
  c=make(x);q=c(tt);a=c(tt,1);b=c(tt,2);speed=np.linalg.norm(a,axis=1);k=np.linalg.norm(np.cross(a,b),axis=1)/np.maximum(speed**3,1e-9)
  active=(tt>offset+5.5)&(q[:,2]>-58.5);wall=sdf(q[active])-.85;sep=tree.query(q[tt>offset+4])[0]
  E=1e5*np.square(np.maximum(1.8-wall,0)).sum()+1e5*np.square(np.maximum(2.35-sep,0)).sum()+1e6*np.square(np.maximum(k-1/5,0)).sum()+.1*np.square(x-base[free].ravel()).sum()
  if report:return float(E),float(wall.min()),float(sep.min()),float(1/k.max())
  return float(E)
 x=base[free].ravel();print('before',i,energy(x,True),flush=True)
 res=minimize(energy,x,method='L-BFGS-B',options={'maxiter':850,'maxfun':60000,'ftol':1e-11,'maxls':35})
 out=base.copy();out[free]=res.x.reshape(-1,3);q=make(res.x)(tt);use=(tt>offset+6)&(q[:,2]>-58.5)
 exact=trimesh.proximity.signed_distance(blank,q[use]);print('after',i,res.message,res.nit,energy(res.x,True),'exact wall',float(exact.min()),flush=True)
 json.dump(out.tolist(),open(P/('channel%d_final.json'%i),'w'))
