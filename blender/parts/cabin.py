"""Cabin tub + roll cage, car coordinates. Pedals are separate, origin at hinge; press = +rotation_euler.y (0..0.25)."""
import bpy, math
from mathutils import Vector, Matrix
from common import *
V=Vector

class Acc:
    def __init__(s): s.v=[]; s.f=[]
    def add(s,v,f):
        n=len(s.v); s.v+=[tuple(p) for p in v]; s.f+=[tuple(i+n for i in q) for q in f]
    def out(s,name,m): return mesh(name,s.v,s.f,m)

def fillet(pts,r=.08,n=7):
    pts=[V(p) for p in pts]; out=[pts[0]]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        u=(a-b).normalized(); w=(c-b).normalized(); ang=u.angle(w)
        t=min(r/math.tan(ang/2),.45*(a-b).length,.45*(c-b).length); rr=t*math.tan(ang/2)
        cen=b+(u+w).normalized()*(rr/math.sin(ang/2)); p=b+u*t-cen; q=b+w*t-cen; th=p.angle(q)
        for i in range(n+1):
            k=i/n; out.append(cen+(p*math.sin((1-k)*th)+q*math.sin(k*th))/math.sin(th))
    return out+[pts[-1]]

def sweep(acc,pts,r,seg=16,cap=True):
    pts=[V(p) for p in pts]; n=len(pts); v=[]; f=[]; N=None
    for i,p in enumerate(pts):
        d=V()
        if i: d+=(p-pts[i-1]).normalized()
        if i<n-1: d+=(pts[i+1]-p).normalized()
        d.normalize()
        if N is None: N=d.orthogonal()
        N=(N-d*N.dot(d)).normalized(); B=d.cross(N)
        v+=[p+(N*math.cos(2*math.pi*k/seg)+B*math.sin(2*math.pi*k/seg))*r for k in range(seg)]
    for i in range(n-1):
        for k in range(seg):
            a=i*seg+k; b=i*seg+(k+1)%seg; f.append((a,b,b+seg,a+seg))
    if cap: f+=[tuple(reversed(range(seg))),tuple(range((n-1)*seg,n*seg))]
    acc.add(v,f)

def ring(acc,c,d,R,r,seg=16,m=4):
    c=V(c); d=V(d).normalized(); N=d.orthogonal().normalized(); B=d.cross(N); v=[]; f=[]
    for i in range(seg):
        e=N*math.cos(2*math.pi*i/seg)+B*math.sin(2*math.pi*i/seg)
        v+=[c+e*(R+r*math.cos(2*math.pi*j/m))+d*r*math.sin(2*math.pi*j/m) for j in range(m)]
    for i in range(seg):
        for j in range(m):
            I=(i+1)%seg; J=(j+1)%m; f.append((i*m+j,I*m+j,I*m+J,i*m+J))
    acc.add(v,f)

def wn(o):
    for p in o.data.polygons: p.use_smooth=True
    m=o.modifiers.new('wn','WEIGHTED_NORMAL'); m.weight=80; return o

def bx(*a,**k): return wn(box(*a,**k))

