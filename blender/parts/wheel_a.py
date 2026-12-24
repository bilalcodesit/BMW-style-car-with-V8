"""wheel_a: original forged track rim. Axle = Y, outer face -Y, centred on origin. Spin every object about Y."""
import bpy, bmesh, math
from common import *

N='wheel_a'

def _soft(pts, r, closed=True, seg=2):
    """Round polygon corners. r: one width or one per corner."""
    out=[]; n=len(pts); rr=r if hasattr(r,'__len__') else [r]*n
    for i,p in enumerate(pts):
        if not closed and i in(0,n-1): out.append(tuple(p)); continue
        p=Vector((*p,0)); a=Vector((*pts[i-1],0))-p; b=Vector((*pts[(i+1)%n],0))-p
        p0=p+a.normalized()*min(rr[i],a.length*.45); p1=p+b.normalized()*min(rr[i],b.length*.45)
        for k in range(seg+1):
            t=k/seg; q=p0*(1-t)**2+p*2*t*(1-t)+p1*t*t; out.append((q.x,q.y))
    return out

def _finish(o, weld=True):
    b=bmesh.new(); b.from_mesh(o.data)
    if weld: bmesh.ops.remove_doubles(b,verts=b.verts,dist=1e-6)
    bmesh.ops.recalc_face_normals(b,faces=b.faces); b.to_mesh(o.data); b.free()
    for p in o.data.polygons: p.use_smooth=True
    m=o.modifiers.new('wn','WEIGHTED_NORMAL'); m.mode='FACE_AREA'; m.weight=80
    return o

def _smooth(t):
    t=max(0,min(1,t)); return t*t*(3-2*t)

