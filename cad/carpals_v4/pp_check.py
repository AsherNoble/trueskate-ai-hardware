"""Additional proximal-phalanx flexion checks using ORCA v2 URDF transforms."""
from pathlib import Path
from carpals_v4_paths import CODE, RUN, REFERENCE, ORCA_BASE
import json,xml.etree.ElementTree as ET
import numpy as np,trimesh,manifold3d as MF
from scipy.spatial.transform import Rotation
P=RUN;D=ORCA_BASE/'01_Fingers'
data=json.load(open(CODE/'interfaces.json'));r=ET.parse(P/'orcahand_right.urdf').getroot()
off=np.array([-5,-1.8770780631086805,49.500000670552255])
def transform(origin):
 a=np.eye(4);a[:3,:3]=Rotation.from_euler('xyz',[float(x) for x in origin.get('rpy','0 0 0').split()]).as_matrix();a[:3,3]=np.array([float(x) for x in origin.get('xyz','0 0 0').split()])*1000;return a
def manifold(mesh):
 # Remove only zero-volume duplicate pairs, as required by the source T-TP STL.
 _,inv,c=np.unique(np.sort(mesh.faces,axis=1),axis=0,return_inverse=True,return_counts=True)
 mesh.update_faces(c[inv]==1);mesh.remove_unreferenced_vertices()
 a=MF.Manifold(MF.Mesh(vert_properties=np.asarray(mesh.vertices,np.float32),tri_verts=np.asarray(mesh.faces,np.uint32)))
 if a.status()!=MF.Error.NoError:raise RuntimeError(str(a.status()))
 return a
palm=manifold(trimesh.load(P/'palm_final.stl'));out={}
for name in ['index','middle','ring','pinky']:
 f=data[name];c=np.array(f['neutral_c']);u=np.array(f['u']);candidates=[]
 for j in r.findall('joint'):
  if j.find('parent').get('link').startswith('R-Carpals') and not j.find('child').get('link').startswith('T-TP'):
   a=transform(j.find('origin'));a[:3,3]-=off;candidates.append((np.linalg.norm(a[:3,3]-(c-u*2.15)),j,a))
 _,ap,AP=min(candidates,key=lambda x:x[0]);apchild=ap.find('child').get('link')
 pp=next(j for j in r.findall('joint') if j.find('parent').get('link')==apchild)
 ppchild=pp.find('child').get('link');pplink=r.find("link[@name='%s']"%ppchild)
 meshname=pplink.find('visual/geometry/mesh').get('filename').split('/')[-1]
 PP=transform(pp.find('origin'));V=transform(pplink.find('visual/origin'))
 axis=np.array([float(x) for x in pp.find('axis').get('xyz').split()]);part=manifold(trimesh.load(D/meshname))
 lim={'index':[-30,0,25],'middle':[-27,0,27],'ring':[-27,0,27],'pinky':[-30,0,30]}[name]
 rows=[]
 for abd in lim:
  Q=Rotation.from_rotvec(np.deg2rad(abd)*u).as_matrix();A=AP.copy();A[:3,:3]=Q@AP[:3,:3];A[:3,3]=c+Q@(AP[:3,3]-c)
  for flex in [-25,0,30,60,100]:
   R=np.eye(4);R[:3,:3]=Rotation.from_rotvec(np.deg2rad(flex)*axis).as_matrix();T=A@PP@R@V
   inter=MF.Manifold.batch_boolean([palm,part.transform(T[:3])],MF.OpType.Intersect);rows.append([abd,flex,float(inter.volume())])
 out[name]={'poses':len(rows),'mesh':meshname,'max_intersection_mm3':max(x[2] for x in rows),'contacts':[x for x in rows if x[2]>1e-5]}
 print(name,out[name],flush=True);json.dump(out,open(P/'pp_results.json','w'),indent=2)
