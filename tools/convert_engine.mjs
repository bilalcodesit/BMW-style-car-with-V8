// Turns the downloaded V8 CAD into models/engine.glb. Not needed to run the page.
// 1. Unzip cad/v8-biturbo-*.zip.   2. In this folder: npm install meshoptimizer@0.22.0 occt-import-js@0.0.23
// 3. node step_to_bin.cjs <V8_Biturbo_Final.STEP> engine.bin 0.4
// 4. node convert_engine.mjs engine.bin ../models/engine.glb
import fs from 'fs'; import v8 from 'v8'; import { MeshoptSimplifier as S } from 'meshoptimizer';
await S.ready; S.useExperimentalFeatures = true;
const [, , src, out] = process.argv;
const bodies = v8.deserialize(fs.readFileSync(src)).map(b => ({ ...b, id: +b.name.slice(-3), kind: b.name.slice(0, -4) }));

// ---------- which moving piece each body belongs to ----------
const SKIP = /^(Compressor blade|Belt upper|Belt return)$/; // rebuilt in engine.js: curved blades, one continuous belt
const INSIDE = 91; // bodies 1-91 are the cranktrain
function nodeOf(b) {
  if (b.id <= INSIDE) {
    const k = Math.floor((b.id - 4) / 22), r = (b.id - 4) % 22; // four throws of 22 bodies, two cylinders each
    if (b.id < 4 || k > 3) return 'crank';
    if (r === 4 || r === 5) return 'rod_' + (2 * k + 1);
    if (r >= 6 && r <= 10) return 'piston_' + (2 * k + 1);
    if (r === 14 || r === 15) return 'rod_' + (2 * k + 2);
    if (r >= 16 && r <= 20) return 'piston_' + (2 * k + 2);
    return 'crank';
  }
  if (b.id >= 107 && b.id <= 110) return 'flywheel';
  if (b.id >= 359 && b.id <= 370) return 'pulley_crank';
  if (b.id >= 371 && b.id <= 382) return 'pulley_L';
  if (b.id >= 383 && b.id <= 394) return 'pulley_R';
  if (/^(Wheel back|Impeller|Impeller nut)$/.test(b.kind)) return b.id < 300 ? 'turbo_R' : 'turbo_L';
  if (/^(Stainless header|Header flange|Exhaust|Collector|End boss|Turbo feed|Turbine|Downpipe|V band|Bearing core|Compressor|Bellmouth|Intake lip|Inducer|Oil supply|Housing bolt|Silicone|Hose|Charge pipe|Throttle|Coupling)/.test(b.kind)) return 'turbos';
  if (b.kind === 'Cylinder liner') return 'liners'; // only seen with the casing turned to glass
  return 'casing';
}
// ---------- materials: linear rgb, metal, rough ----------
const M = {
  block: [[.20, .205, .215], .8, .52], head: [[.42, .43, .45], .9, .42], sump: [[.075, .078, .085], .7, .5], cover: [[.30, .008, .012], .25, .42],
  plastic: [[.014, .014, .016], 0, .48], brushed: [[.62, .63, .65], 1, .28], pipe: [[.66, .67, .69], 1, .16], volute: [[.50, .51, .53], 1, .36],
  iron: [[.17, .115, .085], .7, .62], header: [[.46, .36, .28], 1, .3], rubber: [[.013, .013, .014], 0, .72], brass: [[.55, .36, .14], 1, .3],
  bolt: [[.45, .45, .47], 1, .3], runner: [[.10, .105, .115], .75, .46], badge: [[.75, .75, .77], .9, .3], badge_red: [[.55, .02, .015], .1, .4],
  dark: [[.03, .031, .034], .6, .45], pulley: [[.40, .41, .43], 1, .3], steel: [[.34, .35, .37], 1, .32], rod: [[.44, .45, .47], 1, .34], piston: [[.62, .63, .64], 1, .3], ring: [[.03, .03, .032], .8, .35],
};
const RULES = [
  [/^(Lower crankcase|Cylinder bank|Timing housing|Accessory|Valley bridge)/, 'block'], [/^(Cylinder head|Camshaft end)/, 'head'], [/^(Wet sump|Oil reservoir|Cooling rib)/, 'sump'],
  [/^(Crimson|Centre inlay)/, 'cover'], [/^(Intake upper|Intake lower|Ignition|Coil pack|Coil cap|Enamel)/, 'plastic'], [/^Intake rib/, 'dark'], [/^(Intake runner|Throttle)/, 'runner'],
  [/^(Charge pipe|Compressor outlet)/, 'pipe'], [/^(Compressor volute)/, 'volute'], [/^(Turbine|Turbo feed|Exhaust neck|Downpipe|Header flange)/, 'iron'], [/^(Stainless|Exhaust collector|Collector|End boss)/, 'header'],
  [/^(Silicone|Coupling|Head gasket|Perimeter|Sump seal|Wheel back|Inducer)/, 'rubber'], [/^(Coil insert|Fuel feed|Oil union|Ferrule|Hub nut|Impeller nut)/, 'brass'],
  [/^(Fastener|Housing bolt|Stud)/, 'bolt'], [/^(Hex socket|Bolt socket|Pulley inset|Bearing core)/, 'dark'], [/^(Pulley|Belt wheel|Hub|Impeller)/, 'pulley'],
  [/^(Cylinder liner|Crank|Main|Web|Counterweight|Drive|Flywheel|Starter|Clutch|Centre boss|Spindle|Wrist)/, 'steel'], [/^(Big end|Connecting)/, 'rod'], [/^Piston/, 'piston'], [/^Compression/, 'ring'],
];
const matOf = b => b.kind === 'Badge stroke' ? 'badge_red' : b.kind === 'V diagonal' ? 'badge' : (RULES.find(r => r[0].test(b.kind)) || [, 'brushed'])[1];

