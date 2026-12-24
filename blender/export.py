from scene import *
import body as B, numpy as np
from body import poly,FA,RA
reset()
black=(.006,.006,.007)
b,c=build(color=black);blackout()
bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
def A(o,n):
    a=o.data.attributes[n].data;v=np.empty(len(a),np.float32);a.foreach_get('value',v);return v.astype(float)
def soup(o):
    me=o.data;n=len(me.vertices);v=np.empty(n*3,np.float32);me.vertices.foreach_get('co',v);nn=np.array([q.normal[:] for q in me.vertices])
    me.calc_loop_triangles();t=np.array([l.vertices[:] for l in me.loop_triangles]);return v.reshape(-1,3).astype(float),nn,t
def clip(V,T,f,sign):
    """keep sign*f>0 part of triangle list; V is (n,k) attribute matrix, f per-vertex. returns V2,T2"""
    f=f*sign;f=np.where(np.abs(f)<1e-7,1e-7,f);ins=f[T]>0;cnt=ins.sum(1);out=[tuple(t) for t in T[cnt==3]];extra=[];cache={};n=len(V)
    def cut(a,b_):
        k=(min(a,b_),max(a,b_))
        if k not in cache: t=f[a]/(f[a]-f[b_]);cache[k]=n+len(extra);extra.append(V[a]+(V[b_]-V[a])*t)
        return cache[k]
    for t in T[(cnt==1)|(cnt==2)]:
        i=[int(q) for q in t];s=[f[q]>0 for q in i]
        while not(s[0] and not s[2]) : i=i[1:]+i[:1];s=s[1:]+s[:1]
        if s[1]: p,q=cut(i[1],i[2]),cut(i[0],i[2]);out+=[(i[0],i[1],p),(i[0],p,q)]
        else: out.append((i[0],cut(i[0],i[1]),cut(i[0],i[2])))
    V2=np.vstack([V]+([np.array(extra)] if extra else []));T2=np.array(out,int).reshape(-1,3)
    u,inv=np.unique(T2,return_inverse=True);return V2[u],inv.reshape(-1,3)
def mk(name,V,T,m):
    if not len(T): return None
    o=mesh(name,V[:,:3],[tuple(int(i) for i in t) for t in T],m);bmw=o.modifiers.new('w','WELD');bmw.merge_threshold=.0004
    d=o.modifiers.new('d','DECIMATE');d.ratio=next((r for k,r in(('roofl',.03),('_i',.04),('body_p',.16),('body_t',.22),('_p',.16),('_t',.3),('roof',.14),('seal',.3),('lens',.5),('win',.10),('quar',.14),('rear',.08)) if k in name),.25);return o
paintm=mat('car_paint',black,.32,0,coat=1);trim=mat('car_trim',(.01,.01,.011),.45);glassm=mat('car_glass',(.02,.022,.025),.03,0,alpha=.35);lens=mat('car_lens',(.9,.93,1),.02,0,alpha=.12);inner=mat('car_inner',(.012,.012,.013),.8)
G={}
def put(g,*o): G.setdefault(g,[]).extend([q for q in o if q])
# ---- body panels, cut cleanly along the shut lines
P,N_,T=soup(b);x,y,z=P.T;ay=np.abs(y)
hole=A(b,'hole');lz=A(b,'lens');tr=A(b,'trim');cab=A(b,'cab')
door=poly(x,z,[(.60,1.1),(.59,.72),(.57,.36),(.49,.215),(-.46,.215),(-.58,.36),(-.64,.60),(-.60,1.1)]);door=np.maximum(door,.60-ay)
bon=np.maximum(poly(x,ay,[(.60,-1),(.60,.64),(.8,.71),(1.55,.70),(1.84,.50),(1.92,0),(1.92,-1)]),.62-z)
boot=np.maximum(poly(x,ay,[(-2.5,.62),(-1.80,.62),(-1.75,.52),(-1.75,-1),(-2.5,-1)]),.90-z)
M0=np.hstack([P,N_,np.c_[hole,lz,tr,cab,door,bon,boot]])
g_=.0025
def region(M,T,idx,sign,off=0): return clip(M,T,M[:,idx]+off*-sign if sign>0 else M[:,idx]+off,sign)
S=region(M0,T,9,1)                       # open the cabin
L=region(*S,7,-1);put('body',mk('lens',*L,lens))
S=region(*S,6,1)                         # real holes: arches, intakes, lamps, tail
def panel(name,M,T,doublesided=True):
    pm=region(M,T,8,1);tm=region(M,T,8,-1);o=[mk(name+'_p',*pm,paintm),mk(name+'_t',*tm,trim)]
    if doublesided:
        M2=M.copy();M2[:,:3]-=M2[:,3:6]*.022;M2[:,3:6]*=-1;o.append(mk(name+'_i',M2,T[:,::-1],inner))
    return o
