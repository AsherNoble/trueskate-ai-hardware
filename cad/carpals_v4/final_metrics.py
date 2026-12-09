"""Independent mesh checks and metrics for the actual native Fusion splines."""
from pathlib import Path
from carpals_v4_paths import CODE, RUN, REFERENCE, ORCA_BASE
import json,numpy as np,trimesh,manifold3d as MF
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from scipy.ndimage import distance_transform_edt
from scipy.interpolate import RegularGridInterpolator
P=RUN;D=REFERENCE
curves=json.load(open(P/'native_curve_samples.json'));interfaces=json.load(open(CODE/'interfaces.json'));chains=json.load(open(D/'chains2.json'))
mesh=trimesh.load(P/'palm_final.stl');print('Final mesh',len(mesh.faces),'watertight',mesh.is_watertight,flush=True)
paths=[];arc=[];offsets=[];masked=[];sampled=[]
for i in range(32):
 q=np.array(curves[str(i)]['points']);s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))];port=np.array(chains[i][-1]);o=s[np.linalg.norm(q-port,axis=1).argmin()]
 paths.append(q);arc.append(s);offsets.append(o);masked.append(q[s>o+4])
 t=np.arange(0,s[-1],.8);sampled.append(np.array([np.interp(t,s,q[:,k]) for k in range(3)]).T)
query=np.concatenate(sampled);inside=np.concatenate([mesh.contains(q) for q in np.array_split(query,max(1,len(query)//48))])
print('Independent mesh centreline queries',len(query),'blocked',int(inside.sum()),flush=True)
best=(float('inf'),None)
for i,q in enumerate(masked):
 other=np.concatenate([a for j,a in enumerate(masked) if j!=i]);owners=np.concatenate([np.full(len(a),j) for j,a in enumerate(masked) if j!=i]);dd,jj=cKDTree(other).query(q);k=dd.argmin()
 if dd[k]<best[0]:best=(float(dd[k]),{'channels':[i,int(owners[jj[k]])],'point_mm':q[k].tolist(),'other_mm':other[jj[k]].tolist()})
print('Native curve spacing',best,flush=True)
def manifold(m):
 out=MF.Manifold(MF.Mesh(vert_properties=np.asarray(m.vertices,np.float32),tri_verts=np.asarray(m.faces,np.uint32)))
 if out.status()!=MF.Error.NoError:raise RuntimeError(str(out.status()))
 return out
blank=manifold(trimesh.load(P/'palm_unbored_pre_fork.stl'))
for angle in [26,27]:
 f=interfaces['ring_fork_relief_%d'%angle];R=Rotation.from_euler('xyz',f['euler_xyz_deg'],degrees=True).as_matrix();c=np.array(f['c'])
 for a,b in [(-9,-4.2),(4.2,9)]:
  cy=trimesh.creation.cylinder(radius=10.1,height=b-a,sections=128);T=np.eye(4);T[:3,:3]=R;T[:3,3]=c+R@np.array([0,0,(a+b)/2]);cy.apply_transform(T)
  blank=MF.Manifold.batch_boolean([blank,manifold(cy)],MF.OpType.Subtract)
b=blank.to_mesh();unbored=trimesh.Trimesh(np.asarray(b.vert_properties)[:,:3],np.asarray(b.tri_verts),process=False);unbored.export(P/'palm_unbored_final.stl')
print('Unbored reference',len(unbored.faces),unbored.is_watertight,flush=True)
v=unbored.voxelized(.5).fill();mask=np.pad(v.matrix,3);origin=v.transform[:3,3]-1.5
g=(distance_transform_edt(mask,sampling=.5)-distance_transform_edt(~mask,sampling=.5)).astype(np.float32)
np.savez_compressed(P/'final_sdf.npz',G=g,origin=origin,pitch=.5)
axes=[origin[k]+np.arange(g.shape[k])*.5 for k in range(3)];sdf=RegularGridInterpolator(axes,g,bounds_error=False,fill_value=-20)
wallrows=[]
for i,q in enumerate(paths):
 use=(arc[i]>offsets[i]+6)&(q[:,2]>-58.5);p=q[use];est=sdf(p);candidates=p[est<2.7]
 if not len(candidates):candidates=p[np.argsort(est)[:30]]
 values=np.concatenate([trimesh.proximity.signed_distance(unbored,a) for a in np.array_split(candidates,max(1,len(candidates)//80))]);j=values.argmin()
 row={'channel':i,'minimum_surface_clearance_mm':float(values[j]),'point_mm':candidates[j].tolist()};wallrows.append(row);print('Wall',i,round(float(values[j]),4),flush=True)
nativeflags=json.load(open(P/'passage_audit.json'));flagpoints=[p for r in nativeflags.values() for p in r.get('blocked_points',[])]
resolved=[]
for p in flagpoints:
 q=np.array([p]);resolved.append({'point_mm':p,'mesh_inside':bool(mesh.contains(q)[0]),'mesh_signed_distance_mm':float(trimesh.proximity.signed_distance(mesh,q)[0])})
summary={'mesh_watertight':mesh.is_watertight,'mesh_winding_consistent':mesh.is_winding_consistent,'mesh_faces':len(mesh.faces),'mesh_centreline_queries':len(query),'mesh_blocked_queries':int(inside.sum()),'thumb_min_radius_mm':min(curves[str(i)]['min_radius_mm'] for i in range(8)),'finger_min_radius_mm':min(curves[str(i)]['min_radius_mm'] for i in range(8,32)),'max_outlet_angle_from_vertical_deg':max(r['outlet_angle_from_vertical_deg'] for r in curves.values()),'minimum_spacing_mm':best[0],'spacing_location':best[1],'surface_clearance_exclusions':'First 6 mm from each joint outlet and final 3.5 mm above neck face excluded; these are intentional openings.','minimum_surface_clearance_mm':min(r['minimum_surface_clearance_mm'] for r in wallrows),'wall_by_channel':wallrows,'native_classifier_flags_independently_checked':resolved}
json.dump(summary,open(P/'final_metrics.json','w'),indent=2)
print('SUMMARY',json.dumps({k:v for k,v in summary.items() if k not in ['wall_by_channel','spacing_location']}),flush=True)
