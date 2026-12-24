// Rivet 23: click the doors, bonnet and boot, start the engine and rev it.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createEngine, createBay } from './engine.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const $ = (id) => document.getElementById(id);
const msg = $('msg');

// ---- scene ----
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.prepend(renderer.domElement);
const canvas = renderer.domElement;

const scene = new THREE.Scene();
scene.environmentIntensity = 0.7;
scene.background = new THREE.Color(0x2b2e35);
scene.fog = new THREE.Fog(0x2b2e35, 14, 30); // hides the edge of the floor
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.02).texture; // reflections

const camera = new THREE.PerspectiveCamera(35, 1, 0.05, 100);
camera.position.set(5.4, 1.9, -4.4);
const controls = new OrbitControls(camera, canvas);
controls.target.set(0, 0.6, 0);
controls.enableDamping = true;
controls.minDistance = 1;
controls.maxDistance = 14;
controls.maxPolarAngle = Math.PI / 2 - 0.02;

const sun = new THREE.DirectionalLight(0xffffff, 2);
sun.position.set(3, 6, -4);
scene.add(sun);

const floor = new THREE.Mesh(new THREE.CircleGeometry(30, 64), new THREE.MeshStandardMaterial({ color: 0x1d2025, roughness: 0.9, envMapIntensity: 0.5 }));
floor.rotation.x = -Math.PI / 2;
const shadow = makeSoftShadow();
scene.add(floor, shadow);

// Painted once onto a flat square, so it costs nothing per frame.
function makeSoftShadow() {
  const cv = document.createElement('canvas');
  cv.width = 256; cv.height = 128;
  const g = cv.getContext('2d');
  g.scale(2, 1);
  const grad = g.createRadialGradient(64, 64, 18, 64, 64, 64);
  grad.addColorStop(0, 'rgba(0,0,0,.85)');
  grad.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry(6, 3),
    new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(cv), transparent: true, depthWrite: false }),
  );
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.y = 0.004;
  return mesh;
}

// ---- the car ----
export const parts = {};             // every movable piece by name: parts.door_L, parts.bonnet ...
const materials = {};                // by name, for switching lamps
const body = new THREE.Group();      // everything that shakes with the engine (not the wheels)
const car = new THREE.Group();
car.add(body);
scene.add(car);

const loader = new GLTFLoader();
let engine = null, bay = null; // see engine.js
Promise.all([loader.loadAsync('models/m2.glb'), loader.loadAsync('models/engine.glb')]).then(([{ scene: model }, { scene: engineModel }]) => {
  for (const part of [...model.children]) {
    parts[part.name] = part;
    (part.name.startsWith('wheel_') ? car : body).add(part);
    part.traverse((o) => {
      if (!o.isMesh) return;
      materials[o.material.name] = o.material;
      if (o.material.transparent) o.material.depthWrite = false;
    });
  }
  parts.engine = engineModel.getObjectByName('engine');
  parts.engine.position.set(1.225, 0.45, 0); // crankshaft centre
  body.add(parts.engine);
  engine = createEngine(parts.engine);
  bay = createBay();
  bay.group.position.copy(parts.engine.position);
  parts.body.add(bay.group);
  setLamps(false);
  setQuality(quality);
  // Draw every view once behind the loading message, so nothing stalls the first time it is shown.
  engine.setInside(true);
  renderer.render(scene, camera);
  engine.setInside(false);
  renderer.render(scene, camera);
  updateHint();
  $('ui').hidden = false;
  window.car = { parts, panels, engine, setView, scene, camera, controls, renderer }; // handy in the browser console
}).catch((e) => {
  msg.textContent = 'The car did not load. Open this folder through a local server (see README).';
  console.error(e);
});

function setLamps(on) {
  materials.headlight_drl.emissiveIntensity = on ? 3 : 0;
  materials.headlight_main.emissiveIntensity = on ? 0.6 : 0;
  materials.taillight_tail.emissiveIntensity = on ? 1.2 : 0;
}

// ---- doors, bonnet and boot ----
const OPEN_SECONDS = 0.8;
const panels = {
  door_L: { axis: 'y', angle: -1.0 },
  door_R: { axis: 'y', angle: 1.0 },
  bonnet: { axis: 'z', angle: 0.9 },
  boot: { axis: 'z', angle: -0.8 },
};
for (const p of Object.values(panels)) Object.assign(p, { open: false, from: 0, t: 1 });

function togglePanel(name) {
  const p = panels[name];
  p.open = !p.open;
  p.from = parts[name].rotation[p.axis]; // start from here, so it can be reversed halfway
  p.t = 0;
  document.querySelector(`[data-part="${name}"]`).setAttribute('aria-pressed', p.open);
}

function updatePanels(dt) {
  for (const [name, p] of Object.entries(panels)) {
    if (p.t >= 1) continue;
    p.t = Math.min(1, p.t + dt / OPEN_SECONDS);
    parts[name].rotation[p.axis] = THREE.MathUtils.lerp(p.from, p.open ? p.angle : 0, THREE.MathUtils.smootherstep(p.t, 0, 1));
  }
}

