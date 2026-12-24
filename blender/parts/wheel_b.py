"""wheel_b: deep-dish crossed-lattice motorsport rim. Axle = Y, outer face = -Y, origin = centre."""
import bpy, bmesh, math
from mathutils import Vector
from common import *
P='wheel_b_'
N=12                      # hub nodes; each sends one spoke each way
TWIST=math.radians(37.5)  # 1.25 node pitches, so the 24 rim feet are evenly spaced
R0,R1=.054,.212

def fillet(pts,closed=True):
    """pts: (r,y,fillet radius, tag). Rounds corners; returns points and a tag per outgoing segment."""
    out=[];tags=[];n=len(pts)
    for i,(r,y,f,t) in enumerate(pts):
        p=Vector((r,y))
        if f==0 or (not closed and i in(0,n-1)): out.append(p);tags.append(t);continue
        a=Vector(pts[i-1][:2])-p; b=Vector(pts[(i+1)%n][:2])-p
        d=min(f,a.length*.45,b.length*.45); A=p+a.normalized()*d; B=p+b.normalized()*d
        for k in range(4):
            u=k/3; out.append(A*(1-u)**2+p*2*u*(1-u)+B*u*u); tags.append(t if k==3 or t==pts[i-1][3] else pts[i-1][3])
    return out,tags

def ring(name,pts,mats,seg=128):
    q,tags=fillet(pts); n=len(q); v=[];f=[];mi=[]
    for i in range(seg):
        a=2*math.pi*i/seg; v+=[(p.x*math.cos(a),p.y,p.x*math.sin(a)) for p in q]
    for i in range(seg):
        for j in range(n):
            k=(j+1)%n;a=i*n;b=((i+1)%seg)*n; f.append((a+j,a+k,b+k,b+j)); mi.append(tags[j])
    return finish(mesh(name,v,f),mats,mi)

def finish(o,mats,mi=None,sharp=40):
    me=o.data; me.materials.clear()
    for m in mats: me.materials.append(m)
    bm=bmesh.new(); bm.from_mesh(me)
    if mi:
        for f,i in zip(bm.faces,mi): f.material_index=i
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free()
    me.set_sharp_from_angle(angle=math.radians(sharp))
    w=o.modifiers.new('wn','WEIGHTED_NORMAL'); w.keep_sharp=True
    return o

def loft(v,f,secs):
    b=len(v); n=len(secs[0])
    for s in secs: v.extend(s)
    for i in range(len(secs)-1):
        for j in range(n):
            k=(j+1)%n; f.append((b+i*n+j,b+i*n+k,b+(i+1)*n+k,b+(i+1)*n+j))
    f.append(tuple(b+j for j in range(n))); f.append(tuple(b+(len(secs)-1)*n+j for j in reversed(range(n))))

def disc(cx,cz,r,y,sides,rot=0):
    return [(cx+r*math.cos(rot+2*math.pi*k/sides),y,cz+r*math.sin(rot+2*math.pi*k/sides)) for k in range(sides)]

def lattice(name,m):
    v=[];f=[]; S=22
    for i in range(N):
        a=2*math.pi*i/N
        for sg in(-1,1):
            pol=lambda r,e: Vector((r*math.cos(e),0,r*math.sin(e)))
            A,B=pol(R0,a),pol(R1,a+sg*TWIST)
            def path(t):   # near-straight: a touch of sweep spreads the crossings out from the hub
                return A.lerp(B,t)*.8+pol(R0+(R1-R0)*t,a+sg*TWIST*t)*.2
            secs=[]
            for k in range(S+1):
                t=u=k/S; c=path(t); side=(path(t+.01)-path(t-.01)).normalized().cross(Vector((0,1,0)))
                w=.0062+.0030*(1-u)**4+.0042*max(0,(u-.72)/.28)**2        # half width, flared at both ends
                y=-.060+.010*math.sin(math.pi*min(1,u)*.9)+.004*u         # gently concave face
                back=-.018-.016*u                                       # deep root, slimmer at rim
                h=back-y
                prof=[(-.74,back),(-1,back-.12*h),(-1,y+.24*h),(-.90,y+.115*h),(-.66,y+.045*h),(-.34,y+.012*h),(0,y),
                      (.34,y+.012*h),(.66,y+.045*h),(.90,y+.115*h),(1,y+.24*h),(1,back-.12*h),(.74,back)]
                secs.append([tuple(c+side*(q*w)+Vector((0,yy,0))) for q,yy in prof])
            loft(v,f,secs)
    return finish(mesh(name,v,f),[m],sharp=50)

