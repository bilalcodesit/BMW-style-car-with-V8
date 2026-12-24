"""Aero kit for Rivet 23, car coordinates: splitter + rods, four canards, side skirts. All static, origins at 0,0,0."""
import bpy, bmesh, math
from mathutils import Vector
from common import *

def _carbon():
    m=bpy.data.materials.get('aero_carbon')
    if m: return m
    m=mat('aero_carbon',(.012,.013,.015),rough=.28,coat=1.)
    t=m.node_tree; N=t.nodes; L=t.links
    b=next(n for n in N if n.type=='BSDF_PRINCIPLED')
    def M(op,a,c=None):
        n=N.new('ShaderNodeMath'); n.operation=op
        for i,v in enumerate((a,c)):
            if v is None: continue
            if isinstance(v,(int,float)): n.inputs[i].default_value=v
            else: L.new(v,n.inputs[i])
        return n.outputs[0]
    # 2x2 twill, 5 mm tows, in x / (y+z) so it stays continuous over the folds
    co=N.new('ShaderNodeTexCoord'); sp=N.new('ShaderNodeSeparateXYZ'); L.new(co.outputs['Object'],sp.inputs[0])
    i=M('FLOOR',M('DIVIDE',sp.outputs[0],.005)); j=M('FLOOR',M('DIVIDE',M('ADD',sp.outputs[1],sp.outputs[2]),.005))
    k=M('LESS_THAN',M('FLOORED_MODULO',M('ADD',i,j),4.),1.5)
    r=N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color=(.007,.0075,.009,1); r.color_ramp.elements[1].color=(.030,.032,.037,1)
    L.new(k,r.inputs[0]); L.new(r.outputs[0],b.inputs['Base Color'])
    L.new(M('ADD',M('MULTIPLY',k,.14),.24),b.inputs['Roughness'])
    return m

class B:
    """collects closed swept solids into one mesh"""
    def __init__(s): s.v=[]; s.f=[]; s.m=[]
    def sweep(s,rings,mi=None,cap=0):
        o=len(s.v); n=len(rings[0])
        for r in rings: s.v+=[tuple(p) for p in r]
        for a in range(len(rings)-1):
            for i in range(n):
                j=(i+1)%n; p=o+a*n
                s.f.append((p+i,p+j,p+n+j,p+n+i)); s.m.append(mi[i] if mi else cap)
        e=o+(len(rings)-1)*n
        s.f+=[tuple(range(o,o+n))[::-1],tuple(range(e,e+n))]; s.m+=[cap,cap]
    def lathe(s,c,axis,prof,mi=0,seg=12):
        """prof: (radius, height along axis) from centre c"""
        c=Vector(c); w=Vector(axis).normalized(); u=w.orthogonal().normalized(); q=w.cross(u)
        s.sweep([[c+w*h+(u*math.cos(2*math.pi*i/seg)+q*math.sin(2*math.pi*i/seg))*r for i in range(seg)] for r,h in prof],cap=mi)
    def bolt(s,c,axis,r=.007,mi=0):
        s.lathe(c,axis,[(r*1.5,-.001),(r*1.5,.0012),(r*1.35,.0018),(r,.0018),(r,.0055),(r*.82,.007),(r*.5,.007),(r*.45,.004)],mi)
    def done(s,name,mats,ang=35):
        o=mesh(name,s.v,s.f,None)
        for m in mats: o.data.materials.append(m)
        for p,i in zip(o.data.polygons,s.m): p.material_index=i
        bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free()
        o.data.set_sharp_from_angle(angle=math.radians(ang)); return o

def _round(pts,rad,k=4):
    """fillet a closed 2D polygon"""
    out=[];n=len(pts)
    for i in range(n):
        p=Vector(pts[i]); a=(Vector(pts[i-1])-p); b=(Vector(pts[(i+1)%n])-p); r=rad[i] if isinstance(rad,(list,tuple)) else rad
        r=min(r,a.length*.49,b.length*.49); A=p+a.normalized()*r; C=p+b.normalized()*r
        for j in range(k+1):
            t=j/k; out.append(A*(1-t)**2+p*2*t*(1-t)+C*t*t)
    return out

