"""Check 8x3 mm thumb bearings along their open insertion path."""
from pathlib import Path
from carpals_v6_paths import CODE,RUN,REFERENCE,ORCA_BASE
import json,numpy as np,trimesh,manifold3d as MF
from scipy.spatial.transform import Rotation
P=RUN
m=trimesh.load(P/'palm_final.stl');palm=MF.Manifold(MF.Mesh(vert_properties=np.asarray(m.vertices,dtype=np.float32),tri_verts=np.asarray(m.faces,dtype=np.uint32)))
f=json.load(open(CODE/'interfaces.json'))['thumb'];R=Rotation.from_euler('xyz',f['euler_xyz_deg'],degrees=True).as_matrix();c=np.array(f['c']);bearing=MF.Manifold.cylinder(3,4,4,256);rows=[]
for side,t in [('back',-14.355),('front',22.195)]:
 for h in [0,2,4,8,12]:
  local=np.array([h*np.sin(np.deg2rad(56.565051)),h*np.cos(np.deg2rad(56.565051)),t]);M=np.column_stack([R,c+R@local]);inter=palm^bearing.transform(M);v=float(inter.volume());rows.append({'side':side,'insertion_offset_mm':h,'overlap_mm3':v});print(rows[-1],flush=True)
json.dump({'bearing_od_mm':8,'bearing_length_mm':3,'axial_margin_each_mm':.125,'rows':rows,'max_overlap_mm3':max(r['overlap_mm3'] for r in rows)},open(P/'bearing_results.json','w'),indent=2)
