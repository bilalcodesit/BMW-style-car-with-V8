"""Slim racing door mirrors, car coordinates. Objects per side (_L is +Y, _R is -Y):
mirrors_stalk, mirrors_shell, mirrors_glass (origin = tilt pivot), mirrors_indicator (own material per side)."""
from common import *
import bmesh, os
A,B,N,D=.100,.055,2.6,.096      # half width, half height, squareness, depth
CX,CY,CZ,XR=.55,.97,1.02,-.046  # shell centre, rim plane
P,Q=2.,2.3
def _T(w): return 1-.30*max(0,min(1,(w/A+1)/2))**1.6
def _nose(w,u): return XR+D*u-.022*u*(w/A+1)/2
def _place(sg,x,w,z): return Vector((CX+x,sg*(CY+w),CZ+z+.05*w))
def _outline(th,s=1.,d=0.):
    c,k=math.cos(th),math.sin(th)
    w=s*(A-d)*math.copysign(abs(c)**(2/N),c); z=s*(B-d)*math.copysign(abs(k)**(2/N),k)
    return w,z*_T(w)
def _surf(w,z):
    r=(abs(w/A)**N+abs(z/(B*_T(w)))**N)**(1/N); u=max(0,1-min(r,1)**Q)**(1/P)
    return Vector((_nose(w,u),w,z))
def _off(w,z,h):
    e=2e-4; n=(_surf(w+e,z)-_surf(w-e,z)).cross(_surf(w,z+e)-_surf(w,z-e)).normalized()
    if n.x<0: n=-n
    return _surf(w,z)+n*h
def _rings(rings,cap0,cap1):
    n=len(rings[0]); v=[p for r in rings for p in r]; f=[]; tag=[]
    for i in range(len(rings)-1):
        for j in range(n):
            k=(j+1)%n; f.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j)); tag.append((i,j))
    for i,c in ((0,cap0),(len(rings)-1,cap1)):
        if c is not None:
            v.append(c); m=len(v)-1
            for j in range(n): f.append((m,i*n+j,i*n+(j+1)%n)); tag.append((i,j))
    return v,f,tag
def _solid(name,v,f,mats,idx=None,pivot=None):
    if pivot is not None: v=[Vector(p)-pivot for p in v]
    o=mesh(name,v,f,mats[0])
    for m in mats[1:]: o.data.materials.append(m)
    if idx:
        for p,i in zip(o.data.polygons,idx): p.material_index=i
    b=bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b,faces=b.faces); b.to_mesh(o.data); b.free()
    if pivot is not None: o.location=pivot
    return o
