// The twin-turbo V8: true crank, rod and piston movement, camshafts and valves timed to the
// firing order, belt, pulleys and turbos. models/engine.glb holds the CAD parts; the camshafts,
// valves, belt and turbo blades are built here because the CAD does not have them (or only roughly).
// Axes: X = front, Y = up, Z = right. The crankshaft turns about the X axis through the origin.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const { sin, cos, PI } = Math;
const deg = PI / 180;
const CRANK = 0.038;  // crank throw
const ROD = 0.134;    // rod length, centre to centre

// Two cylinders share each crankpin, one per bank. `fires` is the crank angle of a cylinder's power stroke
// in the 720 degree cycle: one firing every 90 degrees, in an uneven left/right order.
const PIN_ANGLE = [0, 90, 270, 180];
const cylinders = [];
for (let i = 0; i < 8; i++) {
  const throwNo = i >> 1, left = i % 2 === 1;
  const bank = left ? 45 : 135; // direction of the bore, measured in the engine's own front view
  const topDead = ((PIN_ANGLE[throwNo] - bank) % 360 + 360) % 360;
  cylinders.push({ pin: PIN_ANGLE[throwNo] * deg, bank: bank * deg, left, topDead, x: [-0.156, -0.052, 0.052, 0.156][throwNo] + (left ? 0.010 : -0.010) });
}
// Firing slots 45, 135, 225, 315 go right, left, left, right; the other cylinder of each pair fires one turn later.
const FIRST_BANK_LEFT = { 45: false, 135: true, 225: true, 315: false };
for (const c of cylinders) c.fires = c.left === FIRST_BANK_LEFT[c.topDead] ? c.topDead : c.topDead + 360;

// Valve lift 0..1 at `a` degrees after the power stroke starts.
const EXHAUST_PEAK = 250, INTAKE_PEAK = 470, DURATION = 260;
const wrap = (a) => ((a + 360) % 720 + 720) % 720 - 360; // to -360..360
const lift = (a, peak) => { const d = Math.abs(wrap(a - peak)); return d < DURATION / 2 ? cos(d / DURATION * PI) ** 2 : 0; };

