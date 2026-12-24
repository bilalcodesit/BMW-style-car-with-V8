import bpy, bmesh, math
from mathutils import Vector, Matrix
from common import *
def frame(loc, tilt=0., yaw=0.):
    """local x = viewer's right (car -Y), y = up the panel, z = out towards the cabin (-X)"""
    t=tilt; n=Vector((-math.cos(t),0,math.sin(t))); v=Vector((math.sin(t),0,math.cos(t))); u=Vector((0,-1,0))
    return Matrix.Translation(loc)@Matrix.Rotation(yaw,4,'Z')@Matrix((u,v,n)).transposed().to_4x4()
def put(o,M,loc=(0,0,0),rot=None):
    L=Matrix.Translation(loc)
    if rot: L=L@rot
    o.matrix_basis=M@L@o.matrix_basis; return o
def sharp(o,deg=35):
    o.data.set_sharp_from_angle(angle=math.radians(deg)); return o
def rloop(w,h,r,n=5):
    r=max(min(r,w/2-1e-4,h/2-1e-4),1e-4); P=[]
    for cx,cy,a0 in((w/2-r,h/2-r,0),(-w/2+r,h/2-r,90),(-w/2+r,-h/2+r,180),(w/2-r,-h/2+r,270)):
        for k in range(n+1):
            a=math.radians(a0+90*k/n); P.append((cx+r*math.cos(a),cy+r*math.sin(a)))
    return P
def plate(name,w,h,r,levels,m,n=5,cap=True):
    """rounded rectangle loft; levels = (inset, z) from back outwards to the capped front"""
    V=[];F=[];c=4*(n+1)
    for ins,z in levels: V+=[(x,y,z) for x,y in rloop(w-2*ins,h-2*ins,r-ins,n)]
    for i in range(len(levels)-1):
        for k in range(c):
            a=i*c+k;b=i*c+(k+1)%c; F.append((a,b,b+c,a+c))
    if cap: F.append(tuple(range((len(levels)-1)*c,len(levels)*c)))
    return sharp(mesh(name,V,F,m))
def slab(name,w,h,d,r,m,b=.002,n=5):
    return plate(name,w,h,r,[(0,-d),(0,-b),(b*.3,-b*.3),(b,0)],m,n)
def text(name,s,size,m,align='CENTER'):
    c=bpy.data.curves.new(name,'FONT'); c.body=s; c.size=size; c.align_x=align; c.align_y='CENTER'; c.resolution_u=2
    t=bpy.data.objects.new(name,c); bpy.context.scene.collection.objects.link(t); bpy.context.view_layer.update()
    me=bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(t); bpy.data.curves.remove(c); me.materials.clear(); me.materials.append(m); me.name=name
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); return o
def quads(name,R,m):
    V=[];F=[]
    for x,y,w,h in R:
        i=len(V); V+=[(x,y,0),(x+w,y,0),(x+w,y+h,0),(x,y+h,0)]; F.append((i,i+1,i+2,i+3))
    return mesh(name,V,F,m,False)
def merge(name,objs):
    """bake modifiers and fuse static pieces into one object at the car origin"""
    bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); bm=bmesh.new(); mats=[]
    for o in objs:
        me=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); idx=[]
        for m in me.materials:
            if m not in mats: mats.append(m)
            idx.append(mats.index(m))
        n=len(bm.faces); bm.from_mesh(me); bm.faces.ensure_lookup_table()
        for f in bm.faces[n:]: f.material_index=idx[f.material_index] if idx else 0
        bpy.data.meshes.remove(me)
    for o in objs:
        d=o.data; k=o.type; bpy.data.objects.remove(o)
        if d.users==0: (bpy.data.meshes if k=='MESH' else bpy.data.curves).remove(d)
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); return o
def grain(m,scale,strength,dist):
    nt=m.node_tree; b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    tc=nt.nodes.new('ShaderNodeTexCoord'); no=nt.nodes.new('ShaderNodeTexNoise'); bp=nt.nodes.new('ShaderNodeBump')
    no.inputs['Scale'].default_value=scale; bp.inputs['Strength'].default_value=strength; bp.inputs['Distance'].default_value=dist
    nt.links.new(tc.outputs['Object'],no.inputs['Vector']); nt.links.new(no.outputs[0],bp.inputs['Height']); nt.links.new(bp.outputs[0],b.inputs['Normal'])
    return b