def gusset(acc,a,b,c,t=.003,hole=.42):
    """flat triangular plate, corner a, with a round lightening hole"""
    a,b,c=V(a),V(b),V(c); nrm=(b-a).cross(c-a).normalized(); n=24
    A,B,C=(b-c).length,(c-a).length,(a-b).length; s=A+B+C; cen=(a*A+b*B+c*C)/s
    rin=(b-a).cross(c-a).length/s*hole*1.4
    e1=(a-cen).normalized(); e2=nrm.cross(e1); P=(a,b,c); O=[];I=[]
    for i in range(n):
        O.append(P[i//8].lerp(P[(i//8+1)%3],(i%8)/8))
    for p in O: I.append(cen+(p-cen).normalized()*rin)
    v=[p+nrm*t for p in O]+[p+nrm*t for p in I]+[p-nrm*t for p in O]+[p-nrm*t for p in I]; f=[]
    for i in range(n):
        j=(i+1)%n; f+=[(i,j,n+j,n+i),(2*n+j,2*n+i,3*n+i,3*n+j),(j,i,2*n+i,2*n+j),(n+i,n+j,3*n+j,3*n+i)]
    acc.add(v,f)

def panel(name,x,outline,t,material):
    n=len(outline); v=[(x,y,z) for y,z in outline]+[(x+t,y,z) for y,z in outline]
    f=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
    o=mesh(name,v,f,material)
    # make normals outward whatever the outline winding
    import bmesh
    b=bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b,faces=b.faces); b.to_mesh(o.data); b.free()
    m=o.modifiers.new('bev','BEVEL'); m.width=.003; m.segments=2; return wn(o)

def round2(pts,r):
    q=[(0,*p) for p in pts]; q=[(V(q[0])+V(q[-1]))/2]+q+[(V(q[0])+V(q[-1]))/2]
    return [(p.y,p.z) for p in fillet(q,r,4)][:-1]

def bump(m,scale,strength,dist):
    nt=m.node_tree
    if nt.nodes.get('cabin_bump'): return m
    b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    t=nt.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale
    k=nt.nodes.new('ShaderNodeBump'); k.name='cabin_bump'; k.inputs['Strength'].default_value=strength; k.inputs['Distance'].default_value=dist
    nt.links.new(t.outputs[0],k.inputs['Height']); nt.links.new(k.outputs[0],b.inputs['Normal']); return m

def build():
    white=mat('cabin_white_paint',(.82,.83,.85),.22,coat=.7)
    carpet=bump(mat('cabin_carpet',(.022,.023,.027),.95),900,.5,.002)
    alu=mat('cabin_alu',(.62,.64,.67),.32,1.)
    dark=mat('cabin_satin_black',(.018,.018,.02),.38,coat=.2)
    foam=bump(mat('cabin_foam',(.025,.025,.028),.85),500,.3,.001)
    red=mat('cabin_ext_red',(.62,.012,.012),.22,coat=.8)
    blue=mat('cabin_blue',(.02,.08,.65),.3,coat=.6)
    O=[]
    # ---------------- cage
    cage=Acc(); weld=Acc(); R=.02
    def T(a,b,r=R,w0=.021,w1=.021):
        a,b=V(a),V(b); d=(b-a).normalized(); sweep(cage,[a,b],r)
        if w0: ring(weld,a+d*w0,d,r+.001,.0035)
        if w1: ring(weld,b-d*w1,d,r+.001,.0035)
    HX=-.72; TY,TZ=.486,1.222
    sweep(cage,fillet([(HX,-.60,.226),(HX,-.60,.80),(HX,-.50,1.24),(HX,.50,1.24),(HX,.60,.80),(HX,.60,.226)],.08,8),R)
    gs=Acc()
    for s in(-1,1):
        A=[(HX,s*TY,TZ),(.03,s*.50,1.222),(.68,s*.64,.88),(.68,s*.64,.226)]
        sweep(cage,fillet(A,.10,8),R); ring(weld,(HX+.022,s*TY,TZ),(1,0,0),.021,.0035)
        T((HX,s*TY,TZ),(-1.45,s*.50,.806),w0=.024,w1=.006)                  # rear stay
        T((HX,s*TY,TZ),(-1.45,-s*.50,.806),.0175,w0=.036,w1=.036)            # rear cross
        T((HX,s*.60,.60),(.68,s*.64,.34),w0=.022,w1=.022)                    # door cross
        T((HX,s*.60,.34),(.68,s*.64,.56),w0=.022,w1=.022)
        T((HX,s*.45,1.238),(.0,-s*.46,1.222),.0175,w0=.026,w1=.026)          # roof cross
        gusset(gs,(HX+.012,s*.489,1.212),(HX+.13,s*.489,1.212),(HX+.012,s*.507,1.09))
        gusset(gs,(.672,s*.638,.80),(.672,s*.52,.80),(.672,s*.638,.69))
        for x,y in((HX,.60),(.68,.627)):                                     # feet
            O.append(bx('cabin_foot_%s%d'%('fr'[x<0],s),(.12,.066,.008),(x,s*(y-.001),.2245),material=white,bevel=.003,segments=2))
            ring(weld,(x,s*(.60 if x<0 else .64),.230),(0,0,1),.021,.0035)
        O.append(bx('cabin_foot_stay%d'%s,(.10,.10,.008),(-1.44,s*.50,.795),material=white,bevel=.003,segments=2))
    T((HX,-TY,TZ),(HX,.60,.29),w0=.03,w1=.024)      # hoop diagonal
    T((HX,-.597,.815),(HX,.597,.815))               # harness bar
    T((.045,-.50,1.217),(.045,.50,1.217))           # screen header
    T((.68,-.64,.80),(.68,.64,.80))                 # dash bar
    O+=[cage.out('cabin_cage',white),weld.out('cabin_cage_welds',white),gs.out('cabin_cage_gussets',white)]
    wn(O[-1])
    # fixings on foot plates
    bolts=Acc()
    def bolt(c,d,r=.007,h=.005):
        c=V(c); d=V(d).normalized(); sweep(bolts,[c,c+d*h],r,6)
    for s in(-1,1):
        for x,y in((HX,.60),(.68,.627)):
            for dx in(-.047,.047):
                for dy in(-.02,.02): bolt((x+dx,s*(y+dy),.2285),(0,0,1))
        for dx in(-.037,.037):
            for dy in(-.037,.037): bolt((-1.44+dx,s*.5+dy,.799),(0,0,1))
    # driver-side padding (right-hand drive), kept below z 1.27
    pad=Acc(); tie=Acc()
    def padding(a,b,nt=4):
        a,b=V(a),V(b); d=(b-a).normalized()
        sweep(pad,[a,a+d*.004,b-d*.004,b],.031,20)
        for i in range(nt): ring(tie,a.lerp(b,(i+.5)/nt),d,.0315,.0018,20,4)
    padding((-.55,-.487,1.216),(-.06,-.496,1.216),5)
    u=V((.68,-.64,.88))-V((.03,-.50,1.222)); p0=V((.03,-.50,1.222)); padding(p0+u*.16+V((0,.006,-.005)),p0+u*.62+V((0,.006,-.005)),4)
    padding((HX,-.38,1.232),(HX,-.12,1.232),3)
    O+=[pad.out('cabin_padding',foam),tie.out('cabin_padding_ties',blue)]
    # ---------------- carpet tub (floor, tunnel, sills in one skin)
    xs=[-1.05,-.95,-.85,-.76,-.5,-.2,.1,.35,.5,.65,.82]
    def smooth(a,b,x): t=min(1,max(0,(x-a)/(b-a))); return t*t*(3-2*t)
    def section(x):
        w=.60+.06*smooth(-1.05,-.76,x); k=smooth(.05,.65,x); tw=.115+.04*k; th=.385+.085*k
        half=[(w+.012,.37),(w,.37),(w,.22),(tw,.22),(tw-.022,th),(0,th+.006)]
        q=[(x,*p) for p in half]+[(x,-y,z) for y,z in half[-2::-1]]
        # individual radii for lip, floor cove, tunnel foot, tunnel shoulder
        rad=[.005,.03,.025,.035,.4,.035,.025,.03,.005]; out=[V(q[0])]
        for i,r in enumerate(rad): out+=fillet(q[i:i+3],r,4)[1:-1]
        return out+[V(q[-1])]
    S=[section(x) for x in xs]; m=len(S[0]); v=[p for s in S for p in s]
    f=[(i*m+j,i*m+j+1,(i+1)*m+j+1,(i+1)*m+j) for i in range(len(xs)-1) for j in range(m-1)]
    tub=mesh('cabin_tub_carpet',v,f,carpet)
    up=max(tub.data.polygons,key=lambda p:p.area).normal.z>0
    if not up: tub.data.flip_normals()
    sm=tub.modifiers.new('sol','SOLIDIFY'); sm.thickness=.006; sm.offset=-1; wn(tub); O.append(tub)
    # sill edge trim
    trim=Acc()
    for s in(0,-1): sweep(trim,[S[i][s]+V((0,0,.001)) for i in range(len(xs))],.006,8)
    O.append(trim.out('cabin_sill_trim',dark))
    # ---------------- firewall and rear bulkhead
    O.append(panel('cabin_firewall',.82,round2([(-.67,.215),(.67,.215),(.67,.80),(.60,.86),(-.60,.86),(-.67,.80)],.03),.006,alu))
    O.append(panel('cabin_bulkhead',-1.056,round2([(-.605,.215),(.605,.215),(.605,.70),(.66,.76),(.66,.90),(-.66,.90),(-.66,.76),(-.605,.70)],.025),.006,dark))
    for i,z in enumerate((.56,.63,.70)):            # pressed swages
        for s in(-1,1): O.append(bx('cabin_fw_swage%d%d'%(i,s),(.012,.40,.022),(.819,s*.36,z),material=alu,bevel=.0055,segments=3))
    for i in range(5):
        for s in(-1,1): O.append(bx('cabin_bh_swage%d%d'%(i,s),(.012,.024,.34),(-1.045,s*(.13+.1*i),.60),material=dark,bevel=.0055,segments=3))
    O.append(bx('cabin_bh_rail',(.022,1.30,.022),(-1.044,0,.888),material=alu,bevel=.004,segments=2))
    for i in range(9):
        y=-.60+.15*i; bolt((-1.033,y,.888),(1,0,0),.006,.004); bolt((.82,y,.835),(-1,0,0),.006,.004)
    grom=Acc()                                       # sealed loom grommets
    for y,z in((.12,.80),(.20,.80),(-.10,.80)): ring(grom,(.818,y,z),(1,0,0),.016,.006); sweep(grom,[(.815,y,z),(.822,y,z)],.015,16)
    # ---------------- driver controls, right-hand side: clutch / brake / throttle from the car's left
    PY=-.36; PX=.655; PZ=.262
    O.append(bx('cabin_heel_plate',(.42,.34,.004),(.46,PY,.223),material=alu,bevel=.0015,segments=1))
    ribs=Acc()
    for i in range(9): sweep(ribs,[(.29+.036*i,PY-.145,.2255),(.29+.036*i,PY+.145,.2255)],.0028,6)
    O.append(ribs.out('cabin_heel_ribs',alu))
    O.append(bx('cabin_pedal_base',(.17,.30,.012),(.712,PY,.229),material=dark,bevel=.003,segments=2))
    axle=Acc(); sweep(axle,[(PX,PY-.135,PZ),(PX,PY+.135,PZ)],.006,12); O.append(axle.out('cabin_pedal_axle',alu))
    for i,y in enumerate((-.135,-.045,.045,.135)): O.append(bx('cabin_pedal_lug%d'%i,(.03,.008,.045),(PX,PY+y,.252),material=dark,bevel=.002,segments=2))
    for name,dy,w,h in(('clutch',.09,.062,.062),('brake',0,.07,.062),('throttle',-.09,.05,.13)):
        P=[]; tilt=-.12; zt=.215
        P.append(box('a',(.016,.014,.20),(.0,0,.10),material=dark,bevel=.004,segments=2))
        P.append(box('b',(.008,w,h),(-.013,0,zt-h/2),material=alu,bevel=.003,segments=2))
        n=6 if h>.1 else 3
        for i in range(n): P.append(box('c',(.004,w-.014,.007),(-.018,0,zt-h/2+(i-(n-1)/2)*.019),material=dark,bevel=.0015,segments=1))
        hub=Acc(); sweep(hub,[(0,-.013,0),(0,.013,0)],.013,16); P.append(hub.out('h',alu))
        o=merge('cabin_pedal_'+name,P,Matrix.Rotation(tilt,4,'Y')); o.location=(PX,PY+dy,PZ); O.append(o)
    cyl=Acc(); rod=Acc()
    for dy in(.09,0,-.09):
        sweep(cyl,[(.735,PY+dy,.262),(.739,PY+dy,.262),(.812,PY+dy,.262),(.816,PY+dy,.262)],.015,16)
        sweep(rod,[(.665,PY+dy,.285),(.70,PY+dy,.270),(.74,PY+dy,.262)],.004,8); ring(rod,(.737,PY+dy,.262),(1,0,0),.013,.004)
    O+=[cyl.out('cabin_master_cyls',dark),rod.out('cabin_pushrods',alu)]
    # co-driver foot board on the left
    O.append(bx('cabin_footboard',(.006,.34,.26),(.735,.38,.345),(0,.42,0),alu,.002,2))
    rb=Acc(); M=Matrix.Translation((.735,.38,.345))@Matrix.Rotation(.42,4,'Y')
    for i in range(7): z=-.10+.033*i; sweep(rb,[M@V((-.004,-.15,z)),M@V((-.004,.15,z))],.0032,6)
    O.append(rb.out('cabin_footboard_ribs',alu))
    # ---------------- extinguisher: transverse behind the driver
    ex,ez,ey=-.895,.300,-.375
    b=lathe('cabin_ext_bottle',[(0,-.15),(.03,-.147),(.047,-.136),(.054,-.118),(.055,-.10),(.055,.09),(.053,.108),(.044,.126),(.028,.139),(.018,.145),(.017,.158),(0,.158)],red,32)
    b.location=(ex,ey,ez); O.append(b)
    l=lathe('cabin_ext_label',[(.0545,-.035),(.0557,-.034),(.0557,.045),(.0545,.046)],white,32); l.location=(ex,ey,ez); O.append(l)
    st=Acc()
    for y in(-.085,.075): 
        c=V((ex,ey+y,ez)); n=32; v=[];f=[]
        for i in range(n):
            a=2*math.pi*i/n
            for r,h in((.0552,-.011),(.0578,-.010),(.0578,.010),(.0552,.011)): v.append(c+V((r*math.cos(a),h,r*math.sin(a))))
        for i in range(n):
            for j in range(3): I=(i+1)%n; f.append((i*4+j,i*4+j+1,I*4+j+1,I*4+j))
        st.add(v,f)
        O.append(bx('cabin_ext_saddle%d'%(y>0),(.10,.024,.03),(ex,ey+y,.235),material=dark,bevel=.003,segments=2))
        O.append(bx('cabin_ext_latch%d'%(y>0),(.024,.026,.008),(ex+.043,ey+y,ez+.043),(0,.785,0),alu,.002,2))
    O.append(st.out('cabin_ext_straps',alu))
    O.append(bx('cabin_ext_valve',(.03,.026,.03),(ex,ey+.168,ez),material=dark,bevel=.004,segments=2))
    O.append(bx('cabin_ext_lever',(.014,.012,.085),(ex,ey+.178,ez+.045),(-.18,0,0),dark,.003,2))
    g=lathe('cabin_ext_gauge',[(0,0),(.013,0),(.014,.002),(.014,.009),(0,.009)],alu,20,'X'); g.location=(ex+.015,ey+.168,ez); O.append(g)
    O+=[bolts.out('cabin_bolts',alu),grom.out('cabin_grommets',dark)]
    for o in O:
        if o.name.startswith('cabin_bolts'):
            for p in o.data.polygons: p.use_smooth=False
    return O

def merge(name,objs,M):
    """bake modifiers and join into one mesh about the local origin"""
    bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); v=[];f=[];mi=[];mats=[]
    for o in objs:
        e=o.evaluated_get(dg); me=e.to_mesh(); n=len(v); X=M@o.matrix_world
        v+=[X@p.co for p in me.vertices]; mm=o.data.materials[0]
        if mm not in mats: mats.append(mm)
        for p in me.polygons: f.append([i+n for i in p.vertices]); mi.append(mats.index(mm))
        e.to_mesh_clear()
    for o in objs:
        d=o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
    r=mesh(name,v,f)
    for mm in mats: r.data.materials.append(mm)
    for p,i in zip(r.data.polygons,mi): p.material_index=i
    return wn(r)