export function createEngine(root) {
  const nodes = {};
  const materials = {};
  root.traverse((o) => { if (o.name) nodes[o.name] = o; });
  root.traverse((o) => {
    if (o.isMesh) (materials[o.material.name] ??= new Set()).add(o.material);
  });
  const each = (name, fn) => { for (const m of materials[name] ?? []) fn(m); };
  dressMaterials(each);

  const inside = new THREE.Group(); // everything that is only drawn in the see-inside view
  for (const name of Object.keys(nodes)) if (/^(crank|liners|rod_|piston_)/.test(name)) inside.add(nodes[name]);
  const valvetrain = makeValvetrain();
  const sparks = makeSparks();
  inside.add(valvetrain.group, sparks);
  inside.visible = false;
  root.add(inside);

  const belt = makeBelt();
  root.add(belt);
  const turbos = [nodes.turbo_L, nodes.turbo_R].map(addBlades);

  let angle = 0;      // crank angle in degrees, 0..720
  let spool = 0;      // turbo speed 0..1, lags behind the throttle
  let heat = 0;       // exhaust heat 0..1
  const m4 = new THREE.Matrix4(), colour = new THREE.Color();

  function pose() {
    const turn = -angle * deg; // clockwise seen from the front, like a real engine
    for (const n of ['crank', 'flywheel', 'pulley_crank', 'pulley_L', 'pulley_R']) nodes[n].rotation.x = turn;
    if (!inside.visible) return;
    cylinders.forEach((c, i) => {
      const p = c.pin + turn;
      const py = CRANK * sin(p), pz = -CRANK * cos(p);                       // crankpin
      const off = CRANK * sin(p - c.bank);
      const s = CRANK * cos(p - c.bank) + Math.sqrt(ROD * ROD - off * off);  // wrist pin, along the bore
      const wy = s * sin(c.bank), wz = -s * cos(c.bank);
      nodes[`piston_${i + 1}`].position.set(c.x, wy, wz);
      const rod = nodes[`rod_${i + 1}`];
      rod.position.set(c.x, py, pz);
      const lean = Math.atan2(wz - pz, wy - py);
      rod.rotation.x = lean - (rod.userData.lean ??= restLean(c));
      // burn: bright just after the spark, gone by a third of the way down
      const after = wrap(angle - c.fires);
      const glow = running && after > -8 && after < 110 ? (1 - Math.max(0, after) / 110) ** 2 : 0;
      const crown = s + 0.0246, gap = Math.max(0.002, 0.209 - crown);
      m4.makeRotationX(c.left ? -45 * deg : 45 * deg);
      m4.scale(new THREE.Vector3(1, gap, 1));
      m4.setPosition(c.x, (crown + gap / 2) * sin(c.bank), -(crown + gap / 2) * cos(c.bank));
      sparks.setMatrixAt(i, m4);
      sparks.setColorAt(i, colour.setRGB(1.0 * glow, 0.42 * glow, 0.12 * glow));
    });
    sparks.instanceMatrix.needsUpdate = true;
    sparks.instanceColor.needsUpdate = true;
    valvetrain.pose(angle);
  }

  let running = false;
  function update(dt, rpm, load) {
    running = rpm > 400;
    // Slow motion: at true speed the crank turns up to twice per screen frame, which looks frozen.
    const revs = rpm > 1 ? 4.2 * Math.pow(rpm / 7200, 0.65) : 0;
    const step = revs * 360 * dt;
    angle = (angle + step) % 720;
    if (step > 0) belt.material.map.offset.x += step * deg * 0.0505 / BELT_TILE;
    const boost = Math.min(1, rpm / 6500) * (0.25 + 0.75 * load);
    spool += (boost - spool) * Math.min(1, dt * (boost > spool ? 2.2 : 0.7));
    for (const t of turbos) t.spin(dt, spool);
    heat += (load * Math.min(1, rpm / 5000) - heat) * Math.min(1, dt * (load > 0.3 ? 0.55 : 0.22));
    each('iron', (m) => { m.emissiveIntensity = heat * heat * 0.75; });
    each('header', (m) => { m.emissiveIntensity = heat * heat * 0.16; });
    if (step > 0 || dirty) pose();
    dirty = false;
  }

  let dirty = true;
  // Each see-through part keeps a solid and a glass material and swaps between them:
  // changing one material back and forth would make the graphics card rebuild it every time.
  const swaps = [];
  for (const name of ['casing', 'liners', 'turbos']) nodes[name].traverse((o) => {
    if (!o.isMesh || (name === 'turbos' && o.material.name !== 'pipe')) return; // of the turbo parts only the big pipes block the view
    const glass = o.material.clone();
    Object.assign(glass, { transparent: true, opacity: 0.09, depthWrite: false });
    swaps.push({ mesh: o, solid: o.material, glass });
  });
  function setInside(on) {
    inside.visible = on;
    for (const w of swaps) w.mesh.material = on ? w.glass : w.solid;
    dirty = true;
  }
  pose();
  return { root, update, setInside, cylinders, nodes, get angle() { return angle; }, set angle(a) { angle = a; dirty = true; } };
}

function restLean(c) {
  const off = CRANK * sin(c.pin - c.bank), s = CRANK * cos(c.pin - c.bank) + Math.sqrt(ROD * ROD - off * off);
  return Math.atan2(-s * cos(c.bank) + CRANK * cos(c.pin), s * sin(c.bank) - CRANK * sin(c.pin));
}

// ---- surfaces ----
function noiseTexture(size, passes, repeat) { // tileable grey noise, used as fine surface relief
  const v = new Float32Array(size * size);
  for (const [cells, weight] of passes) {
    const g = Float32Array.from({ length: cells * cells }, Math.random);
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
      const fx = x / size * cells, fy = y / size * cells, x0 = fx | 0, y0 = fy | 0, x1 = (x0 + 1) % cells, y1 = (y0 + 1) % cells;
      const u = fx - x0, w = fy - y0;
      v[y * size + x] += weight * ((g[y0 * cells + x0] * (1 - u) + g[y0 * cells + x1] * u) * (1 - w) + (g[y1 * cells + x0] * (1 - u) + g[y1 * cells + x1] * u) * w);
    }
  }
  const data = new Uint8Array(size * size * 4);
  v.forEach((n, i) => { data.fill(Math.max(0, Math.min(255, n * 255)), i * 4, i * 4 + 3); data[i * 4 + 3] = 255; });
  const t = new THREE.DataTexture(data, size, size);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.setScalar(repeat);
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return t;
}