plan=lambda y:.03*(y/.66)**2
def hood(y):
    t=max(0,1-abs(y+.36)/.21); return .022*t*t*(3-2*t)
def interp(P,x):
    if x<=P[0][0]: return P[0][1]
    for (a,p),(b,q) in zip(P,P[1:]):
        if x<=b:
            t=(x-a)/(b-a); return p+(q-p)*t
    return P[-1][1]
def build():
    suede=mat('dash_suede',(.022,.023,.027),.95); b=grain(suede,900,.35,.0006)
    if 'Sheen Weight' in b.inputs: b.inputs['Sheen Weight'].default_value=.45; b.inputs['Sheen Roughness'].default_value=.4
    hide=mat('dash_leather',(.03,.031,.035),.55); grain(hide,420,.25,.0008)
    carbon=mat('dash_carbon',(.018,.019,.022),.32,coat=1.)
    nt=carbon.node_tree
    if not any(n.type=='TEX_CHECKER' for n in nt.nodes):
        tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); ck=nt.nodes.new('ShaderNodeTexChecker')
        mp.inputs['Rotation'].default_value=(math.radians(45),0,0); ck.inputs['Scale'].default_value=240
        ck.inputs['Color1'].default_value=(.012,.013,.015,1); ck.inputs['Color2'].default_value=(.05,.052,.058,1)
        nt.links.new(tc.outputs['Object'],mp.inputs[0]); nt.links.new(mp.outputs[0],ck.inputs[0])
        nt.links.new(ck.outputs[0],next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'])
    black=mat('dash_black',(.012,.012,.014),.42); void=mat('dash_void',(.002,.002,.002),.9)
    alu=mat('dash_alu',(.62,.63,.65),.28,1.); blue=mat('dash_blue',(.02,.08,.65),.25,.3,coat=1.)
    pink=mat('dash_pink',(.9,.05,.35),.45); red=mat('dash_red',(.75,.008,.01),.28,coat=1.); white=mat('dash_white',(.85,.85,.85),.4)
    glass=mat('dash_screen',(.004,.005,.008),.08,coat=1.)
    em=lambda n,c,s:mat('dash_ui_'+n,c,.5,emit=c,strength=s)
    ew=em('white',(.85,.92,1),2.2); eb=em('blue',(.03,.18,1),3); ep=em('pink',(1,.05,.35),2.5); eg=em('green',(.05,.9,.25),2.2); ey=em('yellow',(1,.6,.02),2.4); er=em('red',(1,.02,.02),3); dim=em('dim',(.05,.07,.1),.5)
    S=[];mv=[]
    # ---- main body: one section swept across the car, 3 trim zones
    def section(y):
        p=plan(y);h=hood(y); q=[(.80,.79,0),(.80,.826,0),(.794,.834,0),(.70,.846,0),(.60,.852+h*.4,0),(.50,.853+h*.8,0),(.42,.852+h,0)]
        q+=[(.362+p-.024*math.sin(math.radians(a)),.828+h+.024*math.cos(math.radians(a)),0) for a in range(0,181,18)]
        q+=[(.385+p,.803+h*.8,0),(.394+p,.798+h*.6,1),(.396+p,.79,1),(.396+p,.712,1),(.39+p,.705,2)]
        q+=[(.374+p-.02*math.sin(math.radians(a)),.681+.022*math.cos(math.radians(a)),2) for a in range(0,136,15)]
        return q+[(.398+p,.61,2),(.42+p,.58,2),(.45+p,.562,2),(.50,.553,2),(.79,.55,2),(.80,.56,2)]
    ys=[-.654+1.308*i/64 for i in range(65)]; st=[(-.66,.007)]+[(y,0) for y in ys]+[(.66,.007)]
    V=[];F=[];mi=[];n=len(section(0))
    for y,ins in st:
        q=section(y);cx=.58;cz=.70
        for x,z,_ in q:
            d=math.hypot(x-cx,z-cz); k=1-ins/d; V.append((cx+(x-cx)*k,y,cz+(z-cz)*k))
    zone=[a[2] for a in section(0)]
    for i in range(len(st)-1):
        for j in range(n):
            k=(j+1)%n; F.append((i*n+j,(i+1)*n+j,(i+1)*n+k,i*n+k)); mi.append(zone[j])
    F+=[tuple(range(n)),tuple(reversed(range((len(st)-1)*n,len(st)*n)))]; mi+=[2,2]
    o=mesh('dash_body',V,F,suede); o.data.materials.append(carbon); o.data.materials.append(hide)
    for p,m in zip(o.data.polygons,mi): p.material_index=m
    S.append(sharp(o,50))
    # blue blade below the fascia
    sec=[(0,-.005),(-.012,-.0045),(-.016,-.002),(-.0165,.0005),(-.015,.003),(0,.006)]; V=[];F=[];n=len(sec)
    for y in ys[1:-1]: V+=[(.398+plan(y)+a,y,.717+b) for a,b in sec]
    N=len(ys)-2
    for i in range(N-1):
        for j in range(n): k=(j+1)%n; F.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
    F+=[tuple(reversed(range(n))),tuple(range((N-1)*n,N*n))]
    S.append(sharp(mesh('dash_blade',V,F,blue),50))
    # contrast stitching along the top pad
    V=[];F=[]
    for i in range(118):
        y0=-.64+i*.01085; i0=len(V)
        for y in(y0,y0+.007):
            x=.392+plan(y); z=.8525+hood(y)
            V+=[(x-.0009,y,z),(x-.0005,y,z+.0011),(x+.0005,y,z+.0011),(x+.0009,y,z)]
        a=i0; F+=[(a+k,a+k+1,a+k+5,a+k+4) for k in range(3)]+[(a,a+3,a+2,a+1),(a+4,a+5,a+6,a+7)]
    S.append(mesh('dash_stitch',V,F,pink))
    # demister slot
    for yc in(-.33,.33):
        M=Matrix.Translation((.715,yc,.8462))@Matrix.Rotation(.10,4,'Y')
        S.append(put(plate('dash_dem',.034,.50,.012,[(0,-.004),(0,.0015),(.001,.0025),(.004,.0025),(.005,-.0015)],black),M))
        S[-1].data.materials.append(void); S[-1].data.polygons[-1].material_index=1
        for i in range(30): S.append(put(box('dash_rib',(.026,.002,.004),material=black,bevel=0),M,(0,-.232+i*.016,0)))
    fas=lambda y,z,out:frame((.396+plan(y)-out,y,z),0,-math.atan(.06*y/.4356))
    # ---- round vents
    for y in(-.585,-.172,.172,.585):
        M=fas(y,.757,0)
        S.append(put(sharp(lathe('dash_vent',[(0,.001),(.029,.001),(.0305,.014),(.032,.0165),(.0345,.0172)],void,40,'Z'),40),M))
        S.append(put(sharp(lathe('dash_ventr',[(.0305,.014),(.0318,.0172),(.034,.0182),(.0365,.0172),(.0385,.013),(.039,-.004)],black,48,'Z'),40),M))
        S.append(put(lathe('dash_ventl',[(.0312,.0162),(.0318,.0176),(.033,.0181),(.0336,.0178)],blue,48,'Z'),M))
        R=Matrix.Rotation(math.radians(20),4,'Z')
        for v in(-.018,-.009,0,.009,.018):
            S.append(put(box('dash_slat',(2*math.sqrt(.0297**2-v*v),.0014,.010),material=black,bevel=.0005,segments=1),M@R,(0,v,.0085),Matrix.Rotation(.35,4,'X')))
        S.append(put(sharp(lathe('dash_hub',[(0,.0165),(.005,.0165),(.0062,.0155),(.0066,.006)],alu,24,'Z')),M))
    S.append(put(text('dash_word','RIVET 23',.026,alu),fas(.375,.757,.0012)))
    # ---- driver display (right-hand drive, Y -0.36)
    M=frame((.319,-.36,.8415),math.radians(9)); W=.27;H=.092
    S.append(put(plate('dash_drv',W,H,.014,[(.012,-.03),(.004,-.016),(0,-.010),(0,-.002),(.0012,0),(.0035,0),(.0042,-.0015)],black),M))
    S.append(put(slab('dash_drvg',W-.0086,H-.0086,.002,.010,glass,.0004),M,(0,0,-.0012)))
    S.append(put(box('dash_drvm',(.12,.05,.05),material=black,bevel=.006),M,(0,-.008,-.05)))
    M=M@Matrix.Translation((0,0,-.0004)); U=[]
    for i in range(20):
        x=-.1205+i*.01215; h=.012+.010*(i/19)**1.6; c=eg if i<11 else ey if i<16 else er
        U.append(put(quads('d',[(x,.012,.0100,h)],dim),M,(0,0,-.0002)))
        s=put(quads('dash_rev_%02d'%i,[(-.005,0,.0100,h)],c),M,(x+.005,.012,.0002)); mv.append(s)
        if i>8: s.hide_render=True   # static pose shows a lit bar up to ~4 of 9
    U.append(put(quads('d',[(-.1205,.0085,.241,.0009)],ew),M))
    for i in range(10): U.append(put(text('d',str(i),.0075,er if i>7 else ew),M,(-.1185+i*.0263,.0025,0)))
    U.append(put(text('d','N',.036,ew),M,(0,-.0205,0)))
    U.append(put(text('d','000',.021,ew),M,(-.083,-.0165,0))); U.append(put(text('d','MPH',.0065,eb),M,(-.083,-.0315,0)))
    U.append(put(text('d','88\u00b0C',.013,ew),M,(.083,-.0145,0))); U.append(put(text('d','OIL  4.2 BAR',.0065,ep),M,(.083,-.0315,0)))
    # ---- centre tablet, turned a little to the driver
    M=frame((.323,0,.812),math.radians(8),math.radians(7)); W=.226;H=.148
    S.append(put(plate('dash_tab',W,H,.013,[(.010,-.016),(.002,-.012),(0,-.009),(0,-.002),(.0012,0),(.003,0),(.0036,-.0012)],alu),M))
    S.append(put(slab('dash_tabg',W-.0074,H-.0074,.002,.010,glass,.0004),M,(0,0,-.0009)))
    S.append(put(box('dash_tabm',(.09,.07,.06),material=black,bevel=.006),M,(0,-.01,-.044)))
    M=M@Matrix.Translation((0,0,-.0002))
    U.append(put(text('d','TRACK',.014,ew,'LEFT'),M,(-.1,.056,0))); U.append(put(text('d','21:04',.010,ew,'RIGHT'),M,(.1,.056,0)))
    U.append(put(quads('d',[(-.1,.044,.2,.0008),(-.1,-.047,.2,.0008)],dim),M))
    # invented circuit outline + car dot
    pts=[]
    for k in range(72):
        a=2*math.pi*k/72; r=.030+.007*math.sin(2*a+.6)+.005*math.sin(3*a); pts.append(Vector((-.052+1.18*r*math.cos(a),-.002+r*math.sin(a),0)))
    V=[];F=[]
    for k in range(72):
        t=(pts[(k+1)%72]-pts[k-1]).normalized(); q=Vector((-t.y,t.x,0))*.0011; V+=[pts[k]+q,pts[k]-q]
        a=2*k;b=2*((k+1)%72); F.append((a,a+1,b+1,b))
    U.append(put(mesh('d',V,F,eb,False),M))
    U.append(put(lathe('d',[(0,0),(.0034,0)],ep,20,'Z'),M,(*pts[9][:2],.0002)))
    for i,(lab,val,c) in enumerate((('LAP','1:42.8',ew),('BEST','1:41.3',ep),('TYRE','82\u00b0C',eg))):
        y=.030-i*.030; U.append(put(text('d',lab,.0075,dim if 0 else eb,'LEFT'),M,(.012,y+.004,0))); U.append(put(text('d',val,.0155,c,'RIGHT'),M,(.1,y-.002,0)))
    for i,s in enumerate(('MAP','CAR','AIR','SET')):
        U.append(put(text('d',s,.009,ew if i==0 else eb),M,(-.075+i*.05,-.058,0)))
    # ---- toggle panel
    M=frame((.338,0,.703),math.radians(12))
    S.append(put(slab('dash_tgl',.25,.046,.05,.009,black,.003),M)); S.append(put(slab('dash_tglc',.238,.036,.002,.006,carbon,.0006),M,(0,0,.0012)))
    for x in(-.118,.118): S.append(put(lathe('dash_scr',[(0,.0008),(.0012,.0008),(.0016,.002),(.0028,.0018),(.0032,.0002)],alu,16,'Z'),M,(x*.965,.0125,.0012)))
    for i in range(6):
        x=-.085+i*.034; L=(x,.001,.0012)
        S.append(put(sharp(lathe('dash_nut',[(.0032,.003),(.0052,.004),(.0062,.0034),(.0064,0)],alu,6 if 0 else 24,'Z')),M,L))
        t=sharp(lathe('dash_toggle_%d'%(i+1),[(0,.0185),(.0022,.018),(.0031,.0165),(.0030,.0145),(.0017,.002),(.0017,0)],red if i==0 else alu,20,'Z'))
        mv.append(put(t,M,(x,.001,.003),Matrix.Rotation(math.radians(-24 if i in(0,2,3) else 24),4,'X')))
        S.append(put(text('dash_lab',('IGN','FUEL','FAN','LAMP','PUMP','AUX')[i],.0052,white),M,(x,-.0135,.0014)))
    for i in range(7):
        x=-.102+i*.034; g=tube('dash_guard',[(x,-.011,0),(x,-.011,.012),(x,-.008,.016),(x,.009,.016),(x,.012,.012),(x,.012,0)],.0013,alu,res=1); S.append(put(g,M))
    # ---- console
    top=[(-.05,.425),(-.035,.436),(-.01,.44),(.17,.446),(.195,.450),(.215,.462),(.35,.602),(.375,.625),(.44,.66)]
    wid=lambda x:.098+.030*max(0,min(1,(x-.1)/.25))
    xs=[-.05,-.046,-.035]+[-.02+.02*i for i in range(9)]+[.17,.183,.195,.205,.215,.24,.27,.30,.33,.35,.362,.375,.40,.44]
    V=[];F=[];n=0
    for i,x in enumerate(xs):
        w=wid(x)-(.006 if i==0 else .0015 if i==1 else 0); z=interp(top,x)-(.004 if i==0 else 0); r=.018
        q=[(-w,.30)]+[(-w+r-r*math.cos(a),z-r+r*math.sin(a)) for a in[math.pi/2*k/6 for k in range(7)]]
        q+=[(-y,zz) for y,zz in reversed(q)]; n=len(q); V+=[(x,y,zz) for y,zz in q]
    for i in range(len(xs)-1):
        for j in range(n): k=(j+1)%n; F.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
    F+=[tuple(reversed(range(n))),tuple(range((len(xs)-1)*n,len(xs)*n))]
    S.append(sharp(mesh('dash_console',V,F,hide),45))
    # sloping switch plate; surface runs (.215,.462)->(.35,.602)
    ang=math.atan2(.135,.140); M=frame((.2825-.0025,0,.532+.0025),ang)
    S.append(put(slab('dash_slope',.196,.168,.006,.014,carbon,.0015),M))
    for x in(-.088,.088):
        for y in(-.074,.074): S.append(put(lathe('dash_scr',[(0,.0008),(.0014,.0008),(.0018,.0022),(.0032,.002),(.0036,0)],alu,16,'Z'),M,(x,y,0)))
    B=M@Matrix.Translation((.045,.012,0))
    S.append(put(sharp(lathe('dash_startring',[(.0205,-.001),(.0212,.0048),(.0225,.006),(.0255,.006),(.0275,.0045),(.0285,0)],alu,56,'Z')),B))
    btn=sharp(lathe('dash_start_button',[(0,.0062),(.010,.0064),(.0165,.0076),(.0185,.0074),(.0197,.0060),(.0198,-.001)],red,56,'Z'))
    t1=put(text('t','START',.0072,white),Matrix.Translation((0,.0028,.0068))); t2=put(text('t','STOP',.0056,white),Matrix.Translation((0,-.0052,.0068)))
    btn=merge('dash_start_button',[btn,t1,t2]); mv.append(put(btn,B))
    for i,(y,lab) in enumerate(((.040,'TRAC'),(-.026,'BRAKE'))):
        K=M@Matrix.Translation((-.045,y+.004,0)); r=.0155; V=[]
        S.append(put(sharp(lathe('dash_kbase',[(.014,.002),(.0195,.002),(.0205,0)],black,40,'Z')),K))
        k=lathe('dash_knob',[(0,.0165),(.0118,.0165),(.0136,.0155),(.0142,.0135),(.0150,.003),(.0152,.0005)],black if i else blue,48,'Z')
        for a,v in enumerate(k.data.vertices):
            if a%6>=3 and (a//6)%4<2: v.co.x*=.94; v.co.y*=.94
        S.append(put(sharp(k,30),K,rot=Matrix.Rotation(-.7+i*1.3,4,'Z')))
        S.append(put(quads('dash_kmark',[(-.0008,.004,.0016,.007)],white),K,(0,0,.0167),Matrix.Rotation(-.7+i*1.3,4,'Z')))
        S.append(put(text('dash_klab',lab,.0062,white),K,(0,-.0262,.0004)))
        for j in range(9):
            a=math.radians(225-j*33.75); S.append(put(quads('dash_ktick',[(.0215,-.0004,.003,.0008)],white),K,(0,0,.0004),Matrix.Rotation(a,4,'Z')))
    S.append(put(text('dash_slab','ENGINE',.0065,white),B,(0,-.036,.0004)))
    for i in range(3):   # small push keys under the start button
        K=M@Matrix.Translation((.021+i*.024,-.056,0)); S.append(put(slab('dash_key',.020,.013,.004,.003,black,.0012,3),K,(0,0,.0045)))
        S.append(put(quads('dash_keyl',[(-.005,-.0006,.010,.0012)],(ey,eb,ep)[i]),K,(0,0,.0047)))
    # ---- sequential shifter
    M=frame((.075,0,.4445),math.radians(90)-.033)
    S.append(put(slab('dash_shp',.116,.176,.006,.016,carbon,.0015),M))
    S.append(put(plate('dash_shf',.084,.104,.020,[(0,-.001),(.0006,.003),(.002,.004),(.005,.004),(.006,.002)],alu,cap=False),M))
    lv=[(.006,.001)]
    for i in range(6):
        c=.007+i*.0050; lv+=[(c,.005+i*.0065),(c+.0012,.0085+i*.0065),(c+.0062,.0100+i*.0065)]
    S.append(put(plate('dash_boot',.084,.104,.020,lv,suede),M))
    for v,s in((.071,'\u2212'),(-.071,'+')): S.append(put(text('dash_gate',s,.022,white),M,(0,v,.0006)))
    sh=[sharp(lathe('s',[(.0062,.155),(.0062,.0)],alu,28,'Z')),
        sharp(lathe('s',[(.0062,.0665),(.0098,.0655),(.0106,.064),(.0106,.058),(.0098,.0565),(.0062,.056)],blue,32,'Z')),
        sharp(lathe('s',[(0,.1520),(.0125,.1518),(.0165,.1500),(.0186,.1460),(.0190,.140),(.0176,.125),(.0150,.108),(.0136,.098),(.0126,.0955),(.0060,.0950)],black,48,'Z'),40),
        sharp(lathe('s',[(.0140,.1012),(.0152,.1008),(.0156,.1035),(.0148,.1045)],pink,48,'Z')),
        put(quads('s',[(-.0012,-.009,.0024,.018)],white),Matrix.Translation((0,0,.1523)))]
    s=merge('dash_shifter',sh); s.matrix_basis=Matrix.Translation((.075,0,.446))@Matrix.Rotation(-.12,4,'Y'); mv.append(s)
    # steering column collar for the wheel part to meet
    S.append(put(sharp(lathe('dash_collar',[(.024,.004),(.026,.014),(.030,.018),(.036,.018),(.041,.013),(.046,-.02)],black,48,'Z')),frame((.360+plan(-.36),-.36,.682),math.radians(12))))
    S.append(put(lathe('dash_collarv',[(0,.004),(.0245,.004)],void,32,'Z'),frame((.360+plan(-.36),-.36,.682),math.radians(12))))
    return [merge('dash_main',S),merge('dash_screen_ui',U)]+mv
