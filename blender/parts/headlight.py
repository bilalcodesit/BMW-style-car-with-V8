"""LEFT headlight interior unit. Origin = unit centre, faces +X, outboard = +Y. No outer lens.
Emissive materials: headlight_drl, headlight_main, headlight_indicator (switch Emission Strength)."""
import bpy, math
from mathutils import Vector
from common import *

def xf(y):                       # front face sweeps rearward toward the outboard corner
    return -.034*max(0.,(y+.19)/.38)**1.6
def P(y,z,d): return (xf(y)-d,y,z)
def top(y): return -.005+.055*(y+.19)/.38
def bot(y): return -.05+.038*(y+.17)/.33

def ring(poly,inset,d,r=.004,seg=4,sub=6):
    """Offset convex CCW (y,z) polygon inward, round corners, subdivide edges -> 3D ring."""
    n=len(poly); Q=[Vector(p) for p in poly]
    N=[]
    for i in range(n):
        t=(Q[(i+1)%n]-Q[i]).normalized(); N.append(Vector((-t.y,t.x)))
    C=[]
    for i in range(n):
        a,b=N[i-1],N[i]; C.append(Q[i]+(a+b)*(inset/(1+a.dot(b))))
    r=max(r-inset,.0004); arcs=[]
    for i in range(n):
        a,b=N[i-1],N[i]; o=C[i]+(a+b)*(r/(1+a.dot(b)))
        a0=math.atan2(-a.y,-a.x); da=math.atan2(-b.y,-b.x)-a0
        da=(da+math.pi)%(2*math.pi)-math.pi
        arcs.append([o+Vector((math.cos(a0+da*k/seg),math.sin(a0+da*k/seg)))*r for k in range(seg+1)])
    out=[]
    for i in range(n):
        out+=arcs[i]; e,f=arcs[i][-1],arcs[(i+1)%n][0]
        out+=[e.lerp(f,k/sub) for k in range(1,sub)]
    return [P(p.x,p.y,d) for p in out]

def loft(name,rings,m,back=True,front=True,angle=35):
    """Rings run back -> front; outward normals."""
    n=len(rings[0]); v=[p for r in rings for p in r]; f=[]
    for j in range(len(rings)-1):
        for i in range(n):
            k=(i+1)%n; f.append((j*n+i,j*n+k,(j+1)*n+k,(j+1)*n+i))
    if back: f.append(tuple(reversed(range(n))))
    if front: f.append(tuple(range((len(rings)-1)*n,len(rings)*n)))
    o=mesh(name,v,f,m); o.data.set_sharp_from_angle(angle=math.radians(angle)); return o

def prism(name,poly,d0,d1,m,bev=.001,r=.002,sub=2):
    """Solid from depth d0 (rear) to d1 (front) with a rounded front edge."""
    return loft(name,[ring(poly,0,d0,r,sub=sub),ring(poly,0,d1+bev,r,sub=sub),
        ring(poly,bev*.3,d1+bev*.3,r,sub=sub),ring(poly,bev,d1,r,sub=sub)],m,angle=50)

def quad(cy,cz,h,lean=.2,slope=.13):      # skewed square, sides lean outboard
    return [(cy+a*h+lean*b*h,cz+b*h+slope*a*h) for a,b in((-1,-1),(1,-1),(1,1),(-1,1))]