def _splitter(carbon,blue,steel):
    H=.010; ZC=.125; Y0=.876; R=.060; TH=math.radians(72)
    path=[(Y0*i/28,ZC,0.) for i in range(29)]
    path+=[(Y0+R*math.sin(TH*i/12),ZC+R*(1-math.cos(TH*i/12)),TH*i/12) for i in range(1,13)]
    y,z,a=path[-1]; path+=[(y+d*math.cos(a),z+d*math.sin(a),a) for d in (.006,.009,.0112)]
    thin=[1]*(len(path)-3)+[1,.8,.4]
    full=[(-p[0],p[1],-p[2],t) for p,t in list(zip(path,thin))[:0:-1]]+[(*p,t) for p,t in zip(path,thin)]
    # section: d = distance behind front edge, h = offset from mid plane
    top=[(.150,1),(.060,1),(.0245,1),(.0240,1.12),(.0125,1.12),(.0120,.98)]
    nose=[(.010-.010*math.cos(t),math.sin(t)) for t in [math.radians(x) for x in (68,45,22,0,-22,-45,-68)]]
    bot=[(.012,-1),(.060,-1),(.150,-1)]
    rings=[]
    for y,z,a,t in full:
        xf=2.27-.25*y*y; L=xf-1.80; r=[]
        def P(x,h): r.append((x,y-math.sin(a)*h*H*t,z+math.cos(a)*h*H*t))
        for h in (-.55,.55): P(1.80,h)
        P(1.804,1)
        for d,h in top+nose+bot: P(xf-d,h)
        P(1.804,-1); rings.append(r)
    n=len(rings[0]); mi=[0]*n
    for i in (5,6,7): mi[i]=1     # raised blue line on the upper leading edge
    b=B(); b.sweep(rings,mi)
    for s in (-1,1):
        for y in (.16,.50,.80): b.bolt((1.845,s*y,.135),(0,0,1),mi=2)
        # low flow fences on the top face
        rr=[]
        for i in range(17):
            u=i/16; x=1.86+.23*u; h=.024*math.sin(math.pi*min(1,.12+.88*(1-u)))**.6*(1-u**3)+.002; y=s*(.70+.045*(1-u)**2)
            rr.append([(x,y+p.x,.134+p.y) for p in _round([(-.0025,0),(.0025,0),(.0020,h),(-.0020,h)],.0012,2)])
        b.sweep(rr)
    return b.done('aero_splitter',[carbon,blue,steel])

def _rods(steel,blue,black):
    b=B()
    for s in (-1,1):
        lo=Vector((2.188,s*.42,.150)); hi=Vector((2.150,s*.40,.262)); w=(hi-lo).normalized(); L=(hi-lo).length
        b.lathe((lo.x,lo.y,.135),(0,0,1),[(.017,-.001),(.017,.003),(.0155,.0045),(.009,.0045)],2,24)
        for q in (-1,1):   # clevis cheeks
            b.sweep([[(lo.x+p.x,lo.y+q*.0065+d,.139+p.y) for p in _round([(-.008,0),(.008,0),(.008,.019),(-.008,.019)],.006)] for d in (-.0018,.0018)],cap=2)
        for c,m in ((lo,0),(hi,0)):   # rod-end eyes and cross bolts
            b.lathe(c-Vector((0,.0042,0)),(0,1,0),[(.0065,0),(.0082,.0012),(.0082,.0072),(.0065,.0084)],m,20)
            b.lathe(c-Vector((0,.0115,0)),(0,1,0),[(.0045,0),(.0055,.001),(.0055,.003),(.0032,.003),(.0032,.020),(.0055,.020),(.0055,.022),(.0045,.023)],0,12)
        b.lathe(lo,w,[(.0030,.006),(.0030,.020),(.0062,.020),(.0062,.026),(.0050,.027),(.0050,L-.027),(.0062,L-.026),(.0062,L-.020),(.0030,L-.020),(.0030,L-.006)],0,18)
        b.lathe(lo,w,[(.0051,.040),(.0058,.041),(.0058,.052),(.0051,.053)],1,18)
        # upper bracket running back into the bumper
        for q in (-1,1):
            b.sweep([[(hi.x+p.x,hi.y+q*.0065+d,hi.z+p.y) for p in _round([(-.050,-.012),(-.002,-.008),(.008,-.004),(.008,.008),(-.050,.008)],.005)] for d in (-.0018,.0018)],cap=2)
    return b.done('aero_splitter_rods',[steel,blue,black])

