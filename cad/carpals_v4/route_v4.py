"""Route complete channels in the reconstructed solid, without transplant masks."""
from pathlib import Path
from carpals_v4_paths import CODE, RUN, REFERENCE, ORCA_BASE
import json,sys
import numpy as np,trimesh
from scipy.ndimage import distance_transform_edt
from scipy.interpolate import RegularGridInterpolator,make_interp_spline
from scipy.spatial import cKDTree
from scipy.optimize import minimize

P=RUN
D=REFERENCE
def make_sdf():
 m=trimesh.load(P/'palm_solid.stl');v=m.voxelized(.5).fill();mask=np.pad(v.matrix,3);o=v.transform[:3,3]-1.5
 g=(distance_transform_edt(mask,sampling=.5)-distance_transform_edt(~mask,sampling=.5)).astype(np.float32)
 np.savez_compressed(P/'solid_sdf.npz',G=g,origin=o,pitch=.5)
 print('SDF',g.shape,'watertight',m.is_watertight,flush=True)
def sample(p,n):
 s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
 return np.array([np.interp(np.linspace(0,s[-1],n),s,p[:,k]) for k in range(3)]).T
def initial():
 old=json.load(open(D/'route_final.json'));chains=json.load(open(D/'chains2.json'));out=[]
 for a,ch in zip(old,chains):
  a=np.array(a);ch=np.array(ch)[::-1]
  arclen=np.r_[0,np.cumsum(np.linalg.norm(np.diff(ch,axis=0),axis=1))]
  tangent=ch[min(3,len(ch)-1)]-ch[0];tangent/=np.linalg.norm(tangent)
  keep=ch[arclen<2.0]
  eligible=np.where((np.linalg.norm(a-ch[0],axis=1)>3.5)&((a-ch[0])@tangent>2))[0]
  k=int(eligible[0]);p=np.vstack([keep,a[k:]])
  dd=np.linalg.norm(np.diff(p,axis=0),axis=1);p=p[np.r_[True,dd>.001]]
  q=sample(p,80);h=np.linalg.norm(np.diff(p,axis=0),axis=1).sum()/79
  q[1]=q[0]+h*tangent
  out.append(q)
 return np.array(out)
def radius(p):
 a,b,c=p[:-2],p[1:-1],p[2:];ab=np.linalg.norm(a-b,axis=1);bc=np.linalg.norm(b-c,axis=1);ac=np.linalg.norm(a-c,axis=1)
 cr=np.linalg.norm(np.cross(b-a,c-a),axis=1)
 return np.divide(ab*bc*ac,2*cr,out=np.full(len(cr),1e6),where=cr>1e-8)

if __name__=='__main__':
 if '--sdf' in sys.argv:make_sdf()
 z=np.load(P/'solid_sdf.npz');G=z['G'];o=z['origin'];pitch=float(z['pitch']);axes=[o[i]+np.arange(G.shape[i])*pitch for i in range(3)]
 sdf=RegularGridInterpolator(axes,G,bounds_error=False,fill_value=-20)
 Q=initial();N=Q.shape[1];S=np.cumsum(np.linalg.norm(np.diff(Q,axis=1),axis=2),axis=1);S=np.pad(S,((0,0),(1,0)))
 active=(S>3)&(Q[:,:,2]>-59)
 print('INITIAL',flush=True)
 for i,q in enumerate(Q):print(i,'wall',round(float(sdf(q[active[i]]).min()),2),'R',round(float(radius(q).min()),2),flush=True)
 np.save(P/'initial_paths.npy',Q)
 if '--check' in sys.argv:sys.exit()
 grad=[RegularGridInterpolator(axes,a,bounds_error=False,fill_value=0) for a in np.gradient(G,pitch)]
 # Keep the exact joint-end segments and bottom's vertical two nodes.
 free=np.ones((32,N),bool);free[:,:2]=False;free[:,-3:]=False
 idx=np.where(free.ravel())[0];own=np.repeat(np.arange(32),N)
 def unpack(x):
  p=Q.copy().reshape(-1,3);p[idx]=x.reshape(-1,3);return p.reshape(32,N,3)
 wallweight=120.;repweight=200.;smoothweight=35.;targetsep=2.35;targetwall=1.8
 def energy(x):
  p=unpack(x);g=np.zeros_like(p);E=0.
  d=p[:,:-2]-2*p[:,1:-1]+p[:,2:];E+=smoothweight*np.square(d).sum()
  g[:,:-2]+=2*smoothweight*d;g[:,1:-1]-=4*smoothweight*d;g[:,2:]+=2*smoothweight*d
  # Keep even point spacing; collapsed nodes make interpolating splines loop.
  d=p[:,1:]-p[:,:-1];length=np.linalg.norm(d,axis=2)+1e-9
  rest=np.linalg.norm(np.diff(Q,axis=1),axis=2).mean(axis=1)[:,None]
  err=length-rest;E+=25*np.square(err).sum()
  force=(50*err/length)[:,:,None]*d;g[:,1:]+=force;g[:,:-1]-=force
  # Bound the discrete curvature, including near the fixed exit tangent.
  d2=p[:,:-2]-2*p[:,1:-1]+p[:,2:]
  norm=np.linalg.norm(d2,axis=2)+1e-10
  rmin=np.r_[np.full(8,3.3),np.full(24,5.0)][:,None]
  limit=rest*rest/rmin
  excess=np.maximum(norm-limit,0)
  E+=15000*np.square(excess).sum()
  bend=(30000*excess/norm)[:,:,None]*d2
  g[:,:-2]+=bend;g[:,1:-1]-=2*bend;g[:,2:]+=bend
  f=p.reshape(-1,3);gf=g.reshape(-1,3)
  pairs=cKDTree(f).query_pairs(targetsep,output_type='ndarray');pairs=pairs[own[pairs[:,0]]!=own[pairs[:,1]]]
  if len(pairs):
   delta=f[pairs[:,0]]-f[pairs[:,1]];dd=np.linalg.norm(delta,axis=1)+1e-9;err=targetsep-dd
   E+=repweight*np.square(err).sum();force=(-2*repweight*err/dd)[:,None]*delta
   np.add.at(gf,pairs[:,0],force);np.add.at(gf,pairs[:,1],-force)
  rows=np.where(active.ravel())[0];q=f[rows];sd=sdf(q)-.25;err=np.maximum(targetwall-sd,0)
  E+=wallweight*np.square(err).sum();gg=np.array([a(q) for a in grad]).T
  gf[rows]+=(-2*wallweight*err)[:,None]*gg
  return E,gf[idx].ravel()
 x=Q.reshape(-1,3)[idx].ravel()
 for stage,(smoothweight,repweight,wallweight) in enumerate([(80.,100.,100.),(35.,300.,200.),(30.,800.,500.)]):
  res=minimize(energy,x,jac=True,method='L-BFGS-B',options={'maxiter':1800,'ftol':1e-10,'maxls':30})
  x=res.x;p=unpack(x);np.save(P/'optimised_paths.npy',p)
  print('stage',stage,res.message,'iterations',res.nit,'E',res.fun,'wall',min(float(sdf(q[active[i]]).min()) for i,q in enumerate(p)),flush=True)
 out=unpack(x)
 json.dump(out.tolist(),open(P/'routed_paths.json','w'))
 print('saved routed_paths.json',flush=True)
