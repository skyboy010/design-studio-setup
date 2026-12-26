# BOXES and SOURCE_SHA256 are supplied by prepare_pair.py, not executed from the manifest.
from pathlib import Path
import bpy,json,math
from mathutils import Vector
dst=Path(STUDIO_DIR)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS'
s['layout_sha256']=SOURCE_SHA256
def color(c):
    def linear(v):
        a=int(v,16)/255
        return a/12.92 if a<=.04045 else ((a+.055)/1.055)**2.4
    return [linear(c[i:i+2]) for i in (1,3,5)]+[1]
mats={}
def surface(key):
    if key not in mats:
        m=bpy.data.materials.new('Finish '+key);m.diffuse_color=color(key);m.use_nodes=True
        shader=m.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=m.diffuse_color
        shader.inputs['Roughness'].default_value=.43;mats[key]=m
    return mats[key]
lo=Vector([min(b['origin'][i] for b in BOXES)*.001 for i in range(3)])
hi=Vector([max(b['origin'][i]+b['size'][i] for b in BOXES)*.001 for i in range(3)])
focus=(hi+lo)*.5
dim=hi-lo
span=max(dim.x,dim.y,dim.z*1.6)
layout=bpy.data.collections.new('01_Layout_mm');s.collection.children.link(layout)
for b in BOXES:
    size=Vector(b['size'])*.001
    center=Vector(b['origin'])*.001+size*.5
    bpy.ops.mesh.primitive_cube_add(size=1,location=center)
    o=bpy.context.object;o.dimensions=size;o.name=b['name'];o['source_name']=b['name']
    o['size_mm']=b['size'];o['origin_mm']=b['origin']
    for c in list(o.users_collection):c.objects.unlink(o)
    layout.objects.link(o)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(surface(b['color']))
    bevel=o.modifiers.new('Micro bevel','BEVEL');bevel.width=min(.007,min(size)*.05);bevel.segments=3
    if max(abs(o.dimensions[i]-size[i]) for i in range(3))>max(.00001,span*1e-6):raise ValueError('Scale mismatch')
bpy.ops.mesh.primitive_plane_add(size=span*30,location=(focus.x,focus.y,lo.z-.002))
floor=bpy.context.object;floor.name='00_Preview_Surface';floor.data.materials.append(surface('#AEB6BA'))
def aim(o):o.rotation_euler=(focus-o.location).to_track_quat('-Z','Y').to_euler()
for name,offset,factor,size,col in [('Softbox',(-.48,-.72,1.12),38,.82,(1,.88,.74)),('Bounce',(.92,-.2,.62),18,.74,(.8,.91,1)),('Horizon',(.3,1,1.35),42,.86,(1,.91,.77))]:
    bpy.ops.object.light_add(type='AREA',location=focus+Vector(offset)*span)
    l=bpy.context.object;l.name=name;l.data.shape='DISK';l.data.size=span*size;l.data.energy=span*span*factor;l.data.color=col;aim(l)
bpy.ops.object.light_add(type='SUN',location=focus+Vector((-1,-.7,1.5))*span)
sun=bpy.context.object;sun.data.energy=1.35;sun.data.angle=.13;aim(sun)
s.render.resolution_x=1080;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=True;s.cycles.max_bounces=4
bpy.ops.object.camera_add(location=focus+Vector((.75,-1.46,.82))*span)
cam=bpy.context.object;cam.name='Review_Camera';s.camera=cam;cam.data.type='ORTHO';aim(cam)
# Project the bounding box to find the framing for this aspect ratio.
inv=cam.rotation_euler.to_matrix().transposed()
pts=[inv@(Vector((x,y,z))-focus) for x in (lo.x,hi.x) for y in (lo.y,hi.y) for z in (lo.z,hi.z)]
cam.data.ortho_scale=2.28*max(max(abs(t.x),abs(t.y)*1.5) for t in pts)
cam.data.clip_start=min(.01,span*.001);cam.data.clip_end=max(100,span*20)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
s.render.filepath='//preview.png'
bpy.ops.wm.save_as_mainfile(filepath=str(dst/'Layout.blend'))
s.render.filepath=str(dst/'preview.png');bpy.ops.render.render(write_still=True)
(dst/'dimensions.json').write_text(json.dumps(dict(source_sha256=SOURCE_SHA256,parts=len(layout.objects),
    size_mm=[round(float(x)*1000,3) for x in dim]),indent=2),encoding='utf-8')