D=region(*S,10,-1,g_);S=region(*S,10,1,g_)
for s,n in((1,'L'),(-1,'R')):
    d=clip(D[0],D[1],D[0][:,1],s);put('door_'+n,*panel('door_'+n,*d))
H=region(*S,11,-1,g_);S=region(*S,11,1,g_);put('bonnet',*panel('bonnet',*H))
K=region(*S,12,-1,g_);S=region(*S,12,1,g_);put('boot',*panel('boot',*K));put('body',*panel('body',*S))
# ---- cabin: roof and pillars, windows
P,N_,T=soup(c);gl=A(c,'glass');v_=P[:,1];M=np.hstack([P,N_,gl[:,None]])
f=clip(M,T,gl,1);fr=clip(f[0],f[1],f[0][:,6]-.024,1);se=clip(f[0],f[1],f[0][:,6]-.024,-1);put('body',mk('roof',*fr,paintm),mk('seal',*se,trim))
M2=fr[0].copy();M2[:,:3]-=M2[:,3:6]*.015;M2[:,3:6]*=-1;put('body',mk('rooflining',M2,fr[1][:,::-1],inner))
q=clip(M,T,gl,-1)
import collections
par=list(range(len(q[0])))
def fd(i):
    while par[i]!=i: par[i]=par[par[i]];i=par[i]
    return i
for t in q[1]:
    r0=fd(t[0]);par[fd(t[1])]=r0;par[fd(t[2])]=fd(r0)
root=np.array([fd(i) for i in range(len(par))])
for r in set(root[q[1][:,0]]):
    t=q[1][root[q[1][:,0]]==r];pts=q[0][np.unique(t)][:,:3];cc=pts.mean(0);sp=np.ptp(pts,axis=0)
    if len(t)<20: continue
    n='windscreen' if cc[0]>.05 and abs(cc[1])<.1 else 'rear_window' if abs(cc[1])<.1 else ('window_' if cc[0]>-.7 else 'quarter_')+('L' if cc[1]>0 else 'R')
    print('glass',n,cc.round(2),len(t));put(n,mk(n,q[0],t,glassm))
for o in(b,c): bpy.data.objects.remove(o)
# ---- everything else, by name
used={o for g in G.values() for o in g}
def group(o):
    n=o.name;w=o.matrix_world.translation
    if n.startswith(('wheel','tyre','brakes')): return None
    for k,g in(('taillight','lights_rear'),('headlight','lights_front'),('mirrors','mirror'),('wing','boot'),('seats','seats'),('dash','dash'),('steering','steering_wheel'),('cabin_cage','roll_cage'),('cabin','cabin'),('v8','engine')):
        if n.startswith(k): 
            if g=='mirror': return 'door_L' if '_L' in n else 'door_R'
            return g
    if n in('ground',): return None
    return 'chassis'
ratio={'seats':.28,'engine':.55,'dash':.5,'steering_wheel':.4,'lights_front':.45,'lights_rear':.6,'chassis':.4,'roll_cage':.6,'cabin':.6,'boot':.4,'door_L':.4,'door_R':.4}
src=[o for o in bpy.data.objects if o.type in('MESH','CURVE') and o not in used]
def bake(o,M,r=1):
    e=o.evaluated_get(dg2);me=bpy.data.meshes.new_from_object(e,depsgraph=dg2)
    me.transform(M)
    if M.determinant()<0: me.flip_normals()
    k=bpy.data.objects.new(o.name+'_b',me);bpy.context.scene.collection.objects.link(k)
    if r<1 and len(me.polygons)>150: d=k.modifiers.new('d','DECIMATE');d.ratio=r
    return k
