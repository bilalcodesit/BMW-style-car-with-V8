"""intake: bumper inserts in car coordinates. Local space is (y, z, d): x = 2.12 - 0.22*y*y - d."""
import math
from common import *

R = .022
CENTRE = [(-.52, .26), (.52, .26), (.45, .50), (-.45, .50)]          # CCW seen from the front
DUCT = [(.65, .28), (.84, .28), (.84, .50), (.62, .50)]

def X(y, z, d): return (2.12 - .22*y*y - d, y, z)
def mirror(p): return [(-y, z) for y, z in reversed(p)]

def inset(poly, t):
    """parallel inset of a convex CCW polygon; None if it collapses"""
    n = len(poly); L = []
    for i in range(n):
        (ax, ay), (bx, by) = poly[i], poly[(i+1) % n]; l = math.hypot(bx-ax, by-ay)
        ux, uy = (bx-ax)/l, (by-ay)/l
        L.append((ax-uy*t, ay+ux*t, ux, uy))
    out = []
    for i in range(n):
        x1, y1, u1, v1 = L[i-1]; x2, y2, u2, v2 = L[i]; k = u1*v2-v1*u2
        if abs(k) < 1e-6: return None
        s = ((x2-x1)*v2-(y2-y1)*u2)/k; out.append((x1+u1*s, y1+v1*s))
    for i in range(n):
        a, b = out[i], out[(i+1) % n]
        if (b[0]-a[0])*L[i][2]+(b[1]-a[1])*L[i][3] <= 1e-5: return None
    return out

def fillet(poly, r, seg=5, sub=1):
    """rounded corners; every straight cut into `sub` so it can follow the bumper curve"""
    n = len(poly); C = []
    for i in range(n):
        p, a, b = Vector(poly[i]), Vector(poly[i-1]), Vector(poly[(i+1) % n])
        u, v = (a-p).normalized(), (b-p).normalized(); h = u.angle(v)/2
        c = p+(u+v).normalized()*(r/math.sin(h)); q = p+u*(r/math.tan(h)); w = p+v*(r/math.tan(h))
        a0 = math.atan2(q.y-c.y, q.x-c.x); da = (math.atan2(w.y-c.y, w.x-c.x)-a0) % (2*math.pi)
        C.append([(c.x+r*math.cos(a0+da*k/seg), c.y+r*math.sin(a0+da*k/seg)) for k in range(seg+1)])
    out = []
    for i in range(n):
        out += C[i]; a, b = C[i][-1], C[(i+1) % n][0]
        out += [(a[0]+(b[0]-a[0])*k/sub, a[1]+(b[1]-a[1])*k/sub) for k in range(1, sub)]
    return out

def clip(poly, by):
    """convex clip (Sutherland-Hodgman)"""
    for i in range(len(by)):
        (ax, ay), (bx, by_) = by[i], by[(i+1) % len(by)]
        f = lambda p: (bx-ax)*(p[1]-ay)-(by_-ay)*(p[0]-ax)
        out = []
        for j in range(len(poly)):
            p, q = poly[j-1], poly[j]; fp, fq = f(p), f(q)
            if (fp >= 0) != (fq >= 0):
                t = fp/(fp-fq); out.append((p[0]+(q[0]-p[0])*t, p[1]+(q[1]-p[1])*t))
            if fq >= 0: out.append(q)
        poly = out
        if len(poly) < 3: return []
    return poly

def yrange(poly, z, t):
    """width of a convex outline at height z"""
    ys = []
    for i in range(len(poly)):
        (ay, az), (by, bz) = poly[i], poly[(i+1) % len(poly)]
        if abs(az-bz) > 1e-6 and min(az, bz)-1e-6 <= z <= max(az, bz)+1e-6: ys.append(ay+(by-ay)*(z-az)/(bz-az))
    return min(ys)+t, max(ys)-t

def housing(name, poly, m, sub):
    # (inset, depth): rolled bezel, step, then the funnel wall back to the core
    prof = [(0, .012), (0, .004), (.0008, .0014), (.0025, 0), (.006, 0), (.0078, .0012), (.0086, .004),
            (.0095, .030), (.0105, .031), (.013, .092), (.013, .100)]
    v = []; f = []; n = 0
    for t, d in prof:
        loop = fillet(inset(poly, t) if t else poly, R-t, 6, sub); n = len(loop); v += [X(y, z, d) for y, z in loop]
    for j in range(len(prof)-1):
        for i in range(n):
            a = j*n+i; b = j*n+(i+1) % n; f.append((a, b, b+n, a+n))
    return mesh(name, v, f, m)

