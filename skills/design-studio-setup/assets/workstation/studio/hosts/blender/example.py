"""An editable gallery, metre units. Re-run in a new job to vary the bay count."""
import bpy, math
from mathutils import Vector
from pathlib import Path
s=bpy.context.scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
s.unit_settings.system='METRIC'
s.render.engine='CYCLES'
s.cycles.samples=12
s.cycles.max_bounces=4
s.cycles.use_denoising=True
s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=960,540,100
s.render.fps=24
s.frame_start,s.frame_end=1,96
dst=Path(STUDIO_DIR)
def collection(name):
    c=bpy.data.collections.new(name); s.collection.children.link(c); return c
arch=collection('01_Architecture')
art=collection('02_Kinetic_Sculpture')
rig=collection('03_Softboxes_Camera')
def assign(o,name,c,mat=None):
    o.name=name
    for old in list(o.users_collection): old.objects.unlink(o)
    c.objects.link(o)
    if mat:o.data.materials.append(mat)
    return o
def matte(name,rgb,metal=0,rough=.48):
    m=bpy.data.materials.new(name); m.diffuse_color=(*rgb,1); m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    for key,v in [('Base Color',m.diffuse_color),('Metallic',metal),('Roughness',rough)]:bs.inputs[key].default_value=v
    return m
sand=matte('Limestone',(.64,.52,.39))
slate=matte('Ink ceramic',(.022,.041,.051),.12,.34)
brass=matte('Brushed champagne',(.73,.34,.095),.86,.23)
clay=matte('Oxide',(.45,.11,.048),0,.67)
white=matte('Ivory',(.85,.77,.64))
def edge(o,w):
    mod=o.modifiers.new('Edge highlight','BEVEL');mod.width=w;mod.segments=3
def box(label,loc,size,mat,bevel=.025):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=assign(bpy.context.object,label,arch,mat);o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    edge(o,bevel)
    return o
def disc(name,r,z,h,mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=r,depth=h,location=(0,0,z))
    o=assign(bpy.context.object,name,arch,mat);edge(o,.022);return o
box('Floor',(0,0,-.12),(80,80,.24),sand)
box('Gallery wall',(0,4.3,4),(36,.32,8),white)
box('Return wall',(-6,1.7,4),(.25,8,8),clay)
box('Rust plane',(-2.85,3.77,2.4),(5.6,.3,4.8),clay)
# Shared mesh for the screen; one edit changes all fins.
fin=box('Screen_01',(.5,3.4,2.6),(.115,.56,5.2),sand,.012)
for i in range(1,28):
    o=fin.copy(); arch.objects.link(o);o.location.x+=i*.275;o.rotation_euler.z=.45
disc('Step 01',2.5,.07,.14,white);disc('Step 02',2.16,.207,.14,white)
disc('Shadow gap',.86,.32,.09,brass);disc('Plinth',.81,.72,.76,slate)
disc('Crown',.83,1.106,.025,brass)
bpy.ops.object.empty_add(type='PLAIN_AXES',location=(0,0,2.18))
pivot=assign(bpy.context.object,'ORBIT_Control',art)
for i,(r,t,rx,ry,rz,m) in enumerate([(.995,.092,1.43,.23,.04,brass),(.805,.066,1.14,-.3,-.79,brass),(.64,.056,1.76,.1,.92,slate)]):
    bpy.ops.mesh.primitive_torus_add(major_segments=112,minor_segments=32,major_radius=r,minor_radius=t)
    o=assign(bpy.context.object,'Orbit_%02d'%i,art,m);o.parent=pivot;o.rotation_euler=(rx,ry,rz);bpy.ops.object.shade_smooth()
bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=.31)
o=assign(bpy.context.object,'Pearl',art,white);o.parent=pivot;bpy.ops.object.shade_smooth()
for f,angle in [(1,-.55),(48,.10),(96,1.2)]:
    pivot.rotation_euler.z=angle;pivot.keyframe_insert(data_path='rotation_euler',frame=f)
def aim(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def light(name,pos,watts,width,target,color):
    bpy.ops.object.light_add(type='AREA',location=pos);o=assign(bpy.context.object,name,rig)
    o.data.energy=watts;o.data.shape='DISK';o.data.size=width;o.data.color=color;aim(o,target)
light('Skylight',(-3.8,-3,6.8),950,4,(0,0,1),(1,.91,.76))
light('Cool fill',(4.5,-1,4),440,3.5,(0,0,1.4),(.74,.84,1))
light('Rim',(-1,2.9,4.6),680,2,(0,0,2),(1,.82,.58))
bpy.ops.object.light_add(type='SUN',location=(6,-5,7))
sun=assign(bpy.context.object,'Late afternoon',rig);sun.data.energy=2.1;sun.data.angle=.055;aim(sun,(0,0,0))
s.world.color=(.14,.16,.2)
bpy.ops.object.camera_add();cam=assign(bpy.context.object,'Hero_52mm',rig);s.camera=cam;cam.data.lens=52
for f,x,y,z in [(1,4.1,-10.9,3.8),(48,2.25,-10.1,3.2),(96,.15,-9.45,2.8)]:
    cam.location=(x,y,z);aim(cam,(0,0,1.7))
    for prop in ('location','rotation_euler'):cam.keyframe_insert(data_path=prop,frame=f)
s.frame_set(48)
s.render.image_settings.file_format='PNG'
s.render.filepath='//frames/hero_'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
bpy.ops.wm.save_as_mainfile(filepath=str(dst/'Orbit.blend'))
s.render.filepath=str(dst/'preview.png')
bpy.ops.render.render(write_still=True)
