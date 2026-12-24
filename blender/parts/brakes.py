"""brakes: brakes_disc (spins about local Y) + brakes_caliper (static). Outer face -Y, front of car +X."""
import bpy, bmesh, math
from mathutils import Vector
from common import *

RI, RO = .120, .190                 # friction ring radii
YO1, YO2, YI1, YI2 = 0., .009, .023, .032   # outer plate, inner plate
CA = math.radians(146)              # caliper centre angle (from +X toward +Z = rear, upper)


def _merge(name, pieces):
    """pieces: (object, facing) facing None = closed solid, +-1 = open sheet facing that Y way."""
    V, F, M, mats = [], [], [], []
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    for o, facing in pieces:
        e = o.evaluated_get(dg); bm = bmesh.new(); me = e.to_mesh(); bm.from_mesh(me); e.to_mesh_clear()
        bm.transform(o.matrix_basis)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
        if facing is None: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        elif facing != 'keep':
            bm.normal_update()
            for f in bm.faces:
                if f.normal.y * facing < 0: f.normal_flip()
        m = o.data.materials[0]
        if m not in mats: mats.append(m)
        base = len(V); bm.verts.index_update()
        V += [v.co.copy() for v in bm.verts]
        for f in bm.faces: F.append([base + v.index for v in f.verts]); M.append(mats.index(m))
        bm.free(); d = o.data; bpy.data.objects.remove(o)
        (bpy.data.curves if isinstance(d, bpy.types.Curve) else bpy.data.meshes).remove(d)
    o = mesh(name, V, F)
    for m in mats: o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index', M)
    o.data.set_sharp_from_angle(angle=math.radians(38))
    w = o.modifiers.new('wn', 'WEIGHTED_NORMAL'); w.keep_sharp = True
    return o


def _polar(r, a, y): return (r * math.cos(a), y, r * math.sin(a))


def _arc(name, a0, a1, r0, r1, y0, y1, b, material, n=16, cs=3):
    """Rounded solid swept along an arc. r0,r1,y0,y1 are numbers or functions of t in -1..1."""
    g = lambda q, t: q(t) if callable(q) else q
    rm = (g(r0, 0) + g(r1, 0)) / 2; off = lambda d: d / rm
    st = [(a0 + off(b * (1 - math.cos(p))), b * (1 - math.sin(p))) for p in [math.pi / 2 * k / 3 for k in range(4)]]
    end = [(a1 - (a - a0), s) for a, s in reversed(st)]
    lo, hi = st[-1][0], end[0][0]
    st += [(lo + (hi - lo) * i / n, 0) for i in range(1, n)] + end
    V = []; N = 4 * (cs + 1)
    for a, s in st:
        t = 2 * (a - a0) / (a1 - a0) - 1; c = b - s
        R0, R1, Y0, Y1 = g(r0, t) + s, g(r1, t) - s, g(y0, t) + s, g(y1, t) - s
        for k, (cr, cy) in enumerate([(R1 - c, Y1 - c), (R0 + c, Y1 - c), (R0 + c, Y0 + c), (R1 - c, Y0 + c)]):
            for j in range(cs + 1):
                p = math.pi / 2 * (k + j / cs); V.append(_polar(cr + c * math.cos(p), a, cy + c * math.sin(p)))
    F = [(i * N + j, i * N + (j + 1) % N, (i + 1) * N + (j + 1) % N, (i + 1) * N + j)
         for i in range(len(st) - 1) for j in range(N)]
    F += [tuple(range(N)), tuple(range(len(V) - N, len(V)))]
    return mesh(name, V, F, material)


def _turn(name, prof, r, a, material, seg=20):
    o = lathe(name, prof, material, seg); o.location = _polar(r, a, 0); return o