def hexmesh(name, poly, m, a, stretch=1.35, d0=.036):
    """honeycomb: each cell clipped to the opening, then a rolled strut profile inside it"""
    lim = fillet(inset(poly, .0085), R-.0085, 4)
    y0 = sum(p[0] for p in poly)/len(poly); z0 = sum(p[1] for p in poly)/len(poly)
    rings = [(.0010, 0), (.0019, .0008), (.0022, .0024), (.0022, .011)]
    v = []; f = []
    dy = 1.5*a*stretch; dz = math.sqrt(3)*a
    for i in range(-60, 61):
        for j in range(-20, 21):
            cy = y0+i*dy; cz = z0+(j+(i % 2)*.5)*dz
            c = clip([(cy+a*stretch*math.cos(k*math.pi/3), cz+a*math.sin(k*math.pi/3)) for k in range(6)], lim)
            p = []
            for q in c:                                             # drop slivers left by the clip
                if not p or math.dist(q, p[-1]) > .0025: p.append(q)
            while len(p) > 2 and math.dist(p[0], p[-1]) <= .0025: p.pop()
            if len(p) < 3: continue
            loops = [inset(p, t) for t, _ in rings]; n = len(p); s = len(v)
            v += [X(y, z, d0) for y, z in p]
            if None in loops: f.append(tuple(range(s, s+n))); continue   # too small: solid web
            for (t, d), l in zip(rings, loops): v += [X(y, z, d0+d) for y, z in l]
            for r in range(len(rings)):
                for k in range(n):
                    b = (k+1) % n; f.append((s+r*n+k, s+r*n+b, s+r*n+n+b, s+r*n+n+k))
    return mesh(name, v, f, m, False)

def core(name, poly, mt, mf, mb, rows, fin):
    """flat cooler tubes, folded fins between them, dark backing"""
    zs = [p[1] for p in poly]; z0, z1 = min(zs)+.012, max(zs)-.012; h = (z1-z0)/rows; out = []
    v = []; f = []; sec = [(.100, -.0022), (.091, -.0022), (.0893, -.0012), (.0888, 0), (.0893, .0012), (.091, .0022), (.100, .0022)]
    fv = []; ff = []
    for r in range(rows+1):
        z = z0+r*h; a, b = yrange(poly, z, .012); N = max(6, int((b-a)/.05)); s = len(v); m = len(sec)
        for i in range(N+1):
            y = a+(b-a)*i/N; v += [X(y, z+e, d) for d, e in sec]
        for i in range(N):
            for k in range(m-1): q = s+i*m+k; f.append((q, q+m, q+m+1, q+1))
        if r == rows: break
        a, b = yrange(poly, z+h/2, .013); N = int((b-a)/fin); s = len(fv)
        for i in range(N+1):
            y = a+(b-a)*i/N; e = z+(.0022 if i % 2 else h-.0022); fv += [X(y, e, .0915), X(y, e, .104)]
        for i in range(N): q = s+2*i; ff.append((q, q+1, q+3, q+2))
    out.append(mesh(name+'_tubes', v, f, mt)); out.append(mesh(name+'_fins', fv, ff, mf, False))
    (a, b), (a1, b1) = yrange(poly, z0, .010), yrange(poly, z1, .010); N = 20; bv = []
    for i in range(N+1): bv += [X(a+(b-a)*i/N, z0, .108), X(a1+(b1-a1)*i/N, z1, .108)]
    out.append(mesh(name+'_back', bv, [(2*i, 2*i+2, 2*i+3, 2*i+1) for i in range(N)], mb)); return out

def vane(name, poly, z, m, chord=.029, thick=.0095, N=32, tilt=.006):
    """aerofoil blade in front of the mesh, tips let into the housing wall"""
    K = 10; prof = []
    for i in range(2*K):
        th = 2*math.pi*i/(2*K); c = (1-math.cos(th))/2                  # 0 = leading edge
        t = thick*1.35*(math.sqrt(c)*(1-c)+.10*c)
        prof.append((.0045+chord*c, (t if th < math.pi else -t)-tilt*c+.003))
    a, b = yrange(poly, z, .0075); v = []; f = []; n = 2*K
    for i in range(N+1):
        y = a+(b-a)*i/N; v += [X(y, z+e, d) for d, e in prof]
    for i in range(N):
        for k in range(n): q = i*n; w = (k+1) % n; f.append((q+k, q+n+k, q+n+w, q+w))
    f += [tuple(range(n)), tuple(reversed(range(N*n, N*n+n)))]
    return mesh(name, v, f, m)

