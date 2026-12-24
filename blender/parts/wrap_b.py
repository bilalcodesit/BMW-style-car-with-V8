"""wrap_b: midnight glass shards + circuit traces. Plain script (PIL + numpy) -> wraps/wrap_b.png"""
import os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
W, H = 4096, 3240
KX, KY = W / 4.8, H / 3.8
R = random.Random(23)
CY, VI, PK = np.array([.03, .80, 1.]), np.array([.42, .16, 1.]), np.array([1., .06, .50])
px = lambda x, s: ((x + 2.4) * KX, (1.9 - s) * KY)
rear = lambda x: min(1, max(0, (1.9 - x) / 4.1))          # 0 front .. 1 tail

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
t = 1 - xx / W
img = np.empty((H, W, 3), np.float32)
for i, (a, b) in enumerate(((.008, .010), (.013, .008), (.050, .055))):
    img[..., i] = a + b * t

def poly_mask(pts):
    """antialiased mask over the polygon's bounding box"""
    P = np.array([px(*p) for p in pts])
    x0, y0 = np.maximum(np.floor(P.min(0)).astype(int) - 2, 0)
    x1, y1 = np.minimum(np.ceil(P.max(0)).astype(int) + 2, (W, H))
    if x1 - x0 < 3 or y1 - y0 < 3: return None
    m = Image.new('L', (int(x1 - x0) * 2, int(y1 - y0) * 2))
    ImageDraw.Draw(m).polygon([((a - x0) * 2, (b - y0) * 2) for a, b in P], fill=255)
    m = m.resize((int(x1 - x0), int(y1 - y0)), Image.BOX)
    return (slice(y0, y1), slice(x0, x1)), np.asarray(m, np.float32) / 255

def shard(pts, col, a, dark=.45, edge=1.):
    """glass pane: darkens what is behind, tinted gradient falling off from edge p0-p1"""
    r = poly_mask(pts)
    if r is None: return
    sl, m = r
    p0, p1 = (np.array(px(*p)) for p in pts[:2])
    d = p1 - p0; n = np.array([-d[1], d[0]]) / (np.hypot(*d) + 1e-6)
    D = [abs((np.array(px(*p)) - p0) @ n) for p in pts]
    dist = np.abs((xx[sl] - p0[0]) * n[0] + (yy[sl] - p0[1]) * n[1]) / max(max(D), 1)
    g = np.clip(1 - dist, 0, 1)
    fill = a * (.10 + .90 * g ** 1.7)
    rim = edge * np.exp(-dist * max(D) / 5) * .75         # bright cut edge
    sheet = (fill + rim)[..., None] * col + (rim * .35)[..., None]
    img[sl] = img[sl] * (1 - dark * m)[..., None] + sheet * m[..., None]

def tint(x):
    u = rear(x) + R.gauss(0, .24)
    if u > .74: return R.choices((PK, VI, CY), (45, 33, 22))[0]
    return CY if u < .42 else VI

# large blades, apex toward the nose; most cross a shoulder (|s| about 0.9)
HERO = [
 ([(-2.5, 1.75), (1.75, .62), (-2.5, .75)], VI, .50), ([(-2.5, -.70), (1.95, -.42), (-2.5, -1.60)], VI, .46),
 ([(-2.5, .30), (1.35, 1.42), (-2.5, 1.12)], PK, .42), ([(-2.5, -1.85), (1.25, -.80), (-2.5, -1.15)], PK, .50),
 ([(-2.5, .55), (.95, -.12), (-2.5, -.20)], CY, .34), ([(-2.5, -.35), (.55, -1.52), (-2.5, -.95)], CY, .36),
 ([(-2.5, 1.95), (.30, 1.62), (-2.5, 1.45)], CY, .40), ([(-2.5, -.05), (.10, .52), (-2.5, .30)], PK, .40),
 ([(2.2, .20), (.45, .95), (1.15, .20)], VI, .30), ([(2.25, -.98), (.85, -.10), (1.30, -.90)], CY, .24),
 ([(2.35, 1.30), (.90, 1.00), (1.70, .72)], CY, .22), ([(2.35, -.05), (1.0, -.62), (1.55, .02)], VI, .28)]
for p, c, a in HERO: shard(p, c, a)

def scatter(n, lo, hi, a):
    for _ in range(n):
        x = 2.3 - 4.8 * R.random() ** .50; s = R.uniform(-1.9, 1.9)
        k = R.uniform(lo, hi) * (.75 + .5 * rear(x))
        th = math.radians(R.choice((-1, 1)) * R.choice((14, 17, 31, 58)) + R.gauss(0, 4))
        c, q = math.cos(th), math.sin(th)
        w = k * R.uniform(.16, .42) * R.choice((-1, 1))
        L = [(-k * .5, 0), (k * .6, 0), (-k * R.uniform(.05, .4), w)]
        if R.random() < .45: L.append((-k * .62, w * .55))
        shard([(x + u * c - v * q, s + u * q + v * c) for u, v in L], tint(x), a * R.uniform(.5, 1.2), .5, R.uniform(.35, 1))
