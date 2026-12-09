"""Measure ORCA v2.1 interfaces and compare candidate mating poses. mm."""
from pathlib import Path
from carpals_v4_paths import CODE, RUN, REFERENCE, ORCA_BASE
import json
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

D = REFERENCE
OUT = RUN
F = json.loads((D/'faces.json').read_text())
IDS = {'index':437, 'middle':546, 'ring':405, 'pinky':454}
AP = {'index':['I-AP-R','I-AP-L'], 'middle':['M-AP'], 'ring':['I-AP-R','I-AP-L'], 'pinky':['P-AP']}
AX = {'index':18.75,'middle':19.25,'ring':18.75,'pinky':17.75}
def frame(u):
    u = np.array(u,dtype=float); u /= np.linalg.norm(u)
    w = np.array([0.,0.,1.])-u[2]*u; w /= np.linalg.norm(w)
    return u,np.cross(u,w),w
z=np.load(D/'carvox.npz'); grid=z['M']; inv=np.linalg.inv(z['T'])
def occ(q):
    ij=np.rint(q@inv[:3,:3].T+inv[:3,3]).astype(int)
    ok=((ij>=0)&(ij<grid.shape)).all(1); ans=np.zeros(len(q),bool)
    ii=ij[ok];ans[ok]=grid[ii[:,0],ii[:,1],ii[:,2]]
    return ans
rng=np.random.default_rng(42)
out={}
for name,idx in IDS.items():
    f=F[idx];u,v,w=frame(f['ax']); c=np.array(f['o'])+2.15*u
    M=np.array([-v,w,u]).T
    out[name]={'u':u.tolist(),'v':v.tolist(),'w':w.tolist(),'c':c.tolist(),
               'euler_xyz_deg':Rotation.from_matrix(M).as_euler('xyz',degrees=True).tolist()}
    candidates=[]
    for ap in AP[name]:
        m=trimesh.load(D/(ap+'.stl'))
        p=rng.uniform(m.bounds[0],m.bounds[1],(1500,3));p=p[np.concatenate([m.contains(a) for a in np.array_split(p,10)])]
        for sign in [1,-1]:
            R=np.array([-w,-sign*v,sign*u]).T
            T=c+u*(-2.15-sign)+w*AX[name]
            q=p@R.T+T
            frac=float(occ(q).mean())
            candidates.append({'mesh':ap,'sign':sign,'fraction_in_original_voxels':frac,'samples':len(q),'R':R.tolist(),'T':T.tolist()})
    candidates.sort(key=lambda x:x['fraction_in_original_voxels']);out[name]['candidates']=candidates
    print(name,'origin',c.round(4),'poses',[(a['mesh'],a['sign'],round(a['fraction_in_original_voxels'],5)) for a in candidates],flush=True)
(OUT/'measured_interfaces.json').write_text(json.dumps(out,indent=2))
