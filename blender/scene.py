import sys,importlib,math,time; sys.path.insert(0,'/home/claude/car')
import bpy,numpy as np; from common import *; import body,paint
from mathutils import Vector
VIEWS={'hero':((8.6,-6.0,2.0),(.05,0,.62),80),'front':((11,0,.95),(0,0,.66),95),'rear':((-11,0,1.15),(0,0,.74),95),'side':((0,-13,1.0),(0,0,.66),95),'rear34':((-8.6,-5.8,2.3),(-.05,0,.64),80),'top':((0,-.01,15),(0,0,0),100)}
def placed(objs,M):
    """parent roots to an empty with matrix"""
    e=bpy.data.objects.new('hold',None);bpy.context.scene.collection.objects.link(e)
    for o in objs:
        if o.parent is None: o.parent=e
    e.matrix_world=M;return e
def part(name):
    try: return list(importlib.import_module('parts.'+name).build())
    except Exception as ex: print('PART FAIL',name,repr(ex)); return []
def build(wrap=None,wheel='wheel_a',parts=True,color=(.85,.86,.88)):
    from mathutils import Matrix
    b,Q,F,hole=body.body_mesh();body.uv(b);m,_=paint.paint(wrap,color);b.data.materials.append(m)
    c=body.cabin_mesh();body.uv(c);c.data.materials.append(paint.cabinmat(wrap,color))
    dark=mat('dark',(.01,.01,.011),.8)
    from mathutils.bvhtree import BVHTree
    T=BVHTree.FromPolygons([tuple(q) for q in Q],F)
    def rx(y,z,s):
        h=T.ray_cast(Vector((4*s,min(abs(y),.86),z)),Vector((-s,0,0)))[0]; return h.x if h else 0
    def rz(x,y): return T.ray_cast(Vector((x,y,3)),Vector((0,0,-1)))[0].z
    def ry(x,z): return T.ray_cast(Vector((x,3,z)),Vector((0,-1,0)))[0].y
    ss=lambda a,b,v:(lambda t:t*t*(3-2*t))(min(1,max(0,(v-a)/(b-a))))
    def warp(objs,f):
        bpy.context.view_layer.update()
        for o in objs:
            if o.type=='MESH' and len(o.data.vertices):
                M=o.matrix_world.copy();I=M.inverted()
                for v in o.data.vertices: v.co=I@Vector(f(*(M@v.co)))
                o.data.update()
    FA,RA=body.FA,body.RA
    for ax in(FA,RA):
        for s in(1,-1):
            l=lathe('liner',[(0,s*.50),(.40,s*.50),(.40,s*.86)],dark); l.location=(ax,0,.34)
    box('floor',(3.7,1.5,.02),(0,0,.15),material=dark)
    # dark recess behind lamp and vents: inner copy of the nose
    ay=np.abs(Q[:,1]);keep=(Q[:,0]>.95)&(ay<.95)
    n=np.array([v.normal[:] for v in b.data.vertices]);In=Q-n*.10
    near=np.zeros(len(Q),bool);near[(Q[:,0]>1.55)&(Q[:,2]>.60)]=1
    fs=[f for f in F if all(near[i] for i in f)]; ids=sorted({i for f in fs for i in f}); m2={i:k for k,i in enumerate(ids)}
    mesh('recess',In[ids],[tuple(m2[i] for i in f) for f in fs],dark)
    if parts:
        dx=-.17
        warp(part('taillight'),lambda x,y,z:(x+rx(y,.81,-1)-(-2.20+.28*y*y)+.022,y*.92,z))
        warp(part('intake'),lambda x,y,z:(x+rx(y*(.93 if abs(y)>.6 else 1),.38,1)-(2.12-.22*y*y)-.045,y*(.93 if abs(y)>.6 else .97),z))
        warp(part('diffuser'),lambda x,y,z:(x+rx(y*.94,.40,-1)+2.24-.05,y*.94,z-.01))
        def aero(x,y,z):
            s=1 if y>0 else -1;a=abs(y)
            if x>1.7 and z>.3: return (x-.10,s*(a-.885+ry(min(1.99,x-.10),z)),z)
            if x<1.0: return (x,s*(ry(x,.22)-.012+(a-.86)*.95),z)
            return x,y*.98,z
        ao=part('aero')
        for o in [o for o in ao if 'canard' in o.name]: ao.remove(o);bpy.data.objects.remove(o)
        warp(ao,aero)
        mz=rz(.30,.775)-.918
        warp(part('mirrors'),lambda x,y,z:(x-.25,y-(.025 if y>0 else -.025),z+mz))
        wz=rz(-1.98,.42)-.98
        warp(part('wing'),lambda x,y,z:(x-.03,y,wz+(.98+(z-.98)*.72 if z<1.36 else z-.106)))
        for n_ in('seats','dash','steering'):
            for o in part(n_):
                if o.parent is None: o.location.x+=dx
        warp(part('cabin'),lambda x,y,z:(x+dx-.10*ss(-.3,.35,x)*ss(.88,1.02,z),y*(1-.03*ss(.88,1.0,z)),z))
        part('engine_v8')
        for s in(1,-1):
            h=part('headlight')
            pi=Vector((rx(.47,.655,1),.47,.655));po=Vector((rx(.805,.715,1),.805,.715));mid=Vector((rx(.64,.69,1),.64,.69))
            Y=(po-pi).normalized();up=Vector((-.30,-.12,.95));X=Y.cross(up).normalized();Z=X.cross(Y).normalized()
            R=Matrix((X,Y,Z)).transposed().to_4x4();ctr=(pi+po)/2-X*.012
            M=Matrix.Translation(ctr)@R@Matrix.Scale((po-pi).length/.40,4)
            placed(h,(Matrix.Scale(-1,4,(0,1,0)) if s<0 else Matrix.Identity(4))@M)
    for ax in(FA,RA):
        for s in(1,-1):
            objs=(part(wheel)+part('tyre')+part('brakes')) if parts else [lathe('ty',[(.25,-.14),(.345,-.12),(.345,.12),(.25,.14)],dark)]
            M=Matrix.Translation((ax,s*(ry(ax,.735)-.160),.340))@Matrix.Scale(.985,4)
            if s>0: M=M@Matrix.Scale(-1,4,(0,1,0))
            placed(objs,M)
    return b,c