function dressMaterials(each) {
  const cast = noiseTexture(256, [[128, 0.7], [64, 0.3]], 3);                // sand-cast metal
  const crinkle = noiseTexture(256, [[64, 0.75], [128, 0.25]], 2.5);         // wrinkle-finish paint
  const patchy = noiseTexture(128, [[4, 0.4], [12, 0.35], [40, 0.25]], 0.7); // uneven wear and heat staining
  const glow = noiseTexture(128, [[3, 0.75], [9, 0.25]], 1.1);               // hot spots
  const relief = (name, map, scale) => each(name, (m) => { m.bumpMap = map; m.bumpScale = scale; });
  relief('block', cast, 0.9); relief('head', cast, 0.5); relief('sump', cast, 0.9); relief('volute', cast, 0.35);
  relief('iron', cast, 1.3); relief('runner', cast, 0.6); relief('cover', crinkle, 1.1); relief('plastic', crinkle, 0.5);
  for (const n of ['block', 'head', 'iron', 'header', 'pipe', 'volute', 'sump']) each(n, (m) => { m.roughnessMap = patchy; m.roughness = Math.min(1, m.roughness * 1.7); });
  for (const n of ['iron', 'header']) each(n, (m) => { m.emissive.setRGB(1, 0.055, 0.004); m.emissiveMap = glow; m.emissiveIntensity = 0; });
}

// ---- belt: one loop round the crank and both accessory pulleys ----
const BELT_TILE = 0.06;
function makeBelt() {
  const R = 0.0505, T = 0.004, X0 = 0.258, X1 = 0.281;
  const centres = [[0, 0], [0.109, 0.114], [0.109, -0.114]]; // y, z
  const path = []; // y, z, outward y, outward z, distance
  let dist = 0;
  const add = (y, z, ny, nz) => { const l = path.at(-1); if (l) dist += Math.hypot(y - l[0], z - l[1]); path.push([y, z, ny, nz, dist]); };
  const normal = (a, b) => { const dy = b[0] - a[0], dz = b[1] - a[1], l = Math.hypot(dy, dz); return Math.atan2(-dy / l, dz / l); }; // angle of (y=cos.., z=sin..)
  for (let i = 0; i < 3; i++) {
    const p = centres[(i + 2) % 3], c = centres[i], n = centres[(i + 1) % 3];
    let a0 = normal(p, c), a1 = normal(c, n);
    // pick the outward side: away from the middle of the triangle
    const out = (a, q) => { const y = cos(a), z = sin(a); return (q[0] - 0.0727) * y + q[1] * z > 0 ? a : a + PI; };
    const mid = (s, e) => [(s[0] + e[0]) / 2, (s[1] + e[1]) / 2];
    a0 = out(a0, mid(p, c)); a1 = out(a1, mid(c, n));
    let d = a1 - a0; while (d > PI) d -= 2 * PI; while (d < -PI) d += 2 * PI;
    for (let k = 0; k <= 16; k++) { const a = a0 + d * k / 16; add(c[0] + R * cos(a), c[1] + R * sin(a), cos(a), sin(a)); }
  }
  add(path[0][0], path[0][1], path[0][2], path[0][3]);
  const tiles = Math.round(dist / BELT_TILE), P = [], N = [], U = [], I = [];
  const strip = (point, nrm, vs) => {
    const o = P.length / 3;
    for (const q of path) for (let e = 0; e < 2; e++) { P.push(...point(q, e)); N.push(...nrm(q)); U.push(q[4] / dist * tiles, vs[e]); }
    for (let k = 0; k < path.length - 1; k++) { const a = o + 2 * k; I.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
  };
  strip((q, e) => [e ? X1 : X0, q[0] + q[2] * T, q[1] + q[3] * T], (q) => [0, q[2], q[3]], [0, 0.8]);      // back of the belt
  strip((q, e) => [X1, q[0] + q[2] * (e ? 0 : T), q[1] + q[3] * (e ? 0 : T)], () => [1, 0, 0], [0.8, 1]);   // front edge
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2));
  g.setIndex(I);
  const cv = document.createElement('canvas'); cv.width = 256; cv.height = 64;
  const c = cv.getContext('2d');
  c.fillStyle = '#161617'; c.fillRect(0, 0, 256, 64);
  for (let i = 0; i < 16; i++) { c.fillStyle = i % 2 ? '#101011' : '#222224'; c.fillRect(i * 16, 0, 16, 64); }
  c.fillStyle = '#b9bcc2'; c.fillRect(20, 24, 46, 5); c.fillRect(74, 24, 14, 5); // printed marking, shows the belt moving
  const map = new THREE.CanvasTexture(cv);
  map.wrapS = THREE.RepeatWrapping; map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 4;
  const belt = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ map, roughness: 0.75, side: THREE.DoubleSide }));
  belt.name = 'belt';
  return belt;
}