bpy.context.view_layer.update();dg2=bpy.context.evaluated_depsgraph_get()
wheelsrc=[]
for o in src:
    g=group(o)
    if o.name.startswith(('wheel','tyre','brakes')): wheelsrc.append(o);continue
    if g: put(g,bake(o,o.matrix_world,ratio.get(g,1)))
# one wheel, reused four times. front right corner is unmirrored
w=[o for o in wheelsrc if (o.matrix_world.translation-Vector((FA,-.8,.34))).length<.45 or (o.parent and (o.parent.matrix_world.translation-Vector((FA,-.8,.34))).length<.3)]
hub=next(o for o in w if o.parent).parent.matrix_world.copy();hubs={}
for e in bpy.data.objects:
    if e.type=='EMPTY' and e.name.startswith('hold') and abs(e.matrix_world.translation.z-.34)<.01: 
        t=e.matrix_world.translation;hubs[('F' if t.x>0 else 'R')+('L' if t.y>0 else 'R')]=t.copy()
cal=[o for o in w if o.name.startswith('brakes') and any(k in o.name.lower() for k in('calip','piston','bridge','pad'))]
for o in w:
    k=bake(o,hub.inverted()@o.matrix_world,.2 if o.name.startswith(('wheel','tyre')) else .3);put('caliper' if o in cal else 'wheel',k)
print('caliper parts',len(cal),'wheel parts',len(w))
for o in src: bpy.data.objects.remove(o)
for e in [e for e in bpy.data.objects if e.type=='EMPTY']: bpy.data.objects.remove(e)
def join(g,objs,origin):
    dgx=bpy.context.evaluated_depsgraph_get();vs=[];
    for o in objs:
        bpy.context.view_layer.update()
    res=[]
    for o in objs:
        if o.modifiers:
            me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()));o.modifiers.clear();o.data=me
        res.append(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in res: o.select_set(True)
    bpy.context.view_layer.objects.active=res[0];bpy.ops.object.join();o=res[0];o.name=g;o.data.name=g
    from mathutils import Matrix
    o.data.transform(Matrix.Translation(-Vector(origin)));o.location=origin;return o
org={'door_L':(.57,.86,.55),'door_R':(.57,-.86,.55),'bonnet':(.62,0,.90),'boot':(-1.76,0,.97),'steering_wheel':(.11,-.36,.82)}
root=bpy.data.objects.new('car',None);bpy.context.scene.collection.objects.link(root);nodes={}
for g,o in G.items():
    j=join(g,o,org.get(g,(0,0,0)));nodes[g]=j
W,C=nodes.pop('wheel'),nodes.pop('caliper',None)
for k,t in hubs.items():
    for nme,q_ in(('wheel_',W),('caliper_',C)):
        if q_ is None: continue
        o=bpy.data.objects.new(nme+k,q_.data);bpy.context.scene.collection.objects.link(o);o.location=t;o.rotation_euler=(0,0,math.pi if k[1]=='L' else 0);nodes[nme+k]=o
for q_ in(W,C):
    if q_: bpy.data.objects.remove(q_)
for g,o in nodes.items():
    if g not in('window_L','window_R'): o.parent=root
bpy.context.view_layer.update()
for s in'LR':
    if 'window_'+s in nodes: d=nodes['door_'+s];o=nodes['window_'+s];o.parent=d;o.matrix_parent_inverse=d.matrix_world.inverted()
tot=0
for g,o in sorted(nodes.items()):
    o.data.calc_loop_triangles();n=len(o.data.loop_triangles);tot+=n;print('%-16s %7d tris %2d mats'%(g,n,len(set(m for m in o.data.materials))))
print('TOTAL',tot)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath='/home/claude/car/game/models/car.glb',export_format='GLB',export_yup=True,export_apply=False,export_animations=False,export_cameras=False,export_lights=False,use_selection=True)
