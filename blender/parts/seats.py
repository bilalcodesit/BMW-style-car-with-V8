"""Two carbon-backed bucket seats with harnesses, car coordinates (Y +/-0.36, facing +X). Static part."""
import numpy as np
from common import *
SEAT_Y=.36
# shell stations: centre line x,z | bolster-top x,z | half width
ST=np.array([
(.030,.340, .030,.352,.200),(.018,.362, .020,.392,.222),(-.020,.378,-.010,.437,.238),(-.11,.388,-.09,.500,.250),
(-.25,.386,-.230,.535,.255),(-.37,.374,-.315,.565,.255),(-.455,.390,-.362,.602,.250),(-.50,.462,-.385,.655,.244),
(-.525,.560,-.400,.718,.240),(-.548,.680,-.415,.790,.246),(-.572,.800,-.435,.865,.260),(-.592,.890,-.470,.932,.262),
(-.606,.955,-.530,.975,.232),(-.618,1.005,-.550,1.015,.178),(-.630,1.055,-.548,1.062,.158),(-.641,1.100,-.562,1.106,.150),
(-.649,1.132,-.604,1.137,.128),(-.653,1.148,-.638,1.150,.092)])
FL=.62  # flat fraction of half width

def _table():
    k=np.r_[0,np.cumsum(np.hypot(*np.diff(ST[:,:2],axis=0).T))]; m=np.gradient(ST,k,axis=0); out=[]
    for i in range(len(k)-1):
        h=k[i+1]-k[i]; t=np.linspace(0,1,41)[:-1,None]
        out.append((2*t**3-3*t**2+1)*ST[i]+(t**3-2*t**2+t)*h*m[i]+(3*t**2-2*t**3)*ST[i+1]+(t**3-t**2)*h*m[i+1])
    T=np.vstack(out+[ST[-1:]]); S=np.r_[0,np.cumsum(np.hypot(*np.diff(T[:,:2],axis=0).T))]
    return S,T
S_,T_=_table(); LEN=S_[-1]
_a=np.linspace(0,np.pi/2,60)
def _arc(row):  # cumulative arc length of the curled side
    h=np.hypot(row[2]-row[0],row[3]-row[1]); p=np.c_[.38*row[4]*np.sin(_a),h*(1-np.cos(_a))]
    return np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]
A_=np.array([FL*r[4]+_arc(r)[-1] for r in T_])
def half(S): return float(np.interp(S,S_,A_))
def s_at(col,val,lo,hi):  # path length where the centre line reaches x or z = val
    i=[i for i in range(len(S_)) if lo<=S_[i]<=hi]; return float(S_[min(i,key=lambda j:abs(T_[j,col]-val))])
def raw(S,q):
    S=min(max(S,0),LEN); r=np.array([np.interp(S,S_,T_[:,j]) for j in range(5)]); s=1 if q>=0 else -1; q=abs(q); w=r[4]
    if q<=FL*w: y,n=q,0.
    else:
        c=_arc(r); a=np.interp(q-FL*w,c,_a); y=w*(FL+.38*math.sin(a)); n=1-math.cos(a)
    return np.array([r[0]+(r[2]-r[0])*n,s*y,r[1]+(r[3]-r[1])*n])
def frame(S,q):
    e=.004; A=half(S)
    S0,S1=max(S-e,0),min(S+e,LEN); q0,q1=max(q-e,-A),min(q+e,A)
    n=np.cross(raw(S1,q)-raw(S0,q),raw(S,q1)-raw(S,q0)); n/=np.linalg.norm(n)
    return n if n[0]*.5+n[2]*.5-n[1]*np.sign(q)>0 else -n
def at(S,q,off=0.): return raw(S,q)+frame(S,q)*off

# ---- upholstery ----
CM=.93; CS=.47; SA,SB=.020,LEN-.016; R=.05
BIGHT0=s_at(0,-.37,0,.5); BIGHT1=s_at(1,.50,.4,.8); SH0=s_at(1,.865,.6,LEN); NECK=s_at(1,.985,.6,LEN)
F0=.075; FLUTES=[(F0,BIGHT0,6),(BIGHT1,SH0,7)]
SEAMS=[F0,BIGHT0,BIGHT1,SH0,NECK]
SSLOT=(s_at(1,.917,.6,LEN),s_at(1,.942,.6,LEN)); SS=sum(SSLOT)/2; SQ=(.052,.118)
LS=s_at(0,-.43,0,.6); LSLOT=(LS-.036,LS+.036); LC=(.60,.665)
def edge(S,q):
    a=half(S)*CM-abs(q); b=min(S-SA,SB-S)
    return R-math.hypot(R-a,R-b) if a<R and b<R else min(a,b)