// ---- the rest of the engine bay: radiator, fans, hoses, wiring, battery, coolant tank ----
// Positions are measured from the crankshaft centre, like everything else here.
export function createBay() {
  const group = new THREE.Group();
  const mat = (color, metalness, roughness, more) => new THREE.MeshStandardMaterial({ color, metalness, roughness, ...more });
  const plastic = mat(0x18191b, 0, 0.55), rubber = mat(0x101011, 0, 0.7), alu = mat(0xa9adb5, 1, 0.38), clamp = mat(0xd0d3d8, 1, 0.25);
  const brass = mat(0xb08a3c, 1, 0.35), tank = mat(0xd9d6c4, 0, 0.45, { transparent: true, opacity: 0.85 }), red = mat(0xa01212, 0, 0.5), label = mat(0x6d7178, 0, 0.6);
  const add = (geo, m, x, y, z, parent = group) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); parent.add(o); return o; };
  const box = (x, y, z) => new THREE.BoxGeometry(x, y, z);
  const tube = (points, r, m, seg = 48) => add(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)), false, 'centripetal'), seg, r, 12), m, 0, 0, 0);
  const ring = (at, dir, r) => { const o = add(new THREE.CylinderGeometry(r, r, 0.010, 24), clamp, ...at); o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(...dir).normalize()); };

  // radiator: finned core between two end tanks, with a shroud and two fans on the engine side
  const cv = document.createElement('canvas'); cv.width = 64; cv.height = 64;
  const c = cv.getContext('2d'); c.fillStyle = '#2b2d31'; c.fillRect(0, 0, 64, 64);
  c.strokeStyle = '#7d828b'; c.lineWidth = 3;
  for (let x = -8; x < 72; x += 16) { c.beginPath(); for (let y = 0; y <= 48; y += 8) c.lineTo(x + (y / 8 % 2) * 8, y); c.stroke(); }
  c.fillStyle = '#90959e'; c.fillRect(0, 50, 64, 12);
  const fins = new THREE.CanvasTexture(cv); fins.wrapS = fins.wrapT = THREE.RepeatWrapping; fins.repeat.set(24, 16); fins.colorSpace = THREE.SRGBColorSpace; fins.anisotropy = 4;
  add(box(0.035, 0.34, 0.66), mat(0xffffff, 0.7, 0.45, { map: fins }), 0.475, 0.0, 0);
  for (const s of [-1, 1]) add(box(0.05, 0.36, 0.045), plastic, 0.475, 0.0, s * 0.35);
  add(box(0.05, 0.025, 0.74), plastic, 0.475, 0.185, 0);
  const cap = add(new THREE.CylinderGeometry(0.022, 0.022, 0.014, 24), alu, 0.475, 0.205, 0.27); cap.name = 'radiator_cap';
  const fans = [];
  for (const s of [-1, 1]) {
    add(new THREE.TorusGeometry(0.142, 0.010, 8, 48).rotateY(PI / 2), plastic, 0.435, 0, s * 0.165);
    for (let k = 0; k < 3; k++) add(box(0.006, 0.284, 0.009), plastic, 0.452, 0, s * 0.165).rotation.x = k * PI / 3;
    const fan = new THREE.Group(); fan.position.set(0.432, 0, s * 0.165); group.add(fan);
    add(new THREE.CylinderGeometry(0.034, 0.038, 0.026, 24).rotateZ(PI / 2), plastic, 0, 0, 0, fan);
    const blade = new THREE.PlaneGeometry(0.052, 0.104, 1, 6), p = blade.attributes.position;
    for (let i = 0; i < p.count; i++) { const t = p.getY(i) / 0.104 + 0.5, w = p.getX(i), a = 0.75 - 0.35 * t; p.setXYZ(i, w * sin(a), p.getY(i) + 0.082, w * cos(a) + 0.018 * t * t); }
    blade.computeVertexNormals();
    const bladeMat = mat(0x202226, 0, 0.5, { side: THREE.DoubleSide });
    for (let k = 0; k < 7; k++) add(blade, bladeMat, 0, 0, 0, fan).rotation.x = k * 2 * PI / 7;
    fans.push(fan);
  }
  // coolant hoses, clamped at both ends
  tube([[0.245, 0.135, 0.055], [0.33, 0.150, 0.10], [0.39, 0.165, 0.22], [0.462, 0.150, 0.335]], 0.018, rubber);
  tube([[0.235, -0.045, -0.085], [0.32, -0.090, -0.13], [0.39, -0.130, -0.25], [0.462, -0.130, -0.335]], 0.020, rubber);
  ring([0.262, 0.1385, 0.062], [0.085, 0.015, 0.045], 0.0195); ring([0.440, 0.157, 0.300], [0.07, -0.015, 0.11], 0.0195); ring([0.252, -0.052, -0.092], [0.085, -0.045, -0.045], 0.0215);

  // ignition wiring: a loom along each cam cover with a plug and lead for every coil
  for (const c0 of cylinders) {
    const s = c0.left ? -1 : 1, slot = Math.floor((c0.x + 0.2) / 0.104), x = -0.166 + slot * 0.104 + (c0.left ? 0.020 : 0);
    const at = (u, v) => [u * sin(PI / 4) + v * 0.7071, s * (u * 0.7071 - v * 0.7071)]; // up the bore, and in towards the valley
    const p = (dx, u, v) => { const [y, z] = at(u, v); return [x + dx, y, z]; };
    tube([p(0.017, 0.337, 0), p(0.026, 0.345, 0.012), p(0.030, 0.338, 0.030), p(0.034, 0.327, 0.041)], 0.0032, rubber, 14);
    const plug = add(box(0.014, 0.012, 0.018), plastic, ...p(0.013, 0.338, 0)); plug.rotation.x = s * PI / 4;
    if (slot === 0) tube([p(-0.055, 0.300, 0.060), p(-0.030, 0.325, 0.043), p(0.05, 0.327, 0.041), p(0.18, 0.327, 0.041), p(0.350, 0.327, 0.041)], 0.0062, rubber, 40);
  }
  // oil filler cap on the left cam cover's front end
  { const o = add(new THREE.CylinderGeometry(0.019, 0.021, 0.016, 10), plastic, 0.196, 0.231, -0.231); o.rotation.x = -PI / 4; }

  // battery and coolant tank against the firewall
  const bat = new THREE.Group(); bat.position.set(-0.185, 0.13, 0.50); group.add(bat);
  add(box(0.17, 0.17, 0.20), plastic, 0, 0, 0, bat); add(box(0.15, 0.30, 0.17), rubber, 0, -0.235, 0, bat); add(box(0.174, 0.028, 0.204), mat(0x232529, 0, 0.5), 0, 0.09, 0, bat); add(box(0.002, 0.07, 0.13), label, 0.087, 0, 0, bat);
  for (const s of [-1, 1]) { add(new THREE.CylinderGeometry(0.010, 0.010, 0.022, 16), brass, 0.045, 0.114, s * 0.068, bat); add(box(0.034, 0.016, 0.034), s > 0 ? red : plastic, 0.045, 0.122, s * 0.068, bat); }
  tube([[-0.14, 0.252, 0.568], [-0.12, 0.30, 0.52], [-0.20, 0.29, 0.40], [-0.268, 0.20, 0.30]], 0.007, red);
  tube([[-0.14, 0.252, 0.432], [-0.10, 0.28, 0.40], [-0.17, 0.24, 0.32], [-0.268, 0.12, 0.24]], 0.007, rubber);
  add(new THREE.CapsuleGeometry(0.062, 0.07, 6, 24), tank, -0.17, 0.17, -0.50); add(new THREE.CylinderGeometry(0.026, 0.026, 0.024, 12), plastic, -0.17, 0.268, -0.50);
  tube([[-0.13, 0.11, -0.46], [-0.06, 0.10, -0.40], [-0.10, 0.06, -0.30], [-0.16, 0.05, -0.21]], 0.010, rubber);

  for (const f of fans) mergeByMaterial(f);
  mergeByMaterial(group, fans);

  let speed = 0;
  return { group, update(dt, on) { speed += ((on ? 3.4 : 0) - speed) * Math.min(1, dt * 1.2); if (speed > 0.01) for (const f of fans) f.rotation.x -= speed * 2 * PI * dt; } };
}