for (const b of document.querySelectorAll('[data-part]')) b.addEventListener('click', () => togglePanel(b.dataset.part));

// ---- clicking on the car ----
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();

// Name of the part under the mouse, or undefined.
function partAt(e) {
  pointer.set((e.clientX / innerWidth) * 2 - 1, 1 - (e.clientY / innerHeight) * 2);
  raycaster.setFromCamera(pointer, camera);
  let o = raycaster.intersectObjects(Object.values(parts).filter((p) => p.visible), true)[0]?.object;
  while (o && parts[o.name] !== o) o = o.parent;
  return o?.name;
}

let press = null; // where the mouse went down: a drag turns the camera, a click opens things
let lastHover = 0;
canvas.addEventListener('pointerdown', (e) => {
  press = e.isPrimary && e.button === 0 ? { x: e.clientX, y: e.clientY } : null;
});
canvas.addEventListener('pointercancel', () => { press = null; });
canvas.addEventListener('pointerup', (e) => {
  const click = press && e.isPrimary && Math.hypot(e.clientX - press.x, e.clientY - press.y) < 6;
  press = null;
  if (!click) return;
  const name = partAt(e);
  if (panels[name]) togglePanel(name);
  else if (name === 'engine') toggleEngine();
});
canvas.addEventListener('pointermove', (e) => {
  if (e.buttons || e.pointerType === 'touch' || e.timeStamp - lastHover < 80) return; // hit-testing every move would be slow
  lastHover = e.timeStamp;
  const name = partAt(e);
  canvas.style.cursor = panels[name] || name === 'engine' ? 'pointer' : '';
});

// ---- engine ----
let v8 = null; // made on the first click, because browsers block sound before that
const REV_KEYS = new Set(['KeyW', 'ArrowUp']);
const held = new Set(); // everything currently pressing the throttle

function toggleEngine() {
  v8 ??= new V8Sound();
  if (v8.running) v8.stop(); else v8.start();
  const on = v8.running;
  held.clear();
  v8.setThrottle(0);
  $('start').textContent = on ? 'Stop engine' : 'Start engine';
  $('start').setAttribute('aria-pressed', on);
  $('rev').disabled = !on;
  setLamps(on);
  updateHint();
}

function throttle(source, down) {
  if (down) held.add(source); else held.delete(source);
  v8?.setThrottle(held.size ? 1 : 0);
}

$('start').addEventListener('click', toggleEngine);
$('rev').addEventListener('pointerdown', (e) => { e.currentTarget.setPointerCapture(e.pointerId); throttle('button', true); });
for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) $('rev').addEventListener(type, () => throttle('button', false));
$('rev').addEventListener('contextmenu', (e) => e.preventDefault()); // long press on a touch screen
$('rev').addEventListener('keydown', (e) => { if (e.code === 'Space' || e.code === 'Enter') throttle(e.code, true); });
addEventListener('keydown', (e) => {
  if (!REV_KEYS.has(e.code) || e.ctrlKey || e.metaKey || e.altKey || !v8?.running) return;
  e.preventDefault();
  throttle(e.code, true);
});
addEventListener('keyup', (e) => throttle(e.code, false));
addEventListener('blur', () => { held.clear(); v8?.setThrottle(0); }); // never leave the throttle stuck open

// Rev counter: 0 to 8000 rpm over 270 degrees.
const dialAngle = (rpm) => -135 + (Math.min(rpm, 8000) / 8000) * 270;
for (let k = 0; k <= 8; k++) {
  const a = THREE.MathUtils.degToRad(dialAngle(k * 1000));
  const t = document.createElementNS('http://www.w3.org/2000/svg', 'text');
  t.setAttribute('x', 60 + Math.sin(a) * 50);
  t.setAttribute('y', 60 - Math.cos(a) * 50);
  t.textContent = k;
  $('ticks').append(t);
}

$('needle').setAttribute('transform', `rotate(${dialAngle(0)} 60 60)`);

let clockTime = 0;
let lastRpm = 0;
function updateEngine(dt) {
  if (!v8) return;
  v8.update(dt);
  const rpm = v8.rpm;
  $('needle').setAttribute('transform', `rotate(${dialAngle(rpm).toFixed(1)} 60 60)`);
  $('rpm').textContent = Math.round(rpm / 10) * 10;

  // Body: rough at idle, smoother as it revs, and it rocks when the revs jump.
  clockTime += dt;
  const turning = Math.min(1, rpm / 600);
  const rough = turning * (0.35 + 0.65 * Math.exp(-Math.max(0, rpm - 800) / 1500));
  const rock = THREE.MathUtils.clamp((rpm - lastRpm) / Math.max(dt, 0.001) / 12000, -1, 1);
  lastRpm = rpm;
  const roll = rough * 0.0011 * Math.sin(clockTime * 47) + rock * 0.006;
  body.rotation.x += (roll - body.rotation.x) * Math.min(1, dt * 30);
  body.position.y = rough * 0.0006 * Math.sin(clockTime * 61);
  parts.engine.rotation.x = rough * 0.004 * Math.sin(clockTime * 53) - rock * 0.02; // it twists against its mounts
  engine.update(dt, rpm, v8.engine.load);
  bay.update(dt, rpm > 400);
}

