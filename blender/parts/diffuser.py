"""Rear diffuser: carbon tray + fascia, six fins, two centre-exit titanium tips. Car coordinates."""
import bpy, math
from mathutils import Matrix, Vector
from common import *

XF, XR, W = -1.75, -2.205, .712          # tray front / rear, outer half width
ZB = .134                                # lowest edge
def floor_z(x):
    t = min(1, max(0, (XF - x) / (XF - XR)))
    return .142 + .128 * (t * t * (1.9 - .9 * t))
def section(x, n=8):
    """tray cross-section (y,z), right to left, with turned-down tunnel walls"""
    zt = floor_z(x); r = min(.055, (zt - ZB) * .85)
    half = [(y * (W - r), zt) for y in (0, .2, .4, .6, .8, 1)]
    half += [(W - r + r * math.sin(a), zt - r + r * math.cos(a)) for a in [math.pi / 2 * i / n for i in range(1, n + 1)]]
    half += [(W, zt - r + (ZB - zt + r) * k) for k in (.5, 1)]
    return [(-y, z) for y, z in half[:0:-1]] + half

def _image(name, w, h, fn):
    im = bpy.data.images.get(name)
    if im: return im
    im = bpy.data.images.new(name, w, h); px = []
    for j in range(h):
        for i in range(w): px += [*fn(i, j), 1.]
    im.pixels[:] = px; im.pack(); return im
def _textured(name, im, **k):
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = mat(name, **k); nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = im
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); return m
def _uv(o, fn):
    me = o.data; uv = me.uv_layers.new(name='UVMap')
    for l in me.loops: uv.data[l.index].uv = fn(me.vertices[l.vertex_index].co)
def _twill(i, j):                         # 2x2 twill, 8 px per tow, 32 px repeat
    a, b = i // 8, j // 8
    warp = (a + b) % 4 < 2
    e = (i if warp else j) % 8
    v = (.20 if warp else .115) + .035 * math.sin(math.pi * (e + .5) / 8)
    return v, v, v * 1.04
def _heat(i, j):
    stops = [(0, (.70, .68, .65)), (.35, (.72, .67, .58)), (.52, (.78, .60, .32)), (.66, (.58, .28, .45)),
             (.80, (.22, .22, .72)), (.92, (.16, .42, .82)), (1, (.40, .66, .82))]
    t = i / 255
    for (a, c), (b, d) in zip(stops, stops[1:]):
        if t <= b:
            k = (t - a) / (b - a); return tuple(p + (q - p) * k for p, q in zip(c, d))

def _plate(name, loops, half, bevel, material, M, uvfn):
    """bevelled plate from 2D outlines (first outer, rest holes), placed by matrix M; returned as plain mesh"""
    c = bpy.data.curves.new(name + '_c', 'CURVE'); c.dimensions = '2D'; c.fill_mode = 'BOTH'
    c.extrude = half - bevel; c.bevel_depth = bevel; c.bevel_resolution = 2; c.offset = -bevel
    for L in loops:
        s = c.splines.new('POLY'); s.points.add(len(L) - 1); s.use_cyclic_u = True
        for p, q in zip(s.points, L): p.co = (*q, 0, 1)
    t = bpy.data.objects.new(name + '_c', c); bpy.context.scene.collection.objects.link(t)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(dg)); me.name = name
    bpy.data.objects.remove(t); bpy.data.curves.remove(c)
    me.transform(M); me.materials.clear(); me.materials.append(material)
    if M.determinant() < 0: me.flip_normals()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    _uv(o, uvfn); return o