def thick(S,q,flute=True):
    e=edge(S,q)
    if e<=0: return -.002
    c=abs(q)/half(S); r=.020; t=min(e/r,1); h=.034*math.sqrt(1-(1-t)**2)
    if c>CS: h*=1+.22*math.sin(math.pi*min((c-CS)/(CM-CS),1))      # fuller bolsters
    if not flute: return h+.002
    d=(c-CS)*half(S); g=.38*math.exp(-(d/.0065)**2)
    if c<CS+.02:
        for s in SEAMS: g=max(g,.38*math.exp(-((S-s)/.0065)**2))
        for a,b,n in FLUTES:
            if a<S<b: g=max(g,.30*(1-abs(math.sin(math.pi*(S-a)/(b-a)*n))**.6)*min(1,max(0,-d/.012)))
    return h*(1-g)
def lines(base,must,gap):
    out=list(must)
    for b in base:
        if all(abs(b-m)>gap for m in must): out.append(b)
    return sorted(out)

def grid(name,Ss,cs,off,mats,holes=(),pick=None,wall=0):
    v=[at(S,c*half(S),off(S,c*half(S))) for S in Ss for c in cs]; n=len(cs); f=[]; mi=[]; cnt={}
    for i in range(len(Ss)-1):
        for j in range(n-1):
            sm=(Ss[i]+Ss[i+1])/2; cm=(cs[j]+cs[j+1])/2
            if any(a<sm<b and c<cm<d for a,b,c,d in holes): continue
            q=(i*n+j,i*n+j+1,(i+1)*n+j+1,(i+1)*n+j); f.append(q); mi.append(pick(sm,cm) if pick else 0)
            for k in range(4): e=(q[k],q[(k+1)%4]); cnt[e]=1
    if wall:   # line the harness openings down to the shell
        low={}
        for a,b in [e for e in cnt if (e[1],e[0]) not in cnt]:
            if any(x//n in(0,len(Ss)-1) or x%n in(0,n-1) for x in(a,b)): continue
            for x in(a,b):
                if x not in low: low[x]=len(v); v.append(at(Ss[x//n],cs[x%n]*half(Ss[x//n]),-.004))
            f.append((b,a,low[a],low[b])); mi.append(0)
    # wind so normals face the occupant
    p=[np.array(v[k]) for k in f[len(f)//2]]; i=f[len(f)//2][0]
    if np.dot(np.cross(p[1]-p[0],p[2]-p[0]),frame(Ss[i//n],cs[i%n]*half(Ss[i//n])))<0: f=[t[::-1] for t in f]
    o=mesh(name,v,f,mats[0])
    for m in mats[1:]: o.data.materials.append(m)
    for p,k in zip(o.data.polygons,mi): p.material_index=k
    return o

def ribbon(name,rows,material,t=.0022):
    """rows: list of rows of (point,normal); closed strap with thickness."""
    n=len(rows[0]); v=[];f=[]
    for r in rows: v+=[p+m*t for p,m in r]+[p for p,m in r][::-1]
    k=2*n
    for i in range(len(rows)-1):
        for j in range(k): f.append((i*k+j,(i+1)*k+j,(i+1)*k+(j+1)%k,i*k+(j+1)%k))
    e=(len(rows)-1)*k; f+=[tuple(range(k)),tuple(range(e+k-1,e-1,-1))]
    o=mesh(name,v,f,material); m=o.modifiers.new('es','EDGE_SPLIT'); m.split_angle=math.radians(50); return o
def smooth(pts,n):
    p=np.array(pts,float); k=np.linspace(0,1,len(p)); m=np.gradient(p,k,axis=0); out=[]
    for x in np.linspace(0,1,n):
        i=min(int(x*(len(p)-1)),len(p)-2); h=k[i+1]-k[i]; t=(x-k[i])/h
        out.append((2*t**3-3*t**2+1)*p[i]+(t**3-2*t**2+t)*h*m[i]+(3*t**2-2*t**3)*p[i+1]+(t**3-t**2)*h*m[i+1])
    return out
def drape(pq,width,n,lift=.0025):
    """strap lying on the pad: pq = control points (path length, lateral metres)."""
    c=smooth(pq,n); d=np.gradient(np.array(c),axis=0); rows=[]
    for (S,q),(ds,dq) in zip(c,d):
        l=math.hypot(ds,dq); a,b=-dq/l,ds/l; r=[]
        for k in(-.5,-.25,0,.25,.5):
            s2,q2=S+a*width*k,q+b*width*k; r.append((at(s2,q2,thick(s2,q2,False)+lift),frame(s2,q2)))
        rows.append(r)
    return rows
def free(pts,wdir,width,n):
    """strap through open air, width along wdir."""
    c=smooth(pts,n); d=np.gradient(np.array(c),axis=0); w=np.array(wdir,float); w/=np.linalg.norm(w); rows=[]
    for p,t in zip(c,d):
        m=np.cross(t,w); m/=np.linalg.norm(m); rows.append([(p+w*width*k,m) for k in(-.5,0,.5)])
    return rows
def orient(o,p,xdir,zdir):
    from mathutils import Matrix
    z=Vector(zdir).normalized(); x=Vector(xdir); x=(x-z*x.dot(z)).normalized(); y=z.cross(x)
    o.matrix_world=Matrix.Translation(Vector(p))@Matrix((x,y,z)).transposed().to_4x4(); return o
def ringplate(name,L,W,r,material,n=6):
    """flat rounded-rectangle wire loop in local XY."""
    p=[]
    for cx,cy,a0 in((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)):
        for i in range(n):
            a=math.radians(a0+90*i/(n-1)); p.append((cx*(L/2-.008)+.008*math.cos(a),cy*(W/2-.008)+.008*math.sin(a),0))
    return tube(name,p,r,material,True,1)
def plate(name,outline,y0,y1,material,bev=.0015):
    n=len(outline); v=[(x,y,z) for y in(y0,y1) for x,z in outline]
    f=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
    o=mesh(name,v,f,material,False); m=o.modifiers.new('b','BEVEL'); m.width=bev; m.segments=2; return o

def _seat():
    carbon=mat('seats_carbon',(.012,.013,.016),.28,.15,coat=1.); cloth=mat('seats_cloth',(.022,.023,.028),.85)
    blue=mat('seats_insert_cobalt',(.02,.08,.65),.7); pink=mat('seats_piping_pink',(.9,.05,.35),.45)
    belt=mat('seats_belt_yellow',(1,.72,.02),.6); steel=mat('seats_steel',(.62,.63,.66),.25,1.)
    black=mat('seats_black_metal',(.03,.03,.035),.35,.8); red=mat('seats_release_pink',(.9,.05,.35),.3,coat=1.)
    O=[]; add=lambda o:(O.append(o),o)[1]
    slots=[(SSLOT[0],SSLOT[1],s*SQ[0 if s>0 else 1]/half(SS),s*SQ[1 if s>0 else 0]/half(SS)) for s in(1,-1)]
    slots+=[(*LSLOT,LC[0],LC[1]),(*LSLOT,-LC[1],-LC[0])]
    hS=[*SSLOT,*LSLOT]; hc=[x for h in slots[:3:2] for x in h[2:]]
    hc=sorted(hc+[-x for x in hc])
    # shell
    Ss=lines([0,.006,.014,.025]+list(np.linspace(.04,LEN-.05,38))+[LEN-.034,LEN-.02,LEN-.010,LEN-.004,LEN],hS,.008)
    cs=lines(np.linspace(-1,1,31),hc,.02)
    sh=add(grid('seats_shell',Ss,cs,lambda S,q:0,[carbon],slots))
    m=sh.modifiers.new('sol','SOLIDIFY'); m.thickness=.008; m.offset=-1; m.use_even_offset=False
    rim=[at(S,half(S),-.004) for S in np.linspace(0,LEN,70)]
    rim=[at(0,q,-.004) for q in np.linspace(-half(0),half(0),12)[1:-1]]+rim+[at(LEN,q,-.004) for q in np.linspace(half(LEN),-half(LEN),8)[1:-1]]+[p*np.array([1,-1,1]) for p in rim[::-1]]
    add(tube('seats_shell_rim',rim,.0062,carbon,True,1))
    # pad
    Sp=[]
    for a,b,n in FLUTES: Sp+=list(np.linspace(a,b,n*6+1))
    Sp+=[SA,SA+.002,SA+.006,SA+.013,SA+.022,SA+.036,SB,SB-.002,SB-.006,SB-.013,SB-.022,SB-.036]
    for s in SEAMS: Sp+=[s-.012,s-.005,s,s+.005,s+.012]
    Sp+=[x for x in np.linspace(BIGHT0+.02,BIGHT1-.02,8)]+list(np.linspace(SH0+.024,NECK-.02,6))+list(np.linspace(NECK+.024,SB-.05,6))
    keep=[]
    for x in sorted(Sp):
        if not keep or x-keep[-1]>.0019: keep.append(x)
    Sp=lines(keep,hS,.0035)
    pos=[0,.08,.16,.24,.32,.39,.44,CS-.012,CS,CS+.012,.51,.56,.63,.70,.77,.83,.87,.90,.918,CM]
    cp=lines(sorted(set(pos+[-x for x in pos])),hc,.011)
    def pick(S,c): return 1 if abs(c)<CS and any(a<S<b for a,b,_ in FLUTES) else 0
    add(grid('seats_upholstery',Sp,cp,thick,[cloth,blue],slots,pick,wall=1))
    # piping: outer edge, long seams, cross seams
    per=[]; nA=8
    for S in np.linspace(SA+R,SB-R,60): per.append((S,half(S)*CM))
    for i in range(1,nA+1):
        a=math.pi/2*i/nA; S=SB-R+R*math.sin(a); per.append((S,half(S)*CM-R+R*math.cos(a)))
    low=[]
    for i in range(1,nA+1):
        a=math.pi/2*i/nA; S=SA+R-R*math.sin(a); low.append((S,half(S)*CM-R+R*math.cos(a)))
    right=low[::-1]+per; loop=right+[(S,-q) for S,q in right[::-1]]
    add(tube('seats_piping_edge',[at(S,q,.003) for S,q in loop],.0036,pink,True,1))
    pp=lambda S,q:at(S,q,thick(S,q)+.0008)
    for s in(1,-1): add(tube('seats_piping_side',[pp(S,s*CS*half(S)) for S in np.linspace(SA+.004,SB-.004,80)],.0027,pink,False,1))
    for S in SEAMS: add(tube('seats_piping_cross',[pp(S,q) for q in np.linspace(-CS*half(S),CS*half(S),14)],.0024,pink,False,1))
    # slot bezels, front and back of the shell
    for s in(1,-1):
        q=s*sum(SQ)/2; T=at(SS+.01,q)-at(SS-.01,q)
        for off in(thick(SS,q,False),-.009):
            add(orient(ringplate('seats_slot_bezel',SQ[1]-SQ[0]+.010,.036,.0042,black),at(SS,q,off),(0,1,0),frame(SS,q)))
        q=s*sum(LC)/2*half(LS); T=at(LS+.03,q)-at(LS-.03,q); g=(LC[1]-LC[0])*half(LS)
        for off in(thick(LS,q,False),-.009):
            add(orient(ringplate('seats_slot_bezel',np.linalg.norm(at(LSLOT[1],q)-at(LSLOT[0],q))+.010,g+.010,.0042,black),at(LS,q,off),T,frame(LS,q)))
    # harness
    BS=s_at(0,-.235,0,.4); bn=frame(BS,0); bp=at(BS,0,thick(BS,0,False)+.004)
    for s in(1,-1):
        qs=s*sum(SQ)/2
        add(ribbon('seats_belt_shoulder',drape([(SS-.004,qs),(SS-.12,s*.082),(SS-.30,s*.074),(BIGHT1,s*.066),(BIGHT0,s*.052),(BS+.042,s*.030)],.046,60),belt))
        a=at(SS,qs,thick(SS,qs,False)+.003); b=at(SS,qs,-.02)
        add(ribbon('seats_belt_shoulder_rear',free([a+np.array([.004,0,-.012]),a,(a+b)/2,b,(-.76,qs,.66),(-.875,qs,.262)],(0,1,0),.046,26),belt))
        add(box('seats_belt_anchor',(.05,.05,.006),(-.885,qs,.224),material=black,bevel=.002,segments=2))
        add(orient(ringplate('seats_belt_anchor_loop',.056,.026,.0035,steel),(-.879,qs,.246),(0,1,0),(.95,0,.3)))
        ql=s*sum(LC)/2*half(LS)
        add(ribbon('seats_belt_lap',drape([(LS,ql),(LS-.03,s*.185),(LS-.10,s*.115),(BS+.006,s*.036)],.046,30),belt))
        a=at(LS,ql,thick(LS,ql,False)+.003); b=at(LS,ql,-.016)
        wd=at(LS+.02,ql)-at(LS-.02,ql)
        add(ribbon('seats_belt_lap_outer',free([a,(a+b)/2,b,(b[0]-.01,s*.274,.36),(b[0]-.015,s*.274,.272)],wd,.044,18),belt))
        # adjusters + webbing keepers
        for S,q,L in((SS-.27,s*.0745,.040),(SS-.36,s*.071,.012)):
            z=frame(S,q); T=at(S+.02,q)-at(S-.02,q); p=at(S,q,thick(S,q,False)+.007)
            add(orient(box('seats_adjuster',(L,.058,.006),material=black if L<.02 else steel,bevel=.002,segments=2),p,T,z))
            if L>.02: add(orient(box('seats_adjuster_bar',(.010,.062,.008),material=black,bevel=.003,segments=2),p+z*.005,T,z))
        # latch tongues into the cam lock
        for S,q in((BS+.046,s*.031),(BS+.007,s*.045)):
            p=at(S,q,thick(S,q,False)+.007); add(orient(box('seats_tongue',(.040,.040,.004),material=steel,bevel=.0015,segments=2),p,p-bp,bn))
    add(orient(lathe('seats_camlock',[(0,0),(.031,0),(.034,.003),(.034,.013),(.031,.017),(.026,.018),(.025,.0165),(0,.0165)],black,28,'Z'),bp,(1,0,0),bn))
    add(orient(lathe('seats_camlock_face',[(.024,.016),(.024,.019),(.022,.021),(0,.0215)],steel,24,'Z'),bp,(1,0,0),bn))
    add(orient(box('seats_camlock_lever',(.046,.011,.009),material=red,bevel=.003,segments=2),bp+bn*.024,(1,.6,0),bn))
    # low rails, side mounts, cross members
    for s in(1,-1):
        y=s*.262
        add(box('seats_rail_track',(.56,.034,.014),(-.24,y,.227),material=black,bevel=.002,segments=2))
        add(box('seats_rail_slider',(.46,.022,.018),(-.23,y,.243),material=steel,bevel=.002,segments=2))
        out=[(-.385,.250),(-.005,.250),(-.005,.268),(-.050,.300),(-.070,.440),(-.085,.458),(-.110,.458),(-.130,.440),(-.155,.330),(-.245,.330),(-.275,.462),(-.292,.478),(-.318,.478),(-.334,.462),(-.355,.300),(-.385,.268)]
        add(plate('seats_side_mount',out,s*.266 if s>0 else s*.272,s*.272 if s>0 else s*.266,black))
        for x,z in((-.098,.436),(-.305,.455)):
            b=lathe('seats_bolt',[(0,.262),(.012,.262),(.012,.273),(.0075,.2735),(.0075,.279),(.0060,.2805),(0,.2805)],steel,14); b.location=(x,0,z)
            if s<0: b.rotation_euler=(0,0,math.pi); 
            add(b)
        for x in(-.49,.01): add(lathe('seats_rail_bolt',[(.008,.234),(.008,.239),(.006,.241),(0,.241)],steel,12,'Z')).location=(x,y,0)
    for x in(-.07,-.36): add(tube('seats_cross_member',[(x,-.262,.262),(x,.262,.262)],.010,black,False,2))
    add(tube('seats_slide_handle',[(-.10,-.20,.262),(.00,-.20,.262),(.035,-.19,.272),(.045,-.17,.280),(.045,.17,.280),(.035,.19,.272),(.00,.20,.262),(-.10,.20,.262)],.006,steel,False,2))
    return O

def build():
    bpy.context.view_layer.update(); L=_seat(); bpy.context.view_layer.update(); out=[]
    for o in L:
        n=o.name.split('.')[0]; d=o.copy(); bpy.context.scene.collection.objects.link(d)  # mesh data shared
        for q,s,t in((o,1,'L'),(d,-1,'R')): q.location.y+=s*SEAT_Y; q.name=n+'_'+t; out.append(q)
    return out