scatter(26, .7, 1.25, .30)
# unlit midnight panes keep dark gaps between the colours at the tail
for x, s, k, q in ((-2.5, 1.32, 1.7, -.42), (-2.5, .62, 1.5, .34), (-2.4, -.28, 1.6, -.36), (-2.5, -1.02, 1.4, .30), (-2.5, -1.45, 1.8, -.34), (-1.2, .05, 1.3, .30)):
    shard([(x, s), (x + k, s + q * .5), (x + .1, s + q)], np.array([.05, .10, .42]), .16, .88, .9)
scatter(80, .2, .55, .38)

# circuit traces: buses of parallel lines on a grid with 45 degree jogs
line = Image.new('RGB', (W * 2, H * 2)); d = ImageDraw.Draw(line)
P2 = lambda p: tuple(2 * q for q in px(*p))
G = .034
def bus():
    x = -2.45 + 3.7 * R.random() ** 1.9; s = round(R.uniform(-1.86, 1.86) / G) * G
    n = R.choice((1, 2, 3, 3, 4, 5)) ; c = tint(x) ; w = R.choice((5, 6, 8))
    path = [(x, s)]; sg = R.choice((-1, 1))
    for _ in range(R.randint(2, 4)):
        x += R.uniform(.12, .55); path.append((x, s))
        j = G * R.randint(2, 7); sg = -sg if R.random() < .35 else sg
        x += j; s += sg * j; path.append((x, s))
    x += R.uniform(.08, .4); path.append((x, s))
    for i in range(n):
        o = (i - (n - 1) / 2) * G
        # shift jogs by o*tan(22.5) so parallel lines keep an even gap
        q = []
        for k, (a, b) in enumerate(path):
            dy = (path[k + 1][1] - b if k % 2 and k + 1 < len(path) else b - path[k - 1][1] if k and k % 2 == 0 else 0)
            q.append((a - o * .4142 * np.sign(dy), b + o))
        q[-1] = (max(q[-1][0] - abs(o) * 1.6 - R.choice((0, .05)), q[-2][0] + .03), q[-1][1])
        f = .55 + .45 * rear(path[0][0])
        col = tuple(int(255 * min(1, v * f + .06)) for v in c)
        d.line([P2(p) for p in q], fill=col, width=w, joint='curve')
        ex, ey = P2(q[-1]); r = w * 1.9
        if R.random() < .6: d.ellipse((ex - r, ey - r, ex + r, ey + r), outline=col, width=w - 1)
        else: d.ellipse((ex - r * .7, ey - r * .7, ex + r * .7, ey + r * .7), fill=col)
for _ in range(74): bus()
line = line.resize((W, H), Image.LANCZOS)

# quiet glass panel on each door, so the number reads
for side in (1, -1):
    shard([(x, side * s) for x, s in ((-.36, 1.67), (.60, 1.67), (.74, 1.00), (-.22, 1.00))], np.array([.05, .22, .60]), .09, .84, .8)
    r = poly_mask([(x, side * s) for x, s in ((-.36, 1.67), (.60, 1.67), (.74, 1.00), (-.22, 1.00))])
    L = np.asarray(line, np.float32).copy(); L[r[0]] *= (1 - .93 * r[1])[..., None]
    line = Image.fromarray(L.astype(np.uint8))

two = [[(0, .2), (0, .12), (.12, 0), (.48, 0), (.6, .12), (.6, .40), (0, .86), (0, 1), (.6, 1)]]
three = [[(0, .12), (.12, 0), (.48, 0), (.6, .12), (.6, .38), (.48, .5), (.2, .5)],
         [(.48, .5), (.6, .62), (.6, .88), (.48, 1), (.12, 1), (0, .88)]]
num = Image.new('RGB', (W * 2, H * 2)); nd = ImageDraw.Draw(num)
HT = .46
for side in (1, -1):
    for ox, strokes in ((-.70, two), (.10, three)):
        for st in strokes:
            # local right/down in metres; +Y side is turned 180 degrees in the image
            pts = [P2((.19 - side * (ox + u) * HT, side * (1.335 + (v - .5) * HT))) for u, v in st]
            for wd, col in ((30, (30, 225, 255)), (12, (235, 253, 255))):
                nd.line(pts, fill=col, width=wd, joint='curve')
                for e in (pts[0], pts[-1]):
                    nd.ellipse([e[0] - wd / 2, e[1] - wd / 2, e[0] + wd / 2, e[1] + wd / 2], fill=col)
num = num.resize((W, H), Image.LANCZOS)

for lay, r1, g1, g2 in ((line, 9, .55, .5), (num, 14, .5, .5)):
    A = np.asarray(lay, np.float32) / 255
    img = 1 - (1 - np.clip(img, 0, 1)) * (1 - A)
    for r, g in ((r1, g1), (r1 * 4, g2)):
        img += g * np.asarray(lay.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255
img = np.clip(img, 0, 1)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'wraps', 'wrap_b.png')
Image.fromarray((img * 255 + .5).astype(np.uint8)).save(out)