def _carbon():
    m=bpy.data.materials.get('mirrors_carbon')
    if m: return m
    m=mat('mirrors_carbon',(.02,.02,.022),.32,coat=1.)
    S=64; im=bpy.data.images.new('mirrors_weave',S,S); px=[]
    for y in range(S):
        for x in range(S):
            i,j=x//8,y//8; warp=(i+j)%4<2; t=((x if warp else y)%8+.5)/8
            g=(.15 if warp else .075)*(.5+.5*math.sin(math.pi*t)); px+=[g,g,g*1.05,1]
    im.pixels=px; im.pack()
    nt=m.node_tree; t=nt.nodes.new('ShaderNodeTexImage'); t.image=im
    nt.links.new(t.outputs[0],next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color']); return m
def _side(sg,tag):
    white=mat('mirrors_white',(.86,.87,.88),.22,coat=1.); blue=mat('mirrors_blue',(.02,.08,.65),.22,coat=1.)
    black=mat('mirrors_black',(.012,.012,.014),.45); glassm=mat('mirrors_glass',(.93,.95,.97),.015,1.)
    amber=mat('mirrors_amber_'+tag,(1,.30,.01),.12,emit=(1,.28,.01),strength=.6,coat=1.); steel=mat('mirrors_steel',(.6,.61,.63),.25,1.)
    # shell: nose -> rim -> rolled lip -> inner well; paint split along a fine groove
    a1,a2=.0032,.0083; half=[a1,a2]+[.03+(math.pi-.06)*i/32 for i in range(33)]+[math.pi-a2,math.pi-a1]
    ths=half+[t+math.pi for t in half]; n=len(ths); h=n//2; groove={0,h-1,h,n-1}
    rings=[];K=14
    for i in range(1,K+1):
        ph=math.pi/2*(1-i/K); u=math.sin(ph); s=(1-u**P)**(1/Q); r=[]
        for j,t in enumerate(ths):
            g=.0013*min(1,i/4) if j in groove else 0
            w,z=_outline(t,s*(1-g/A)); r.append(_place(sg,_nose(w,u)-g,w,z))
        rings.append(r)
    for d,x in ((.0006,-.0018),(.0019,-.0028),(.0035,-.0024),(.0043,-.0008),(.0046,.0125)):
        r=[]
        for t in ths:
            w,z=_outline(t,1,d); r.append(_place(sg,XR+x,w,z))
        rings.append(r)
    v,f,tg=_rings(rings,_place(sg,_nose(0,1),0,0),_place(sg,XR+.0125,0,0))
    seam={h-1,n-1}  # groove floor only
    idx=[2 if (i>=K+1 or j in seam) else (0 if j<h else 1) for i,j in tg]
    out=[_solid('mirrors_shell_'+tag,v,f,[white,blue,black],idx)]
    # glass: convex, bevelled edge, toed in to the driver
    piv=_place(sg,XR+.0055,0,0); rings=[]; th=[2*math.pi*i/72 for i in range(72)]
    def gl(d,x,s=1):
        r=[]
        for t in th:
            w,z=_outline(t,s,d); a=math.radians(2); r.append(_place(sg,XR+.0055+x+.0022*(w*w/A/A+z*z/B/B)+w*math.sin(a),w,z))
        return r
    rings=[gl(.0062,.003),gl(.0062,-.0002),gl(.0068,-.0009),gl(.0080,-.0014)]+[gl(.0080,-.0014,s) for s in(.8,.55,.3)]
    v,f,_=_rings(rings,_place(sg,XR+.0085,0,0),_place(sg,XR+.0041,0,0))
    out.append(_solid('mirrors_glass_'+tag,v,f,[glassm],None,piv))
    # indicator: dark bezel in shell mesh style + raised amber lens
    def strip(name,w0,w1,z0,z1,ht,m):
        M=24; sec=[(0,-.0008),(0,ht*.6),(.12,ht*.92),(.3,ht),(.7,ht),(.88,ht*.92),(1,ht*.6),(1,-.0008)]; R=[]
        for i in range(M+1):
            q=i/M; w=w0+(w1-w0)*math.sin(q*math.pi/2)**.9; e=min(1,.25+min(q,1-q)*9); e=math.sqrt(e); zc=(z0+z1)/2; hz=(z1-z0)/2*e
            R.append([_place(sg,*_off(w,zc+hz*(2*a-1),b)) for a,b in sec])
        c0=sum(R[0],Vector())/8; c1=sum(R[-1],Vector())/8
        v,f,_=_rings(R,c0,c1); return _solid(name,v,f,[m])
    out.append(strip('mirrors_bezel_'+tag,.008,.0985,.0036,.0118,.0006,black))
    out.append(strip('mirrors_indicator_'+tag,.0105,.0980,.0050,.0104,.0016,amber))
    # stalk: aerofoil section swept along a gooseneck
    b=[Vector((.800,.922)),Vector((.806,.972)),Vector((.868,.958)),Vector((.925,.990))]
    M,H=26,14; R=[]; ln=[]; L=0; prev=None
    xs=[.5*(1+math.cos(math.pi*i/H)) for i in range(H+1)]
    def th_(c): return 5*(.2969*math.sqrt(c)-.126*c-.3516*c*c+.2843*c**3-.1036*c**4)
    sec=[(c,th_(c)) for c in xs]+[(c,-th_(c)) for c in xs[-2:0:-1]]
    for i in range(M+1):
        t=i/M; k=1-t; p=b[0]*k**3+b[1]*3*k*k*t+b[2]*3*k*t*t+b[3]*t**3
        d=((b[1]-b[0])*k*k+(b[2]-b[1])*2*k*t+(b[3]-b[2])*t*t).normalized(); nn=Vector((-d.y,d.x))
        fl=max(0,1-t/.16)**2+.6*max(0,(t-.86)/.14)**2; ch=.058-.012*t+.016*fl; tk=.0125+.010*fl
        if prev: L+=(p-prev).length
        prev=p; ln.append(L); R.append([Vector((CX+ch*(.5-c)-.006*t,sg*(p.x+nn.x*q*tk),p.y+nn.y*q*tk)) for c,q in sec])
    v,f,tg=_rings(R,sum(R[0],Vector())/len(sec),sum(R[-1],Vector())/len(sec))
    piv=Vector((CX,sg*.80,.93)); o=_solid('mirrors_stalk_'+tag,v,f,[_carbon()],None,piv)
    uv=o.data.uv_layers.new(name='UVMap').data; per=len(sec)
    for l in o.data.loops:
        q=l.vertex_index; uv[l.index].uv=(o.data.vertices[q].co.x/.02,ln[min(q//per,M)]/.02)
    out.append(o)
    # foot pad with two cap screws
    R=[]
    for d,z in ((0,-.012),(0,.0010),(.0005,.0022),(.0018,.0028)):
        R.append([Vector((CX+(.056-d)*math.copysign(abs(math.cos(t))**.8,math.cos(t)),sg*.80+(.017-d)*math.copysign(abs(math.sin(t))**.8,math.sin(t)),.93+z)) for t in [2*math.pi*i/48 for i in range(48)]])
    v,f,_=_rings(R,Vector((CX,sg*.80,.918)),Vector((CX,sg*.80,.9328))); out.append(_solid('mirrors_foot_'+tag,v,f,[black]))
    for i,x in enumerate((.0455,-.0455)):
        o=lathe(f'mirrors_screw{i}_{tag}',[(0,.0018),(.0022,.0018),(.0024,.0040),(.0036,.0040),(.0042,.0034),(.0042,-.001),(0,-.001)],steel,20,'Z')
        o.location=(CX+x,sg*.80,.9328); out.append(o)
    return out
def build():
    # MIRRORS_ONLY=L or R builds one side for close-up previews
    only=os.environ.get('MIRRORS_ONLY','LR'); r=[]
    for sg,t in ((1,'L'),(-1,'R')):
        if t in only: r+=_side(sg,t)
    return r