def _disc():
    steel = mat('brakes_steel', (.60, .61, .63), .24, 1.)
    cast = mat('brakes_cast', (.20, .20, .215), .5, 1.)
    dark = mat('brakes_hole', (.006, .006, .007), .85)
    hatm = mat('brakes_hat', (.022, .023, .027), .36, .6, coat=.3)
    zinc = mat('brakes_zinc', (.72, .70, .64), .25, 1.)
    P = []
    # friction plates: polished swept band with shallow wear rings, cast edges
    def plate(yf, yb):
        s = 1 if yb > yf else -1; c = .0009
        P.append((lathe('p', [(RI, yb), (RI, yf + s * c), (RI + c, yf), (RI + .006, yf), (RI + .007, yf + s * .0004)], cast, 96), 's'))
        sw = [(RI + .007, yf + s * .0004)]; a, b = RI + .0075, RO - .0045
        for i in range(9): sw.append((a + (b - a) * i / 8, yf + s * (.00022 if i % 2 else .0001)))
        sw.append((RO - .004, yf + s * .0004)); P.append((lathe('p', sw, steel, 96), 's'))
        P.append((lathe('p', [(RO - .004, yf + s * .0004), (RO - .0035, yf), (RO - c, yf), (RO, yf + s * c), (RO, yb - s * c), (RO - c, yb), (RI, yb)], cast, 96), 's'))
    plate(YO1, YO2); plate(YI2, YI1)
    # curved cooling vanes
    for i in range(44):
        a = 2 * math.pi * i / 44; V = []
        for k in range(4):
            t = k / 3; r = RI + .003 + (RO - RI - .006) * t; q = a + .20 * t * t
            for d in (-.0013, .0013):
                for y in (YO2 - .0003, YI1 + .0003): V.append(_polar(r, q + d / r, y))
        F = []
        for k in range(3):
            b = k * 4; F += [(b, b + 1, b + 5, b + 4), (b + 2, b + 6, b + 7, b + 3)]
        F += [(0, 2, 3, 1), (12, 13, 15, 14)]
        P.append((mesh('v', V, F, cast), 's'))
    # fake drillings (dark disc in a bright countersink ring) and slots
    for face, y in ((-1, YO1), (1, YI2)):
        V, F, V2, F2 = [], [], [], []; yy = y + face * .0002; S = 12
        for g in range(12):
            for k in range(4):
                r = .1335 + .0145 * k; a = 2 * math.pi * (g + .16 * k) / 12
                cx, _, cz = _polar(r, a, 0); b = len(V); b2 = len(V2)
                ring = lambda R, h: [(cx + R * math.cos(2 * math.pi * j / S), h, cz + R * math.sin(2 * math.pi * j / S)) for j in range(S)]
                V += ring(.0031, yy); F.append(tuple(range(b, b + S)))
                V2 += ring(.0042, y - face * .0001) + ring(.0031, yy)
                F2 += [(b2 + j, b2 + (j + 1) % S, b2 + S + (j + 1) % S, b2 + S + j) for j in range(S)]
            b = len(V); n = 10; a0 = 2 * math.pi * (g + .55) / 12
            for i in range(n + 1):
                t = i / n; r = .1295 + .054 * t; a = a0 + .26 * t; w = .0012 * (.35 if i in (0, n) else 1)
                V += [_polar(r, a - w / r, yy), _polar(r, a + w / r, yy)]
            F += [(b + 2 * i, b + 2 * i + 1, b + 2 * i + 3, b + 2 * i + 2) for i in range(n)]
        P.append((mesh('h', V, F, dark, False), face)); P.append((mesh('c', V2, F2, steel, False), face))
    # hat: closed ring section
    hat = [(.031, -.022), (.031, -.0272), (.0318, -.028), (.078, -.028), (.0815, -.0268), (.0835, -.024), (.0875, -.002),
           (.0885, .0005), (.0905, .0015), (.1125, .0015), (.1135, .0025), (.1135, .0085), (.1125, .0095), (.086, .0095),
           (.0835, .0075), (.079, -.020), (.077, -.022), (.031, -.022)]
    P.append((lathe('hat', hat, hatm, 72), None))
    # hub nose, studs, floating bobbins
    P.append((lathe('hub', [(0, .03), (.030, .03), (.030, -.0335), (.0285, -.035), (.024, -.035), (.0225, -.033), (0, -.033)], cast, 40), None))
    for i in range(5):
        a = 2 * math.pi * i / 5 + math.pi / 2
        P.append((_turn('st', [(0, -.0385), (.0052, -.0385), (.0062, -.0375), (.0062, -.0282), (.0095, -.0282), (.0095, -.026), (0, -.026)], .056, a, zinc, 14), None))
    for i in range(10):
        a = 2 * math.pi * (i + .5) / 10
        P.append((_arc('tab', a - .075, a + .075, .108, .1195, .0025, .0085, .001, hatm, 3, 1), None))
        P.append((_turn('bob', [(0, -.0008), (.0028, -.0008), (.0032, -.0022), (.0058, -.0022), (.0066, -.0014), (.0066, .0105), (0, .0105)], .1165, a, zinc, 16), None))
    return P