// ---- views: the whole car, the engine by itself, or the engine with a glass casing ----
let view = 'car';
let flight = null;  // camera on its way somewhere
let carPose = null; // where the camera was before looking at the engine
const pose = () => ({ eye: camera.position.clone(), target: controls.target.clone() });

function setView(next) {
  if (next === view) next = 'car'; // pressing the same button again goes back
  if (view === 'car') carPose = pose();
  const wasCar = view === 'car';
  view = next;
  const close = view !== 'car';
  for (const [name, part] of Object.entries(parts)) part.visible = !close || name === 'engine';
  resetResolution();
  shadow.scale.setScalar(close ? 0.3 : 1);
  shadow.position.x = close ? parts.engine.position.x : 0;
  engine.setInside(view === 'inside');
  controls.minDistance = close ? 0.45 : 1;
  controls.maxPolarAngle = Math.PI / 2 - 0.02;
  if (close && wasCar) {
    const at = parts.engine.position.clone().add(new THREE.Vector3(0, 0.1, 0));
    const back = camera.aspect < 1 ? 1.35 : 1;
    fly({ eye: at.clone().add(new THREE.Vector3(1.25, 0.62, -0.95).multiplyScalar(back)), target: at });
  } else if (!close) fly(carPose);
  $('close-up').setAttribute('aria-pressed', view === 'engine');
  $('inside').setAttribute('aria-pressed', view === 'inside');
  $('panels').hidden = close;
  updateHint();
}

function fly(to) { flight = { from: pose(), to, t: 0 }; controls.enabled = false; }
function updateFlight(dt) {
  if (!flight) return;
  flight.t = Math.min(1, flight.t + dt / 0.9);
  const k = THREE.MathUtils.smootherstep(flight.t, 0, 1);
  camera.position.lerpVectors(flight.from.eye, flight.to.eye, k);
  controls.target.lerpVectors(flight.from.target, flight.to.target, k);
  if (flight.t === 1) { flight = null; controls.enabled = true; }
}
$('close-up').addEventListener('click', () => setView('engine'));
$('inside').addEventListener('click', () => setView('inside'));

function updateHint() {
  const on = v8?.running;
  msg.textContent = on
    ? 'Hold W, the up arrow or the button to rev, then let go at high revs for pops and bangs.' + (view === 'inside' ? ' Shown in slow motion.' : '')
    : view === 'car' ? 'Click a door, the bonnet or the boot. Drag to look around, scroll to zoom.' : 'Start the engine to see it move. Drag to look around, scroll to zoom.';
}

// ---- quality ----
let quality = 'high';
try { quality = localStorage.getItem('quality') === 'low' ? 'low' : 'high'; } catch { /* storage blocked */ }

// Draws at full sharpness, then eases off a little if the computer cannot keep up.
let sharpness = 1, slow = 0;
function resetResolution() {
  sharpness = Math.min(devicePixelRatio, quality === 'low' ? 1 : 1.5);
  slow = 0;
  renderer.setPixelRatio(sharpness);
}
function adaptResolution(dt) {
  const least = quality === 'low' ? 0.75 : 1;
  if (dt >= 0.1 || sharpness <= least) return; // 0.1 and over: the tab was asleep, not slow
  slow = Math.max(0, slow + (dt > 0.022 ? 1 : -1));
  if (slow < 20) return;
  slow = 0;
  sharpness = Math.max(least, sharpness - 0.125);
  renderer.setPixelRatio(sharpness);
}

function setQuality(q) {
  quality = q;
  try { localStorage.setItem('quality', q); } catch { /* storage blocked */ }
  resetResolution();
  $('quality').textContent = `Quality: ${q}`;
}
$('quality').addEventListener('click', () => setQuality(quality === 'low' ? 'high' : 'low'));

// ---- every frame ----
function resize() {
  renderer.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight;
  camera.fov = camera.aspect < 1 ? 60 : 35; // fit the whole car on a phone held upright
  camera.updateProjectionMatrix();
}
addEventListener('resize', resize);
setQuality(quality);
resize();

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.1);
  update(dt);
  adaptResolution(dt);
  controls.update();
  renderer.render(scene, camera);
});

function update(dt) {
  if (!parts.body) return; // still loading
  updatePanels(dt);
  // nothing under a shut bonnet can be seen, so do not draw it
  bay.group.visible = parts.bonnet.rotation.z > 0.001;
  parts.engine.visible = view !== 'car' || bay.group.visible;
  updateEngine(dt);
  updateFlight(dt);
}
