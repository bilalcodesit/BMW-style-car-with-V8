import numpy as np, bpy
from common import *
g=lambda x,c,s: np.exp(-((x-c)/s)**2)
ss=lambda a,b,x: (lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def cube(nx,ny,nz):
    """six welded faces on [-1,1]^3 grid; returns verts, quads(outward)"""
    idx={};V=[];F=[]
    def vid(i,j,k):
        t=(i,j,k)
        if t not in idx: idx[t]=len(V);V.append((2*i/nx-1,2*j/ny-1,2*k/nz-1))
        return idx[t]
    for i in range(nx):
        for j in range(ny):
            F.append((vid(i,j,nz),vid(i+1,j,nz),vid(i+1,j+1,nz),vid(i,j+1,nz)))
            F.append((vid(i,j,0),vid(i,j+1,0),vid(i+1,j+1,0),vid(i+1,j,0)))
        for k in range(nz):
            F.append((vid(i,0,k),vid(i+1,0,k),vid(i+1,0,k+1),vid(i,0,k+1)))
            F.append((vid(i,ny,k),vid(i,ny,k+1),vid(i+1,ny,k+1),vid(i+1,ny,k)))
    for j in range(ny):
        for k in range(nz):
            F.append((vid(nx,j,k),vid(nx,j+1,k),vid(nx,j+1,k+1),vid(nx,j,k+1)))
            F.append((vid(0,j,k),vid(0,j,k+1),vid(0,j+1,k+1),vid(0,j+1,k)))
    return np.array(V),F
def rounded(P,half,r):
    h=np.array(half);p=P*h;q=np.clip(p,-(h-r),h-r);d=p-q;n=np.linalg.norm(d,axis=1)
    m=np.max(np.abs(d),axis=1);k=np.where(n>1e-9,m/np.maximum(n,1e-9),1)
    return q+d*k[:,None]
def poly(px,py,pts,r=0.):
    """signed distance to polygon (neg inside), rounded by r"""
    pts=np.array(pts,float);n=len(pts);d=np.full(px.shape,1e9);s=np.ones(px.shape)
    for i in range(n):
        a=pts[i];b=pts[i-1];ex,ey=b-a;wx=px-a[0];wy=py-a[1]
        t=np.clip((wx*ex+wy*ey)/(ex*ex+ey*ey),0,1);d=np.minimum(d,(wx-ex*t)**2+(wy-ey*t)**2)
        c1=py>=a[1];c2=py<b[1];c3=ex*wy>ey*wx
        s=np.where((c1&c2&c3)|(~c1&~c2&~c3),-s,s)
    return s*np.sqrt(d)-r
def line(px,py,pts):
    d=np.full(px.shape,1e9)
    for a,b in zip(pts[:-1],pts[1:]):
        ex,ey=b[0]-a[0],b[1]-a[1];t=np.clip(((px-a[0])*ex+(py-a[1])*ey)/(ex*ex+ey*ey),0,1)
        d=np.minimum(d,np.hypot(px-a[0]-ex*t,py-a[1]-ey*t))
    return d
def smooth_curve(pts,x):
    X,Y=zip(*pts);xs=np.linspace(-2.7,2.7,1081);ys=np.interp(xs,X,Y);k=np.hanning(61);k/=k.sum()
    return np.interp(x,xs,np.convolve(np.pad(ys,30,'edge'),k,'valid'))
TOP=[(-2.7,1.0),(-2.28,1.0),(-1.95,.995),(-1.4,.955),(-.6,.915),(.3,.905),(.6,.915),(1.0,.90),(1.4,.88),(1.8,.815),(2.1,.75),(2.7,.66)]
def H(x): return smooth_curve(TOP,x)
FA,RA=1.37,-1.35
def deform(P):
    """P: x[-2.2,2.2] y[-.9,.9] z[0,1]"""
    x,y,t=P[:,0].copy(),P[:,1].copy(),P[:,2].copy()
    a=np.abs(y)/.9; sg=np.sign(y)
    zb=.14+.05*ss(1.7,2.2,x)+.13*ss(-1.8,-2.28,x)
    z=zb+t*(H(x)-zb)
    side=ss(.55,1,a)
    w=.90-.035*ss(.45,1.0,t)-.05*ss(.35,0,t)
    w=w-.05*g(x,.05,.75)*(1-.4*t)-.11*ss(1.5,2.2,x)-.06*ss(-1.7,-2.2,x)
    blF=g(x,FA,.40);blR=g(x,RA,.50)
    w=w+.062*blF*ss(1.05,.6,t)+.082*blR*ss(1.08,.62,t)
    w=w-.045*g(t,.30,.17)*ss(-.95,-.45,x)*ss(1.0,.55,x)      # lower door scallop
    w=w-.07*g(t,.62,.16)*g(x,-.76,.16)                        # side scoop ahead of rear wheel
    w=w+.012*g(t,.80,.05)*ss(-2.1,-1.6,x)*ss(1.9,1.4,x)       # shoulder crease
    Y=sg*a*w
    crown=ss(.5,1,t)
    z=z-.055*a**3*crown*(1-.75*blF-.75*blR)
    z=z+.035*crown*g(a,.80,.22)*blF+.045*crown*g(a,.82,.22)*blR      # muscular fender tops
    hood=ss(.75,1.0,x)*ss(2.1,1.6,x)*crown
    z=z+.022*hood*ss(.42,.30,a)+.008*hood*g(a,.42,.05)
    f=ss(1.45,2.2,x)
    X=x-f*(.20*a**2.4+.24*np.clip(t-.52,0,1)**1.35*1.05+.07*ss(.3,0,t))
    X=X-f*.035*g(t,.50,.05)*(a<2)                               # bumper undercut
    r=ss(-1.65,-2.28,x)
    X=X+r*(.18*a**2.6+.10*ss(.72,.0,t)-.05*ss(.8,1,t))
    return np.stack([X,Y,z],1)
def attr(me,name,v):
    a=me.attributes.new(name,'FLOAT','POINT'); a.data.foreach_set('value',v.astype(np.float32))
HEAD=[(.455,.632),(.50,.686),(.775,.752),(.822,.742),(.80,.688),(.62,.648)]
CEN=[(-.50,.46),(.50,.46),(.43,.27),(-.43,.27)]
DUCT=[(.60,.435),(.775,.475),(.785,.35),(.67,.285)]
SLOT=[(-.34,.655),(.34,.655),(.30,.637),(-.30,.637)]
def body_mesh():
    V,F=cube(330,130,64)
    P=rounded(V*np.array([1,1,1]),(2.2,.9,.33),.115); P[:,2]=(P[:,2]+.33)/.66; P[:,0]=np.where(P[:,0]<0,P[:,0]*2.28/2.2,P[:,0])
    Q=deform(P);x,y,z=Q.T;ay=np.abs(y)
    o=mesh('body',Q,F)
    me=o.data
    front=np.where(x>1.45,0,9.);rear=np.where(x<-1.75,0,9.)
    arch=np.where(ay>.60,np.minimum(np.hypot(x-FA,z-.345),np.hypot(x-RA,z-.345)),9.)
    head=np.maximum(poly(ay,z,HEAD,.006),1.62-x)
    cen=poly(y,z,CEN,.02)+front; duct=poly(ay,z,DUCT,.012)+np.where(x>1.70,0,9.)
    slot=poly(y,z,SLOT,.004)+front
    tail=poly(y,z,[(-1.2,.875),(1.2,.875),(1.2,.765),(-1.2,.765)],0)+np.where((x<-1.9)&(ay<.775),0,9.)
    dif=poly(y,z,[(-.74,.0),(.74,.0),(.62,.40),(-.62,.40)],.02)+rear
    scoop=poly(x,z,[(-.86,.70),(-.78,.72),(-.72,.53),(-.82,.45)],.012)+np.where(ay>.6,0,9.)
    vent=np.minimum(poly(x,ay,[(1.30,.16),(1.22,.34),(1.30,.37),(1.40,.19)],.008),poly(x,ay,[(1.13,.17),(1.05,.35),(1.12,.38),(1.23,.20)],.008))+np.where(z>.75,0,9.)
    hole=np.minimum.reduce([arch-.375,head,cen,duct,tail,scoop])
    attr(me,'hole',np.clip(hole,-1,1)); attr(me,'lens',np.clip(np.minimum(head,9),-1,1)); attr(me,'tail',np.clip(tail,-1,1))
    attr(me,'trim',np.clip(np.minimum.reduce([arch-.402,cen-.014,duct-.010,np.abs(slot)*0+slot,dif,z-.175,scoop-.012]),-1,1))
    door=[(.60,1.05),(.59,.72),(.57,.36),(.49,.215),(-.46,.215),(-.58,.36),(-.64,.60),(-.60,1.05)]
    L=line(x,z,door)+np.where((ay>.6),0,9.)
    hood=line(x,ay,[(.60,0),(.60,.64),(.8,.71),(1.55,.70),(1.84,.50),(1.92,0)])+np.where(z>.62,0,9.)
    boot=line(x,ay,[(-2.5,.62),(-1.80,.62),(-1.75,.52),(-1.75,0)])+np.where((z>.9)|(x<-2.05),0,9.)
    bump=line(x,z,[(1.72,.60),(1.60,.52)])*0+9
    attr(me,'seam',np.clip(np.minimum.reduce([L,hood,boot,bump]),-1,1))
    attr(me,'cab',np.clip(poly(x,ay,[(.46,-1),(.46,.60),(.1,.67),(-1.0,.64),(-1.5,.52),(-1.5,-1)],.0)+np.where(z>.85,0,9.),-1,1))
    return o,Q,F,hole
def cabin_mesh():
    V,F=cube(200,90,50)
    P=rounded(V,(1,.62,.25),.095)/np.array([1,.62,.25]);u,v,w=P.T;w=(w+1)/2
    zr=1.415;xf=.66+(-.14-.66)*w**.93;xr=-1.90+(-1.24+1.90)*w**.95
    x=xr+(xf-xr)*(u+1)/2; f=ss(.2,1,u);r=ss(-.2,-1,u)
    hw=.795+(.650-.795)*w**1.15; hw=hw*(1-.05*f*(1-w)-.10*r)
    y=v*hw; x=x-f*.16*v*v+r*.10*v*v
    base=H(x)-.05; z=base+(zr-base)*w-.040*w*np.clip(np.abs(u),0,1)**2.6-.018*w*v*v
    z=z-.012*g(v,0,.35)*ss(.9,1,w)*ss(1,.6,np.abs(u))
    o=mesh('cabin',np.stack([x,y,z],1),F)
    sc=np.where(np.abs(v)>.90,0,9.)
    side=np.minimum(poly(u*1.0,w*.42,[(-.13,.085),(.93,.085),(.84,.375),(-.13,.375)],.012),poly(u*1.0,w*.42,[(-.21,.085),(-.21,.375),(-.36,.36),(-.66,.10),(-.62,.085)],.010))+sc
    fr=poly(v*.68,w*.75,[(-.60,.07),(.60,.07),(.585,.69),(-.585,.69)],.02)+np.where(u>.90,0,9.)
    re=poly(v*.6,w*.75,[(-.50,.10),(.50,.10),(.50,.68),(-.50,.68)],.02)+np.where(u<-.90,0,9.)
    gl=np.minimum.reduce([side,fr,re])
    attr(o.data,'glass',np.clip(gl,-1,1)); attr(o.data,'low',np.clip(w-.0,-1,1))
    roofv=np.where(w>.93,1.,0.); attr(o.data,'roof',roofv)
    return o
def uv(o):
    me=o.data;n=len(me.vertices);c=np.empty(n*3,np.float32);me.vertices.foreach_get('co',c);c=c.reshape(-1,3);x,y,z=c.T
    ay=np.abs(y);sg=np.where(y>=0,1,-1)
    fr=ss(1.75,2.05,x);k=np.where(x>1.5,ss(.35,.80,ay),1.)
    s=sg*(ay+np.maximum(0,1.0-z)*(1-fr*(1-k)))
    xx=x+fr*(1-k)*np.maximum(0,.70-z)*.5
    U=(xx+2.4)/4.8;Vv=(s+1.9)/3.8
    li=np.empty(len(me.loops),np.int32);me.loops.foreach_get('vertex_index',li)
    l=me.uv_layers.new(name='wrap');l.data.foreach_set('uv',np.stack([U[li],Vv[li]],1).astype(np.float32).ravel())
