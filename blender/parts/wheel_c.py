"""wheel_c: turbofan aero-disc rim. Axle Y, outer face -Y. All objects share the wheel-centre origin."""
import bpy, bmesh, math
from common import *
NV=10; R0,R1=.066,.2205; SW=math.radians(-46)
PI2=2*math.pi

def _sm(a,b,x):
    t=max(0,min(1,(x-a)/(b-a))); return t*t*(3-2*t)
def _finish(o,weighted=True):
    b=bmesh.new(); b.from_mesh(o.data)
    bmesh.ops.remove_doubles(b,verts=b.verts,dist=1e-6)
    bmesh.ops.recalc_face_normals(b,faces=b.faces)
    b.to_mesh(o.data); b.free()
    if weighted:
        m=o.modifiers.new('wn','WEIGHTED_NORMAL'); m.keep_sharp=True
    return o
def _round(pts,n=3):
    """closed polygon of (r,y,corner_radius) -> closed profile with filleted corners"""
    out=[]
    for i,(x,y,c) in enumerate(pts):
        if not c: out.append((x,y)); continue
        p=Vector((x,y)); a=Vector(pts[i-1][:2])-p; b=Vector(pts[(i+1)%len(pts)][:2])-p
        c=min(c,a.length*.45,b.length*.45); A=p+a.normalized()*c; B=p+b.normalized()*c
        for k in range(n+1):
            t=k/n; q=A*(1-t)**2+p*2*t*(1-t)+B*t*t; out.append((q.x,q.y))
    return out+[out[0]]
def _ring(name,pts,m,seg=96,n=2): return _finish(lathe(name,_round(pts,n),m,seg))

