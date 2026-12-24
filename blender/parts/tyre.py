"""Low-profile semi-slick tyre. Centred on origin, axle along Y. r .250-.345, width .285."""
import bpy, math
from common import *

PITCH=28                     # shoulder groove pitches round the tyre
# columns inside a pitch: 6 shape the groove (groove half widths, depth factor), 2 split the land
COLS=[(-1.25,0),(-1,.12),(-.6,1),(.6,1),(1,.12),(1.25,0),(None,1/3),(None,2/3)]
HALF_W=.0032; DEPTH=.0055

def _smooth(a,b,x):
    t=min(1,max(0,(x-a)/(b-a))); return t*t*(3-2*t)

def _half():
    """centre line -> shoulder -> sidewall -> bead -> inner liner: (y, r, tag)"""
    p=[]
    crown=lambda y:.345-.0022*(y/.112)**2
    def tread(*ys):
        for y in ys: p.append((y,crown(y),'t'))
    tread(0,.0235)
    # circumferential groove, real walls with a chamfered lip
    p.extend([(.0243,crown(.0243)-.0006,'t'),(.0258,.3385,'g'),(.0342,.3385,'g'),(.0357,crown(.0357)-.0006,'t')])
    tread(.0365,.043,.052,.062,.078,.088,.100,.112)
    # rounded shoulder (superellipse quarter) down to the widest point
    y0,r0,y1,r1=.112,crown(.112),.1418,.3075
    for k in range(1,8):
        a=math.pi/2*k/7; e=.86
        p.append((y0+(y1-y0)*math.sin(a)**e, r1+(r0-r1)*math.cos(a)**e,'s'))
    # sidewall: raised yellow stripe, fine ribs, rim protector, bead
    p+= [(.1418,.3045,'s'),(.1425,.3040,'y'),(.1425,.2985,'y'),(.1417,.2980,'s')]
    r=.2955
    for _ in range(3):       # concentric ribs
        y=.1412-(.2955-r)*.16
        p+= [(y,r,'s'),(y+.0009,r-.0006,'s'),(y,r-.0022,'s')]
        r-=.0056
    p+= [(.1370,.2770,'s'),(.1385,.2745,'s'),(.1385,.2700,'s'),(.1360,.2670,'s'),   # rim protector
         (.1290,.2610,'s'),(.1225,.2520,'s'),(.1200,.2500,'s'),
         (.1020,.2500,'s'),(.0990,.2520,'s'),(.0940,.2620,'s'),(0,.2640,'s')]
    return p

def build():
    rubber=mat('tyre_rubber',(.018,.018,.020),rough=.62)
    tread=mat('tyre_tread',(.024,.024,.025),rough=.78)
    yellow=mat('tyre_stripe',(1,.72,.02),rough=.45)
    half=_half(); n=len(half)
    # closed section loop: +Y side, then mirrored back (centre points shared)
    sec=[(y,r,t) for y,r,t in half]+[(-y,r,t) for y,r,t in reversed(half[1:-1])]
    m=len(sec)
    # outward normals of the section
    nrm=[]
    for j in range(m):
        a,b=sec[j-1],sec[(j+1)%m]; dy,dr=b[0]-a[0],b[1]-a[1]; l=math.hypot(dy,dr) or 1
        nrm.append((-dr/l,dy/l))
    cols=[(p,c) for p in range(PITCH) for c in COLS]; w=len(cols)
    da=2*math.pi/PITCH; v=[]; f=[]; mi=[]
    for q,(p,(off,dep)) in enumerate(cols):
        even=.5+(q%len(COLS)-2.5)/len(COLS)          # regular spacing, used on the sidewall
        for j,(y,r,t) in enumerate(sec):
            ay=abs(y); outer=t!='s' or r>.3080
            start=.043 if p%2==(y<0) else .078             # long / short grooves alternate
            on=_smooth(start,start+.009,ay)*(1-_smooth(.129,.1375,ay)) if outer else 0
            hw=HALF_W*(.55+.45*_smooth(start,.112,ay))     # tapers towards the inner end
            sweep=.62*da*_smooth(.036,.150,ay)*2           # angled, mirrored across the tread
            gw=hw/.345/da
            if off is None: loc=.5+1.25*gw+dep*(1-2.5*gw); d=0
            else: loc=.5+off*gw; d=DEPTH*dep*on
            e=0 if t in 'tg' else 1-_smooth(.306,.328,r)   # keeps the sidewall circles round
            th=(p+loc+(even-loc)*e)*da+sweep
            ny,nr=nrm[j]
            yy,rr=y-ny*d,r-nr*d
            v.append((rr*math.cos(th),yy,rr*math.sin(th)))
    for i in range(w):
        i2=(i+1)%w
        for j in range(m):
            k=(j+1)%m
            f.append((i*m+j,i*m+k,i2*m+k,i2*m+j))
            a,b=sec[j][2],sec[k][2]
            mi.append(2 if a==b=='y' else 1 if a in'tg' and b in'tg' else 0)
    o=mesh('tyre',v,f,rubber); me=o.data
    me.materials.append(tread); me.materials.append(yellow)
    me.polygons.foreach_set('material_index',mi)
    me.set_sharp_from_angle(angle=math.radians(38))
    me.update()
    return [o]
