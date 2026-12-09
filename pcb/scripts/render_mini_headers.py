"""Deterministic Blender model from verified Mini drill/outline geometry.
Run: Blender --background --python /absolute/path/render_mini_headers.py
Connector envelopes/seating heights and component bodies are illustrative.
"""
import bpy, json, math
import sys
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'renders/mini-headers'; OUT.mkdir(parents=True,exist_ok=True)
G=json.loads((ROOT/'sources/mini-geometry.json').read_text())
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def mat(name,c,metal=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=.32
 return m
blue=mat('Mini solder mask',(.018,.08,.24));green=mat('Carrier solder mask',(.025,.19,.10));black=mat('Header plastic',(.018,.022,.03));gold=mat('Gold contacts',(.65,.40,.08),.8);silver=mat('Solder',(.65,.68,.72),.8);beige=mat('Capacitor ceramic',(.55,.37,.18));white=mat('Markings',(.85,.9,.95))
module=[];carrier=[]
def finish(o,name,m,group):
 o.name=name;o.data.materials.append(m);group.append(o);return o
def box(name,p,sz,m,group=module):
 bpy.ops.mesh.primitive_cube_add(size=1,location=p);o=bpy.context.object;o.dimensions=sz;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 finish(o,name,m,group);b=o.modifiers.new('Edges','BEVEL');b.width=.06;b.segments=2;return o
def cyl(name,p,r,h,m,group=module):
 bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=r,depth=h,location=p);return finish(bpy.context.object,name,m,group)
def ring(name,x,y,z,outer,inner,h,m,group=module):
 n=32;v=[(x+r*math.cos(i*2*math.pi/n),y+r*math.sin(i*2*math.pi/n),zz) for zz in (z-h/2,z+h/2) for r in (outer,inner) for i in range(n)]
 f=[]
 for i in range(n):
  j=(i+1)%n
  f += [(i,j,n+j,n+i),(2*n+i,3*n+i,3*n+j,2*n+j),(i,2*n+i,2*n+j,j),(n+i,n+j,3*n+j,3*n+i)]
 mesh=bpy.data.meshes.new(name);mesh.from_pydata(v,[],f);mesh.update();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);return finish(o,name,m,group)
# Exact tagged outline, including corner ears. Boolean drills make actual holes.
poly=G['outline_polygon'][:-1];n=len(poly)
verts=[(x,y,z) for z in (0,1.6) for x,y in poly]
faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
mesh=bpy.data.meshes.new('Tagged Mini outline');mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new('Mini PCB',mesh);bpy.context.collection.objects.link(o);finish(o,'Mini PCB',blue,module)
contacts=[(group,p) for group,ps in G['connectors'].items() for p in ps]
assert len(contacts)==15
def hole(obj,x,y,r):
 cutter=cyl('drill tool',(x,y,.8),r,4,black,[]);bpy.context.view_layer.objects.active=obj
 mod=obj.modifiers.new('Plated drill','BOOLEAN');mod.object=cutter;mod.operation='DIFFERENCE';bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(cutter,do_unlink=True)
for group,p in contacts:
 x,y=p['x_mm'],p['y_mm'];hole(o,x,y,p['drill_mm']/2)
 ring(group+' land',x,y,1.61,.86,p['drill_mm']/2,.08,gold)
 ring(group+' underside land',x,y,-.02,.86,p['drill_mm']/2,.08,gold)
 # Pins run through board with short solder tail above and long mating end below.
 if group=='power':cyl('Power male '+p['pin'],(x,y,-1.7),.32,7.4,gold)
 else:box(group+' male '+p['pin'],(x,y,-1.7),(.64,.64,7.4),gold)
 ring('Solder fillet '+group+p['pin'],x,y,1.72,.72,.32,.22,silver)
 if group!='power':box('Male header spacer '+group+p['pin'],(x,y,-1.25),(2.50,2.50,2.5),black)
 else:cyl('Power pin shoulder '+p['pin'],(x,y,-.45),.58,.9,black)
