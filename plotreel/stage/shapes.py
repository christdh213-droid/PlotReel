"""Building blocks: boxes, balls, discs, lights and materials. Fronts face -y, up is +z."""
import math
from math import sin, cos, pi, radians as rad
import bpy
import bmesh
from mathutils import Vector

INK = '080611'
DETAIL = 1          # steps per rounded corner. 4 looks the same in a video and triples the triangles

def reset():
    global coll, materials, meshes
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coll = bpy.data.collections.new("Stage")
    bpy.context.scene.collection.children.link(coll)
    materials, meshes = {}, {}

def rgb(color):
    if not isinstance(color, str):
        return color
    return tuple((int(color[i:i+2],16)/255)**2.2 for i in (0,2,4))

def mat(color, glow=0):
    if isinstance(color, bpy.types.Material):
        return color
    k = (color,glow)
    if k in materials:
        return materials[k]
    m = materials[k] = bpy.data.materials.new(str(color)+"-"+str(glow))
    m.use_nodes = True
    shader = m.node_tree.nodes.get("Principled BSDF")
    m.diffuse_color = (*rgb(color),1)
    shader.inputs["Base Color"].default_value = m.diffuse_color
    shader.inputs["Roughness"].default_value = .52
    shader.inputs["Specular IOR Level"].default_value = .22
    if glow:
        shader.inputs["Emission Color"].default_value = m.diffuse_color
        shader.inputs["Emission Strength"].default_value = glow
        m.cycles.emission_sampling = 'NONE'
    return m

def mesh(name, vs, faces, color, parent=None, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vs, [], faces)
    data.update()
    data.materials.append(mat(color))
    if smooth:
        data.polygons.foreach_set('use_smooth', [True] * len(data.polygons))
    return obj(name, data, (0, 0, 0), parent)

def obj(name, data, pos, parent=None, rot=(0,0,0)):
    o = bpy.data.objects.new(name,data)
    coll.objects.link(o)
    o.parent = parent
    o.location = pos
    o.rotation_euler = tuple(map(rad,rot))
    if data is None:
        o.empty_display_size = .1
        o.empty_display_type = 'PLAIN_AXES'
    return o

def pivot(name, pos=(0,0,0), parent=None, rot=(0,0,0)):
    return obj(name,None,pos,parent,rot)

def shape(name, kind, pos, size, color, bevel, parent, rot, glow):
    m = mat(color,glow)
    k = (kind,tuple(size),bevel,m.name)
    if k not in meshes:
        bm = bmesh.new()
        if kind == "box":
            bmesh.ops.create_cube(bm,size=1)
        elif kind == "ball":
            bmesh.ops.create_uvsphere(bm,u_segments=32,v_segments=20,radius=.5)
        else:
            bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=kind,
                                  radius1=.5,radius2=.5,depth=1)
        bmesh.ops.scale(bm,vec=Vector(size),verts=list(bm.verts))
        bevel = min(bevel,min(size)*.49)
        if bevel:
            bmesh.ops.bevel(bm,geom=list(bm.edges),offset=bevel,segments=DETAIL,affect='EDGES',
                            profile=.5,clamp_overlap=True)
        for f in bm.faces:
            f.smooth = kind == "ball" or (kind != "box" and len(f.verts) <= 4)
        mesh = meshes[k] = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(m)
    return obj(name,meshes[k],pos,parent,rot)

def box(name,pos,size,color,b=.03,p=None,r=(0,0,0),g=0):
    return shape(name,'box',pos,size,color,b,p,r,g)

def ball(name,pos,size,color,p=None,g=0,r=(0,0,0)):
    return shape(name,'ball',pos,size,color,0,p,r,g)

def disc(name,pos,d,thick,color,p=None,g=0,r=(90,0,0),n=32):
    return shape(name,n,pos,(d,d,thick),color,0,p,r,g)

def star(name,pos,radius,color,p=None,g=0,points=5):
    verts = []
    for i in range(points*2):
        angle = i*pi/points
        length = radius*(.46 if i%2 else 1)
        verts.append((length*sin(angle),0,length*cos(angle)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],[list(range(len(verts)))])
    mesh.materials.append(mat(color,g))
    return obj(name,mesh,pos,p)

def beam(name,a,b,width,color,p=None,g=0):
    delta = Vector(b)-Vector(a)
    o = box(name,(Vector(a)+Vector(b))/2,(width,width,delta.length+width*.35),color,width*.45,p,g=g)
    o.rotation_euler = delta.to_track_quat("Z","Y").to_euler()
    return o

def light(name,pos,color,power,size=1,target=None,p=None):
    data = bpy.data.lights.new(name,'AREA' if target is not None else 'POINT')
    data.energy, data.color = power, rgb(color)
    if target is not None:
        data.shape, data.size = 'DISK', size
    else:
        data.shadow_soft_size = size
    o = obj(name,data,pos,p)
    if target is not None:
        o.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat("-Z","Y").to_euler()
    return o
