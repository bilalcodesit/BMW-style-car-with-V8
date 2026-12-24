"""Part `engine`: original unbranded turbo four (crank along X) + dressed bay, in car coordinates.
Static: engine_static. Rotating about local X, origin at pivot: engine_pulley_*, engine_compressor_wheel, engine_fan."""
import bpy, bmesh, math
from mathutils import Vector, Matrix
from common import *

def P():
    m=lambda n,*a,**k: mat('engine_'+n,*a,**k)
    return dict(
    pink=m('pink',(.9,.05,.35),.34,0.,coat=.6), blue=m('blue',(.02,.08,.65),.32,.1,coat=.6), yel=m('yellow',(1,.72,.02),.4),
    alu=m('castalloy',(.56,.57,.59),.42,1.), pol=m('polished',(.8,.81,.83),.14,1.), steel=m('steel',(.45,.46,.48),.28,1.),
    iron=m('heatiron',(.24,.18,.15),.55,1.), hot=m('titan',(.42,.33,.36),.25,1.), blk=m('blackplastic',(.018,.018,.02),.45),
    rub=m('rubber',(.012,.012,.013),.62), carb=m('carbon',(.022,.023,.026),.25,.2,coat=1.), white=m('whiteplastic',(.78,.8,.78),.35),
    body=m('baypaint',(.78,.79,.8),.35,coat=.5), core=m('core',(.10,.105,.11),.5,.8), red=m('terminalred',(.6,.02,.02),.4))

def smoothpath(pts,n=8):
    p=[Vector(q) for q in pts]; p=[2*p[0]-p[1]]+p+[2*p[-1]-p[-2]]; out=[]
    for i in range(1,len(p)-2):
        a,b,c,d=p[i-1:i+3]
        for k in range(n):
            t=k/n; out.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return out+[p[-2]]

