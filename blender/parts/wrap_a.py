"""wrap_a: comic-energy wrap on white. Plain cairo script -> wraps/wrap_a.png (4096x3240).
Drawn directly in car coordinates: x -2.4..2.4 left-right, s +1.9 (top) .. -1.9 (bottom)."""
import math, os, random
import cairocffi as cairo

W, H = 4096, 3240
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "wraps", "wrap_a.png")
def col(h): return tuple(int(h[i:i+2], 16)/255 for i in (0, 2, 4))
WHITE, INK = col("fbfbf8"), col("0d1030")
COBALT, PINK, YEL, SKY = col("1546d8"), col("ff2d8e"), col("ffd60a"), col("4cc4ff")

surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
c = cairo.Context(surf)
c.scale(W/4.8, -H/3.8); c.translate(2.4, -1.9)
c.set_line_join(cairo.LINE_JOIN_MITER); c.set_miter_limit(16)
c.set_source_rgb(*WHITE); c.paint()

def path(pts):
    c.move_to(*pts[0])
    for p in pts[1:]: c.line_to(*p)
    c.close_path()

def shape(pts, fill, lw=.03, ink=INK):
    path(pts)
    if lw:
        c.set_source_rgb(*ink); c.set_line_width(lw*2); c.stroke_preserve()
    c.set_source_rgb(*fill); c.fill()

def bez(p, t):
    u = 1-t
    return tuple(u**3*p[0][i]+3*u*u*t*p[1][i]+3*u*t*t*p[2][i]+t**3*p[3][i] for i in (0, 1))

def ribbon_pts(p, width, off=0., n=120):
    """Swoosh along a bezier; width(t) is the half width, off shifts it sideways."""
    a, b = [], []
    for k in range(n+1):
        t = k/n
        x, y = bez(p, t)
        x0, y0 = bez(p, max(0, t-.004)); x1, y1 = bez(p, min(1, t+.004))
        dx, dy = x1-x0, y1-y0; L = math.hypot(dx, dy)
        nx, ny = -dy/L, dx/L; w = width(t)
        a.append((x+nx*(off+w), y+ny*(off+w))); b.append((x+nx*(off-w), y+ny*(off-w)))
    return a+b[::-1]

def halftone(color, radius, box, pitch=.075, ang=.45, clip=None):
    """Rotated dot grid; radius(x, s) in 0..1 sets the dot size."""
    c.save()
    if clip: path(clip); c.clip()
    c.set_source_rgb(*color)
    x0, y0, x1, y1 = box; R = math.hypot(x1-x0, y1-y0)/2; n = int(R/pitch)+2
    cx, cy = (x0+x1)/2, (y0+y1)/2; ca, sa = math.cos(ang), math.sin(ang)
    for i in range(-n, n+1):
        for j in range(-n, n+1):
            x, y = cx+(i*ca-j*sa)*pitch, cy+(i*sa+j*ca)*pitch
            if not (x0 <= x <= x1 and y0 <= y <= y1): continue
            r = max(0, min(1, radius(x, y)))*pitch*.62
            if r > pitch*.07: c.arc(x, y, r, 0, 2*math.pi); c.fill()
    c.restore()

def blob(cx, cy, rx, ry, k=1.):
    return lambda x, y: k*(1-math.hypot((x-cx)/rx, (y-cy)/ry))

