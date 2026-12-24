"""steering: flat-bottomed racing wheel.  Steer with steering_wheel.rotation_euler.z (base 0).
Wheel frame: X = driver's right, Y = wheel up, Z = column axis towards the driver."""
import bpy, math
from math import pi, sin, cos, sqrt, atan2, exp
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon
from common import *

CENTRE=(.28,-.36,.82); TILT=math.radians(22)
R,FLAT,RF=.1455,.112,.036          # rim centreline radius, flat height, corner radius

# ---------- materials ----------
def _bsdf(m): return next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
def _suede():
    new='steering_suede' not in bpy.data.materials
    m=mat('steering_suede',(.017,.017,.019),.95)
    if new:
        nt=m.node_tree; b=_bsdf(m)
        b.inputs['Sheen Weight'].default_value=.35; b.inputs['Sheen Roughness'].default_value=.45
        no=nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=900
        bu=nt.nodes.new('ShaderNodeBump'); bu.inputs['Strength'].default_value=.35; bu.inputs['Distance'].default_value=.0006
        tc=nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'],no.inputs['Vector'])
        nt.links.new(no.outputs[0],bu.inputs['Height']); nt.links.new(bu.outputs[0],b.inputs['Normal'])
    return m
def _carbon():
    if 'steering_carbon' in bpy.data.materials: return bpy.data.materials['steering_carbon']
    m=mat('steering_carbon',(.03,.03,.033),.32,.0,coat=1.)
    n,c=64,16; px=[]                        # 2x2 twill, 4x4 cells
    for y in range(n):
        for x in range(n):
            i,j=x//c,y//c; warp=((i-j)%4)<2
            t=((x%c) if warp else (y%c))/(c-1)*2-1
            v=(.085 if warp else .028)*(1-.55*t*t)+.006
            px+=[v,v,v*1.06,1]
    im=bpy.data.images.new('steering_carbon_weave',n,n,float_buffer=False); im.colorspace_settings.name='Non-Color'
    im.pixels=px; im.pack()
    t=m.node_tree.nodes.new('ShaderNodeTexImage'); t.image=im
    m.node_tree.links.new(t.outputs[0],_bsdf(m).inputs['Base Color'])
    return m

# ---------- geometry helpers ----------
def _round(pts,r,n=6):
    """fillet polygon corners; pts = (x,y) or (x,y,radius)"""
    out=[];N=len(pts)
    for i in range(N):
        p=Vector(pts[i][:2]); rr=pts[i][2] if len(pts[i])>2 else r
        u=(Vector(pts[i-1][:2])-p); w=(Vector(pts[(i+1)%N][:2])-p)
        lu,lw=u.length,w.length; u/=lu; w/=lw
        h=math.acos(max(-1,min(1,u.dot(w))))/2
        t=min(rr/math.tan(h),lu*.48,lw*.48); rr=t*math.tan(h)
        c=p+(u+w).normalized()*(rr/sin(h)); a=p+u*t-c; b=p+w*t-c
        a0=atan2(a.y,a.x); d=(atan2(b.y,b.x)-a0+pi)%(2*pi)-pi
        out+=[(c.x+rr*cos(a0+d*k/n),c.y+rr*sin(a0+d*k/n)) for k in range(n+1)]
    return out
def _area(l): return sum(l[i-1][0]*l[i][1]-l[i][0]*l[i-1][1] for i in range(len(l)))
def _inset(l,d):
    out=[];N=len(l)
    for i in range(N):
        p=Vector(l[i]); e=(p-Vector(l[i-1])).normalized(); f=(Vector(l[(i+1)%N])-p).normalized()
        n=Vector((-e.y-f.y,e.x+f.x)).normalized(); k=max(.5,n.dot(Vector((-e.y,e.x))))
        out.append(tuple(p+n*d/k))
    return out
