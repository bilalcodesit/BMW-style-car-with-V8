"""Swan-neck rear wing, built in real car coordinates (+X front, +Y left, +Z up). Static part."""
import bpy, bmesh, math
from mathutils import Vector, Matrix
from common import *

LE=(-1.893,1.437); CH=.262; PITCH=6.
FLE=(-2.139,1.483); FCH=.101; FPITCH=20.
TIP=.8205; UY=.42

def _clean(o):
    bm=bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free(); return o

def _wash(y): # gentle washout toward the tips
    t=max(0,min(1,(abs(y)-.5)/.3)); return 1.6*t*t*(3-2*t)

def foil(kind,xc,side,y=0.):
    """Point (x,z) on an upside-down cambered section. side +1 top, -1 bottom, 0 camber line."""
    (lx,lz),c,p,t,m,q=(LE,CH,PITCH,.125,.055,.42) if kind=='main' else (FLE,FCH,FPITCH,.115,.05,.4)
    yt=5*t*(.2969*math.sqrt(xc)-.126*xc-.3516*xc**2+.2843*xc**3-.1015*xc**4)+.004*xc
    yc=-(m/q**2*(2*q*xc-xc**2) if xc<q else m/(1-q)**2*(1-2*q+2*q*xc-xc**2))
    a=math.radians(p-_wash(y)); u=xc*c; w=(yc+side*yt)*c
    return lx-u*math.cos(a)+w*math.sin(a), lz+u*math.sin(a)+w*math.cos(a)

def top_z(x,y):
    a,b=0.,1.
    for _ in range(40):
        k=(a+b)/2
        if foil('main',k,1,y)[0]>x: a=k
        else: b=k
    return foil('main',a,1,y)[1]

def loft(name,kind,material,n=22,ns=20):
    xs=[(1-math.cos(math.pi*i/n))/2 for i in range(n+1)]
    prof=[(x,1) for x in reversed(xs)]+[(x,-1) for x in xs[1:]]
    ys=[-TIP+2*TIP*j/ns for j in range(ns+1)]; k=len(prof); v=[];f=[]
    for y in ys:
        for x,s in prof:
            X,Z=foil(kind,x,s,y); v.append((X,y,Z))
    for j in range(ns):
        for i in range(k):
            a=j*k+i;b=j*k+(i+1)%k; f.append((a,b,b+k,a+k))
    f+= [tuple(range(k)),tuple(range(ns*k,ns*k+k))]
    o=_clean(mesh(name,v,f,material))
    o.data.set_sharp_from_angle(angle=math.radians(40)); return o

def plate(name,loops,y0,y1,material,bev=.0012,res=2,flat=False):
    """Bevelled plate from XZ outlines (first outer, others holes) between y0..y1. flat: outlines are XY, y0..y1 is z."""
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='2D'; c.fill_mode='BOTH'
    c.bevel_depth=bev; c.bevel_resolution=res; c.offset=-bev; c.extrude=abs(y1-y0)/2-bev
    for L in loops:
        s=c.splines.new('POLY'); s.points.add(len(L)-1); s.use_cyclic_u=True; s.use_smooth=True
        for p,q in zip(s.points,L): p.co=(q[0],q[1],0,1)
    t=bpy.data.objects.new(name+'_tmp',c); bpy.context.scene.collection.objects.link(t)
    me=bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(t); bpy.data.curves.remove(c)
    mid=(y0+y1)/2
    me.transform(Matrix.Translation((0,0,mid)) if flat else Matrix.Translation((0,mid,0))@Matrix.Rotation(math.pi/2,4,'X'))
    me.name=name; me.materials.clear(); me.materials.append(material)
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o)
    bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth=True
    w=o.modifiers.new('wn','WEIGHTED_NORMAL'); w.keep_sharp=True; w.weight=100
    return o

def rounded(pts,r,n=6):
    out=[]; N=len(pts); rs=r if isinstance(r,(list,tuple)) else [r]*N
    for i in range(N):
        p=Vector(pts[i]); a=Vector(pts[i-1])-p; b=Vector(pts[(i+1)%N])-p
        d=min(rs[i],a.length*.48,b.length*.48); A=p+a.normalized()*d; B=p+b.normalized()*d
        for k in range(n+1):
            t=k/n; out.append(tuple(A*(1-t)**2+p*2*t*(1-t)+B*t*t))
    return out