def bolts(name,m,r,y,count,phase,size):
    v=[];f=[]
    for i in range(count):
        a=phase+2*math.pi*i/count; x,z=r*math.cos(a),r*math.sin(a)
        loft(v,f,[disc(x,z,size*q,y+d*size,12) for q,d in((1.35,.4),(1.35,-.18),(1.2,-.32))])
        loft(v,f,[disc(x,z,size*q,y+d*size,6,a) for q,d in((1,0),(1,-.95),(.84,-1.15))])
    return finish(mesh(name,v,f),[m],sharp=25)

def build():
    white=mat(P+'white',(.86,.87,.88),.28,0,coat=1)
    pol=mat(P+'polished',(.90,.91,.93),.07,1)
    steel=mat(P+'bolt',(.62,.64,.68),.20,1)
    dark=mat(P+'dark',(.02,.02,.024),.35,.6)
    o=[]
    # closed section (r, y, corner radius, 0=white 1=polished); index 1 runs over lip and dish
    o.append(ring(P+'rim',[
        (.2330,-.0500,.003,1),(.2415,-.1180,.006,1),(.2470,-.1350,.004,1),(.2550,-.1350,.004,1),
        (.2550,-.1260,.003,0),(.2425,-.1210,.004,0),(.2400,-.0800,.006,0),(.2380,-.0440,.008,0),(.2210,-.0280,.008,0),
        (.2210,.0180,.008,0),(.2360,.0380,.008,0),(.2410,.1200,.004,0),(.2550,.1260,.003,0),(.2550,.1350,.004,0),
        (.2470,.1350,.004,0),(.2330,.1150,.008,0),(.2280,.0420,.008,0),(.2140,.0220,.008,0),(.2130,-.0250,.004,0),(.2150,-.0500,.002,0)],
        [white,pol],144))
    # bolted flange the lattice runs into
    o.append(ring(P+'flange',[(.2055,-.0580,.0025,0),(.2325,-.0580,.0020,0),(.2325,-.0460,.001,0),(.2160,-.0300,.003,0),(.2055,-.0330,.003,0)],[white],144))
    o.append(lattice(P+'lattice',white))
    o.append(ring(P+'hub',[(.0360,-.0600,.002,0),(.0400,-.0680,.003,0),(.0560,-.0680,.005,0),(.0660,-.0600,.004,0),(.0680,-.0200,.004,0),
        (.0760,.0050,.004,0),(.0760,.0120,.002,0),(.0360,.0120,.002,0)],[white],96))
    o.append(bolts(P+'rim_bolts',steel,.2195,-.0580,48,math.radians(3.75),.0034))
    o.append(bolts(P+'hub_bolts',steel,.0490,-.0680,12,math.radians(15),.0030))
    # single centre-lock nut: seat, hexagon, bored spindle end
    o.append(ring(P+'nut_seat',[(.0200,-.0660,.001,0),(.0345,-.0660,.002,0),(.0375,-.0590,.001,0),(.0375,-.0300,.001,0),(.0200,-.0300,.001,0)],[pol],72))
    v=[];f=[]; loft(v,f,[disc(0,0,r,y,6) for r,y in((.0300,-.0600),(.0300,-.0870),(.0285,-.0895),(.0205,-.0905),(.0190,-.0890),(.0180,-.0760))])
    o.append(finish(mesh(P+'nut',v,f),[steel],sharp=25))
    v=[];f=[]; loft(v,f,[disc(0,0,r,y,32) for r,y in((.0150,-.0700),(.0150,-.0835),(.0138,-.0848),(.0085,-.0848),(.0078,-.0838),(.0075,-.0740))])
    o.append(finish(mesh(P+'spindle',v,f),[dark],sharp=30))
    # valve stem, angled in from the dish wall
    a=math.radians(90); u=Vector((math.cos(a),0,math.sin(a))); d=(-u*.55+Vector((0,-1,0))).normalized(); p=u*.2375+Vector((0,-.084,0))
    s=d.orthogonal().normalized(); t=d.cross(s); v=[];f=[]
    loft(v,f,[[tuple(p+d*l+(s*math.cos(2*math.pi*k/14)+t*math.sin(2*math.pi*k/14))*r) for k in range(14)]
        for l,r in((-.002,.0060),(.004,.0060),(.0055,.0040),(.014,.0040),(.0145,.0048),(.026,.0048),(.0275,.0036))])
    o.append(finish(mesh(P+'valve',v,f),[dark],sharp=35))
    return o
