from common import *
import math
def build():
    O=[];A=O.append
    pink=mat('v8_cover',(.85,.04,.30),.28,.25,coat=.6);alu=mat('v8_alu',(.62,.63,.65),.32,1);iron=mat('v8_block',(.09,.095,.105),.5,.7)
    blk=mat('v8_black',(.012,.012,.014),.42);blue=mat('v8_blue',(.02,.10,.75),.25,.8);rub=mat('v8_rubber',(.015,.015,.015),.75);hot=mat('v8_header',(.42,.33,.25),.3,1);yel=mat('v8_yellow',(1,.6,.02),.35)
    cx=1.36;z0=.42;L=.52
    A(box('v8_block_low',(L,.26,.20),(cx,0,z0-.02),material=iron,bevel=.02));A(box('v8_sump',(L*.9,.22,.09),(cx,0,z0-.15),material=alu,bevel=.025))
    for s in(1,-1):
        a=math.radians(45)*s   # 90 degree vee
        ax=Vector((0,math.sin(a),math.cos(a)));sd=Vector((0,math.cos(a),-math.sin(a)));rot=(-a,0,0)
        off=.012*s
        P=lambda x,u,v:tuple(Vector((cx+x+off,0,z0))+ax*u+sd*v)
        A(box('v8_bank',(L,.17,.15),P(0,.12,0),rot,iron,.012));A(box('v8_head',(L+.01,.19,.075),P(0,.225,0),rot,alu,.010));A(box('v8_gasket',(L+.02,.198,.012),P(0,.265,0),rot,blk,.003))
        A(box('v8_covr',(L,.165,.055),P(0,.292,0),rot,pink,.020,5))
        for k in range(9): A(box('v8_rib',(.012,.15,.012),P(-.225+k*.05625,.322,0),rot,pink,.004))
        for k in range(4):
            x=-.185+k*.123
            A(box('v8_coil',(.05,.05,.035),P(x,.338,0),rot,blk,.007));A(box('v8_coil_plug',(.022,.03,.022),P(x,.342,.034*s),rot,yel,.004))
            # headers
            p0=Vector(P(x,.215,.095*s));p1=p0+sd*s*.05;end=Vector((cx-.10-.03*k,.40*s,z0-.06-.02*k))
            pts=[]
            for t in range(13):
                t/=12;q=(1-t)**3*p0+3*(1-t)**2*t*(p0+sd*s*.13)+3*(1-t)*t*t*(end+Vector((.10,0,.12)))+t**3*end;pts.append(tuple(q))
            A(tube('v8_header',pts,.019,hot))
        A(tube('v8_collector',[(cx-.12,.40*s,z0-.10),(cx-.24,.38*s,z0-.13),(cx-.38,.32*s,z0-.15)],.036,hot))
        for sx in(-1,1):
            for v in(-.07,.07):
                b=lathe('v8_coverbolt',[(0,.012),(.008,.012),(.009,0)],alu,16,'Z');b.location=P(sx*.24,.318,v);b.rotation_euler=rot;A(b)
        A(lathe('v8_cap',[(0,.03),(.026,.03),(.03,.022),(.03,0)],blue,24,'Z') if s>0 else box('v8_breather',(.04,.04,.03),(0,0,0),material=blk));O[-1].location=P(.215,.318,0);O[-1].rotation_euler=rot
    # intake: eight runners into a carbon plenum
    A(box('v8_plenum',(.50,.17,.10),(cx-.01,0,z0+.335),material=alu,bevel=.035,segments=6))
    for k in range(6): A(box('v8_plenum_fin',(.40,.008,.012),(cx-.01,-.05+k*.02,z0+.387),material=alu,bevel=.002))
    for s in(1,-1):
        for k in range(4):
            x=cx-.185+k*.123;pts=[]
            for t in range(11):
                t/=10;a0=Vector((x,.07*s,z0+.33));b0=Vector((x,.095*s,z0+.20));q=(1-t)**2*a0+2*(1-t)*t*Vector((x,.135*s,z0+.29))+t*t*b0;pts.append(tuple(q))
            A(tube('v8_runner',pts,.022,alu));A(tube('v8_fuel_rail',[(cx-.23,.075*s,z0+.262),(cx+.23,.075*s,z0+.262)],.009,blue)) if k==0 else None
    t=lathe('v8_throttle',[(.05,0),(.056,0),(.056,.06),(.050,.06),(.050,.02),(0,.02)],alu,48,'X');t.location=(cx+.24,0,z0+.335);A(t)
    A(tube('v8_airpipe',[(cx+.30,0,z0+.335),(cx+.36,-.02,z0+.33),(cx+.42,-.12,z0+.30),(cx+.44,-.26,z0+.26)],.05,blk))
    f=lathe('v8_airfilter',[(0,-.08)]+[(.082 if i%2 else .072,-.08+i*.008) for i in range(21)]+[(0,.08)],rub,64,'Y');f.location=(cx+.42,-.37,z0+.24);A(f)
    # front drive
    xf=cx+L/2+.035
    for n,y,z,r in(('crank',0,-.06,.075),('water',0,.10,.05),('alt',.20,.05,.036),('idler',-.12,.04,.03),('steer',-.21,-.05,.045)):
        p=lathe('v8_pulley_'+n,[(0,.012),(r*.35,.012),(r*.4,.004),(r*.8,.004),(r*.86,.016),(r,.016),(r*.95,.008),(r,0),(r*.95,-.008),(r,-.016),(0,-.016)],blue if n=='crank' else alu,64,'X');p.location=(xf,y,z0+z);A(p)
    c=[(-.21,-.05,.047),(0,-.06,.077),(.20,.05,.038),(0,.10,.052)]
    import itertools
    pts=[(y+r*math.cos(q),z+r*math.sin(q)) for y,z,r in c for q in[2*math.pi*i/40 for i in range(40)]]
    pts=sorted(set(pts));H=[]
    def hull(P):
        h=[]
        for p in P:
            while len(h)>1 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1])-(h[-1][1]-h[-2][1])*(p[0]-h[-2][0])<=0:h.pop()
            h.append(p)
        return h
    H=hull(pts)[:-1]+hull(pts[::-1])[:-1]
    n=len(H);A(mesh('v8_belt',[(xf-.012+.024*j,y,z0+z) for j in(0,1) for y,z in H],[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],rub))
    a=lathe('v8_alternator',[(0,-.06),(.05,-.06),(.055,-.05),(.055,.04),(.03,.05),(0,.05)],alu,40,'X');a.location=(xf-.085,.20,z0+.05);A(a)
    A(tube('v8_strut_brace',[(cx-.22,-.56,z0+.40),(cx-.24,0,z0+.43),(cx-.22,.56,z0+.40)],.014,blue))
    for y in(-.56,.56):
        d=lathe('v8_strut_top',[(0,.02),(.03,.02),(.06,.008),(.07,0),(.07,-.03)],blk,40,'Z');d.location=(cx-.10,y*.93,z0+.38);A(d)
    A(box('v8_battery',(.17,.13,.14),(1.10,.44,z0+.10),material=blk,bevel=.01));A(box('v8_fluid',(.10,.10,.13),(1.72,.40,z0+.12),material=mat('v8_tank',(.8,.82,.8),.35),bevel=.03));A(box('v8_radiator',(.05,.92,.32),(1.90,0,z0),material=blk,bevel=.01))
    return O