def _canards(s,carbon,blue,steel):
    b=B(); N=16
    for z0,k in ((.42,1.),(.52,.88)):
        x0=2.10; C=.15*k; W=.090*(.94 if k<1 else 1); T=.0025
        rings=[]
        for i in range(N+1):
            u=i/N; x=x0-C*u
            w=W*(.10+.90*min(1,(1-(1-min(u/.62,1))**2.0))**.8); w=max(w,.010)
            zc=z0-.018*k+.045*k*u**1.7
            slope=math.atan(.045*k*1.7*max(u,.01)**.7/C); t=T*(.35+.65*min(1,u/.08,(1-u)/.06+.0))
            lip=.016*k*min(1,u/.5)**1.5
            top=[];botm=[]
            K=8
            for j in range(K+1):
                v=j/K; yy=.880+w*v; e=max(0,(v-.70)/.30); zz=zc+lip*e*e
                sl=lip*2*e/.30/max(w,.01); nn=1/math.sqrt(1+sl*sl); tt=t*(.45 if j==K else 1)
                top.append((x-tt*math.sin(slope)*0,s*(yy-sl*nn*tt),zz+nn*tt)); botm.append((x,s*(yy+sl*nn*tt*(0 if j==K else 1)),zz-nn*tt))
            rings.append(top+botm[::-1])
        mi=[0]*len(rings[0])
        for j in (7,8,9): mi[j]=1     # blue outer edge
        b.sweep(rings,mi)
        # curved mounting flange against the body
        fl=[]
        for i in range(N+1):
            u=i/N; x=x0-.004-(C-.008)*u; z=z0-.018*k+.045*k*u**1.7; h=.020*min(1,.35+6*u,.35+6*(1-u))
            fl.append([(x,s*(.8805+p.x),z+p.y) for p in _round([(-.002,-.004),(.002,-.004),(.002,h),(-.002,h)],.0012,2)])
        b.sweep(fl)
        for u in (.22,.78):
            b.bolt((x0-C*u,s*.8825,z0-.018*k+.045*k*u**1.7+.0115),(0,s,0),.0042,2)
    return b.done('aero_canards_'+('L' if s>0 else 'R'),[carbon,blue,steel])

def _skirt(s,carbon,blue,steel):
    b=B(); XA,XB=.92,-.88; US=[0,.004,.012]+[.03*i for i in range(1,9)]+[.24+.0732*i for i in range(1,11)]+[.988,.996,1]; rings=[]
    sm=lambda t:(lambda t:t*t*(3-2*t))(max(0,min(1,t)))
    for u in US:
        x=XA+(XB-XA)*u
        out=.905+.085*sm(u/.22)-.012*math.sin(math.pi*sm((u-.2)/.8))   # sweeps out behind front wheel, gentle waist
        t=.35+.65*sm(min(u,1-u)/.012)
        yt=.888; zt=.17
        lipz=.138+.006*sm((u-.75)/.25)
        pr=[(.860,.120),(out-.004,.120),(out,.1235),(out,lipz-.003),(out-.003,lipz),(out-.011,lipz),(yt+.012,.1335),(yt,.146),(yt-.004,zt),(.860,zt)]
        P=_round(pr,[.002,.002,.002,.002,.0015,.002,.010,.010,.002,.002],2)
        c=Vector((.89,.140)); rings.append([(x,s*(c.x+(p.x-c.x)*(1-.06*(1-t))),c.y+(p.y-c.y)*(1-.10*(1-t))) for p in P])
    n=len(rings[0]); mi=[0]*n
    for i in range(9,15): mi[i]=1    # blue lip edge
    b.sweep(rings,mi)
    for x in (.70,.35,0,-.35,-.62): b.bolt((x,s*.925,.1335),(0,0,1),.0055,2)
    # rear fin: swept vertical blade with foot
    out=_round([(-.655,.136),(-.872,.136),(-.880,.150),(-.880,.232),(-.868,.240),(-.835,.240)],[.004,.006,.01,.012,.006,.04],6)
    c=Vector((-.80,.18)); y=.972
    b.sweep([[(c.x+(p.x-c.x)*k,s*(y+d-.10*max(0,p.y-.15)),c.y+(p.y-c.y)*k) for p in out] for d,k in ((-.003,.975),(-.0018,1),(.0018,1),(.003,.975))])
    b.sweep([[(x,s*(y-.010+p.x),.139+p.y) for p in _round([(-.012,0),(.012,0),(.010,.007),(-.010,.007)],.002,2)] for x in (-.70,-.86)])
    for x in (-.725,-.835): b.bolt((x,s*(y-.015),.146),(0,0,1),.0038,2)
    return b.done('aero_skirt_'+('L' if s>0 else 'R'),[carbon,blue,steel])

def build():
    c=_carbon(); bl=mat('aero_blue',(.02,.08,.65),.25,coat=1.); st=mat('aero_steel',(.62,.64,.67),.25,1.); bk=mat('aero_black',(.015,.015,.017),.4,.6)
    o=[_splitter(c,bl,st),_rods(st,bl,bk)]
    for s in (1,-1): o+=[_canards(s,c,bl,st),_skirt(s,c,bl,st)]
    return o