def _plate(name,outer,holes,z0,z1,b,m,seg=3,uv=None):
    """flat plate with holes and rolled edges, no booleans"""
    loops=[outer if _area(outer)>0 else outer[::-1]]+[h if _area(h)<0 else h[::-1] for h in holes]
    rings=[(b*(1-sin(k*pi/2/seg)),z0+b*(1-cos(k*pi/2/seg))) for k in range(seg+1)]
    rings+=[(b*(1-cos(k*pi/2/seg)),z1-b*(1-sin(k*pi/2/seg))) for k in range(seg+1)]
    V=[];F=[];bot=[];top=[]
    for l in loops:
        N=len(l); s=len(V)
        for d,z in rings: V+=[(x,y,z) for x,y in _inset(l,d)]
        for r in range(len(rings)-1):
            for i in range(N):
                j=(i+1)%N; F.append((s+r*N+i,s+r*N+j,s+(r+1)*N+j,s+(r+1)*N+i))
        bot+=range(s,s+N); top+=range(s+(len(rings)-1)*N,s+len(rings)*N)
    nw=len(F); k=0; poly=[]
    for l in loops: poly.append([Vector(V[top[k+i]][:2]).to_3d() for i in range(len(l))]); k+=len(l)
    for a,bb,c in tessellate_polygon(poly):
        A,B,C=(Vector(V[top[q]][:2]) for q in(a,bb,c))
        if (B-A).cross(C-A)<0: bb,c=c,bb
        F.append((top[a],top[bb],top[c])); F.append((bot[a],bot[c],bot[bb]))
    o=mesh(name,V,F,m)
    for p in o.data.polygons[nw:]: p.use_smooth=False
    if uv:
        L=o.data.uv_layers.new(name='UVMap')
        for lp in o.data.loops:
            v=o.data.vertices[lp.vertex_index].co; L.data[lp.index].uv=(v.x/uv,v.y/uv)
    return o
def _merge(name,objs):
    """join small static objects into one mesh"""
    bpy.context.view_layer.update(); V=[];F=[];S=[];M=[];mats=[]
    for o in objs:
        s=len(V); V+=[o.matrix_world@v.co for v in o.data.vertices]; mt=o.data.materials[0]
        if mt not in mats: mats.append(mt)
        for p in o.data.polygons: F.append([s+i for i in p.vertices]); S.append(p.use_smooth); M.append(mats.index(mt))
        me=o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    n=mesh(name,V,F)
    for mt in mats: n.data.materials.append(mt)
    for p,s,i in zip(n.data.polygons,S,M): p.use_smooth=s; p.material_index=i
    return n
def _text(s,size,x,y,z,m):
    c=bpy.data.curves.new('steering_tmp','FONT'); c.body=s; c.size=size; c.align_x='CENTER'; c.align_y='CENTER'; c.resolution_u=2; c.materials.append(m)
    t=bpy.data.objects.new('steering_tmp',c); bpy.context.scene.collection.objects.link(t); bpy.context.view_layer.update()
    me=bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(t); bpy.data.curves.remove(c)
    if not me.materials: me.materials.append(m)
    o=bpy.data.objects.new('steering_tmp',me); bpy.context.scene.collection.objects.link(o); o.location=(x,y,z); return o
def _lz(name,prof,m,seg=24,loc=(0,0,0)):
    o=lathe(name,prof,m,seg,'Z'); o.location=loc; return o

# ---------- rim ----------
def _path(n=150):
    cx=sqrt((R-RF)**2-(FLAT-RF)**2); cy=-FLAT+RF; a=atan2(cy,cx)
    arc=pi-2*a; segs=[('arc',R*arc),('c1',RF*(a+pi/2)),('flat',2*cx),('c2',RF*(a+pi/2))]
    tot=sum(s[1] for s in segs); out=[]
    for i in range(n):
        s=i/n*tot
        for k,l in segs:
            if s<l: break
            s-=l
        if k=='arc': t=a+s/R; p=(R*cos(t),R*sin(t))
        elif k=='c1': t=pi-a+s/RF; p=(-cx+RF*cos(t),cy+RF*sin(t))
        elif k=='flat': t=-pi/2; p=(-cx+s,-FLAT)
        else: t=-pi/2+s/RF; p=(cx+RF*cos(t),cy+RF*sin(t))
        out.append((Vector((*p,0)),Vector((cos(t),sin(t),0))))
    return out