// ---------- collect; CAD (x right-hand side, y up, z front, mm) -> car axes (X front, Y up, Z right, metres) ----------
const nodes = {};
for (const b of bodies) {
  if (SKIP.test(b.kind)) continue;
  const n = nodeOf(b), m = matOf(b), P = [], N = [];
  // the big "V8" on the plaque is made of badge strokes too: those sit above the red lettering
  let yMin = 1e9; for (let i = 1; i < b.P.length; i += 3) yMin = Math.min(yMin, b.P[i]);
  const mat = b.kind === 'Badge stroke' && yMin > 204 ? 'badge' : m;
  for (let i = 0; i < b.P.length; i += 3) { P.push(b.P[i + 2] / 1000, b.P[i + 1] / 1000, -b.P[i] / 1000); N.push(b.N[i + 2], b.N[i + 1], -b.N[i]); }
  // simplify each body by itself so small bolts and big castings are treated alike
  const w = weld(P, N, b.I), size = Math.max(...[0, 1, 2].map(c => { let a = 9, z = -9; for (let i = c; i < P.length; i += 3) { a = Math.min(a, P[i]); z = Math.max(z, P[i]); } return z - a; }));
  const e = size < .03 ? .0004 : /Cooling|Intake rib|Starter|Brushed|Crown/.test(b.kind) ? .0006 : .00018;
  const [I] = S.simplifyWithAttributes(w.I, w.P, 3, w.N, 3, [.002, .002, .002], null, 0, e, ['ErrorAbsolute']);
  ((nodes[n] ??= {})[mat] ??= []).push({ P: w.P, N: w.N, I });
}
function weld(P, N, idx) {
  const map = new Map(), p = [], n = [], I = [];
  const r = Array.from(idx, v => { const k = [0, 1, 2].map(c => Math.round(P[3 * v + c] * 1e6)).join() + '|' + [0, 1, 2].map(c => Math.round(N[3 * v + c] * 20)).join(); let j = map.get(k); if (j === undefined) { map.set(k, j = p.length / 3); for (let c = 0; c < 3; c++) { p.push(P[3 * v + c]); n.push(N[3 * v + c]); } } return j; });
  for (let i = 0; i < r.length; i += 3) if (r[i] !== r[i + 1] && r[i + 1] !== r[i + 2] && r[i] !== r[i + 2]) I.push(r[i], r[i + 1], r[i + 2]);
  return { P: new Float32Array(p), N: new Float32Array(n), I: new Uint32Array(I) };
}
// split long triangles of the fixed parts so the baked shadowing has somewhere to live
function split(g, max) {
  const P = [...g.P], N = [...g.N]; let I = [...g.I];
  for (let pass = 0; pass < 5; pass++) {
    const mid = new Map(), next = []; let did = false;
    const len = (a, b) => Math.hypot(P[3 * a] - P[3 * b], P[3 * a + 1] - P[3 * b + 1], P[3 * a + 2] - P[3 * b + 2]);
    const m = (a, b) => { const k = a < b ? a + ',' + b : b + ',' + a; let j = mid.get(k); if (j === undefined) { j = P.length / 3; mid.set(k, j); const n = [0, 1, 2].map(c => N[3 * a + c] + N[3 * b + c]), l = Math.hypot(...n) || 1; for (let c = 0; c < 3; c++) { P.push((P[3 * a + c] + P[3 * b + c]) / 2); N.push(n[c] / l); } } return j; };
    for (let i = 0; i < I.length; i += 3) {
      const t = [I[i], I[i + 1], I[i + 2]], q = [0, 1, 2].map(k => len(t[k], t[(k + 1) % 3]) > max), c = q.filter(Boolean).length;
      if (!c) { next.push(...t); continue; } did = true;
      if (c === 3) { const a = m(t[0], t[1]), b = m(t[1], t[2]), d = m(t[2], t[0]); next.push(t[0], a, d, a, t[1], b, d, b, t[2], a, b, d); continue; }
      const s = c === 1 ? q.indexOf(true) : (q.indexOf(false) + 1) % 3, [A, B, C] = [t[s], t[(s + 1) % 3], t[(s + 2) % 3]], ab = m(A, B);
      if (c === 1) next.push(A, ab, C, ab, B, C); else { const bc = m(B, C); next.push(A, ab, C, ab, bc, C, ab, B, bc); }
    }
    I = next; if (!did) break;
  }
  return { P, N, I };
}
// ---------- baked ambient shadowing: march rays through a 5 mm voxel copy of the engine ----------
const V = .005, O = [-.30, -.22, -.46], D = [140, 125, 186], vox = new Uint8Array(D[0] * D[1] * D[2]);
for (const [n, mats] of Object.entries(nodes)) if (!/rod|piston|^crank/.test(n)) for (const l of Object.values(mats)) for (const g of l) for (let i = 0; i < g.I.length; i += 3) {
  const t = [0, 1, 2].map(k => [0, 1, 2].map(c => g.P[3 * g.I[i + k] + c])), L = Math.max(...[0, 1, 2].map(k => Math.hypot(...t[k].map((v, c) => v - t[(k + 1) % 3][c])))), s = Math.max(1, Math.ceil(L / V * 1.4));
  for (let u = 0; u <= s; u++) for (let v = 0; u + v <= s; v++) { const q = [0, 1, 2].map(c => Math.floor(((t[0][c] * u + t[1][c] * v + t[2][c] * (s - u - v)) / s - O[c]) / V)); if (q.every((x, c) => x >= 0 && x < D[c])) vox[q[0] + D[0] * (q[1] + D[1] * q[2])] = 1; }
}
const RAYS = Array.from({ length: 40 }, (_, i) => { const y = 1 - 2 * (i + .5) / 40, r = Math.sqrt(1 - y * y), a = i * 2.39996; return [r * Math.cos(a), y, r * Math.sin(a)]; });
function ao(p, n) {
  let sum = 0, open = 0;
  for (const d of RAYS) {
    const c = d[0] * n[0] + d[1] * n[1] + d[2] * n[2]; if (c < .12) continue; const w = c * (1.15 + .5 * d[1]); sum += w; let hit = 0;
    for (let k = 1.7 / Math.max(c, .4); k < 24; k += 1) { const q = [0, 1, 2].map(i => Math.floor((p[i] + d[i] * k * V + n[i] * V * .6 - O[i]) / V)); if (!q.every((x, i) => x >= 0 && x < D[i])) break; if (vox[q[0] + D[0] * (q[1] + D[1] * q[2])]) { hit = 1 - k / 34; break; } }
    open += w * (1 - hit);
  }
  return sum ? open / sum : 1;
}
// ---------- write GLB ----------
const r = .038, pinA = [0, 90, 270, 180].map(a => a * Math.PI / 180), pinZ = [-.156, -.052, .052, .156], PIV = { turbo_R: [.2455, 0, .35], turbo_L: [.2455, 0, -.35], pulley_L: [.27, .109, -.114], pulley_R: [.27, .109, .114] };
for (let k = 0; k < 4; k++) for (let b = 0; b < 2; b++) {
  const beta = (b ? 45 : 135) * Math.PI / 180, z = pinZ[k] + (b ? .010 : -.010), c = Math.cos(pinA[k] - beta), s = r * c + Math.sqrt(.134 ** 2 - (r * r) * (1 - c * c));
  PIV['rod_' + (2 * k + b + 1)] = [z, r * Math.sin(pinA[k]), -r * Math.cos(pinA[k])]; PIV['piston_' + (2 * k + b + 1)] = [z, s * Math.sin(beta), -s * Math.cos(beta)];
}
const g = { asset: { version: '2.0', generator: 'rivet23 engine' }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ name: 'engine', children: [] }], meshes: [], materials: [], accessors: [], bufferViews: [], buffers: [] };
const chunks = []; let off = 0; const view = (b, target, stride) => { const pad = (4 - b.length % 4) % 4; chunks.push(b, Buffer.alloc(pad)); g.bufferViews.push({ buffer: 0, byteOffset: off, byteLength: b.length, target, ...(stride && { byteStride: stride }) }); off += b.length + pad; return g.bufferViews.length - 1; };
const mi = {}, mat = n => mi[n] ??= (g.materials.push({ name: n, pbrMetallicRoughness: { baseColorFactor: [...M[n][0], 1], metallicFactor: M[n][1], roughnessFactor: M[n][2] } }), g.materials.length - 1);
const stat = {}; const f32 = a => Buffer.from(new Float32Array(a).buffer);
for (const [name, mats] of Object.entries(nodes)) {
  const pv = PIV[name] || [0, 0, 0], prims = [], fixed = name === 'casing' || name === 'turbos';
  for (const [m, list] of Object.entries(mats)) {
    const P = [], N = [], C = [], U = [], I = [];
    for (const g0 of list) {
      const q = fixed ? shade(split(compact(g0), .03)) : compact(g0), o = P.length / 3;
      for (let i = 0; i < q.P.length; i += 3) {
        const p = q.P.slice(i, i + 3), n = q.N.slice(i, i + 3); P.push(...p.map((v, c) => v - pv[c])); N.push(...n);
        const a = fixed ? q.A[i / 3] : 1; let t = [a, a, a];
        if (m === 'header') { const h = Math.max(0, Math.min(1, (p[1] + .03) / .13)); t = [a * (1 - .35 * h), a * (1 - .12 * h), Math.min(1, a * (1 + .25 * h))]; } // heat tint: straw to blue towards the head
        C.push(...t.map(v => Math.round(Math.min(1, v) * 255)), 255);
        const ax = n.map(Math.abs), k = ax.indexOf(Math.max(...ax)); U.push(...[0, 1, 2].filter(c => c !== k).map(c => p[c] * 10));
      }
      for (const v of q.I) I.push(v + o);
    }
    const n = P.length / 3, lo = [9, 9, 9], hi = [-9, -9, -9]; const pb = new Float32Array(P); pb.forEach((v, i) => { lo[i % 3] = Math.min(lo[i % 3], v); hi[i % 3] = Math.max(hi[i % 3], v); });
    const A = g.accessors.length, big = n > 65535;
    g.accessors.push({ bufferView: view(f32(P), 34962, 12), componentType: 5126, count: n, type: 'VEC3', min: lo, max: hi }, { bufferView: view(f32(N), 34962, 12), componentType: 5126, count: n, type: 'VEC3' }, { bufferView: view(f32(U), 34962, 8), componentType: 5126, count: n, type: 'VEC2' }, { bufferView: view(Buffer.from(C), 34962, 4), componentType: 5121, normalized: true, count: n, type: 'VEC4' }, { bufferView: view(Buffer.from((big ? Uint32Array : Uint16Array).from(I).buffer), 34963), componentType: big ? 5125 : 5123, count: I.length, type: 'SCALAR' });
    prims.push({ attributes: { POSITION: A, NORMAL: A + 1, TEXCOORD_0: A + 2, ...(fixed && { COLOR_0: A + 3 }) }, indices: A + 4, material: mat(m) }); stat[name] = (stat[name] || 0) + I.length / 3;
  }
  g.meshes.push({ name, primitives: prims }); g.nodes[0].children.push(g.nodes.length); g.nodes.push({ name, mesh: g.meshes.length - 1, translation: pv });
}
// bake, then drop every triangle that neither shape nor shadow needs
function shade(q) {
  const n = q.P.length / 3, A = new Float32Array(n), at = new Float32Array(n * 4);
  for (let i = 0; i < n; i++) { A[i] = Math.pow(ao(q.P.slice(3 * i, 3 * i + 3), q.N.slice(3 * i, 3 * i + 3)), 1.25) * .92 + .08; at.set([q.N[3 * i], q.N[3 * i + 1], q.N[3 * i + 2], A[i]], 4 * i); }
  const [I] = S.simplifyWithAttributes(new Uint32Array(q.I), new Float32Array(q.P), 3, at, 4, [.002, .002, .002, .006], null, 0, .0004, ['ErrorAbsolute']);
  const c = compact({ ...q, I }), used = [...new Set(I)]; return { ...c, A: used.map(v => A[v]) };
}
function compact(q) { const m = new Map(), P = [], N = [], I = []; for (const v of q.I) { let j = m.get(v); if (j === undefined) { m.set(v, j = P.length / 3); P.push(q.P[3 * v], q.P[3 * v + 1], q.P[3 * v + 2]); N.push(q.N[3 * v], q.N[3 * v + 1], q.N[3 * v + 2]); } I.push(j); } return { P, N, I }; }
g.buffers = [{ byteLength: off }]; let js = Buffer.from(JSON.stringify(g)); js = Buffer.concat([js, Buffer.alloc((4 - js.length % 4) % 4, 32)]);
const h = Buffer.alloc(20); h.write('glTF'); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + js.length + off, 8); h.writeUInt32LE(js.length, 12); h.write('JSON', 16); const bh = Buffer.alloc(8); bh.writeUInt32LE(off, 0); bh.write('BIN\0', 4);
fs.writeFileSync(out, Buffer.concat([h, js, bh, ...chunks])); console.log('triangles', Object.values(stat).reduce((a, b) => a + b), 'MB', (off / 1e6).toFixed(1), 'draws', g.accessors.length / 5, JSON.stringify(stat));
