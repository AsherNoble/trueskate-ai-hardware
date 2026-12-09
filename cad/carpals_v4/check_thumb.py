"""Coarse pose search for the v2.1 trapezium, using shrunken surface samples."""
from pathlib import Path
from carpals_v4_paths import CODE, RUN, REFERENCE, ORCA_BASE
import numpy as np,json,trimesh
from scipy.spatial.transform import Rotation
D=REFERENCE
OUT=RUN
u=np.array([.5676,.3788,-.731]);u/=np.linalg.norm(u)
w=np.array([0.,0,1])-u[2]*u;w/=np.linalg.norm(w);v=np.cross(u,w)
c=np.array([-26.47,10.82,-14.95])
z=np.load(D/'carvox.npz');grid=z['M'];inv=np.linalg.inv(z['T'])
def occ(q):
 ij=np.rint(q@inv[:3,:3].T+inv[:3,3]).astype(int)
 ok=((ij>=0)&(ij<grid.shape)).all(1);a=np.zeros(len(q),bool)
 t=ij[ok];a[ok]=grid[t[:,0],t[:,1],t[:,2]];return a
m=trimesh.load(D/'T-TP-R.stl');rng=np.random.default_rng(1)
# Inset surface points suppress voxel-surface noise. This is a screening test,
# not an interference-volume measurement, especially on the non-watertight STL.
idx=rng.choice(len(m.faces),size=8000,replace=False)
p=m.triangles_center[idx]-.5*m.face_normals[idx]
rows=[]
for sign,shift in [(1,1.57),(-1,9.27)]:
 for angle in range(0,360,2):
  a=np.deg2rad(angle);ex=-v*np.cos(a)+w*np.sin(a);ey=np.cross(sign*u,ex)
  R=np.array([ex,ey,sign*u]).T;T=c+shift*u
  q=p@R.T+T;rows.append((float(occ(q).mean()),sign,angle,shift,R,T))
rows.sort(key=lambda x:x[:4])
for sign in [-1,1]:
 print('zero rolls',sign,[x[2] for x in rows if x[1]==sign and x[0]==0])
for frac,sign,ang,shift,_,_ in rows[:30]:print(round(frac,5),'sign',sign,'roll',ang,'shift',shift)
data={'c':c.tolist(),'u':u.tolist(),'v':v.tolist(),'w':w.tolist(),
 'euler_xyz_deg':Rotation.from_matrix(np.array([-v,w,u]).T).as_euler('xyz',degrees=True).tolist(),
 'candidates':[{'fraction_in_original_voxels':a,'sign':b,'roll':d,'shift':e,'R':r.tolist(),'T':t.tolist()} for a,b,d,e,r,t in rows[:40]]}
(OUT/'thumb_interface.json').write_text(json.dumps(data,indent=2))
