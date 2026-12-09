"""Compact the elastic routes for native, dimensioned Fusion splines."""
import json,numpy as np
from pathlib import Path
from carpals_v4_paths import CODE, RUN, REFERENCE, ORCA_BASE
from scipy.interpolate import CubicSpline,RegularGridInterpolator
from scipy.spatial import cKDTree
P=RUN;Q=np.array(json.load(open(P/'routed_paths.json')))
z=np.load(P/'solid_sdf.npz');G=z['G'];o=z['origin'];h=float(z['pitch']);sdf=RegularGridInterpolator([o[i]+h*np.arange(G.shape[i]) for i in range(3)],G,bounds_error=False,fill_value=-20)
paths=[];dense=[];report=[]
for i,p in enumerate(Q):
 s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
 tangent=(p[1]-p[0]);tangent/=np.linalg.norm(tangent)
 cs=CubicSpline(s,p,bc_type=((1,tangent),(1,[0,0,-1])))
 t=np.linspace(0,s[-1],1600);truth=cs(t)
 for n in range(18,61,2):
  tt=np.unique(np.r_[np.linspace(0,s[-1],n),s[:3],s[-3:]])
  pp=cs(tt);rr=CubicSpline(tt,pp,bc_type=((1,tangent),(1,[0,0,-1])))
  err=np.linalg.norm(rr(t)-truth,axis=1).max()
  if err<.035:break
 # Extend through the joint mouth and ensure the terminal lead is truly vertical.
 pp=np.vstack([pp[0]-1.2*tangent,pp]);pp[-3:,0:2]=pp[-1,0:2]
 a=rr(t,1);b=rr(t,2);rad=np.linalg.norm(a,axis=1)**3/np.maximum(np.linalg.norm(np.cross(a,b),axis=1),1e-10)
 active=(t>3)&(truth[:,2]>-59)
 wall=float(sdf(truth[active]).min())-.25
 paths.append(pp.tolist());dense.append(truth)
 row={'channel':i,'fit_points':len(pp),'fit_error_mm':float(err),'spline_min_radius_mm':float(rad.min()),'grid_wall_mm_conservative':wall}
 report.append(row);print(row,flush=True)
pts=np.concatenate([p[60:-20] for p in dense]);own=np.repeat(np.arange(32),1520)
pairs=cKDTree(pts).query_pairs(2.5,output_type='ndarray');pairs=pairs[own[pairs[:,0]]!=own[pairs[:,1]]]
dist=np.linalg.norm(pts[pairs[:,0]]-pts[pairs[:,1]],axis=1)
print('dense spacing',float(dist.min()),'worst channels',own[pairs[dist.argmin()]].tolist(),flush=True)
json.dump(paths,open(P/'native_paths_candidates.json','w'))
json.dump({'paths':report,'dense_spacing_mm':float(dist.min())},open(P/'routing_metrics.json','w'),indent=2)
