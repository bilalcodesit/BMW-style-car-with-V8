import bpy, math, os
from mathutils import Vector
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name,color=(.8,.8,.8),rough=.4,metal=0.,emit=None,strength=0.,coat=0.,trans=0.,ior=1.45,alpha=1.):
    m=bpy.data.materials.get(name)
    if m: return m
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    def s(k,v):
        if k in b.inputs: b.inputs[k].default_value=v
    s('Base Color',(*color,1)); s('Roughness',rough); s('Metallic',metal); s('Coat Weight',coat); s('Coat Roughness',.03)
    s('Transmission Weight',trans); s('IOR',ior); s('Alpha',alpha)
    if emit: s('Emission Color',(*emit,1)); s('Emission Strength',strength)
    return m
def mesh(name,verts,faces,material=None,smooth=True):
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts],[],[tuple(f) for f in faces]); me.update()
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o)
    if material: me.materials.append(material)
    if smooth:
        for p in me.polygons: p.use_smooth=True
    return o
def box(name,size,loc=(0,0,0),rot=(0,0,0),material=None,bevel=.004,segments=3):
    x,y,z=[s/2 for s in size]
    v=[(a*x,b*y,c*z) for a in(-1,1) for b in(-1,1) for c in(-1,1)]
    f=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    o=mesh(name,v,f,material,False); o.location=loc; o.rotation_euler=rot
    if bevel:
        m=o.modifiers.new('bev','BEVEL'); m.width=bevel; m.segments=segments
    return o
def lathe(name,profile,material=None,seg=96,axis='Y'):
    """profile: list of (radius, along_axis). Closed ends if radius 0."""
    n=len(profile); v=[];f=[]
    for i in range(seg):
        a=2*math.pi*i/seg; c,s=math.cos(a),math.sin(a)
        for r,h in profile:
            v.append({'Y':(r*c,h,r*s),'X':(h,r*c,r*s),'Z':(r*c,r*s,h)}[axis])
    for i in range(seg):
        for j in range(n-1):
            a=i*n+j;b=((i+1)%seg)*n+j; f.append((a,a+1,b+1,b))
    return mesh(name,v,f,material)
def tube(name,pts,radius,material=None,cyclic=False,res=6):
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='3D'; c.bevel_depth=radius; c.bevel_resolution=res; c.use_fill_caps=True
    s=c.splines.new('POLY'); s.points.add(len(pts)-1)
    for p,q in zip(s.points,pts): p.co=(*q,1)
    s.use_cyclic_u=cyclic
    if material: c.materials.append(material)
    o=bpy.data.objects.new(name,c); bpy.context.scene.collection.objects.link(o); return o
def look(o,target):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def area(loc,target,size,energy,color=(1,1,1),size_y=None):
    d=bpy.data.lights.new('area','AREA'); d.energy=energy; d.color=color; d.size=size
    if size_y: d.shape='RECTANGLE'; d.size_y=size_y
    o=bpy.data.objects.new('area',d); o.location=loc; bpy.context.scene.collection.objects.link(o); look(o,target); return o
def camera(loc,target,lens=60):
    c=bpy.data.objects.new('Cam',bpy.data.cameras.new('Cam')); c.location=loc; c.data.lens=lens; bpy.context.scene.collection.objects.link(c)
    look(c,target); bpy.context.scene.camera=c; return c
def render(path,w,h,samples):
    s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.samples=samples; s.cycles.use_denoising=True
    s.render.resolution_x=w; s.render.resolution_y=h; s.render.filepath=path; s.view_settings.view_transform='AgX'
    bpy.ops.render.render(write_still=True)