def _caliper():
    pink = mat('brakes_pink', (.9, .05, .35), .28, 0., coat=1.)
    groove = mat('brakes_groove', (.012, .010, .012), .6)
    pad = mat('brakes_pad', (.035, .033, .032), .9)
    plate = mat('brakes_padplate', (.32, .33, .35), .4, 1.)
    zinc = mat('brakes_zinc', (.72, .70, .64), .25, 1.)
    P = []; add = lambda o: P.append((o, None)); D = math.radians
    H = D(39)
    top = lambda t: .2145 - .009 * abs(t) ** 4
    bot = lambda t: .1290 + .010 * abs(t) ** 4
    # two half bodies
    add(_arc('o', CA - H, CA + H, bot, top, lambda t: -.0365 + .007 * abs(t) ** 3, -.0125, .0045, pink, 28))
    add(_arc('i', CA - H, CA + H, bot, top, .0445, lambda t: .0685 - .007 * abs(t) ** 3, .0045, pink, 24))
    # bridges: two solid ends, slim centre rib, leaving two pad windows
    for a, w in ((-32, 6.5), (0, 3.2), (32, 6.5)):
        add(_arc('b', CA + D(a - w), CA + D(a + w), .1965, .2205 if a == 0 else .2175, -.031, .0635, .0035, pink, 5))
    # three opposed piston pairs, growing toward the trailing end
    for a, r in ((-23, .0165), (0, .0185), (23, .0205)):
        q = CA + D(a)
        add(_turn('pb', [(0, -.030), (r + .0035, -.030), (r + .003, -.0385), (r + .0015, -.0425), (r - .0015, -.0440), (r - .003, -.0434),
                         (r - .0035, -.0415), (0, -.0415)], .1690, q, pink, 36))
        add(_turn('pg', [(0, -.0405), (r - .0036, -.0405), (r - .0036, -.0418), (r - .0055, -.0418), (0, -.0418)], .1690, q, groove, 28))
        add(_turn('pc', [(0, -.041), (r - .006, -.041), (r - .006, -.0432), (r - .007, -.0440), (.0045, -.0440), (.0035, -.0428), (0, -.0428)], .1690, q, pink, 28))
        add(_turn('pi', [(0, .062), (r + .003, .062), (r + .003, .0725), (r + .001, .0745), (0, .0745)], .1690, q, pink, 24))
        # pistons pressing on pad backs
        add(_turn('ps', [(0, -.014), (r - .003, -.014), (r - .003, -.0118), (0, -.0118)], .1625, q, zinc, 20))
        add(_turn('ps', [(0, .046), (r - .003, .046), (r - .003, .0438), (0, .0438)], .1625, q, zinc, 20))
    # pads
    for s in (0, 1):
        f = (lambda y: y) if not s else (lambda y: .032 - y)
        for y0, y1, r0, r1, m in ((-.0118, -.0072, .1325, .1935, plate), (-.0074, -.0006, .1345, .1865, pad)):
            lo, hi = sorted((f(y0), f(y1)))
            add(_arc('pad', CA - D(24.5), CA + D(24.5), r0, r1, lo, hi, .0009, m, 16, 1))
    # hex-socket body bolts through the end bridges
    for a in (-34.5, 34.5):
        for r in (.1515, .1975):
            q = CA + D(a * (.985 if r > .19 else 1))
            add(_turn('bw', [(0, -.026), (.0072, -.026), (.0072, -.0342), (.0066, -.0348), (0, -.0348)], r, q, zinc, 18))
            add(_turn('bh', [(0, -.034), (.0054, -.034), (.0054, -.0385), (.0047, -.0393), (.0029, -.0393), (.0029, -.0375), (0, -.0375)], r, q, zinc, 18))
            add(_turn('bs', [(0, -.0370), (.0029, -.0370), (.0029, -.0377), (0, -.0377)], r, q, groove, 6))
    # pad retaining pins across the windows, with spring plate
    for a in (-14, 14):
        x, _, z = _polar(.2035, CA + D(a), 0)
        add(tube('pin', [(x, -.0165, z), (x, .0485, z)], .0021, zinc, res=2))
        add(_arc('sp', CA + D(a - 7), CA + D(a + 7), .1975, .1987, .004, .028, .0005, plate, 5, 1))
    # crossover pipe hugging the lower end, and bleed nipple at the top end
    q = CA + H + .012
    pts = [_polar(.176, CA + H - .03, -.022), _polar(.176, q + .012, -.022), _polar(.176, q + .028, -.016), _polar(.176, q + .032, -.006),
           _polar(.1975, q + .028, .000), _polar(.1985, q + .028, .032), _polar(.176, q + .032, .040), _polar(.176, q + .028, .050),
           _polar(.176, q + .012, .056), _polar(.176, CA + H - .03, .056)]
    # smooth the pipe with two rounds of corner cutting
    pts = [Vector(p) for p in pts]
    for _ in range(2):
        s = [pts[0]]
        for a, b in zip(pts, pts[1:]): s += [a.lerp(b, .25), a.lerp(b, .75)]
        pts = s + [pts[-1]]
    add(tube('pipe', pts, .0022, zinc, res=2))
    for y in (-.022, .056):
        for ang, r, sgn, prof in ((CA + H, .176, 1, [(0, -.004), (.0052, -.004), (.0052, .005), (.0044, .006), (0, .006)]),
                                  (CA - H, .186, -1, [(0, -.004), (.0046, -.004), (.0046, .004), (.0022, .005), (.0022, .011), (.003, .012), (.003, .014), (0, .015)])):
            o = lathe('nip', prof, zinc, 6 if sgn > 0 else 10)
            t = Vector((-math.sin(ang), 0, math.cos(ang))) * sgn
            o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 1, 0)).rotation_difference(t)
            o.location = _polar(r, ang, y); add(o)
    return P


def build():
    P = _disc()
    # 's' pieces are open shells of a revolved/closed body: orient by hand
    fixed = []
    shells = [o for o, f in P if f == 's']
    fixed = [(o, f) for o, f in P if f != 's']
    # join shells of the friction ring so normals can be solved on watertight geometry
    groups = [shells[0:3], shells[3:6]] + [[v] for v in shells[6:]]
    disc = _merge('brakes_disc', _solve(groups) + fixed)
    cal = _merge('brakes_caliper', _caliper())
    return [disc, cal]


def _solve(groups):
    out = []
    for g in groups:
        if len(g) == 1: out.append((g[0], None)); continue
        bm = bmesh.new()
        for o in g: bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ref = {tuple(round(c, 5) for c in f.calc_center_median()): f.normal.copy() for f in bm.faces}; bm.free()
        for o in g:
            b2 = bmesh.new(); b2.from_mesh(o.data)
            b2.normal_update()
            for f in b2.faces:
                n = ref.get(tuple(round(c, 5) for c in f.calc_center_median()))
                if n and n.dot(f.normal) < 0: f.normal_flip()
            b2.to_mesh(o.data); b2.free(); out.append((o, 'keep'))
    return out