def _sec(p,m,f,grow=0.):
    th=atan2(p.y,abs(p.x)); g=exp(-((th-.42)/.20)**2)       # thumb swell just above the side spokes
    a=.0145+grow+(.0028*g if cos(f)<0 else 0); b=.0165+grow+.0012*g
    return p+m*a*cos(f)+Vector((0,0,b*sin(f)))
def _rim(m,yel,thread):
    P=_path(); N=len(P); K=22
    V=[_sec(p,n,2*pi*j/K) for p,n in P for j in range(K)]
    F=[(i*K+j,((i+1)%N)*K+j,((i+1)%N)*K+(j+1)%K,i*K+(j+1)%K) for i in range(N) for j in range(K)]
    rim=mesh('steering_rim',V,F,m)
    A=[-.085+.17*i/12 for i in range(13)]; st=[(A[0],-.0008)]+[(a,.0009) for a in A]+[(A[-1],-.0008)]
    V=[]
    for a,g in st:
        n=Vector((sin(-a),cos(a),0)); V+=[_sec(n*R,n,2*pi*j/28,g) for j in range(28)]
    F=[(i*28+j,(i+1)*28+j,(i+1)*28+(j+1)%28,i*28+(j+1)%28) for i in range(len(st)-1) for j in range(28)]
    mk=mesh('steering_top_marker',V,F,yel)
    V=[];F=[]; f=pi-.5                                       # stitched seam on the inner face
    Q=_path(168)
    for i,(p,n) in enumerate(Q):
        if p.y>0 and abs(p.x)<.014: continue
        c=_sec(p,n,f,.0002); up=(_sec(p,n,f,.01)-c).normalized(); t=n.cross(Vector((0,0,1))); s=up.cross(t)
        t2=(t+s*.75).normalized(); s2=up.cross(t2); b=len(V)
        for x in(-1,1):
            for y in(-1,1):
                V+=[c+t2*x*.0019+s2*y*.00042-up*.0004, c+t2*x*.0014+s2*y*.0003+up*.0005]
        for q in[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]: F.append([b+k for k in q])
    return [rim,mk,mesh('steering_stitching',V,F,thread)]

# ---------- small controls ----------
def _screw(x,y,z,r,steel,dark):
    return [_lz('steering_tmp',[(0,r*.62),(r*.55,r*.58),(r*.88,r*.36),(r,0)],steel,18,(x,y,z)),
            _lz('steering_tmp',[(0,r*.66),(r*.42,r*.66),(r*.42,r*.3)],dark,6,(x,y,z))]
def _dial(name,x,y,z,body,ring,white):
    prof=[(0,.0118),(.0072,.0118),(.0084,.0112),(.0098,.0104),(.0106,.0094),(.0108,.0022),(.0100,.0014),(.0100,0)]
    n=96; k=len(prof); V=[];F=[]
    for i in range(n):
        a=2*pi*i/n; g=.00055*(i%4 in(0,1))
        for q,(r,h) in enumerate(prof):
            rr=r-(g if q in(4,5) else 0); V.append((rr*cos(a),rr*sin(a),h))
    for i in range(n):
        for j in range(k-1): b=(i+1)%n; F.append((i*k+j,i*k+j+1,b*k+j+1,b*k+j))
    o=mesh('steering_tmp',V,F,body)
    c=_lz('steering_tmp',[(.0066,.01175),(.0066,.0123),(.0078,.0123),(.0078,.0114)],ring,40)
    p=_plate('steering_tmp',_round([(-.0009,.0005),(.0009,.0005),(.0009,.0092),(-.0009,.0092)],.0006,3),[],.0113,.0127,.0002,white,1)
    d=_merge(name,[o,c,p]); d.location=(x,y,z); return d