# Four mounting holes use the native footprint NPTH coordinates extracted below.
sys.path.insert(0,str(ROOT/'scripts'))
from extract_mini import drills
mounts=[(d['x_mm'],d['y_mm'],d['drill_mm']/2) for d in drills() if d['tool']=='T05']
assert len(mounts)==4
for x,y,r in mounts:hole(o,x,y,r)
# Representative top components, not claimed as a manufacturer CAD model.
box('DRV8313 package',(6,8.2,2.2),(6,7,1.1),black)
for x in (2.6,9.4):
 for j in range(14):box('IC lead',(x,5.05+j*.48,1.8),(.8,.26,.22),silver)
cyl('Electrolytic body',(14,13,4.1),2.8,5,black);cyl('Electrolytic lid',(14,13,6.64),2.72,.10,silver)
box('Regulator',(14,3,2.2),(3,3,1.1),black)
for j in range(5):box('SMD passive',(2+j*2.1,13.4,1.95),(1.2,.7,.6),beige)
# Carrier patch: same local axes and exact 15 socket centres.
box('Carrier crop',(7,8,-10.8),(42,34,1.6),green,carrier)
for group,p in contacts:
 x,y=p['x_mm'],p['y_mm']
 if group=='power':ring('Individual power receptacle '+p['pin'],x,y,-6.25,1,.37,7.5,gold,carrier)
 else:
  # Four walls form an actual open square socket, one cell per contact.
  for dx in (-.91,.91):box('Socket wall',(x+dx,y,-6.25),(.68,2.5,7.5),black,carrier)
  for dy in (-.91,.91):box('Socket wall',(x,y+dy,-6.25),(1.14,.68,7.5),black,carrier)
  ring('Socket contact',x,y,-3.0,.55,.36,.3,gold,carrier)
 box('Socket solder tail',(x,y,-10.9),(.64,.64,3),silver,carrier)
 ring('Carrier solder joint',x,y,-11.65,.83,.32,.28,silver,carrier)
 ring('Carrier land',x,y,-9.96,1,.5,.1,gold,carrier)

scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=True
scene.render.resolution_x=1500;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.world.color=(.65,.65,.65);scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False
scene.view_settings.view_transform='AgX'
for name,p,power,size in [('Key',(-25,-35,65),100000,45),('Fill',(40,25,35),60000,35),('Bottom',(0,0,-40),30000,30)]:
 bpy.ops.object.light_add(type='AREA',location=p);l=bpy.context.object;l.name=name;l.data.energy=power;l.data.shape='DISK';l.data.size=size
 l.rotation_euler=(Vector((7,8,0))-l.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.lens=50
views=[('01-component-perspective',(42,-46,43),(7,8,0),43,False,0),('02-underside',(-34,-38,-43),(7,8,-1),43,False,0),('03-side-profile',(43,-48,6),(7,8,-.5),43,False,0),('04-exploded',(43,-48,39),(7,8,0),53,True,12),('05-seated',(43,-48,24),(7,8,-5),53,True,0)]
projections={}
for name,pos,target,scale,show_carrier,lift in views:
 for ob in carrier:ob.hide_render=not show_carrier
 for ob in module:ob.location.z+=lift
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
 bpy.context.view_layer.update()
 points={'control':(5.08,1.27,-1.25+lift),'phase':(6.096,17.653,-1.25+lift),'power':(17.399,6.2865,-1+lift),'solder':(0,0,1.85+lift),'carrier':(-9,10,-10),'female':(5.08,1.27,-3),'bottom':(0,0,-11.65)}
 projections[name]={k:[world_to_camera_view(scene,cam,Vector(p)).x*1500,(1-world_to_camera_view(scene,cam,Vector(p)).y)*1200]for k,p in points.items()}
 scene.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
 for ob in module:ob.location.z-=lift
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'mini-headers.blend'))
(OUT/'projections.json').write_text(json.dumps(projections,indent=2))
(OUT/'provenance.json').write_text(json.dumps({'renderer':'Blender Cycles CPU, 24 samples, deterministic meshes','geometry_source':'pcb/sources/mini-geometry.json; native footprint mounting drills','contacts':15,'control':10,'phase':3,'power':2,'power_pitch_mm':G['power_pitch_mm'],'limitations':['Component package bodies/positions simplified','Connector bodies and seated height illustrative; final mating parts not yet selected','Carrier shown as cropped substrate with exact socket contact centres, not full copper model']},indent=2))