def _slot(y0, y1, z0, z1, r, n=6):
    P = []
    for cy, cz, a0 in ((y1 - r, z1 - r, 0), (y0 + r, z1 - r, 90), (y0 + r, z0 + r, 180), (y1 - r, z0 + r, 270)):
        P += [(cy + r * math.cos(math.radians(a0 + 90 * i / n)), cz + r * math.sin(math.radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return P

def build():
    out = []; S = 22                      # texture repeats per metre
    carbon = _textured('diffuser_carbon', _image('diffuser_twill', 32, 32, _twill), rough=.38, coat=1.)
    ti = _textured('diffuser_titanium_heat', _image('diffuser_heat', 256, 4, _heat), rough=.2, metal=1.)
    raw = mat('diffuser_titanium', (.45, .43, .40), .28, 1.)
    dark = mat('diffuser_soot', (.006, .006, .006), .9)
    # tray with tunnel walls
    nx = 28; xs = [XF + (XR - XF) * i / nx for i in range(nx + 1)]
    V = [(x, y, z) for x in xs for y, z in section(x)]; m = len(V) // (nx + 1)
    F = [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(nx) for j in range(m - 1)]
    tray = mesh('diffuser_tray', V, F, carbon); _uv(tray, lambda c: (c.x * S, c.y * S))
    s = tray.modifiers.new('sol', 'SOLIDIFY'); s.thickness = .005; s.offset = 0
    b = tray.modifiers.new('bev', 'BEVEL'); b.width = .0015; b.segments = 2; b.limit_method = 'ANGLE'
    out.append(tray)
    # fascia (local 2D = y, height above tray edge), leaning forward toward the top
    rear = section(XR); zr = floor_z(XR); ztop = .374; R = .061
    low = [(y, z - zr) for y, z in rear if z > zr - .030]
    top = [(.702, .03), (.694, .09), (.672, ztop - zr)]
    for cy in (.09, -.09):
        top.append((cy + R, ztop - zr))
        top += [(cy + R * math.cos(a), .36 - zr - R * math.sin(a)) for a in [math.pi * i / 28 for i in range(29)]]
        top.append((cy - R, ztop - zr))
    top += [(-.672, ztop - zr), (-.694, .09), (-.702, .03)]
    slots = [_slot(*sorted((q * a, q * c)), .027, .086, .014) for q in (1, -1) for a, c in ((.215, .405), (.435, .625))]
    lean = .22
    M = Matrix(((0, lean, 1, XR), (1, 0, 0, 0), (0, 1, 0, zr), (0, 0, 0, 1)))
    out.append(_plate('diffuser_fascia', [low + top] + slots, .004, .0015, carbon, M, lambda c: (c.y * S, c.z * S)))
    fx = lambda z: XR + lean * (z - zr)
    # louvres and dark backing behind the four outlets
    for i, L in enumerate(slots):
        cy = (min(p[0] for p in L) + max(p[0] for p in L)) / 2
        for k in range(3):
            z = zr + .040 + k * .0165
            out.append(box(f'diffuser_louvre_{i}{k}', (.022, .198, .0035), (fx(z) + .014, cy, z), (0, .5, 0), carbon, .001, 2))
        out.append(box(f'diffuser_outlet_{i}', (.004, .206, .072), (fx(.327) + .034, cy, .327), (0, lean, 0), dark, 0))
    # rolled trailing edge hides the tray/fascia joint
    lip = tube('diffuser_lip', [(XR - .002, y, z) for y, z in rear], .0055, carbon, res=3)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(lip.evaluated_get(dg)); c = lip.data; bpy.data.objects.remove(lip); bpy.data.curves.remove(c)
    lip = bpy.data.objects.new('diffuser_lip', me); bpy.context.scene.collection.objects.link(lip)
    for q in me.polygons: q.use_smooth = True
    _uv(lip, lambda c: (c.y * S, c.z * S)); out.append(lip)
    # six fins
    for i, y in enumerate((-.56, -.35, -.14, .14, .35, .56)):
        n = 18; x0, x1 = -1.80, -2.236
        P = [(x0 + (x1 - x0) * k / n, floor_z(x0 + (x1 - x0) * k / n) + .001) for k in range(n + 1)]
        P += [(x1, .20)] + [(x1 + .06 - .06 * math.cos(a), .192 - .06 * math.sin(a)) for a in [math.pi / 2 * k / 9 for k in range(10)]]
        P += [(-1.98, .132), (x0, .134)]
        M = Matrix(((1, 0, 0, 0), (0, 0, 1, y), (0, 1, 0, 0), (0, 0, 0, 1)))
        out.append(_plate(f'diffuser_fin_{i+1}', [P], .0045, .0018, carbon, M, lambda c: (c.x * S, c.z * S)))
    # exhaust tips: double wall, rolled lip, dark bore
    for side, cy in (('L', .09), ('R', -.09)):
        xt = -2.24
        prof = [(.043, -1.97), (.0455, -1.99), (.047, -2.06), (.0485, -2.10), (.0485, xt + .012)]
        prof += [(.0455 + .0045 * math.cos(a), xt + .0045 - .0045 * math.sin(a)) for a in [math.pi * k / 10 for k in range(11)]]
        prof += [(.0408, xt + .010), (.040, xt + .03)]
        o = lathe('diffuser_tip_' + side, prof, ti, 64, 'X')
        _uv(o, lambda c: (min(.998, max(.002, (-2.06 - c.x) / .18)), .5)); o.location = (0, cy, .36); out.append(o)
        o = lathe('diffuser_bore_' + side, [(.0402, xt + .028), (.0395, -2.10), (.036, -2.04), (0, -2.04)], dark, 48, 'X')
        o.location = (0, cy, .36); out.append(o)
        o = lathe('diffuser_clamp_' + side, [(.047, -2.075), (.0505, -2.077), (.0505, -2.091), (.047, -2.093)], raw, 48, 'X')
        o.location = (0, cy, .36); out.append(o)
    # button-head fasteners
    for i, (y, z) in enumerate([(q * a, b) for q in (1, -1) for a, b in ((.42, .326), (.185, .295), (.652, .326))]):
        o = lathe(f'diffuser_bolt_{i}', [(.0068, 0), (.0068, -.0015), (.0055, -.0036), (.003, -.0042), (.0028, -.0022), (0, -.0022)], raw, 18, 'X')
        o.location = (fx(z) - .0038, y, z); o.rotation_euler = (0, lean, 0); out.append(o)
    # consistent outward normals on lathed parts
    import bmesh
    for o in out:
        if o.type == 'MESH' and o.name.startswith(('diffuser_tip', 'diffuser_clamp', 'diffuser_bolt')):
            bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
    return out