class B:
    def __init__(s): s.o=[]
    def add(s,o): s.o.append(o); return o
    def box(s,size,loc,m,bev=.004,rot=(0,0,0),seg=2): return s.add(box('engine_t',size,loc,rot,m,bev,seg))
    def lat(s,prof,loc,m,seg=32,axis='X',d=None):
        o=s.add(lathe('engine_t',prof,m,seg,'Z' if d is not None else axis)); o.location=loc
        if d is not None: o.rotation_mode='QUATERNION'; o.rotation_quaternion=Vector(d).to_track_quat('Z','Y')
        return o
    def cyl(s,r,h,loc,m,seg=24,axis='Z',b=.002,d=None):
        return s.lat([(0,-h/2),(r-b,-h/2),(r,-h/2+b),(r,h/2-b),(r-b,h/2),(0,h/2)],loc,m,seg,axis,d)
    def tube(s,pts,r,m,res=3,n=6,raw=False): return s.add(tube('engine_t',pts if raw else smoothpath(pts,n),r,m,False,res))
    def bolt(s,loc,m,d=(0,0,1),r=.006):
        s.cyl(r*1.45,.002,loc,m,12,b=.0005,d=d); s.cyl(r,.008,Vector(loc)+Vector(d)*.004,m,6,b=.0008,d=d)
    def clamp(s,loc,d,r,M):
        s.lat([(r,-.005),(r+.002,-.005),(r+.002,.005),(r,.005)],loc,M['steel'],28,d=d)
        q=Vector(d).to_track_quat('Z','Y'); o=s.box((.016,.008,.009),Vector(loc)+q@Vector((0,r+.004,0)),M['steel'],.001); o.rotation_mode='QUATERNION'; o.rotation_quaternion=q
    def pipe(s,pts,r,M,joints=(),n=8,m='pol'):
        """charge pipe; joints = path fractions given a blue silicone sleeve and two clamps"""
        q=smoothpath(pts,n); s.tube(q,r,M[m],5,raw=True); L=len(q)-1
        for f in joints:
            i=min(max(round(f*L),1),L-1); d=(q[i+1]-q[i-1]).normalized(); R=r+.004
            s.lat([(r,-.026),(R,-.026),(R+.0015,-.012),(R+.0015,.012),(R,.026),(r,.026)],q[i],M['blue'],28,d=d)
            for e in(-.018,.018): s.clamp(q[i]+d*e,d,R,M)
    def ext(s,poly,x0,x1,m,b=.006):
        """bevelled extrusion along X of a closed (y,z) outline"""
        cy=sum(p[0] for p in poly)/len(poly); cz=sum(p[1] for p in poly)/len(poly)
        w=max(abs(p[0]-cy) for p in poly); h=max(abs(p[1]-cz) for p in poly); v=[];n=len(poly)
        for x,i in((x0,b),(x0+b*.3,b*.3),(x0+b,0),(x1-b,0),(x1-b*.3,b*.3),(x1,b)):
            v+=[(x,cy+(y-cy)*(1-i/w),cz+(z-cz)*(1-i/h)) for y,z in poly]
        f=[(r*n+i,r*n+(i+1)%n,(r+1)*n+(i+1)%n,(r+1)*n+i) for r in range(5) for i in range(n)]+[tuple(range(n)),tuple(range(5*n,6*n))]
        return s.add(mesh('engine_t',v,f,m))
    def join(s,name,pivot=(0,0,0)):
        bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); bm=bmesh.new(); ms=[]; T=Matrix.Translation(-Vector(pivot))
        for o in s.o:
            e=o.evaluated_get(dg); me=bpy.data.meshes.new_from_object(e); t=bmesh.new(); t.from_mesh(me)
            t.transform(T@o.matrix_world); bmesh.ops.recalc_face_normals(t,faces=t.faces)
            sm=o.type=='CURVE' or o.data.polygons[0].use_smooth; mt=o.data.materials[0]
            if mt not in ms: ms.append(mt)
            for f in t.faces: f.smooth=sm; f.material_index=ms.index(mt)
            t.normal_update()
            if sm:
                for ed in t.edges: ed.smooth=not(ed.is_manifold and ed.calc_face_angle(0)>math.radians(42))
            t.to_mesh(me); t.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
        me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        for q in ms: me.materials.append(q)
        for o in s.o:
            d=o.data; c=o.type=='CURVE'; bpy.data.objects.remove(o); (bpy.data.curves if c else bpy.data.meshes).remove(d)
        r=bpy.data.objects.new(name,me); r.location=pivot; bpy.context.scene.collection.objects.link(r); s.o=[]; return r

def rrect(y0,y1,z0,z1,r,n=5):
    out=[]
    for cy,cz,a in((y1-r,z1-r,0),(y0+r,z1-r,90),(y0+r,z0+r,180),(y1-r,z0+r,270)):
        for i in range(n+1): t=math.radians(a+90*i/n); out.append((cy+r*math.cos(t),cz+r*math.sin(t)))
    return out

PX=1.625
PUL={'crank':(0,.385,.062),'pump':(0,.545,.045),'alternator':(.155,.50,.032),'tensioner':(-.145,.47,.034)}
TB=(1.565,-.285,.60)   # compressor wheel pivot