def _carbon():
    """2x2 twill as a small packed image, so it survives export"""
    m=bpy.data.materials.get('wheel_c_carbon')
    if m: return m
    m=mat('wheel_c_carbon',(.02,.02,.022),.32,.15,coat=1.)
    N=64; cell=N//4; px=[]
    for j in range(N):
        for i in range(N):
            warp=((i//cell)+(j//cell))%4<2
            t=((i if warp else j)%cell+.5)/cell
            v=(.030 if warp else .009)*(.55+.45*math.sin(math.pi*t))
            # stored sRGB encoded
            s=1.055*v**(1/2.4)-.055 if v>.0031308 else v*12.92
            px+=[s,s,s*1.03,1]
    im=bpy.data.images.new('wheel_c_twill',N,N); im.pixels.foreach_set(px); im.update(); im.pack()
    nt=m.node_tree; t=nt.nodes.new('ShaderNodeTexImage'); t.image=im
    nt.links.new(t.outputs['Color'],next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'])
    return m
def _uv(o,s=.016):
    uv=o.data.uv_layers.new(name='UVMap')
    for l in o.data.loops:
        c=o.data.vertices[l.vertex_index].co; uv.data[l.index].uv=(c.x/s,c.z/s)

def _face(r):   # gently crowned disc, dished to the hub
    t=(r-R0)/(R1-R0)
    return -.106-.022*math.sin(math.pi*min(1,.12+.62*t))+.010*_sm(.72,1,t)
def _ang(k,u,r): return PI2*(k+u)/NV+SW*((r-R0)/(R1-R0))**.85

def _cover(m):
    S=11; M=4*S; sq=[]
    for a,b in(((-1,-1),(1,-1)),((1,-1),(1,1)),((1,1),(-1,1)),((-1,1),(-1,-1))):
        sq+=[(a[0]+(b[0]-a[0])*i/S,a[1]+(b[1]-a[1])*i/S) for i in range(S)]
    slot=[]
    for x,z in sq:
        a=math.atan2(z,x); c,s=math.cos(a),math.sin(a); e=3.4
        q=(abs(c)**e+abs(s)**e)**(-1/e); slot.append((.34*q*c,.74*q*s))
    # vent mouth widens to the rim, narrows to a blade tip at the hub
    slot=[(x*(.84+.26*z)+.02,z) for x,z in slot]
    V=[];F=[]
    def pt(k,x,z,y,lean=0):
        r=R0+(R1-R0)*(z+1)/2; a=_ang(k,(x+1)/2,r)+lean
        return (r*math.cos(a),_face(r)+y,r*math.sin(a))
    for k in range(NV):
        rows=[]
        def row(f):
            rows.append(len(V)); V.extend(f(i) for i in range(M))
        def scoop(i,t):   # leading side ramps down into the vent
            x,z=slot[i]; return .011*t*t*(3-2*t)*_sm(-.05,.32,x)*(1-.6*_sm(.35,.74,abs(z)))
        def mix(i,t): return tuple(sq[i][j]*(1-t)+slot[i][j]*t for j in(0,1))
        def inset(i,d): x,z=slot[i]; return x*(1-d*1.6),z*(1-d)
        for t in(1,.5,0): row(lambda i:pt(k,*mix(i,t),.012))           # back skin
        back=rows[::-1]; rows=[]
        for t in(0,.2,.4,.6,.78,.9,.97): row(lambda i:pt(k,*mix(i,t),scoop(i,t)))
        for d,h in((.006,.0004),(.018,.0022),(.024,.0055)): row(lambda i:pt(k,*inset(i,d),scoop(i,1)+h))
        row(lambda i:pt(k,*inset(i,.028),.020,.012))
        row(lambda i:pt(k,*inset(i,.034),.034,.035))
        row(lambda i:pt(k,*inset(i,.016),.034,.035))
        row(lambda i:pt(k,*slot[i],.0125,.004))
        for a,b in zip(rows,rows[1:]):
            for i in range(M): j=(i+1)%M; F.append((a+i,a+j,b+j,b+i))
        for a,b in zip(back,back[1:]):
            for i in range(M): j=(i+1)%M; F.append((a+i,a+j,b+j,b+i))
        # duct skirt to back skin, and inner/outer rolled edges of the panel
        for i in range(M):
            j=(i+1)%M; F.append((rows[-1]+i,rows[-1]+j,back[-1]+j,back[-1]+i))
            if sq[i][1]==sq[j][1]: F.append((rows[0]+i,rows[0]+j,back[0]+j,back[0]+i))
    o=_finish(mesh('wheel_c_cover',V,F,m),False); o.data.set_sharp_from_angle(angle=math.radians(50)); _uv(o); return o

def _spokes(m):
    V=[];F=[]; n=8
    for k in range(NV):
        base=len(V)
        for i in range(n):
            r=.058+(.230-.058)*i/(n-1); rr=min(r,R1); a=_ang(k,0,max(rr,R0)); w=.0075+.004*abs(2*i/(n-1)-1)**2
            for dx,dy in((-1,-.6),(-.6,-1),(.6,-1),(1,-.6),(1,.6),(.6,1),(-.6,1),(-1,.6)):
                y=-.066+.008*i/(n-1)+dy*.011
                V.append((r*math.cos(a)-dx*w*math.sin(a),y,r*math.sin(a)+dx*w*math.cos(a)))
        for i in range(n-1):
            for j in range(8):
                p=base+i*8; q=(j+1)%8; F.append((p+j,p+q,p+8+q,p+8+j))
        F+=[tuple(base+j for j in range(8)),tuple(base+(n-1)*8+j for j in range(8))]
    return _finish(mesh('wheel_c_spokes',V,F,m))

def _prism(prof,sides,cx=0,cz=0,ph=0):
    """stack of n-gon loops (circumradius,y), capped both ends"""
    V=[(cx+r*math.cos(ph+PI2*i/sides),y,cz+r*math.sin(ph+PI2*i/sides)) for r,y in prof for i in range(sides)]
    F=[(j*sides+i,j*sides+(i+1)%sides,(j+1)*sides+(i+1)%sides,(j+1)*sides+i) for j in range(len(prof)-1) for i in range(sides)]
    return V,F+[tuple(range(sides)),tuple((len(prof)-1)*sides+i for i in range(sides))]
def _join(name,parts,m,angle=35):
    V=[];F=[]
    for v,f in parts:
        b=len(V); V+=v; F+=[tuple(i+b for i in q) for q in f]
    o=_finish(mesh(name,V,F,m),False); o.data.set_sharp_from_angle(angle=math.radians(angle)); return o

def build():
    carbon=_carbon()
    pink=mat('wheel_c_pink',(.9,.05,.35),.25,0,coat=1.)
    dark=mat('wheel_c_satin_black',(.018,.018,.02),.38,.7)
    alloy=mat('wheel_c_alloy',(.55,.56,.58),.24,1.)
    blue=mat('wheel_c_blue_anodised',(.02,.08,.65),.22,.85,coat=.4)
    yellow=mat('wheel_c_yellow',(1,.72,.02),.35,0,coat=.5)
    black=mat('wheel_c_socket',(.004,.004,.004),.7)
    O=[]
    # barrel: outer skin with flanges, humps and drop centre, then inner skin back
    O.append(_ring('wheel_c_barrel',[(.2500,-.1335,.0015),(.2550,-.1335,.002),(.2550,-.1250,.002),(.2440,-.1190,.003),
        (.2425,-.0880,.003),(.2380,-.0800,.004),(.2220,-.0550,.006),(.2220,.0050,.006),(.2380,.0350,.005),(.2425,.0850,.003),
        (.2440,.1190,.003),(.2550,.1250,.002),(.2550,.1350,.002),(.2480,.1350,.002),(.2360,.1180,.004),(.2320,.0380,.005),
        (.2155,.0070,.006),(.2155,-.0570,.006),(.2320,-.0840,.004),(.2360,-.1180,.003)],dark,96,1))
    O.append(_ring('wheel_c_lip',[(.2494,-.1350,.0008),(.2520,-.1350,.001),(.2520,-.1300,0),(.2494,-.1300,0)],alloy,96))
    # hot pink outer ring: broad crowned band with a stepped inner edge
    O.append(_ring('wheel_c_pink_ring',[(.2226,-.1215,.0012),(.2262,-.1290,.0025),(.2420,-.1335,.004),(.2487,-.1320,.002),
        (.2487,-.1150,.001),(.2226,-.1120,.001)],pink,96))
    O.append(_cover(carbon)); O.append(_spokes(dark))
    # hub: mounting pad, dished collar, centre-lock nut
    O.append(_ring('wheel_c_hub',[(.036,-.098,.002),(.060,-.098,.004),(.078,-.070,.006),(.078,.010,.003),(.036,.010,.002)],dark,48,1))
    O.append(_ring('wheel_c_collar',[(.0465,-.1090,.0015),(.0500,-.1165,.002),(.0600,-.1175,.003),(.0672,-.1130,.002),
        (.0672,-.0960,.001),(.0465,-.0960,.001)],pink,72))
    O.append(_join('wheel_c_nut',[_prism([(.043,-.096),(.043,-.104),(.0415,-.1055),(.0350,-.1060),(.0350,-.1235),(.0335,-.1255),
        (.0245,-.1260),(.0232,-.1248),(.0225,-.1100)],48)]+
        [_prism([(.0075,-.104),(.0075,-.1165),(.0062,-.1180)],16,.0355*math.cos(a),.0355*math.sin(a)) for a in [PI2*i/6 for i in range(6)]],blue))
    O.append(_join('wheel_c_nut_socket',[_prism([(.0226,-.1080),(.0226,-.1105)],48)],black))
    O.append(_join('wheel_c_lock_pin',[_prism([(.0125,-.108),(.0125,-.1205),(.0112,-.1220),(.0060,-.1224)],24)],alloy))
    # button-head fasteners round the cover edge
    B=[];K=[]
    for i in range(2*NV):
        a=PI2*(i+.5)/(2*NV)+SW; r=.2135; y=_face(r); c,s=r*math.cos(a),r*math.sin(a)
        B.append(_prism([(.0044,y+.002),(.0044,y-.0008),(.0038,y-.0021),(.0026,y-.0027)],14,c,s))
        K.append(_prism([(.0019,y-.002),(.0019,y-.0028)],6,c,s,a))
    O.append(_join('wheel_c_bolts',B,alloy)); O.append(_join('wheel_c_bolt_sockets',K,black))
    # tyre valve in a grommet, on the bolt circle
    a=PI2*1/(2*NV)+SW; r=.2130; y=_face(r); c,s=r*math.cos(a),r*math.sin(a)
    O.append(_join('wheel_c_valve_grommet',[_prism([(.0060,y+.004),(.0060,y-.0008),(.0050,y-.0018)],20,c,s)],black))
    O.append(_join('wheel_c_valve',[_prism([(.0034,y),(.0034,y-.0085),(.0026,y-.0098)],16,c,s)],yellow))
    return O