def bolt(p0, p1, amp, w, fill, teeth=2, shadow=None, lw=.03):
    """Tapering lightning zigzag with a sharp tip at p1: mitred offsets of a zigzag centreline."""
    dx, dy = p1[0]-p0[0], p1[1]-p0[1]; L = math.hypot(dx, dy)
    ux, uy = dx/L, dy/L
    st = .30*abs(amp)/L                      # how far each return stroke steps back
    mid = [(0., 0.)]
    for k in range(1, teeth+1):
        f = k/(teeth+.75)
        mid += [(f*L+st*L*.5, amp*.5), (f*L-st*L*.5, -amp*.5)]
    mid.append((L, amp*.35))
    n = len(mid); up, dn = [], []
    nrm = lambda a, b: (-(b[1]-a[1])/math.dist(a, b), (b[0]-a[0])/math.dist(a, b))
    for i, (x, y) in enumerate(mid[:-1]):
        q = w*(1-.5*i/(n-1)); n2 = nrm(mid[i], mid[i+1]); n1 = nrm(mid[i-1], mid[i]) if i else n2
        mx, my = n1[0]+n2[0], n1[1]+n2[1]; m = max(.34, 1+n1[0]*n2[0]+n1[1]*n2[1])
        up.append((x+mx*q/m, y+my*q/m)); dn.append((x-mx*q/m, y-my*q/m))
    pts = [(p0[0]+ux*a-uy*b, p0[1]+uy*a+ux*b) for a, b in up+[mid[-1]]+dn[::-1]]
    if shadow:
        ox, oy, sc = shadow
        shape([(x+ox, y+oy) for x, y in pts], sc, lw)
    shape(pts, fill, lw)

def star(x, y, r, fill, n=4, inner=.26, rot=0., lw=.02, sx=1.):
    pts = []
    for k in range(2*n):
        a = rot+math.pi*k/n; q = r if k % 2 == 0 else r*inner
        pts.append((x+math.cos(a)*q*sx, y+math.sin(a)*q))
    shape(pts, fill, lw)

def burst(x, y, rx, ry, fill, n, seed, lw=.03, inner=.74):
    rnd = random.Random(seed); pts = []
    for k in range(2*n):
        a = math.pi*k/n+rnd.uniform(-.05, .05)
        q = rnd.uniform(.9, 1.12) if k % 2 == 0 else inner*rnd.uniform(.94, 1.04)
        pts.append((x+math.cos(a)*rx*q, y+math.sin(a)*ry*q))
    shape(pts, fill, lw)

TWO = [(0,1.5),(.85,1.5),(1,1.35),(1,.76),(.85,.61),(.3,.61),(.3,.28),(1,.28),(1,0),(0,0),
       (0,.74),(.15,.89),(.7,.89),(.7,1.22),(0,1.22)]
THREE = [(0,1.5),(.85,1.5),(1,1.35),(1,.87),(.88,.75),(1,.63),(1,.15),(.85,0),(0,0),(0,.28),
         (.7,.28),(.7,.61),(.2,.61),(.2,.89),(.7,.89),(.7,1.22),(0,1.22)]

def number(x, side, h, face, ext):
    """Blocky 23, upright for a viewer standing on that side (side=+1 is +Y)."""
    c.save(); c.translate(x, side*1.31)
    if side > 0: c.scale(-1, -1)          # viewer's right is -x, up is towards the roof
    k = h/1.5; c.scale(k, k); sl = .12
    G = [[(px+ox+sl*(py-.75)-1.13, py-.75) for px, py in g] for g, ox in ((TWO, 0), (THREE, 1.26))]
    N = 14; d = .11
    for lw, cc in ((.07, INK), (0, ext)):   # extrusion: ink silhouette, then colour
        for i in range(N+1):
            for g in G: shape([(a+d*i/N, b-d*i/N) for a, b in g], cc, lw, INK)
    for g in G: shape(g, face, .035)
    c.restore()

# ---------- halftone fields ----------
halftone(SKY, lambda x, y: 1.05-abs(x+.45)/1.0-.25*abs(y), (-1.5, -.95, .6, .95), .085)          # roof
halftone(PINK, lambda x, y: (x-.75)/1.35-.12*abs(y), (.7, -1.0, 2.4, 1.0), .085)                 # bonnet
halftone(COBALT, lambda x, y: (-x-1.35)/.95, (-2.4, -.95, -1.3, .95), .08)                       # boot
for s, a in ((1, SKY), (-1, SKY)):
    halftone(a, lambda x, y: 1.0-(1.9-abs(y))/.8, (-2.4, min(s*1.0, s*1.9), 2.4, max(s*1.0, s*1.9)), .07)

