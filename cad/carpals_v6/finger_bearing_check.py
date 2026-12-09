"""MCP bearing insertion using nominal OD and a 20 um radial mesh allowance."""
from pathlib import Path
from carpals_v6_paths import CODE,RUN,REFERENCE,ORCA_BASE
import json,numpy as np,trimesh,manifold3d as MF
from scipy.spatial.transform import Rotation
P=RUN
m=trimesh.load(P/'palm_final.stl');palm=MF.Manifold(MF.Mesh(vert_properties=np.asarray(m.vertices,np.float32),tri_verts=np.asarray(m.faces,np.uint32)));data=json.load(open(CODE/'interfaces.json'));rows=[]
for n in ['index','middle','ring','pinky']:
 f=data[n];R=Rotation.from_euler('xyz',f.get('neutral_euler_xyz_deg',f['euler_xyz_deg']),degrees=True).as_matrix();c=np.array(f['neutral_c'])
 for side,t in [('back',-9.825),('front',2.525)]:
  for h in [0,2,4,8,12]:
   M=np.column_stack([R,c+R@np.array([0,h,t])]);volumes=[]
   for radius in [4,3.98]:
    part=MF.Manifold.cylinder(3,radius,radius,256);inter=palm^part.transform(M)
    if inter.status()!=MF.Error.NoError:raise RuntimeError(str(inter.status()))
    volumes.append(float(inter.volume()))
   rows.append({'finger':n,'side':side,'insertion_offset_mm':h,'nominal_overlap_mm3':volumes[0],'mesh_allowance_overlap_mm3':volumes[1]})
out={'nominal_od_mm':8,'length_mm':3,'axial_margin_each_mm':.025,'radial_mesh_allowance_mm':.02,'seated_max_allowance_overlap_mm3':max(r['mesh_allowance_overlap_mm3'] for r in rows if r['insertion_offset_mm']==0),'interpretation':'Seated MCP bearings are clear with a 20 um STL allowance. Rigid straight insertion contacts the retained 1.28 mm groove arc overhang; this is not a printed-insertion pass.','max_nominal_overlap_mm3':max(r['nominal_overlap_mm3'] for r in rows),'max_allowance_overlap_mm3':max(r['mesh_allowance_overlap_mm3'] for r in rows),'rows':rows};json.dump(out,open(P/'finger_bearing_results.json','w'),indent=2);print({k:v for k,v in out.items() if k!='rows'})