def build():
    O=[]
    gloss=mat('headlight_bezel_black',(.006,.006,.008),.12,coat=1.)
    satin=mat('headlight_satin_graphite',(.05,.052,.06),.32,.7)
    shell=mat('headlight_shell',(.02,.02,.022),.55)
    chrome=mat('headlight_reflector',(.85,.87,.9),.07,1.)
    accent=mat('headlight_accent_cobalt',(.02,.08,.65),.22,.6,coat=1.)
    glass=mat('headlight_projector_glass',(.96,.98,1.),.01,trans=1.,ior=1.45)
    drl=mat('headlight_drl',(.9,.93,1.),.25,emit=(.86,.93,1.),strength=3.)
    main=mat('headlight_main',(.95,.96,1.),.2,emit=(.93,.96,1.),strength=6.)
    ind=mat('headlight_indicator',(.9,.32,.02),.25,emit=(1.,.3,.01),strength=1.2)

    # ---- bezel tray: outer skin, rolled rim, deep inner wall, floor (one closed skin)
    T=[(-.172,bot(-.172)),(.156,bot(.156)),(.19,.05),(-.19,top(-.19))]
    R=lambda i,d:ring(T,i,d,.008,5,14)
    rs=[R(.004,.060),R(.0015,.058),R(0,.054),R(0,.003),R(.0006,.0012),R(.002,.0),R(.0035,.0),
        R(.0048,.0012),R(.0053,.003),R(.0060,.016),R(.0068,.0165),R(.0072,.018),R(.0078,.046),R(.0092,.049)]
    floor=[]
    for x,y,z in rs[-1]:
        yy=max(-.165,min(.16,y)); floor.append(P(yy,(top(yy)+bot(yy))/2,.049))
    O.append(loft('headlight_tray',rs+[floor],gloss,back=True,front=False,angle=40))

    # ---- two square projectors
    for i,cy in enumerate((-.139,-.090)):
        cz=(top(cy)+bot(cy))/2+.0012; q=quad(cy,cz,.0152); n=f'headlight_projector{i+1}_'
        r=lambda a,d:ring(q,a,d,.005,5,3)
        d0=.007+.002*i
        O.append(loft(n+'pod',[r(-.001,.050),r(-.001,d0+.012),r(0,d0+.011),r(0,d0+.0012),r(.0004,d0+.0004),
            r(.0012,d0),r(.0022,d0),r(.0028,d0+.0006),r(.0030,d0+.006)],satin,front=False))
        O.append(loft(n+'accent',[r(-.0007,d0+.0095),r(-.0011,d0+.0091),r(-.0011,d0+.0074),r(-.0007,d0+.007),r(.0004,d0+.007)],accent,False,False))
        # reflector funnel (inward facing) and light source at its base
        O.append(loft(n+'reflector',[r(.0030,d0+.006),r(.0034,d0+.010),r(.0046,d0+.018),r(.0066,d0+.025),r(.0082,d0+.028)],chrome,False,False))
        O.append(prism(n+'led',quad(cy,cz,.0078),d0+.030,d0+.0262,main,.0006,.002))
        O.append(prism(n+'cutoff',[(cy-.0085,cz-.0020),(cy+.0010,cz-.0008),(cy+.0085,cz+.0014),(cy+.0085,cz+.0026),(cy-.0085,cz-.0008)],d0+.026,d0+.0235,satin,.0003,.0003))
        # solid glass block: flat rear, cushion-shaped front
        L=[r(.0040,d0+.0070),r(.0031,d0+.0064),r(.0031,d0+.0036)]; base=r(.0031,0); c=(cy,cz)
        for k in range(1,9):
            t=k/9.; s=math.cos(t*math.pi/2); h=.0048*math.sin(t*math.pi/2)
            L.append([P(c[0]+(p[1]-c[0])*s,c[1]+(p[2]-c[1])*s,d0+.0036-h) for p in base])
        O.append(loft(n+'lens',L,glass,angle=60))

    # ---- light signature: three stacked blades, long -> short, rising outboard
    SL=.20
    def blade(y0,y1,off,w0,w1,g=0.):
        z=lambda y:.0335+SL*(y-.17)-off
        return [(y0-g,z(y0)-w0/2-g),(y1-.004+g,z(y1)-w1/2-g),(y1+g,z(y1)+w1/2+g),(y0+.012-g,z(y0+.012)+w0/2+g)]
    for i,(y0,y1,off,d) in enumerate(((-.046,.171,0,.010),(.040,.163,.0150,.014),(.092,.1555,.0290,.018))):
        n=f'headlight_blade{i+1}_'
        O.append(prism(n+'carrier',blade(y0,y1,off,.0026,.0062,.0012),.049,d+.006,satin,.0008,.0014,12))
        O.append(prism(n+'light',blade(y0,y1,off,.0026,.0062),d+.008,d,drl,.0012,.0010,12))

    # ---- fine strakes on the tray floor in the gaps
    for i,(y0,y1,off) in enumerate(((-.048,.026,.0125),(-.044,.028,.0185),(.010,.150,.0076),(.052,.144,.0222))):
        O.append(prism(f'headlight_strake{i+1}',blade(y0,y1,off,.0012,.0016),.049,.030 if off>.01 and i<2 else .034,satin,.0004,.0005,8))

    # ---- indicator light-pipe on a ledge along the lower wall
    lo=lambda y:bot(y)+.0062
    S=lambda a,b,h0,h1:[(a,lo(a)+h0),(b,lo(b)+h0),(b+.004,lo(b)+h1),(a+.002,lo(a)+h1)]
    O.append(prism('headlight_indicator_ledge',S(-.158,.146,-.002,.0034),.049,.017,satin,.0006,.0008,12))
    O.append(prism('headlight_indicator_strip',S(-.155,.143,.0002,.0027),.020,.0135,ind,.0007,.0008,12))

    # ---- rear service detail: LED driver, connector, aim adjusters
    def rear(name,y,z,sy,sz,d0,d1,m):
        q=[(y-sy,z-sz),(y+sy,z-sz),(y+sy,z+sz),(y-sy,z+sz)]
        O.append(loft(name,[ring(q,.001,d1,.002),ring(q,0,d1-.001,.002),ring(q,0,d0,.002)],m))
    rear('headlight_driver',-.105,-.020,.036,.014,.058,.076,shell)
    for k in range(6): rear(f'headlight_driver_fin{k+1}',-.135+k*.012,-.020,.0014,.012,.075,.086,satin)
    rear('headlight_connector',-.040,-.012,.012,.008,.058,.080,shell)
    for k,(y,z) in enumerate(((.02,.0),(.12,.018))):
        o=lathe(f'headlight_adjuster{k+1}',[(0,0),(.0045,0),(.005,.0006),(.005,.012),(0,.012)],satin,20,'X')
        o.data.transform(__import__('mathutils').Matrix.Translation((xf(y)-.0695,y,z))); o.data.set_sharp_from_angle(angle=.6); O.append(o)
    return O