def spline(P,n=6):
    out=[]; Q=[P[0]]+P+[P[-1]]
    for i in range(1,len(Q)-2):
        for k in range(n):
            t=k/n; out.append(tuple(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3) for a,b,c,d in zip(*Q[i-1:i+3])))
    return out+[tuple(P[-1])]

def ribbon(C,round_start=True,round_end=True):
    """Outline around a centreline of (x,z,halfwidth)."""
    L=[];R=[];N=len(C)
    def nrm(i):
        a,b=C[max(0,i-1)],C[min(N-1,i+1)]; return Vector((b[0]-a[0],b[1]-a[1])).normalized()
    for i,(x,z,h) in enumerate(C):
        t=nrm(i); L.append((x-t.y*h,z+t.x*h)); R.append((x+t.y*h,z-t.x*h))
    def cap(i,s):
        x,z,h=C[i]; t=nrm(i)*s; m=Vector((-t.y,t.x))
        return [(x+h*(m.x*math.cos(a)+t.x*math.sin(a)),z+h*(m.y*math.cos(a)+t.y*math.sin(a))) for a in [math.pi*k/12 for k in range(1,12)]]
    return L+(cap(-1,1) if round_end else [])+R[::-1]+(cap(0,-1) if round_start else [])

class Bolts:
    """Socket-head bolts with washers, gathered into one mesh."""
    def __init__(s): s.v=[];s.f=[]
    def add(s,p,axis,r=.005,h=.005,seg=12):
        M=Vector(axis).to_track_quat('Z','Y').to_matrix(); p=Vector(p); k=h/.005
        # (radius/r, height, hexagonal?)
        P=[(1.55,-.001,0),(1.55,.0008*k,0),(1.45,.0011*k,0),(1.,.0011*k,0),(1.,.0044*k,0),(.88,.005*k,0),(.56,.005*k,1),(.52,.0022*k,1)]
        b=len(s.v); n=len(P)
        for i in range(seg):
            a=2*math.pi*i/seg; hx=math.cos(math.pi/6)/math.cos((a%(math.pi/3))-math.pi/6)
            for q,z,hexa in P:
                R=q*r*(hx if hexa else 1); s.v.append(p+M@Vector((R*math.cos(a),R*math.sin(a),z)))
        for i in range(seg):
            for j in range(n-1):
                A=b+i*n+j;B=b+((i+1)%seg)*n+j; s.f.append((A,B,B+1,A+1))
        s.f.append(tuple(b+i*n+n-1 for i in range(seg)))
        s.f.append(tuple(b+i*n for i in reversed(range(seg))))
    def make(s,name,m):
        o=_clean(mesh(name,s.v,s.f,m)); o.data.set_sharp_from_angle(angle=math.radians(35)); return o