def studio(view='hero'):
    w=bpy.data.worlds.new('w');bpy.context.scene.world=w;w.use_nodes=True
    next(n for n in w.node_tree.nodes if n.type=='BACKGROUND').inputs[0].default_value=(.085,.09,.10,1)
    fl=mesh('ground',[(-40,-40,0),(40,-40,0),(40,40,0),(-40,40,0)],[(0,1,2,3)],mat('ground',(.055,.058,.065),.16,0,coat=.4),False)
    area((0,0,5.2),(0,0,0),6.5,420,(1,.98,.95),2.2)
    area((1.5,-6.5,3.0),(0,0,.6),7,330,(1,.97,.93),1.0)
    area((0,7,3.2),(0,0,.6),7,260,(.85,.92,1),1.2)
    area((8,3.5,2.6),(1,0,.6),3.5,230,(1,1,1),1.2)
    area((-8,-2,2.8),(-1,0,.6),3.5,200,(.9,.95,1),1.2)
def shot(view,path,w,h,sp):
    p,t,l=VIEWS[view]
    for o in list(bpy.data.objects):
        if o.type=='CAMERA': bpy.data.objects.remove(o)
    c=camera(p,t,l)
    if view=='top': c.rotation_euler=(0,0,0)
    bpy.context.scene.view_settings.look='AgX - Punchy';bpy.context.scene.view_settings.exposure=.1;t0=time.time();render(path,w,h,sp);print(view,round(time.time()-t0,1),'s')

def blackout():
    for m in bpy.data.materials:
        if m.name.startswith(('taillight','headlight','ground','dash','steering')) or m.name in('paint','cabin'): continue
        if not m.use_nodes: continue
        for n in m.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED':
                i=n.inputs['Base Color']
                for l in list(i.links): m.node_tree.links.remove(l)
                metal=n.inputs['Metallic'].default_value>.6
                col=tuple(i.default_value)[:3];lum=sum(col)/3
                if 'glass' in m.name or n.inputs['Transmission Weight'].default_value>.3: continue
                v=.045 if metal else min(.014,lum)
                i.default_value=(v,v,v*1.04,1)
