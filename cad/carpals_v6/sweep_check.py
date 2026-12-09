"""Volumetric mesh interference checks against the rebuilt native solid export."""
from pathlib import Path
from carpals_v6_paths import CODE,RUN,REFERENCE,ORCA_BASE
import json,numpy as np,trimesh,manifold3d as MF
from scipy.spatial.transform import Rotation
P=RUN
D=REFERENCE
data=json.load(open(CODE/'interfaces.json'))
def manifold(mesh):
 a=MF.Manifold(MF.Mesh(vert_properties=np.asarray(mesh.vertices,dtype=np.float32),tri_verts=np.asarray(mesh.faces,dtype=np.uint32)))
 if a.status()!=MF.Error.NoError:raise RuntimeError(str(a.status()))
 return a
palm=manifold(trimesh.load(P/'palm_final.stl'))
out={}
for name in ['index','middle','ring','pinky','thumb']:
 f=data[name];u=np.array(f['u']);c=np.array(f['neutral_c'] if name!='thumb' else f['c']);R=np.array(f['mating_R']);T=np.array(f['mating_T'])
 mesh=trimesh.load(P/'T-TP-R-repaired.stl' if name=='thumb' else D/(f['mating_mesh']+'.stl'))
 part=manifold(mesh);angles=np.arange(-45,34,1) if name=='thumb' else np.arange(-32,33,1)
 rows=[]
 for angle in angles:
  Q=Rotation.from_rotvec(np.deg2rad(angle)*u).as_matrix();M=np.column_stack([Q@R,c+Q@(T-c)])
  inter=MF.Manifold.batch_boolean([palm,part.transform(M)],MF.OpType.Intersect)
  if inter.status()!=MF.Error.NoError:raise RuntimeError(str(inter.status()))
  vol=float(inter.volume());rows.append([int(angle),vol])
 bad=[x for x in rows if x[1]>1e-5]
 limits={'index':[-30,25],'middle':[-27,27],'ring':[-27,27],'pinky':[-30,30],'thumb':[-45,33]}[name]
 nominal=[x for x in rows if limits[0]<=x[0]<=limits[1]]
 out[name]={'nominal_range_deg':limits,'nominal_samples':len(nominal),'nominal_max_intersection_mm3':max(x[1] for x in nominal),'nominal_collisions':[x for x in nominal if x[1]>1e-5],'rows':rows,'step_deg':1,'range_deg':[int(angles[0]),int(angles[-1])],'samples':len(rows),'max_intersection_mm3':max(x[1] for x in rows),'collisions':bad}
 print(name,out[name],flush=True)
 json.dump(out,open(P/'sweep_results.json','w'),indent=2)