// Joins all the fixed pieces that share a material into one mesh: far fewer things to draw.
function mergeByMaterial(group, keep = []) {
  group.updateMatrixWorld(true);
  const home = group.matrixWorld.clone().invert(), byMat = new Map();
  const collect = (o) => {
    if (keep.includes(o)) return;
    if (o.isMesh) {
      if (!byMat.has(o.material)) byMat.set(o.material, []);
      byMat.get(o.material).push(o.geometry.clone().applyMatrix4(home.clone().multiply(o.matrixWorld)));
    }
    o.children.forEach(collect);
  };
  collect(group);
  group.clear();
  for (const [material, list] of byMat) group.add(new THREE.Mesh(mergeGeometries(list), material));
  if (keep.length) group.add(...keep);
}

// ---- turbo compressor wheels ----
function addBlades(node) {
  const P = [], I = [];
  for (let b = 0; b < 12; b++) {
    const short = b % 2, o = P.length / 3, A = 8, B = 4;
    for (let i = 0; i <= A; i++) for (let j = 0; j <= B; j++) {
      const t = (short ? 0.35 : 0) + (short ? 0.65 : 1) * i / A;     // 0 = nose, 1 = back plate
      const hub = 0.0065 + 0.010 * t * t, tip = 0.0305 + 0.0005 * t;
      const r = hub + (tip - hub) * j / B, a = b * 30 * deg - 1.05 * (1 - t) ** 1.6 * (0.55 + 0.45 * j / B);
      P.push(0.0125 - 0.0275 * t, r * cos(a), r * sin(a));
      if (i < A && j < B) { const q = o + i * (B + 1) + j; I.push(q, q + 1, q + B + 1, q + 1, q + B + 2, q + B + 1); }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  g.setIndex(I); g.computeVertexNormals();
  const metal = new THREE.MeshStandardMaterial({ color: 0xc9ccd2, metalness: 1, roughness: 0.25, side: THREE.DoubleSide });
  node.add(new THREE.Mesh(g, metal));
  // at speed the blades smear into a shimmering disc
  const cv = document.createElement('canvas'); cv.width = cv.height = 128;
  const c = cv.getContext('2d');
  for (let i = 0; i < 48; i++) { c.fillStyle = `rgba(205,210,220,${0.25 + 0.4 * Math.random()})`; c.beginPath(); c.moveTo(64, 64); c.arc(64, 64, 62, i * PI / 24, (i + 0.7) * PI / 24); c.fill(); }
  const disc = new THREE.Mesh(new THREE.CircleGeometry(0.0305, 40), new THREE.MeshStandardMaterial({ map: new THREE.CanvasTexture(cv), transparent: true, opacity: 0, depthWrite: false, metalness: 0.8, roughness: 0.4 }));
  disc.rotation.y = PI / 2; disc.position.x = 0.0128; disc.visible = false;
  node.parent.add(disc); disc.position.add(node.position);
  return {
    spin(dt, s) {
      node.rotation.x -= Math.min(4.5, s * 14) * 2 * PI * dt; // capped: any faster looks frozen on a screen
      disc.rotation.z += s * 2.1 * dt * 2 * PI;
      disc.material.opacity = Math.max(0, Math.min(0.55, (s - 0.12) * 1.6));
      disc.visible = disc.material.opacity > 0.01;
    },
  };
}

// ---- camshafts, valves and springs (four cams, 32 valves) ----
const VALVE_SEAT = 0.210, VALVE_TIP = 0.276, CAM_BASE = 0.013, LIFT = 0.009, CAM_SIDE = 0.022, VALVE_GAP = 0.0165;
function makeValvetrain() {
  const group = new THREE.Group();
  const steel = new THREE.MeshStandardMaterial({ color: 0xb9bdc6, metalness: 1, roughness: 0.28 });
  const spring = new THREE.MeshStandardMaterial({ color: 0x3f6fae, metalness: 0.8, roughness: 0.35 });
  const lobe = () => {
    const g = new THREE.CylinderGeometry(1, 1, 0.013, 48), p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), z = p.getZ(i); if (Math.hypot(x, z) < 0.5) continue;
      const a = Math.atan2(z, x), h = Math.abs(a) < 65 * deg ? cos(a / (65 * deg) * PI / 2) ** 2 : 0, r = CAM_BASE + LIFT * h;
      p.setX(i, cos(a) * r); p.setZ(i, sin(a) * r);
    }
    g.computeVertexNormals();
    return g.rotateZ(PI / 2); // axis along X, nose pointing up (+Y)
  };
  const cams = [], valves = [];
  for (const left of [false, true]) {
    const bank = new THREE.Group();
    bank.rotation.x = left ? -45 * deg : 45 * deg; // local Y runs along the bores
    group.add(bank);
    const mine = cylinders.filter((c) => c.left === left);
    for (const intake of [true, false]) {
      const z = (intake === left ? 1 : -1) * CAM_SIDE, peak = intake ? INTAKE_PEAK : EXHAUST_PEAK;
      const mid = left ? 0.010 : -0.010;
      const bits = [new THREE.CylinderGeometry(0.0085, 0.0085, 0.40, 24).rotateZ(PI / 2).translate(mid, 0, 0),
        new THREE.CylinderGeometry(0.019, 0.019, 0.008, 28).rotateZ(PI / 2).translate(mid + 0.196, 0, 0)];
      for (const c of mine) for (const side of [-1, 1]) {
        bits.push(lobe().rotateX(PI + (c.fires + peak) / 2 * deg).translate(c.x + side * VALVE_GAP, 0, 0));
        valves.push({ bank: bank.rotation.x, x: c.x + side * VALVE_GAP, z, c, peak });
      }
      const cam = new THREE.Mesh(mergeGeometries(bits), steel);
      cam.position.set(0, VALVE_TIP + CAM_BASE, z);
      bank.add(cam); cams.push(cam);
    }
  }
  const valveGeo = mergeGeometries([
    new THREE.CylinderGeometry(0.0028, 0.0028, VALVE_TIP - VALVE_SEAT, 10).translate(0, (VALVE_TIP + VALVE_SEAT) / 2, 0),
    new THREE.CylinderGeometry(0.0035, 0.0133, 0.008, 24).translate(0, VALVE_SEAT + 0.005, 0),
    new THREE.CylinderGeometry(0.0095, 0.0095, 0.003, 20).translate(0, VALVE_TIP - 0.0015, 0)]);
  const coil = new THREE.Curve();
  coil.getPoint = (t, v = new THREE.Vector3()) => v.set(0.0078 * cos(t * 5 * 2 * PI), t, 0.0078 * sin(t * 5 * 2 * PI));
  const springGeo = new THREE.TubeGeometry(coil, 60, 0.0012, 5);
  { // the coil is one unit tall and gets squashed to length, so make its wire flat enough to survive that
    const p = springGeo.attributes.position;
    for (let i = 0; i < p.count; i++) { const t = Math.floor(i / 6) / 60; p.setY(i, t + (p.getY(i) - t) * 30); }
  }
  const V = new THREE.InstancedMesh(valveGeo, steel, valves.length), S = new THREE.InstancedMesh(springGeo, spring, valves.length);
  V.frustumCulled = S.frustumCulled = false;
  group.add(V, S);
  const rot = new THREE.Matrix4(), m = new THREE.Matrix4();
  return {
    group,
    pose(angle) {
      for (const cam of cams) cam.rotation.x = -angle / 2 * deg; // cams turn at half crank speed
      valves.forEach((v, i) => {
        const open = LIFT * lift(angle - v.c.fires, v.peak);
        rot.makeRotationX(v.bank);
        V.setMatrixAt(i, m.copy(rot).multiply(new THREE.Matrix4().makeTranslation(v.x, -open, v.z)));
        const foot = 0.238, len = VALVE_TIP - 0.003 - open - foot;
        S.setMatrixAt(i, m.copy(rot).multiply(new THREE.Matrix4().makeTranslation(v.x, foot, v.z)).scale(new THREE.Vector3(1, len, 1)));
      });
      V.instanceMatrix.needsUpdate = S.instanceMatrix.needsUpdate = true;
    },
  };
}

function makeSparks() { // burning gas above each piston
  const s = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.038, 0.038, 1, 28), new THREE.MeshBasicMaterial({ blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, toneMapped: false }), 8);
  for (let i = 0; i < 8; i++) s.setColorAt(i, new THREE.Color(0, 0, 0));
  s.frustumCulled = false;
  return s;
}