def build():
    gun=mat(N+'_gunmetal',(.17,.18,.2),.32,1.,coat=.35)
    mach=mat(N+'_machined',(.78,.79,.81),.16,1.)
    blue=mat(N+'_blue',(.02,.08,.65),.22,1.,coat=.5)
    steel=mat(N+'_steel',(.45,.46,.48),.28,1.)
    black=mat(N+'_black',(.012,.012,.014),.5)
    objs=[]

    # ---- barrel: closed (radius, y) section, outer skin then inner skin
    prof=[(.2550,-.1350),(.2550,-.1265),(.2415,-.1225),(.2400,-.0830),(.2430,-.0780),(.2400,-.0720),
          (.2200,-.0440),(.2200,.0150),(.2400,.0560),(.2430,.0800),(.2400,.0860),(.2415,.1225),(.2550,.1265),(.2550,.1350),
          (.2440,.1350),(.2330,.1220),(.2310,.0600),(.2120,.0180),(.2120,-.0400),(.2250,-.0640),(.2260,-.1130),
          (.2310,-.1200),(.2330,-.1270),(.2420,-.1310),(.2440,-.1350)]
    p=_soft(prof,.0022); p.append(p[0])
    rim=lathe(N+'_barrel',p,gun,seg=96); rim.data.materials.append(mach); _finish(rim)
    for f in rim.data.polygons:      # machined lip + its inner step
        c=f.center; r=math.hypot(c.x,c.z)
        if c.y<(-.1292 if r>.25 else -.1267): f.material_index=1
    objs.append(rim)

    # ---- spokes: five roots, each splitting into two twisted blades
    v=[];f=[]; ST=23; R0,R1=.044,.2305
    for s in range(5):
        for side in(-1,1):
            base=len(v); n=0
            for i in range(ST):
                t=i/(ST-1); t=t+.10*math.sin(2*math.pi*t)*-1*.5   # denser at both ends
                r=R0+(R1-R0)*t
                ang=math.radians(90+72*s + 17*t**1.35 + side*(3.2+10.8*_smooth((t-.12)/.88)))
                flare=max(0,(t-.86)/.14)**2; root=max(0,1-t/.22)**2
                hw=(.0098-.0024*t)+.0055*flare+.0035*root
                hd=(.0225-.0065*t)+.0030*flare
                yc=-.0575-.0395*t**1.7                          # concave face
                tw=math.radians(side*4+24*_smooth(t))
                g=.42*_smooth((t-.16)/.14)*_smooth((.93-t)/.12)  # milled channel, fades at both ends
                sec=[(-.80,1),(-1,.7),(-1,-.72),(-.74,-1),(-.50,-1),(-.36,-1+g),(.36,-1+g),(.50,-1),(.74,-1),(1,-.72),(1,.7),(.80,1)]
                sec=_soft([(a*hw,b*hd) for a,b in sec],[.0012]*3+[.0008]*6+[.0012]*3,seg=2)
                n=len(sec)
                for a,b in sec:
                    u=a*math.cos(tw)-b*math.sin(tw); w=a*math.sin(tw)+b*math.cos(tw)
                    q=ang+u/max(r,.05); v.append((r*math.cos(q),yc+w,r*math.sin(q)))
            for i in range(ST-1):
                for k in range(n):
                    a=base+i*n+k; b=base+i*n+(k+1)%n; f.append((a,b,b+n,a+n))
            f.append(tuple(range(base,base+n))); f.append(tuple(range(base+(ST-1)*n,base+ST*n)))
    objs.append(_finish(mesh(N+'_spokes',v,f,gun),False))

    # ---- hub with stepped nut seat and open bore
    h=[(.0300,-.0790),(.0470,-.0790),(.0485,-.0850),(.0570,-.0850),(.0620,-.0800),(.0640,-.0350),(.0720,-.0220),(.0720,-.0100),(.0300,-.0100)]
    h=_soft(h,.0016); h.append(h[0])
    objs.append(_finish(lathe(N+'_hub',h,gun,seg=64)))

    # ---- centre-lock nut: castellated crown, one locked vertex ring per profile point
    SEG=96
    def crown(a):                      # 0 in the 6 slots, 1 on the lugs
        x=abs(((a/(math.pi/3))%1)-.5)*2
        return _smooth((1-x-.22)/.16)
    rings=[(.0285,-.0720,0),(.0450,-.0800,0),(.0458,-.0812,0),(.0458,-.0850,0),(.0448,-.0862,0),(.0400,-.0868,0),(.0392,-.0880,.6),
           (.0386,-.0900,1),(.0368,-.1110,1),(.0360,-.1124,1),(.0346,-.1130,1),(.0275,-.1130,0),(.0262,-.1124,0),(.0256,-.1108,0),(.0256,-.0720,0)]
    v=[];f=[];m=len(rings)
    for i in range(SEG):
        a=2*math.pi*i/SEG; k=crown(a)
        for r,y,d in rings:
            q=r-.0070*d*(1-k); v.append((q*math.cos(a),y,q*math.sin(a)))
    for i in range(SEG):
        for j in range(m):
            a=i*m+j; b=i*m+(j+1)%m; c=((i+1)%SEG)*m; f.append((a,b,c+(j+1)%m,c+j))
    nut=_finish(mesh(N+'_nut',v,f,blue),False); objs.append(nut)

    # ---- steel spindle end inside the nut, with a dark centre drilling
    sp=_soft([(0,-.0980),(.0085,-.0980),(.0100,-.1060),(.0205,-.1060),(.0232,-.1030),(.0232,-.0750),(0,-.0750)],.0010,closed=False)
    spi=_finish(lathe(N+'_spindle',sp,steel,seg=48)); spi.data.materials.append(black)
    for q in spi.data.polygons:
        if math.hypot(q.center.x,q.center.z)<.0088 and q.center.y<-.09: q.material_index=1
    objs.append(spi)

    # ---- valve stem between two spoke pairs, leaning toward the axle
    a=math.radians(90+36+17); c,s=math.cos(a),math.sin(a)
    P=lambda r,y:Vector((r*c,y,r*s))
    def pin(name,p0,p1,rad,m):         # bevelled pin as a real mesh, origin kept on the axle
        L=(p1-p0).length
        o=lathe(name,_soft([(0,0),(rad,0),(rad,L),(0,L)],.0010,closed=False),m,seg=16,axis='Z')
        R=(p1-p0).to_track_quat('Z','Y')
        for q in o.data.vertices: q.co=R@q.co+p0
        return _finish(o)
    objs.append(pin(N+'_valve_stem',P(.2275,-.0900),P(.2150,-.0990),.0030,steel))
    objs.append(pin(N+'_valve_cap',P(.2160,-.0983),P(.2060,-.1055),.0042,black))
    return objs