# ---------- ribbons: bonnet centre -> over the shoulder -> door -> rear quarter ----------
def flow(s, A, B):
    main = [(2.55, s*.12), (1.25, s*.35), (.75, s*1.35), (-2.6, s*1.18)]
    wm = lambda t: .035+.17*math.sin(math.pi*min(1, t*.80+.05))**1.2
    up = [(2.5, s*.62), (1.3, s*.75), (.2, s*1.05), (-2.6, s*.62)]
    wu = lambda t: .015+.085*math.sin(math.pi*t*.85)
    lo = [(2.6, s*1.05), (1.5, s*1.05), (.4, s*1.8), (-2.6, s*1.52)]
    wl = lambda t: .02+.10*math.sin(math.pi*min(1, t*.9))
    shape(ribbon_pts(up, wu), YEL)
    shape(ribbon_pts(lo, wl), B)
    r = ribbon_pts(main, wm); shape(r, A)
    # dots inside the main ribbon, plus one crisp highlight line
    halftone(B if A != COBALT else SKY, lambda x, y: (-x-.2)/2.3, (-2.4, min(s*.5, s*1.6), 0, max(s*.5, s*1.6)), .06, .3, r)
    shape(ribbon_pts(main, lambda t: .013*math.sin(math.pi*t), off=-s*.075), WHITE, 0)
flow(1, PINK, COBALT)
flow(-1, COBALT, PINK)

# ---------- lightning ----------
bolt((2.2, .06), (.45, -.02), .46, .11, YEL, 2, (-.05, -.06, COBALT))                # bonnet spear
bolt((-1.15, -.62), (.45, .62), .50, .12, YEL, 2, (.06, -.05, PINK))                  # roof diagonal
for s, sh in ((1, COBALT), (-1, PINK)):
    bolt((-2.32, s*.86), (-.52, s*1.42), .42*s, .115, YEL, 2, (.03, -.055*s, sh))    # rear quarter
    bolt((2.15, s*1.36), (.70, s*1.04), .32*s, .085, SKY if s > 0 else YEL, 2, (.02, -.045*s, INK))  # front wing

# ---------- door numbers on comic bursts ----------
for s, f, e in ((1, YEL, PINK), (-1, YEL, COBALT)):
    burst(.13, s*1.33, .66, .46, INK, 15, 7+s)
    burst(.13, s*1.33, .62, .42, f, 15, 7+s, 0)
    burst(.13, s*1.33, .52, .345, WHITE, 15, 7+s, .014)
    number(.13, s, .43, e, INK if e == INK else (COBALT if e == PINK else PINK))

# ---------- star sparks ----------
for x, y, r, f in [
    (1.72, .47, .15, SKY), (1.02, -.46, .17, PINK), (2.2, -.52, .12, YEL), (1.25, .30, .07, WHITE),
    (-.62, .42, .19, PINK), (-.05, -.45, .16, COBALT), (-.95, .10, .09, WHITE), (.45, .10, .09, YEL),
    (-1.55, .28, .18, YEL), (-1.95, -.22, .22, PINK), (-1.6, -.42, .09, WHITE), (-2.2, .34, .10, WHITE),
    (.80, 1.62, .10, PINK), (.86, -1.60, .11, SKY), (2.05, 1.66, .12, YEL), (2.05, -1.66, .12, PINK),
    (-2.1, 1.50, .13, WHITE), (-2.1, -1.52, .13, YEL)]:
    star(x, y, r, f, rot=.18)
    star(x+r*.95, y+r*.8, r*.3, INK, rot=.18, lw=0)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
surf.write_to_png(OUT)