def build():
    suede=_suede(); carbon=_carbon()
    alu=mat('steering_anodised',(.035,.037,.042),.33,.9); steel=mat('steering_steel',(.62,.63,.65),.24,1.)
    black=mat('steering_black',(.012,.012,.013),.42); dark=mat('steering_socket',(.004,.004,.004),.7)
    yel=mat('steering_yellow',(1,.72,.02),.45,coat=.3); blue=mat('steering_cobalt',(.02,.08,.65),.28,.0,coat=.6)
    pink=mat('steering_pink',(.9,.05,.35),.3,coat=.5); white=mat('steering_white',(.85,.85,.83),.4)
    red=mat('steering_red',(.75,.02,.015),.3,coat=.5); green=mat('steering_green',(.02,.5,.12),.3,coat=.5)
    blueA=mat('steering_blue_anodised',(.03,.10,.72),.25,.85)
    out=_rim(suede,yel,blue)

    # spokes
    sp=[]
    for s in(1,-1):
        o=_round([(s*x,y,r) for x,y,r in[(.055,-.030,.004),(.100,-.021,.03),(.143,-.027,.004),(.143,.027,.004),(.100,.021,.03),(.055,.030,.004)]],.004,8)
        h=_round([(s*x,y) for x,y in[(.1015,-.0095),(.1225,-.0125),(.1225,.0125),(.1015,.0095)]],.0045)
        sp.append(_plate('steering_tmp',o,[h],-.0075,-.002,.0011,alu))
    o=_round([(-.040,-.114,.003),(.040,-.114,.003),(.030,-.075,.03),(.036,-.035,.004),(-.036,-.035,.004),(-.030,-.075,.03)],.004,8)
    sp.append(_plate('steering_tmp',o,[_round([(-.0215,-.090),(.0215,-.090),(.0165,-.063),(-.0165,-.063)],.005)],-.0075,-.002,.0011,alu))
    out.append(_merge('steering_spokes',sp))

    # carbon centre plate + thin cobalt under-plate showing as an edge line
    C=_round([(-.066,-.053),(.066,-.053),(.088,-.031),(.088,.035),(.071,.050),(-.071,.050),(-.088,.035),(-.088,-.031)],.009)
    zt=.0034
    out.append(_plate('steering_centre_plate',C,[],-.0006,zt,.0010,carbon,uv=.0115))
    out.append(_plate('steering_edge_trim',_inset(C,-.0016),[],-.0021,-.0004,.0004,blueA,2))

    # fixed trim on the plate
    fx=[]
    for i in range(6): a=pi/6+i*pi/3; fx+=_screw(.0225*cos(a),.0225*sin(a),zt,.0030,steel,dark)
    for s in(1,-1):
        for y in(-.0135,.0135): fx+=_screw(s*.0945,y,-.002,.0028,steel,dark)
    fx.append(_lz('steering_tmp',[(0,.0052),(.0095,.0048),(.0115,.0036)],blue,40,(0,0,zt)))
    fx.append(_lz('steering_tmp',[(.0112,.0030),(.0116,.0046),(.0136,.0046),(.0148,.0036),(.0150,0)],steel,40,(0,0,zt)))
    fx.append(_text('23',.0125,0,-.0002,zt+.0056,white))
    # shift lights
    fx.append(_plate('steering_tmp',_round([(-.032,.0385),(.032,.0385),(.032,.0465),(-.032,.0465)],.003),[],zt-.0005,zt+.0014,.0005,black,2))
    for i in range(9):
        n=('green','yellow','pink')[(abs(i-4)<4)+(abs(i-4)<2)]; col={'green':(.02,.5,.12),'yellow':(1,.72,.02),'pink':(.9,.05,.35)}[n]
        fx.append(_lz('steering_tmp',[(0,.0010),(.0012,.0008),(.0019,0)],mat('steering_led_'+n,col,.2,emit=col,strength=.6),14,((i-4)*.0066,.0425,zt+.0014)))
    # buttons
    B=[(-.070,.030,red,'FIRE'),(-.047,.030,yel,'PIT'),(.047,.030,blue,'RADIO'),(.070,.030,green,'START'),
       (-.070,.005,white,'FLASH'),(-.047,.005,pink,'HORN'),(.047,.005,yel,'WIPE'),(.070,.005,pink,'N')]
    for x,y,m,t in B:
        fx.append(_lz('steering_tmp',[(.0056,.0008),(.0056,.0026),(.0061,.0032),(.0070,.0031),(.0077,.0022),(.0078,0)],alu,28,(x,y,zt)))
        b=_lz('steering_button_'+t.lower(),[(0,.0050),(.0026,.0049),(.0042,.0045),(.0050,.0037),(.0053,.0024),(.0053,.0004)],m,24,(x,y,zt)); out.append(b)
        fx.append(_text(t,.0034,x,y-.0102,zt+.00015,white))
    # dials, ticks
    for s,n,ring in((-1,'map',pink),(1,'tc',yel)):
        x,y=s*.052,-.0265
        for i in range(11):
            a=math.radians(-60+30*i); r=.0143; big=i%5==0
            q=box('steering_tmp',(.0020 if big else .0014,.0005,.0002),(x+r*cos(a),y+r*sin(a),zt+.0001),(0,0,a),yel if big else white,0); fx.append(q)
        fx.append(_text(n.upper(),.0040,x,y-.0185,zt+.00015,white))
        d=_dial('steering_dial_'+n,x,y,zt,black,ring,white); d.rotation_euler.z=s*-.52; out.append(d)
    out.append(_merge('steering_plate_details',fx))

    # rotating hub behind the plate: shifter housing + quick release
    hb=[_plate('steering_tmp',_round([(-.046,-.026),(.046,-.026),(.046,.034),(-.046,.034)],.010),[],-.036,-.0065,.002,black),
        _lz('steering_tmp',[(.012,-.036),(.031,-.036),(.032,-.038),(.032,-.043),(.030,-.045),(.024,-.046),(.024,-.066),(.012,-.066)],alu,48),
        _lz('steering_tmp',[(.024,-.048),(.0285,-.048),(.0295,-.049),(.0295,-.052),(.0275,-.0535),(.0275,-.0565),(.0295,-.058),(.0295,-.061),(.0285,-.062),(.024,-.062)],blueA,48)]
    out.append(_merge('steering_hub',hb))
    # paddles, origin at the hinge, hinge axis = local Y
    for s,n in((1,'right'),(-1,'left')):
        pts=[(0,-.012,.003),(.030,-.014,.02),(.074,-.004,.012),(.081,.040,.012),(.062,.058,.012),(.026,.030,.02),(0,.022,.003)]
        p=_plate('steering_paddle_'+n,_round([(s*x,y,r) for x,y,r in pts],.004,8),[],-.0016,.0016,.0008,carbon,2,uv=.0115)
        p.location=(s*.042,.004,-.024); out.append(p)
        bars=[(.012,.0032)]+([(.0032,.012)] if s>0 else [])
        w=[]
        for a,b in bars: w.append(_plate('steering_tmp',_round([(-a/2,-b/2),(a/2,-b/2),(a/2,b/2),(-a/2,b/2)],.0008,3),[],.0014,.0023+.0001*len(w),.0003,pink if s>0 else yel,1))
        g=_merge('steering_paddle_mark_'+n,w); g.location=(s*.060,.034,0); g.parent=p; out.append(g)

    # static column
    col=[_lz('steering_tmp',[(.012,-.060),(.0195,-.060),(.0195,-.085)],steel,40),
         _lz('steering_tmp',[(.0195,-.074),(.027,-.074),(.0295,-.0765),(.031,-.090),(.034,-.175),(.034,-.2),(.0325,-.202),(.012,-.202)],black,56),
         _lz('steering_tmp',[(.0325,-.128),(.0375,-.128),(.0385,-.129),(.0385,-.143),(.0375,-.144),(.0325,-.144)],alu,56)]
    for i in range(4):
        a=pi/4+i*pi/2; q=_screw(0,0,0,.0034,steel,dark)
        M=Matrix.Rotation(a,4,'Z')@Matrix.Translation((.0383,0,-.136))@Matrix.Rotation(pi/2,4,'Y')
        for o in q: o.matrix_world=M
        col+=q
    column=_merge('steering_column',col)

    # hierarchy: static mount (orientation) > steering_wheel (spin about local Z) > everything that turns
    def empty(n,sz):
        e=bpy.data.objects.new(n,None); e.empty_display_size=sz; bpy.context.scene.collection.objects.link(e); return e
    c,s=cos(TILT),sin(TILT)
    mount=empty('steering_mount',.05); mount.location=CENTRE
    mount.rotation_euler=Matrix(((0,s,-c),(-1,0,0),(0,c,s))).to_euler()
    wheel=empty('steering_wheel',.1); wheel.parent=mount; column.parent=mount
    for o in out:
        if o.parent is None: o.parent=wheel
    return [mount,wheel,column]+out
