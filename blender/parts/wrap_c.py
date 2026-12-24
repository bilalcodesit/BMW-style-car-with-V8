"""wrap_c: cream retro endurance livery -> wraps/wrap_c.png (plain cairo script)."""
import math, os
try:
    import cairocffi as cairo
except ImportError:
    import cairo

W, H = 4096, 3240
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'wraps', 'wrap_c.png')
CREAM, IVORY = (.945, .885, .745), (.985, .96, .89)
TEAL, ORANGE, BURG = (.02, .37, .38), (.90, .36, .06), (.36, .035, .10)

surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
c = cairo.Context(surf)
c.set_source_rgb(*CREAM); c.paint()
# metres: x right, v up
c.scale(W / 4.8, -H / 3.8); c.translate(2.4, -1.9)

# Centreline (x, s) for one half: nose, over shoulder, along door, over rear wing, across boot
BEZ = [((2.45, .50), (1.22, .44), (1.02, 1.27), (.12, 1.27)),
       ((-.95, 1.27), (-1.76, .80), (-1.76, 0))]

def centreline(n=160):
    pts, p0 = [], BEZ[0][0]
    for seg in BEZ:
        p1, p2, p3 = seg[-3:]
        for i in range(n):
            t = i / n; u = 1 - t
            f = lambda k: u**3*p0[k] + 3*u*u*t*p1[k] + 3*u*t*t*p2[k] + t**3*p3[k]
            g = lambda k: 3*u*u*(p1[k]-p0[k]) + 6*u*t*(p2[k]-p1[k]) + 3*t*t*(p3[k]-p2[k])
            pts.append((f(0), f(1), g(0), g(1)))
        p0 = p3
    pts.append((p0[0], p0[1], 0, -1))
    return pts

LINE = centreline()

def flare(x):                       # slimmer on the bonnet, full width from the door back
    t = min(1, max(0, (1.5 - x) / 1.1)); t = t*t*(3 - 2*t)
    return .76 + .24*t

def ribbon(a, b, col, sign):        # a..b = offsets from centreline, + = outward
    def edge(o):
        r = []
        for x, s, dx, ds in LINE:
            m = math.hypot(dx, ds); k = o * flare(x)
            r.append((x + ds/m*k, sign * (s - dx/m*k)))
        return r
    e = edge(a) + edge(b)[::-1]
    c.move_to(*e[0])
    for p in e[1:]: c.line_to(*p)
    c.close_path(); c.set_source_rgb(*col); c.fill()

for sg in (1, -1):
    ribbon(-.305, -.075, TEAL, sg)
    ribbon(-.045, .125, ORANGE, sg)
    ribbon(.155, .305, BURG, sg)
    # burgundy sill
    c.rectangle(-2.4, min(sg*1.67, sg*1.9), 4.8, .23); c.set_source_rgb(*BURG); c.fill()

def digits():                       # own stroked "23", cap height 1, y up, centred on 0,0
    c.set_line_width(.215); c.set_line_cap(cairo.LINE_CAP_BUTT); c.set_line_join(cairo.LINE_JOIN_MITER)
    c.save(); c.translate(-.40, 0)
    c.rectangle(-.315, -.5, .64, 1.0); c.clip()      # square off the foot of the 2
    c.arc_negative(0, .185, .2075, math.radians(170), math.radians(-37))
    c.line_to(-.18, -.3925); c.line_to(.325, -.3925)
    c.stroke(); c.restore()
    c.save(); c.translate(.38, 0)
    c.arc_negative(0, .205, .1875, math.radians(165), math.radians(-90))
    c.stroke()
    c.arc_negative(0, -.185, .2075, math.radians(90), math.radians(-168))
    c.stroke(); c.restore()

def roundel(x, v, r, ang):          # ang: rotation in x/v space (ccw)
    c.save(); c.translate(x, v); c.rotate(ang)
    for rr, col in ((r, CREAM), (r*.93, BURG), (r*.85, IVORY)):
        c.arc(0, 0, rr, 0, 2*math.pi); c.set_source_rgb(*col); c.fill()
    c.scale(r*.95, r*.95); c.set_source_rgb(*BURG); digits()
    c.restore()

roundel(.15, 1.36, .295, math.pi)   # +Y door: sill at top of image, front to viewer's left
roundel(.15, -1.36, .295, 0)        # -Y door
roundel(1.42, 0, .25, math.pi/2)    # bonnet, read from in front of the car

surf.write_to_png(OUT)