def build():
    white=mat('wing_white',(.86,.87,.88),.28,coat=1.)
    blue=mat('wing_blue',(.02,.08,.65),.25,coat=1.)
    pink=mat('wing_pink',(.9,.05,.35),.3,coat=.6)
    carbon=mat('wing_carbon',(.018,.019,.022),.34,coat=1.)
    steel=mat('wing_steel',(.62,.63,.66),.25,1.)
    alloy=mat('wing_alloy',(.10,.105,.115),.38,.9)
    rubber=mat('wing_rubber',(.012,.012,.013),.8)
    O=[]; B=Bolts()
    O.append(loft('wing_main','main',white)); O.append(loft('wing_flap','flap',white,16,20))
    # gurney strip standing on the flap trailing edge
    n=20; v=[];f=[]
    for j in range(n+1):
        y=-TIP+2*TIP*j/n; x,z=foil('flap',1,1,y); a=math.radians(FPITCH-_wash(y)); U=Vector((-math.cos(a),0,math.sin(a))); W=Vector((math.sin(a),0,math.cos(a)))
        o0=Vector((x,y,z))
        for u,w in((-.016,-.0005),(-.016,.001),(-.002,.0014),(-.0014,.009),(-.0008,.0095),(.0003,.0095),(.0009,.009),(.0009,-.0016),(-.002,-.0016)): v.append(o0+U*u+W*w)
    k=9
    for j in range(n):
        for i in range(k):
            a=j*k+i;b=j*k+(i+1)%k; f.append((a,b,b+k,a+k))
    f+=[tuple(range(k)),tuple(range(n*k,n*k+k))]
    g=_clean(mesh('wing_gurney',v,f,carbon)); g.data.set_sharp_from_angle(angle=math.radians(50)); O.append(g)
    # flap slot brackets
    for i,y in enumerate((-.62,-.21,.21,.62)):
        a=foil('main',.80,0,y);b=foil('main',.93,0,y);c=foil('flap',.30,0,y);d=foil('flap',.62,0,y)
        low=(b[0]-.012,b[1]-.013)
        O.append(plate(f'wing_slot_bracket_{i}',[rounded([a,b,c,d,(d[0]+.004,d[1]-.014),low,(a[0]-.006,a[1]-.017)],.006,4)],y-.002,y+.002,carbon,.0007,1))
    ep=rounded([(-1.88,1.485),(-1.955,1.545),(-2.25,1.557),(-2.25,1.468),(-2.185,1.425),(-2.13,1.345),(-1.945,1.345),(-1.88,1.395)],
               [.03,.05,.018,.03,.05,.035,.04,.03],8)
    slots=[ribbon([(x,1.366,.0045),(x+.011,1.386,.0045),(x+.018,1.406,.0045)]) for x in(-2.075,-2.045,-2.015,-1.985)]
    for s,t in((1,'L'),(-1,'R')):
        O.append(plate(f'wing_endplate_{t}',[ep]+slots,s*.8185,s*.8265,blue,.0018,2))
        for i,(x,w) in enumerate(((-2.02,.013),(-1.993,.006))): # raised pink slashes
            O.append(plate(f'wing_slash_{t}{i}',[rounded([(x,1.487),(x+w,1.487),(x+w+.030,1.536),(x+.030,1.536)],.002,3)],s*.826,s*.8274,pink,.0004,1))
        for kd,xc in(('main',.22),('main',.66),('flap',.38)):
            x,z=foil(kd,xc,0,.82); B.add((x,s*.8265,z),(0,s,0),.0052,.0035)
        # swan-neck upright
        y=s*UY; sf=lambda x:top_z(x,UY)
        C=spline([(-2.100,sf(-2.1)+.0145,.015),(-2.045,sf(-2.045)+.0205,.021),(-1.970,sf(-1.97)+.036,.026),(-1.895,1.514,.029),(-1.846,1.468,.029),
                  (-1.826,1.395,.029),(-1.834,1.300,.031),(-1.864,1.185,.035),(-1.905,1.075,.041),(-1.950,.978,.050)])
        out=[(a,max(b,.985)) for a,b in ribbon(C,True,False)]
        cl=[(a,b,min(.0145,h*.40)) for a,b,h in C if 1.115<b<1.35 and a>-1.9]
        O.append(plate(f'wing_upright_{t}',[out,ribbon(cl)],y-.006,y+.006,carbon,.0022,2))
        # curved saddle bonded and bolted on the wing's top skin
        xs=[-2.115+.115*i/14 for i in range(15)]
        O.append(plate(f'wing_saddle_{t}',[[(x,sf(x)-.001) for x in xs]+[(x,sf(x)+.0045) for x in reversed(xs)]],y-.025,y+.025,alloy,.0010,2))
        for x in(-2.100,-2.0575,-2.015):
            sl=(sf(x-.005)-sf(x+.005))/.01
            for q in(-.0155,.0155): B.add((x,y+q,sf(x)+.0045),(sl,0,1),.0042,.0048)
        # foot: gasket, base plate, two cheeks
        def rect(l,w,r): return [rounded([(-1.95-l,y-w),(-1.95+l,y-w),(-1.95+l,y+w),(-1.95-l,y+w)],r,6)]
        O.append(plate(f'wing_gasket_{t}',rect(.084,.040,.018),.980,.9825,rubber,.0005,1,True))
        O.append(plate(f'wing_foot_{t}',rect(.081,.037,.016),.982,.990,alloy,.0018,3,True))
        for q in(-1,1):
            O.append(plate(f'wing_cheek_{t}{"ab"[q>0]}',[rounded([(-2.002,.989),(-1.888,.989),(-1.888,1.004),(-1.905,1.040),(-1.965,1.040),(-2.002,1.004)],[.001,.001,.008,.012,.012,.008],5)],y+q*.0058,y+q*.0108,alloy,.0010,2))
            for x,z in((-1.965,1.008),(-1.922,1.022)): B.add((x,y+q*.0108,z),(0,q,0),.0050,.0050)
            for x in(-2.014,-1.886): B.add((x,y+q*.0235,.990),(0,0,1),.0060,.0065)
    O.append(B.make('wing_bolts',steel))
    return O