def strap(y0, zt, my, ms, mm):
    """folded webbing loop with stitching and its steel anchor, hung above the vane"""
    path = [(.0350, 0), (.0270, .003), (.0180, .001), (.0115, -.006), (.0085, -.016), (.0075, -.030), (.0070, -.045), (.0066, -.056),
            (.0070, -.064), (.0095, -.0695), (.0135, -.0705), (.0175, -.067), (.0195, -.058), (.0200, -.045), (.0190, -.030),
            (.0180, -.020), (.0200, -.012), (.0270, -.008), (.0350, -.007)]
    w = .013; th = .0011; sec = [(-w, -.4), (-w+.0008, -1), (w-.0008, -1), (w, -.4), (w, .4), (w-.0008, 1), (-w+.0008, 1), (-w, .4)]
    v = []; f = []; m = len(sec)
    for i, (d, z) in enumerate(path):
        p, q = path[max(0, i-1)], path[min(len(path)-1, i+1)]; l = math.hypot(q[0]-p[0], q[1]-p[1])
        nd, nz = (q[1]-p[1])/l, -(q[0]-p[0])/l
        v += [X(y0+y, zt+z+nz*th*s, d+nd*th*s) for y, s in sec]
    for i in range(len(path)-1):
        for k in range(m): a = i*m+k; b = i*m+(k+1) % m; f.append((a, b, b+m, a+m))
    o = [mesh('intake_tow_strap', v, f, my, False)]
    v = []; f = []                                                    # box-and-cross stitching on the front face
    def stitch(a, b, n):
        for i in range(n):
            p = Vector(a).lerp(Vector(b), (i+.18)/n); q = Vector(a).lerp(Vector(b), (i+.82)/n); u = (q-p).normalized()*.00045; s = len(v)
            for y, z in ((p.x+u.y, p.y-u.x), (q.x+u.y, q.y-u.x), (q.x-u.y, q.y+u.x), (p.x-u.y, p.y+u.x)):
                d = .0085-(.0010*(-.016-z)/.014)                      # follows path between z -.016 and -.030
                v.append(X(y0+y, zt+z, d-.0011-.0004))
            f.append((s, s+1, s+2, s+3))
    c = [(-.009, -.030), (.009, -.030), (.009, -.017), (-.009, -.017)]
    for i in range(4): stitch(c[i], c[(i+1) % 4], 6 if i % 2 == 0 else 4)
    stitch(c[0], c[2], 6); stitch(c[1], c[3], 6)
    o.append(mesh('intake_tow_stitching', v, f, ms, False))
    a = math.atan(-.44*y0)
    o.append(box('intake_tow_anchor', (.004, .040, .020), X(y0, zt-.0035, .0335), (0, 0, a), mm, .0015, 2))
    for s in (-1, 1):
        b = lathe(f'intake_tow_bolt_{"R" if s < 0 else "L"}', [(0, .003), (.0024, .003), (.003, .0024), (.003, 0)], mm, 12, 'X')
        b.location = X(y0+s*.0165, zt-.0035, .0315); b.rotation_euler = (0, 0, a); o.append(b)
    return o

def ductring(name, yc, zc, m, mi):
    """round brake cooling hose mouth between mesh and cooler"""
    o = lathe(name, [(.043, -.034), (.047, -.031), (.047, -.0035), (.045, -.001), (.0425, 0), (.040, -.001), (.0385, -.004), (.036, -.034)], m, 40, 'X')
    h = lathe(name+'_throat', [(.037, -.030), (0, -.030)], mi, 40, 'X')
    for q in (o, h):
        q.location = X(yc, zc, .060); q.rotation_euler = (0, 0, math.atan(-.44*yc)*0)
    return [o, h]

def build():
    trim = mat('intake_satin_black', (.012, .012, .014), .38, coat=.25)
    wire = mat('intake_mesh_black', (.022, .023, .026), .30, .6, coat=.4)
    carbon = mat('intake_carbon', (.010, .011, .013), .30, .1, coat=1.)
    alu = mat('intake_core_alu', (.36, .37, .39), .42, .9)
    fins = mat('intake_core_fins', (.17, .175, .19), .5, .85)
    dark = mat('intake_void', (.003, .003, .003), .9)
    yel = mat('intake_strap_yellow', (1, .72, .02), .62)
    thr = mat('intake_thread', (.03, .03, .035), .7)
    steel = mat('intake_steel', (.30, .31, .33), .28, 1.)
    o = [housing('intake_centre_housing', CENTRE, trim, 24), hexmesh('intake_centre_mesh', CENTRE, wire, .0150)]
    o += core('intake_centre_core', CENTRE, alu, fins, dark, 11, .0065)
    o.append(vane('intake_centre_vane', CENTRE, .335, carbon))
    o += strap(.30, .458, yel, thr, steel)
    for s, p in (('L', DUCT), ('R', mirror(DUCT))):
        o += [housing('intake_duct_housing_'+s, p, trim, 6), hexmesh('intake_duct_mesh_'+s, p, wire, .0125)]
        o += core('intake_duct_core_'+s, p, alu, fins, dark, 10, .0065)
        o.append(vane('intake_duct_vane_'+s, p, .345, carbon, N=8))
        o += ductring('intake_duct_ring_'+s, .738 if s == 'L' else -.738, .405, trim, dark)
    return o