def build():
    M=P(); b=B(); out=[]
    # ---- bay shell
    b.box((.012,1.08,.38),(.958,0,.50),M['body'],.003); b.box((.016,.80,.20),(.972,0,.57),M['pol'],.006)
    for i in range(9): b.box((.006,.012,.17),(.981,-.36+i*.09,.57),M['pol'],.0025)
    b.box((.86,1.06,.008),(1.40,0,.304),M['carb'],.002)
    for s in(-1,1):
        b.box((.88,.012,.32),(1.40,s*.540,.48),M['body'],.004); b.box((.88,.035,.014),(1.40,s*.530,.645),M['body'],.004)
        b.tube([(.97,s*.40,.36),(1.4,s*.41,.35),(1.80,s*.37,.36)],.024,M['body'],3,4)
        for x in(1.02,1.18,1.52,1.68,1.80): b.bolt((x,s*.530,.653),M['steel'])
        b.lat([(.088,.33),(.086,.62),(.080,.665),(.068,.684),(.034,.688),(.030,.680),(0,.680)],(1.35,s*.457,0),M['body'],40,'Z')
        b.lat([(.030,.689),(.056,.689),(.058,.691),(.058,.696),(.056,.698),(.030,.698)],(1.35,s*.457,0),M['blue'],36,'Z')
        b.cyl(.013,.030,(1.35,s*.457,.698),M['yel'],24)
        for k in range(3):
            a=math.radians(90+120*k); b.bolt((1.35+.045*math.cos(a),s*.457+.045*math.sin(a),.699),M['steel'],r=.005)
        # brace foot
        for e in(-1,1): b.box((.006,.075,.052),(1.35+e*.019,s*.425,.722),M['blue'],.002,(s*-.30,0,0))
        b.cyl(.008,.060,(1.35,s*.402,.752),M['steel'],16,'X')
        b.cyl(.0165,.050,(1.35,s*.365,.7595),M['pol'],24,'Y'); b.cyl(.019,.010,(1.35,s*.332,.760),M['steel'],6,'Y')
    b.tube([(1.35,-.40,.756),(1.35,-.33,.762),(1.35,-.2,.772),(1.35,0,.775),(1.35,.2,.772),(1.35,.33,.762),(1.35,.40,.756)],.0135,M['blue'],5,4)
    # ---- block / sump / head
    b.ext(rrect(-.115,.115,.312,.385,.02),1.12,1.52,M['alu'],.01)
    b.ext(rrect(-.128,.128,.375,.565,.016),1.09,1.55,M['alu'],.008)
    for i in range(6):
        for s in(-1,1): b.box((.010,.016,.15),(1.13+i*.077,s*.132,.465),M['alu'],.004)
    for z in(.42,.51):
        for s in(-1,1): b.box((.42,.012,.010),(1.32,s*.131,z),M['alu'],.003)
    b.ext(rrect(-.134,.134,.562,.568,.002,2),1.088,1.552,M['steel'],.001)
    b.ext(rrect(-.132,.132,.567,.642,.012),1.09,1.55,M['alu'],.008)
    b.ext(rrect(-.120,.120,.38,.640,.03),1.545,1.572,M['alu'],.006)      # timing cover
    b.box((.02,.10,.13),(1.06,0,.45),M['alu'],.006); b.lat([(.0,1.0),(.10,1.0),(.13,1.09),(.0,1.09)],(0,0,.43),M['alu'],36)
    # ---- cam cover
    b.ext(rrect(-.130,.130,.640,.650,.004,2),1.094,1.546,M['pink'],.004)
    b.ext([(-.118,.648),(-.118,.682),(-.112,.694),(-.100,.700),(-.038,.700),(-.030,.697),(-.026,.690),(.026,.690),(.030,.697),(.038,.700),(.100,.700),(.112,.694),(.118,.682),(.118,.648)],1.10,1.54,M['pink'],.010)
    for s in(-1,1):
        for i in range(6): b.box((.385,.0055,.009),(1.32,s*(.046+i*.0118),.7025),M['pink'],.002)
        for i in range(12): b.box((.007,.008,.030),(1.13+i*.0345,s*.1195,.668),M['pink'],.0025)
        for i in range(6): b.bolt((1.112+i*.0832,s*.125,.650),M['pol'],r=.0042)
    b.box((.40,.046,.004),(1.32,0,.692),M['carb'],.0015)
    for i in range(4):   # coil packs
        x=1.155+i*.103
        b.box((.050,.036,.020),(x,0,.704),M['blk'],.004,seg=3); b.cyl(.015,.022,(x-.004,0,.722),M['blk'],24)
        b.cyl(.0105,.004,(x-.004,0,.734),M['yel'],24); b.box((.018,.024,.014),(x+.027,0,.714),M['blk'],.003); b.bolt((x+.017,.012,.7145),M['pol'],r=.003)
        b.tube([(x+.034,0,.714),(x+.045,.012,.717),(x+.048,.034,.716)],.0035,M['rub'],2,4)
    b.tube([(1.12,.036,.714),(1.3,.036,.716),(1.50,.036,.714),(1.55,.06,.70),(1.56,.13,.66)],.0055,M['rub'],2,6)
    b.cyl(.021,.012,(1.505,-.078,.711),M['blk'],28); b.cyl(.017,.012,(1.505,-.078,.721),M['yel'],10,b=.003)   # oil cap
    # ---- intake
    b.lat([(0,1.165),(.030,1.167),(.046,1.178),(.052,1.195),(.052,1.485),(.047,1.505),(.034,1.518),(0,1.518)],(0,.292,.625),M['alu'],36)
    for x in(1.215,1.32,1.425,1.478): b.lat([(.051,-.004),(.0545,-.003),(.0545,.003),(.051,.004)],(x,.292,.625),M['alu'],36)
    b.box((.43,.012,.052),(1.32,.137,.603),M['alu'],.004)
    for i in range(4):
        x=1.155+i*.103; X=1.19+i*.083
        b.tube([(x,.138,.603),(x,.17,.607),(x*.6+X*.4,.205,.632),(X,.238,.650),(X,.27,.645)],.0205,M['alu'],4,5)
        b.lat([(.0205,-.004),(.0245,-.003),(.0245,.003),(.0205,.004)],(X,.243,.651),M['alu'],24,d=(0,1,.1))
        for z in(-.019,.019): b.bolt((x+.030,.144,.603+z*.8),M['pol'],(0,1,0),.0042)
        b.tube([(x,.140,.640),(x,.158,.662)],.0075,M['blk'],2,2); b.box((.013,.014,.012),(x+.013,.153,.655),M['yel'],.002)
    b.cyl(.0105,.40,(1.32,.163,.670),M['blue'],20,'X'); 
    for x in(1.12,1.52): b.cyl(.013,.014,(x,.163,.670),M['steel'],6,'X')
    b.tube([(1.115,.163,.670),(1.07,.165,.665),(1.02,.19,.60),(.99,.20,.52)],.007,M['rub'],2,6)
    b.lat([(.030,1.516),(.044,1.516),(.044,1.524),(.034,1.526),(.034,1.565),(.030,1.565)],(0,.292,.625),M['pol'],32)   # throttle
    b.box((.034,.030,.050),(1.546,.334,.625),M['blk'],.005)
    # ---- exhaust manifold + turbo
    b.box((.43,.010,.050),(1.32,-.137,.598),M['iron'],.003)
    for i in range(4):
        x=1.155+i*.103
        b.tube([(x,-.140,.598),(x+.004,-.172,.595),(x*.7+1.42*.3,-.205,.565-.008*i),(1.395+.008*i,-.245,.535),(1.44,-.270,.545)],.0175,M['hot'],4,6)
        for e in(-1,1): b.bolt((x+e*.028,-.143,.598+e*.012),M['steel'],(0,-1,0),.0042)
    ty,tz=TB[1:]
    def volute(xc,r0,r1,R,m,start):
        n,k=40,14; v=[]
        for i in range(n+1):
            t=i/n; r=r0+(r1-r0)*t; a=start+2*math.pi*t
            for j in range(k):
                q=2*math.pi*j/k; rr=R+r+r*math.cos(q); v.append((xc+r*math.sin(q)*1.05,ty+rr*math.cos(a),tz+rr*math.sin(a)))
        f=[(i*k+j,i*k+(j+1)%k,(i+1)*k+(j+1)%k,(i+1)*k+j) for i in range(n) for j in range(k)]+[tuple(range(k)),tuple(range(n*k,n*k+k))]
        b.add(mesh('engine_t',v,f,m))
    volute(1.452,.012,.025,.036,M['iron'],math.radians(-100))
    b.lat([(0,1.425),(.040,1.425),(.044,1.43),(.044,1.476),(.030,1.482),(.030,1.522),(0,1.522)],(0,ty,tz),M['iron'],36)
    b.lat([(.031,1.488),(.037,1.490),(.037,1.496),(.033,1.500),(.037,1.504),(.037,1.512),(.031,1.514)],(0,ty,tz),M['steel'],32)
    volute(1.545,.012,.025,.038,M['pol'],math.radians(-100))
    b.lat([(0,1.520),(.062,1.520),(.064,1.523),(.064,1.528),(.058,1.531),(0,1.531)],(0,ty,tz),M['alu'],40)
    # shroud: open bellmouth, wheel visible inside
    b.lat([(.0465,1.535),(.0465,1.548),(.041,1.556),(.0355,1.568),(.0345,1.590),(.037,1.600),(.041,1.603),(.044,1.601),(.0445,1.594),(.041,1.588),(.041,1.578),(.052,1.568),(.056,1.555)],(0,ty,tz),M['pol'],44)
    for k in range(6): a=math.pi*(k/3+.17); b.bolt((1.531,ty+.0585*math.cos(a),tz+.0585*math.sin(a)),M['steel'],(1,0,0),.0032)
    # downpipe, wastegate, oil lines
    b.pipe([(1.43,ty,tz),(1.385,ty,.598),(1.32,-.283,.575),(1.24,-.275,.49),(1.14,-.262,.40),(.99,-.25,.36)],.030,M,(),m='hot')
    b.lat([(.030,-.006),(.040,-.005),(.040,.005),(.030,.006)],(1.385,ty,.598),M['steel'],32,d=(1,0,.05))
    b.cyl(.024,.020,(1.475,-.372,.560),M['blue'],28,'X',.004); b.cyl(.026,.004,(1.475,-.372,.560),M['steel'],28,'X',.001); b.cyl(.0035,.075,(1.435,-.372,.560),M['steel'],10,'X',.0005)
    b.tube([(1.505,ty,.632),(1.505,-.265,.665),(1.49,-.20,.655),(1.47,-.137,.625)],.0045,M['pol'],2,6); b.cyl(.008,.012,(1.505,ty,.638),M['blue'],6)
    # ---- cooling pack and charge pipes
    b.box((.026,.64,.31),(1.772,0,.505),M['core'],.002)
    for i in range(46): b.box((.031,.0025,.305),(1.772,-.306+i*.0136,.505),M['alu'],0)
    for s in(-1,1): b.box((.040,.040,.335),(1.772,s*.338,.505),M['alu'],.010,seg=3)
    b.box((.040,.72,.016),(1.772,0,.673),M['alu'],.004); b.box((.05,1.0,.018),(1.80,0,.690),M['body'],.005)
    b.cyl(.019,.022,(1.772,.31,.690),M['pol'],28); b.cyl(.022,.010,(1.772,.31,.7045),M['yel'],10,b=.003)
    b.lat([(.106,1.728),(.110,1.726),(.114,1.730),(.114,1.758),(.106,1.758)],(0,0,PUL['pump'][1]),M['blk'],48)
    b.box((.038,.60,.15),(1.822,0,.405),M['core'],.003)
    for i in range(9): b.box((.042,.60,.004),(1.823,0,.340+i*.0163),M['pol'],.0008,seg=1)
    for s in(-1,1): b.box((.044,.060,.156),(1.822,s*.328,.405),M['pol'],.012,seg=3)
    # turbo outlet (bottom tangent) -> intercooler right; intercooler left -> throttle
    b.pipe([(1.548,ty-.035,.536),(1.552,-.325,.485),(1.590,-.375,.435),(1.68,-.405,.42),(1.76,-.405,.415),(1.815,-.36,.41)],.0235,M,(.22,.72))
    b.pipe([(1.555,.292,.625),(1.60,.296,.622),(1.66,.335,.59),(1.695,.395,.50),(1.755,.412,.43),(1.815,.36,.41)],.0265,M,(.10,.66))
    b.cyl(.017,.034,(1.665,.300,.612),M['blue'],24,'Y'); b.cyl(.014,.014,(1.665,.279,.612),M['pol'],20,'Y')   # bypass valve
    b.tube([(1.55,.075,.60),(1.61,.10,.632),(1.68,.19,.655),(1.735,.27,.645),(1.77,.32,.635)],.0155,M['rub'],4,6)
    b.clamp((1.565,.0815,.6085),(.8,.35,.43),.0155,M)
    # ---- accessories: alternator, tensioner arm
    ay,az=PUL['alternator'][:2]
    b.lat([(0,1.50),(.036,1.50),(.043,1.508),(.043,1.585),(.036,1.596),(.012,1.598),(.012,1.612),(0,1.612)],(0,ay+.012,az),M['alu'],36)
    for i in range(12): a=i*math.pi/6; b.box((.05,.006,.006),(1.547,ay+.012+.0435*math.cos(a),az+.0435*math.sin(a)),M['steel'],.0015,(a,0,0),1)
    ey,ez=PUL['tensioner'][:2]; b.box((.014,.11,.026),(1.592,ey+.045,ez+.008),M['alu'],.005,(-.15,0,0)); b.cyl(.012,.026,(1.60,ey,ez),M['steel'],20,'X')
    for k in('crank','pump'): b.cyl(.016,.045,(1.590,0,PUL[k][1]),M['steel'],24,'X')
    # belt: hull of the pulley circles, five grooves outside
    pts=sorted({(round(y+(r+.0005)*math.cos(t*math.pi/24),6),round(z+(r+.0005)*math.sin(t*math.pi/24),6)) for y,z,r in PUL.values() for t in range(48)})
    def half(q):
        h=[]
        for p in q:
            while len(h)>1 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1])-(h[-1][1]-h[-2][1])*(p[0]-h[-2][0])<=0: h.pop()
            h.append(p)
        return h[:-1]
    H=half(pts)+half(pts[::-1]); n=len(H); prof=[(-.010,0),(-.010,.004)]
    for i in range(5): c=-.008+i*.004; prof+=[(c-.0012,.0045),(c+.0012,.0045),(c+.002,.0032)]
    prof+=[(.010,.004),(.010,0)]; v=[]; k=len(prof)
    for i in range(n):
        a,c=Vector(H[i-1]),Vector(H[(i+1)%n]); t=(c-a).normalized()
        for x,h in prof: v.append((PX+x,H[i][0]+t.y*h,H[i][1]-t.x*h))
    b.add(mesh('engine_t',v,[(i*k+j,i*k+(j+1)%k,((i+1)%n)*k+(j+1)%k,((i+1)%n)*k+j) for i in range(n) for j in range(k)],M['rub']))
    # ---- battery
    b.box((.185,.215,.014),(1.080,.418,.468),M['steel'],.004); b.box((.160,.190,.130),(1.080,.418,.540),M['blk'],.006,seg=3)
    b.box((.166,.196,.026),(1.080,.418,.616),M['carb'],.006,seg=3); b.box((.030,.204,.008),(1.080,.418,.633),M['pol'],.002)
    for y in(.313,.523): b.bolt((1.080,y,.637),M['steel'])
    for y,c in((.355,'red'),(.480,'blk')): b.cyl(.009,.020,(1.128,y,.636),M['steel'],16); b.box((.034,.028,.016),(1.128,y,.641),M[c],.004)
    b.tube([(1.14,.355,.642),(1.17,.36,.64),(1.19,.385,.58),(1.21,.39,.45),(1.30,.35,.36)],.0075,M['red'],2,6)
    b.tube([(1.14,.480,.642),(1.18,.485,.63),(1.21,.505,.56),(1.215,.53,.50)],.0075,M['rub'],2,6)
    # ---- reservoirs, right rear and front corners
    b.box((.130,.150,.110),(1.060,-.440,.575),M['white'],.018,seg=4); b.box((.133,.153,.004),(1.060,-.440,.585),M['white'],.001)
    b.cyl(.022,.022,(1.075,-.440,.638),M['white'],28); b.cyl(.026,.018,(1.075,-.440,.655),M['blue'],12,b=.004)
    b.tube([(1.115,-.40,.60),(1.17,-.37,.61),(1.21,-.33,.655),(1.20,-.20,.665),(1.10,-.09,.60)],.0085,M['rub'],2,6)
    b.cyl(.024,.07,(1.015,-.215,.615),M['steel'],28,'X'); b.box((.090,.052,.045),(1.035,-.215,.658),M['white'],.010,seg=3); b.cyl(.021,.016,(1.040,-.215,.688),M['yel'],12,b=.003)
    for y in(-.20,-.23): b.tube([(1.045,y,.605),(1.065,y-.02,.59),(1.05,-.30,.56),(1.0,-.34,.50)],.003,M['steel'],1,6)
    b.box((.130,.110,.170),(1.600,.470,.510),M['white'],.020,seg=4); b.cyl(.018,.040,(1.600,.470,.610),M['white'],24); b.cyl(.026,.012,(1.600,.470,.634),M['blue'],28,b=.004)
    b.lat([(0,.50),(.034,.50),(.038,.505),(.038,.60),(.034,.605),(.034,.612),(.039,.614),(.039,.626),(.034,.630),(0,.630)],(1.615,-.470,0),M['pol'],36,'Z')   # catch can
    for y in(-.018,.018): b.cyl(.008,.018,(1.615,-.470+y,.637),M['blue'],6)
    b.tube([(1.615,-.452,.645),(1.60,-.44,.675),(1.54,-.40,.70),(1.50,-.24,.715),(1.46,-.14,.69),(1.45,-.115,.68)],.0075,M['rub'],2,6)
    b.box((.150,.080,.045),(1.735,-.462,.600),M['blk'],.007,seg=3); b.box((.130,.064,.006),(1.735,-.462,.625),M['carb'],.002)   # fuse box
    b.tube([(1.21,.525,.60),(1.35,.533,.61),(1.50,.525,.605),(1.70,.50,.63),(1.78,.42,.65)],.008,M['rub'],2,5)
    b.tube([(1.10,.128,.55),(1.12,.150,.60),(1.115,.155,.70),(1.10,.150,.725)],.003,M['steel'],1,5); b.add(lathe('engine_t',[(.010,-.0025),(.014,-.0025),(.014,.0025),(.010,.0025),(.010,-.0025)],M['yel'],20,'X')).location=(1.10,.150,.738)
    out.append(b.join('engine_static'))
    # ---- moving: pulleys
    for name,(y,z,r) in PUL.items():
        c=B(); g=[(r-.006,-.012),(r+.002,-.012),(r+.002,-.0105)]
        for i in range(5): q=-.008+i*.004; g+=[(r-.0015,q-.001),(r,q+.0005)]
        g+=[(r+.002,.0105),(r+.002,.012),(r-.006,.012),(r-.007,.010),(r-.007,-.010),(r-.006,-.012)]
        c.lat(g,(0,0,0),M['pol'],48); c.lat([(0,-.008),(.013,-.008),(.013,.009),(.011,.011),(0,.011)],(0,0,0),M['alu'],28); c.bolt((.011,0,0),M['steel'],(1,0,0),.006)
        ns=5 if r>.04 else 3; l=r-.007-.011
        for i in range(ns): a=2*math.pi*i/ns; d=.011+l/2; c.box((.010,l+.003,.011 if r>.04 else .009),(0,d*math.cos(a),d*math.sin(a)),M['pink' if name=='crank' else 'blue'],.002,(a,0,0))
        out.append(c.join('engine_pulley_'+name)); out[-1].location=(PX,y,z)
    # compressor wheel: hub + 6 main + 6 splitter backswept blades, local X toward the inlet
    c=B(); hub=[(.0065,.026),(.0068,.016),(.009,.006),(.015,-.004),(.026,-.012),(.042,-.0165)]; tip=[(.0325,.022),(.0325,.012),(.0335,.004),(.036,-.003),(.0390,-.009),(.0425,-.0125)]
    c.lat([(0,.030),(.0045,.030),(.0065,.026)]+hub[1:]+[(.042,-.0185),(0,-.0185)],(0,0,0),M['pol'],48); c.cyl(.0055,.008,(.032,0,0),M['steel'],6,'X',.001)
    for i in range(12):
        s0=0 if i%2==0 else 1; v=[]; N=6; K=5; a0=2*math.pi*i/12; th=.0005
        for sd in(-1,1):
            for j in range(s0,N):
                for k in range(K):
                    t=k/(K-1); r=hub[j][0]*(1-t)+tip[j][0]*t; x=hub[j][1]*(1-t)+tip[j][1]*t; u=j/(N-1)
                    a=a0+.95*(1-u)**2*(.35+.65*t)-.75*u*u*(r/.0425)+sd*th/max(r,.008); v.append((x,r*math.cos(a),r*math.sin(a)))
        R=N-s0; o=R*K; f=[]
        for j in range(R-1):
            for k in range(K-1): q=j*K+k; f+=[(q,q+1,q+K+1,q+K),(o+q,o+q+K,o+q+K+1,o+q+1)]
        rim=[k for k in range(K)]+[j*K+K-1 for j in range(1,R)]+[(R-1)*K+k for k in range(K-2,-1,-1)]+[j*K for j in range(R-2,0,-1)]
        f+=[(rim[e],o+rim[e],o+rim[(e+1)%len(rim)],rim[(e+1)%len(rim)]) for e in range(len(rim))]
        c.add(mesh('engine_t',v,f,M['pol']))
    out.append(c.join('engine_compressor_wheel')); out[-1].location=TB
    # fan on the pump axis
    c=B(); c.lat([(0,-.045),(.012,-.045),(.012,-.014),(.034,-.012),(.038,-.008),(.038,.008),(.032,.013),(0,.014)],(0,0,0),M['blk'],40)
    for i in range(4): a=math.pi/2*i+.4; c.bolt((.0135,.022*math.cos(a),.022*math.sin(a)),M['pol'],(1,0,0),.0035)
    for i in range(7):
        a0=2*math.pi*i/7; v=[]; J=7; K=5
        for sd in(-1,1):
            for j in range(J):
                u=j/(J-1); r=.034+u*.066; ch=.026+.014*math.sin(u*2.2); p=.75-.35*u; sw=.30*u*u
                for k in range(K):
                    t=k/(K-1)-.5; y=t*ch*2*math.cos(p)+sw*r; x=t*ch*2*math.sin(p)*.45+.004*(1-4*t*t)+sd*.0011*(1-3*t*t)
                    a=a0+y/r; v.append((x,r*math.cos(a),r*math.sin(a)))
        o=J*K; f=[]
        for j in range(J-1):
            for k in range(K-1): q=j*K+k; f+=[(q,q+1,q+K+1,q+K),(o+q,o+q+K,o+q+K+1,o+q+1)]
        rim=[k for k in range(K)]+[j*K+K-1 for j in range(1,J)]+[(J-1)*K+k for k in range(K-2,-1,-1)]+[j*K for j in range(J-2,0,-1)]
        f+=[(rim[e],o+rim[e],o+rim[(e+1)%len(rim)],rim[(e+1)%len(rim)]) for e in range(len(rim))]
        c.add(mesh('engine_t',v,f,M['yel']))
    out.append(c.join('engine_fan')); out[-1].location=(1.695,0,PUL['pump'][1])
    return out
