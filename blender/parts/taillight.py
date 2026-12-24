"""Full-width slim tail light, car coordinates. Nothing moves; light functions are switched by material emission."""
import math, bmesh
from common import *
Y0,ZC=0.80,0.81
def pt(y,d,z):
    """d = distance outward (rearward) from the design surface x=-2.20+0.28y^2, along its normal"""
    nx,ny=-1.0,0.56*y; l=math.hypot(nx,ny)
    return (-2.20+0.28*y*y+d*nx/l, y+d*ny/l, z)
def finish(o,angle=35):
    bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free()
    o.data.set_sharp_from_angle(angle=math.radians(angle)); return o
def loft(prof,ys,v,f):
    """sweep closed (d,z) profile along y, capped"""
    b=len(v); n=len(prof)
    for y in ys: v.extend(pt(y,d,z) for d,z in prof)
    for i in range(len(ys)-1):
        for j in range(n):
            k=(j+1)%n; f.append((b+i*n+j,b+i*n+k,b+(i+1)*n+k,b+(i+1)*n+j))
    f.append(tuple(range(b,b+n))); f.append(tuple(range(b+(len(ys)-1)*n,b+len(ys)*n)))
def lin(a,b,n): return [a+(b-a)*i/(n-1) for i in range(n)]
def fin(y,h,w,v,f,front=-.011,back=-.022):
    """one light blade: domed front edge, chamfered ends"""
    b=len(v); l=math.hypot(1,.56*y); tx,ty=.56*y/l,1/l; r=w/2
    sec=[(-r,back),(-r,front-r)]+[(-r*math.cos(a),front-r+r*math.sin(a)) for a in (math.pi*k/4 for k in (1,2,3))]+[(r,front-r),(r,back)]
    n=len(sec); c=.0018
    for z,s in((-h/2,.55),(-h/2+c,1),(h/2-c,1),(h/2,.55)):
        for t,d in sec:
            p=pt(y,front-.010+(d-front+.010)*(s if s==1 else .88),ZC+z); v.append((p[0]+tx*t*s,p[1]+ty*t*s,p[2]))
    for i in range(3):
        for j in range(n):
            k=(j+1)%n; f.append((b+i*n+j,b+i*n+k,b+(i+1)*n+k,b+(i+1)*n+j))
    f.append(tuple(range(b,b+n))); f.append(tuple(range(b+3*n,b+4*n)))
def height(y):
    a=abs(y)/Y0; saw=((abs(y)+.03)/.155)%1.0        # repeated ramps that grow toward the corners
    return .026+.030*a+.022*saw
def build():
    M=dict(
      housing=mat('taillight_housing',(.012,.012,.014),.28,coat=.6),
      reflector=mat('taillight_reflector',(.10,.10,.11),.22,1.),
      lens=mat('taillight_lens',(.42,.39,.40),.02,trans=1.,ior=1.45),
      tail=mat('taillight_tail',(.55,.008,.012),.25,emit=(1,.012,.015),strength=2.),
      brake=mat('taillight_brake',(.55,.008,.012),.25,emit=(1,.012,.015),strength=.5),
      indicator=mat('taillight_indicator',(.85,.26,.02),.25,emit=(1,.28,.01),strength=.25),
      reverse=mat('taillight_reverse',(.8,.82,.85),.25,emit=(.9,.95,1),strength=.15))
    out=[]; ys=lin(-.792,.792,73)
    # housing: U-section tray with a rounded lip, and solid ends
    v=[];f=[]
    loft([(-.050,.7615),(-.0485,.760),(-.0055,.760),(-.0040,.7605),(-.0032,.7618),(-.0036,.7634),(-.0045,.7640),(-.046,.7640),
          (-.046,.8560),(-.0045,.8560),(-.0036,.8566),(-.0032,.8582),(-.0040,.8595),(-.0055,.860),(-.0485,.860),(-.050,.8585)],ys,v,f)
    for s in(-1,1):
        loft([(-.050,.7615),(-.0485,.760),(-.0055,.760),(-.0036,.7612),(-.0030,.763),(-.0030,.857),(-.0036,.8588),(-.0055,.860),(-.0485,.860),(-.050,.8585)],
             [s*.7918,s*.7985,s*.7998],v,f)
    out.append(finish(mesh('taillight_housing',v,f,M['housing'])))
    # fluted dark mirror behind the fins doubles them in reflection
    v=[];f=[]; zs=lin(.7645,.8555,15)
    loft([(-.0455,zs[0])]+[(-.0405 if i%2 else -.0440,z) for i,z in enumerate(zs)]+[(-.0455,zs[-1])],lin(-.7915,.7915,49),v,f)
    out.append(finish(mesh('taillight_reflector',v,f,M['reflector']),20))
    # smoked lens: thin crowned shell, highest point on the design surface
    v=[];f=[]; zs=lin(.7643,.8557,9); crown=lambda z:-.0042*((z-ZC)/.0457)**2
    loft([(crown(z),z) for z in zs]+[(crown(z)-.0028,z) for z in reversed(zs)],lin(-.7915,.7915,73),v,f)
    out.append(finish(mesh('taillight_lens',v,f,M['lens'])))
    # fins at equal arc spacing, mirrored about the centre line
    g={k:([],[]) for k in('tail','brake','indicator','reverse')}
    y=.0081; i=0
    while y<.781:
        k='indicator' if y>.612 else 'reverse' if .405<y<.475 else 'brake' if i%3==1 else 'tail'
        w=.0072 if k in('brake','reverse') else .0056
        for s in(-1,1): fin(s*y,height(y),w,*g[k])
        y+=.0162/math.hypot(1,.56*y); i+=1
    for k,(v,f) in g.items(): out.append(finish(mesh('taillight_'+k,v,f,M[k]),50))
    return out
