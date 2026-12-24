/* V8Sound: synthesised cross-plane V8 with pops and bangs (no samples, no libraries).
   The tone was tuned by measuring real V8 recordings (idle boom near 80 Hz, a broad roar with
   bumps near 160, 350 and 700 Hz, cracks with a rumbling tail). No recorded audio is used.
   const s = new V8Sound(); button.onclick = () => s.running ? s.stop() : s.start();
   every frame: s.setThrottle(t); s.update(dtSeconds); */
(function (root) {
'use strict';

/* ---------- DSP core: pure, self-contained (its source is sent to the worklet) ---------- */
class V8Core {
  constructor(fs) {
    this.fs = fs;
    // targets set from outside
    this.p = { rpm: 0, load: 0, throttle: 0, fire: 0, starter: 0, limit: 0, inside: 0, windows: 0, volume: 0.8, on: 0 };
    this.seed = 22222;
    // Firing order 1-8-4-3-6-5-7-2; odd cylinders = left bank, even = right.
    this.bank = [0, 1, 1, 0, 1, 0, 0, 1];
    this.cyl = [1.02, 0.94, 0.56, 0.90, 1.14, 1.20, 0.58, 0.86]; // slots 2 and 6 follow a same-bank firing by 90 deg: weaker
    this.head = [this.line(0.00155), this.line(0.0019)];  // header echoes
    this.pipe = [this.line(0.0059), this.line(0.0067)];   // tailpipe echoes
    this.slap = this.line(0.083);                         // bangs bouncing off the surroundings
    // exhaust tone: Hz, damping, level at idle, level at full revs
    this.res = [[79, 0.20, 3.4, 1.0], [156, 0.42, 0.85, 2.6], [345, 0.55, 0.28, 0.95], [700, 0.6, 0.14, 1.0]].map(r =>
      ({ f: 2 * Math.sin(Math.PI * r[0] / fs), q: r[1], g0: r[2], g1: r[3], g: 0, l: 0, b: 0 }));
    this.dcA = Math.exp(-2 * Math.PI * 18 / fs);
    this.reset();
  }
  line(sec) { return { b: new Float32Array(Math.round(sec * this.fs)), i: 0, lp: 0 }; }
  reset() {
    this.phase = 0; this.slot = 0; this.tick = 0; this.sp = 0; this.sp2 = 0;
    this.drift = 0; this.rpm = this.p.rpm; this.load = 0; this.thr = 0; this.fire = 0; this.starter = 0; this.on = 0;
    this.inside = this.p.inside; this.win = this.p.windows; this.vol = this.p.volume;
    this.e = [0, 0]; this.a = [0, 0]; this.y = [0, 0]; this.n1 = [0, 0]; this.n2 = [0, 0];
    this.dx = [0, 0]; this.dy = [0, 0]; this.d2x = [0, 0]; this.d2y = [0, 0];
    this.f1 = [0, 0]; this.f2 = [0, 0]; this.g1 = [0, 0];
    this.inL = 0; this.inB = 0; this.valve = 0; this.vh = 0; this.heat = 0; this.ctl = 0;
    this.bangs = []; this.queue = []; this.wasOpen = 0; this.quiet = 0;
    for (const d of this.pipe.concat(this.head, this.slap)) { d.b.fill(0); d.lp = 0; }
    for (const r of this.res) r.l = r.b = 0;
  }
  rnd() { // white noise -1..1
    this.seed = (Math.imul(this.seed, 1664525) + 1013904223) | 0;
    return this.seed / 2147483648;
  }
  r01() { return this.rnd() * 0.5 + 0.5; }
  set(o) { Object.assign(this.p, o); }
  sat(x) { // smooth tanh-like curve, |out| <= 1
    if (x > 3) return 1; if (x < -3) return -1;
    const s = x * x; return x * (27 + s) / (27 + 9 * s);
  }
  control(n) { // parameter smoothing, once per 16 samples
    const p = this.p, fs = this.fs, k = 1 - Math.exp(-n / (fs * 0.02)), ks = 1 - Math.exp(-n / (fs * 0.06));
    this.drift += this.rnd() * 0.0012 - this.drift * 0.01;   // revs never hold perfectly still
    this.rpm += (p.rpm * (1 + this.drift) - this.rpm) * k; this.load += (p.load - this.load) * k;
    this.thr += (p.throttle - this.thr) * k; this.fire += (p.fire - this.fire) * k;
    this.starter += (p.starter - this.starter) * k; this.on += (p.on - this.on) * ks;
    this.inside += (p.inside - this.inside) * ks; this.win += (p.windows - this.win) * ks;
    this.vol += (p.volume - this.vol) * ks;
    // "heat": unburnt fuel waiting in the exhaust, charged by load at high rpm
    const hot = p.throttle > 0.3 && this.rpm > 2800 ? 1 : 0;
    this.heat += (hot - this.heat) * (1 - Math.exp(-n / (fs * (hot ? 0.3 : 1.3))));
    // lifting off with a hot exhaust: a run of bangs, the last one biggest
    if (p.throttle > 0.4) this.wasOpen = 1;
    else if (p.throttle < 0.1 && this.wasOpen) {
      this.wasOpen = 0;
      if (this.heat > 0.3 && this.rpm > 3000 && p.fire) this.liftOff();
    }
    for (const q of this.queue) q.t -= n / fs;
    while (this.queue.length && this.queue[0].t <= 0) { const q = this.queue.shift(); this.bang(q.size, q.bank); }

    const rn = Math.min(1, this.rpm / 7200), rps = Math.max(1, this.rpm) / 60;
    this.inc = this.rpm / 60 * 4 / fs;                       // firings per sample
    this.dec = Math.exp(-1 / (fs * Math.min(0.006, Math.max(0.0008, 0.07 / rps)))); // blowdown
    const lp = f => 1 - Math.exp(-2 * Math.PI * f / fs);
    this.att = lp(420 + 1300 * this.load + 900 * rn);
    this.amp = (0.05 + this.fire * (0.40 + 0.60 * this.load)) * (0.95 + 0.7 * rn + 0.5 * rn * rn) * Math.min(1, this.rpm / 150);
    this.turb = 0.5 + 3.4 * this.load + 2.3 * rn;           // gas roar riding on each pulse
    for (const r of this.res) r.g = r.g0 + (r.g1 - r.g0) * Math.min(1, Math.max(0, (this.rpm - 800) / (r === this.res[0] ? 800 : 3200)));
    this.dry = 0.08 + 0.26 * rn;
    this.inF = 2 * Math.sin(Math.PI * Math.min(0.12, (260 + 0.13 * this.rpm) / fs));
    this.inG = this.thr * Math.sqrt(this.thr) * rn * (0.13 + 0.10 * this.inside) * this.fire;
    this.valG = 0.09 * (0.7 + 0.3 * rn) * Math.min(1, this.rpm / 400);
    this.valD = Math.exp(-1 / (fs * 0.0011));
    const closed = this.inside * (1 - this.win);
    this.fc = lp((1500 + 1500 * this.load + 900 * rn) * Math.pow(0.7, this.inside) * Math.pow(0.35, closed));
    this.bfc = lp(14000 * Math.pow(0.4, this.inside) * Math.pow(0.12, closed));
    this.cross = 0.32 + 0.3 * closed;
    this.viewG = 1 - 0.12 * this.inside - 0.12 * closed;
    this.master = this.on * this.vol;
    this.stF = Math.min(this.rpm, 270) / 60 * 153 / fs;                     // starter pinion on ring gear
  }
  liftOff() {
    const n = 2 + Math.floor(this.r01() * 3), power = this.heat * Math.min(1, this.rpm / 5500);
    let t = 0.05 + 0.06 * this.r01();
    this.queue.length = 0;
    for (let i = 0; i < n; i++) {
      const last = i === n - 1;
      this.queue.push({ t, size: power * (last ? 0.85 + 0.25 * this.r01() : 0.35 + 0.3 * this.r01()), bank: this.rnd() > 0 ? 1 : 0 });
      t += 0.075 + 0.11 * this.r01();
    }
  }
  bang(size, bank) { // size 0.1 = crackle, 1 = full backfire
    if (this.bangs.length > 11) this.bangs.shift();
    const d = s => Math.exp(-1 / (this.fs * s)), z = Math.min(1, size);
    this.bangs.push({ bank, size, crack: 1, punch: 1, tail: z * z, thump: z, spit: 0, l1: 0, l2: 0, ph: 0,
      f: (95 + 45 * this.r01()) / this.fs, dCrack: d(0.0022 + 0.003 * z), dPunch: d(0.007 + 0.02 * z),
      dTail: d(0.03 + 0.14 * z), dThump: d(0.02 + 0.06 * z), dF: d(0.11), c1: 0.12 + 0.12 * this.r01() });
  }
  bangOut(v) {
    const n = this.rnd();
    v.crack *= v.dCrack; v.punch *= v.dPunch; v.tail *= v.dTail; v.thump *= v.dThump; v.f *= v.dF;
    v.l1 += v.c1 * (n - v.l1); v.l2 += 0.055 * (n - v.l2); v.ph += v.f;
    if (this.r01() > 0.9988) v.spit = 0.4 + 0.6 * this.r01(); // embers in the tail
    v.spit *= 0.992;
    return v.size * (0.75 * n * v.crack + 2.3 * v.l1 * v.punch + (2.6 * v.l2 + 0.5 * v.l1 + 0.5 * n * v.spit) * v.tail +
      1.15 * Math.sin(6.2831853 * v.ph) * v.thump);
  }
  fireNext(frac) {
    const s = this.slot, b = this.bank[s], over = this.thr < 0.08 && this.rpm > 1700 && this.fire > 0.5;
    const rough = 0.35;             // no two firings are the same
    let a = this.amp * this.cyl[s] * (1 + this.rnd() * rough);
    if (over) {
      a *= 0.55 + 0.8 * this.r01() * this.r01();             // burble
      const chance = 0.13 * this.heat * Math.min(1, (this.rpm - 1700) / 1800);
      if (this.r01() < chance) { const r = this.r01(); this.bang(0.12 + 0.42 * r * r * r, b); }
    }
    if (this.p.limit) {
      a *= 0.15;                                             // limiter cuts the spark...
      if (this.r01() < 0.02) this.bang(0.25 + 0.35 * this.r01(), b); // ...and spits flame
    }
    this.e[b] += a * Math.pow(this.dec, frac);
    this.phase += this.rnd() * 0.16;                         // uneven timing: without it the revs whistle like a siren
    this.slot = (s + 1) & 7;
  }
  process(L, R, n) {
    const p = this.p;
    if (!p.on && this.on < 1e-4) { // engine off: true silence, no work
      if (this.on !== 0 || this.live) { this.reset(); this.live = false; }
      L.fill(0, 0, n); R.fill(0, 0, n); return;
    }
    this.live = true;
    const y = this.y, res = this.res;
    for (let i = 0; i < n; i++) {
      if ((this.ctl++ & 15) === 0) {
        this.control(16);
        if (this.bangs.length) this.bangs = this.bangs.filter(v => v.tail + v.punch + v.thump > 1e-3);
      }
      this.phase += this.inc;
      if (this.phase >= 1) { this.phase -= 1; this.fireNext(this.phase / this.inc); }
      const w = this.rnd(), w2 = this.rnd();
      // --- exhaust banks ---
      const b0 = this.exh(0, w), b1 = this.exh(1, w2);
      // --- intake: noise through a band-pass, breathing with the pulses ---
      const hi = w * (0.6 + 0.5 * (y[0] + y[1])) - this.inL - 0.7 * this.inB;
      this.inB += this.inF * hi; this.inL += this.inF * this.inB;
      let mech = this.inB * this.inG * 2.2;
      // --- valvetrain ticks, two per firing, uneven ---
      this.tick += this.inc * 2;
      if (this.tick >= 1) { this.tick -= 1; this.valve += 0.35 + 0.9 * this.r01() * this.r01(); }
      this.valve *= this.valD;
      const vn = w2 * this.valve; mech += (vn - this.vh) * this.valG; this.vh += 0.35 * (vn - this.vh);
      // --- starter: gear whine and grit, straining against each compression ---
      if (this.starter > 1e-3) {
        this.sp += this.stF * 2.2; if (this.sp >= 1) this.sp -= 1;
        this.sp2 += this.stF * 4.55; if (this.sp2 >= 1) this.sp2 -= 1;
        const s1 = Math.sin(6.2831853 * this.sp), s2 = Math.sin(6.2831853 * this.sp2 + 1.5 * s1);
        mech += this.starter * (0.6 + 0.4 * Math.cos(6.2831853 * this.phase)) *
          (0.008 * s1 + 0.012 * s2 + 0.26 * (this.n1[0] - this.n1[1]) * (0.4 + 0.6 * s2) + 0.05 * w * s2);
      }
      // --- mix, body tone, saturate ---
      const m = 1.35 * b0 + 0.3 * b1; let body = 0;         // mostly one bank, which keeps the lumpy V8 beat
      for (let r = 0; r < 4; r++) {
        const z = res[r]; z.l += z.f * z.b; z.b += z.f * (m - z.l - z.q * z.b); body += z.b * z.q * z.g;
      }
      const x0 = (b0 + this.cross * b1) * this.dry, x1 = (this.cross * b0 + b1) * this.dry;
      // --- pops and bangs, with a short echo ---
      let k0 = 0, k1 = 0;
      for (const v of this.bangs) { const s = this.bangOut(v); if (v.bank) { k1 += s; k0 += 0.5 * s; } else { k0 += s; k1 += 0.5 * s; } }
      const d = this.slap, o = d.b[d.i]; d.lp += 0.12 * (o - d.lp); d.b[d.i] = (k0 + k1) * 0.5 + 0.35 * d.lp; if (++d.i === d.b.length) d.i = 0;
      k0 += 0.4 * d.lp; k1 += 0.4 * d.lp;
      L[i] = this.out(0, this.sat(x0 + body) * 0.8, mech, k0);
      R[i] = this.out(1, this.sat(x1 + body) * 0.8, mech, k1);
    }
  }
  exh(b, w) { // pulse with gas roar -> header -> tailpipe, inverted damped echoes
    let e = this.e[b] * this.dec, a = this.a[b], y = this.y[b];
    this.e[b] = e; a += this.att * (e - a); y += this.att * (a - y); this.a[b] = a; this.y[b] = y;
    this.n1[b] += 0.13 * (w - this.n1[b]); this.n2[b] += 0.02 * (this.n1[b] - this.n2[b]); // roughly 150 to 1000 Hz
    const x = y * (1 + (this.n1[b] - this.n2[b]) * this.turb * 1.6) + w * 1e-7; // the tiny noise keeps denormals away
    let d = this.head[b], o = d.b[d.i]; d.lp += 0.35 * (o - d.lp);
    const h = x - 0.3 * d.lp; d.b[d.i] = h; if (++d.i === d.b.length) d.i = 0;
    d = this.pipe[b]; o = d.b[d.i]; d.lp += 0.2 * (o - d.lp);
    const t = h - 0.4 * d.lp; d.b[d.i] = t; if (++d.i === d.b.length) d.i = 0;
    const r = t - this.dx[b] + this.dcA * this.dy[b]; this.dx[b] = t; this.dy[b] = r;
    return r;
  }
  out(c, x, mech, bang) { // low-pass, DC block, volume, final safety curve
    this.f1[c] += this.fc * (x - this.f1[c]); this.f2[c] += this.fc * (this.f1[c] - this.f2[c]);
    this.g1[c] += this.bfc * (mech + bang - this.g1[c]);     // cracks and ticks stay bright
    const s = this.f2[c] + this.g1[c];
    const h = s - this.d2x[c] + this.dcA * this.d2y[c]; this.d2x[c] = s; this.d2y[c] = h;
    return 0.95 * this.sat(h * this.viewG * this.master * 1.25);
  }
}

/* ---------- rpm physics: pure ---------- */
class V8Engine {
  constructor() { this.state = 'off'; this.rpm = 0; this.throttle = 0; this.t = 0; this.load = 0; this.i = 0; this.w = 0; this.cut = false; }
  start() { if (this.state === 'off' || this.state === 'stopping') { this.state = 'crank'; this.t = 0; } }
  stop() { if (this.state !== 'off') { this.state = 'stopping'; this.t = 0; } }
  update(dt) {
    dt = Math.min(0.1, Math.max(0, dt || 0));
    while (dt > 1e-6) { const h = Math.min(dt, 0.004); this.step(h); dt -= h; }
  }
  step(h) {
    this.t += h; const r = this.rpm;
    if (this.state === 'crank') {
      const target = 215 + 28 * Math.sin(this.t * 24);       // compression lumps
      this.rpm += (target - r) * h * 9; this.load = 0;
      if (this.t > 0.95) { this.state = 'run'; this.t = 0; this.i = 0.111; }
    } else if (this.state === 'run') {
      const flare = this.t < 0.42 ? 0.36 : 0;                // catch and flare
      const err = 820 - r;
      if (r < 1000 && this.t > 0.6) this.i = Math.min(0.16, Math.max(0, this.i + err * h * 0.0006));
      this.w += (Math.random() - 0.5) * h * 1.2 - this.w * h * 3; // idle hunt
      const idle = r < 1500 ? Math.min(0.2, Math.max(0, this.i + err * 0.0003 + this.w * 0.02)) : 0;
      if (r > 7190) this.cut = true; else if (r < 6960) this.cut = false; // rev limiter: cut, drop, catch, repeat
      const thr = this.cut ? 0 : Math.max(idle, flare, this.throttle);
      this.load = thr;
      const torque = 13500 * Math.pow(thr, 1.15) * (0.62 + 0.38 * Math.sin(Math.min(1, r / 5200) * 1.5708));
      this.rpm = r + (torque - 420 - 0.42 * r) * h;
    } else if (this.state === 'stopping') {
      this.load = 0; this.rpm = r - (420 + 1.5 * r) * h;
      if (this.rpm <= 25) { this.rpm = 0; this.state = 'off'; }
    } else { this.rpm = 0; this.load = 0; }
  }
  params() {
    const run = this.state === 'run';
    return { rpm: this.rpm, load: this.load, throttle: run ? this.throttle : 0, fire: run ? 1 : 0,
      starter: this.state === 'crank' || (run && this.t < 0.12) ? 1 : 0,
      limit: run && this.cut ? 1 : 0, on: this.state === 'off' ? 0 : 1 };
  }
}

const WORKLET = 'const V8Core = ' + V8Core.toString() + `;
registerProcessor('v8-sound', class extends AudioWorkletProcessor {
  constructor() { super(); this.c = new V8Core(sampleRate); this.c.seed = (Math.random() * 2147483647) | 0; this.port.onmessage = m => this.c.set(m.data); }
  process(i, o) { const c = o[0]; this.c.process(c[0], c[1] || c[0], c[0].length); return true; }
});`;

/* ---------- browser wrapper ---------- */
const clamp = v => Math.min(1, Math.max(0, +v || 0));
class V8Sound {
  constructor() { this.engine = new V8Engine(); this.ctx = null; this.node = null; this._want = false; this._ui = { inside: 0, windows: 0, volume: 0.8 }; this._off = 0; }
  get rpm() { return this.engine.rpm; }
  get running() { return this._want; }                       // true from start() until stop()
  setThrottle(v) { this.engine.throttle = clamp(v); }
  setView(v) { this._ui.inside = v === 'inside' ? 1 : 0; this._send(); }
  setWindows(v) { this._ui.windows = clamp(v); this._send(); }
  setVolume(v) { this._ui.volume = clamp(v); this._send(); }
  async start() {
    if (this._want) return;
    this._want = true; this._off = 0;
    try {
      if (!this.ctx) {
        const AC = root.AudioContext || root.webkitAudioContext;
        this.ctx = new AC({ latencyHint: 'interactive' });
        if (root.document) document.addEventListener('visibilitychange', () => { // no drone from a hidden tab
          if (document.hidden) this.ctx.suspend(); else if (this._want) this.ctx.resume();
        });
      }
      const awake = this.ctx.resume();                       // must happen inside the click
      if (awake && awake.catch) awake.catch(() => {});
      if (!this._ready) this._ready = this._build();
      await this._ready;
    } catch (err) { console.warn('V8Sound: no audio, rpm still works', err); }
    if (this._want) this.engine.start();
  }
  async _build() {
    const ctx = this.ctx;
    try {
      const url = URL.createObjectURL(new Blob([WORKLET], { type: 'text/javascript' }));
      try { await ctx.audioWorklet.addModule(url); }
      catch (e) { await ctx.audioWorklet.addModule('data:text/javascript,' + encodeURIComponent(WORKLET)); } // page opened from disk
      finally { URL.revokeObjectURL(url); }
      this.node = new AudioWorkletNode(ctx, 'v8-sound', { numberOfInputs: 0, outputChannelCount: [2] });
    } catch (err) {
      console.warn('V8Sound: AudioWorklet unavailable, using ScriptProcessor:', err && err.message);
      const core = this._core = new V8Core(ctx.sampleRate);
      this.node = ctx.createScriptProcessor(1024, 0, 2);
      this.node.onaudioprocess = ev => core.process(ev.outputBuffer.getChannelData(0), ev.outputBuffer.getChannelData(1), ev.outputBuffer.length);
    }
    this.node.connect(ctx.destination);
    this._send();
  }
  stop() { this._want = false; this.engine.stop(); }
  update(dt) {
    this.engine.update(dt);
    if (this.engine.state !== 'off') { this._off = 0; this._send(); }
    else if (!this._want && this._off < 1) {                 // let the tail fade, then sleep
      this._send(); this._off += dt; if (this._off >= 1 && this.ctx) this.ctx.suspend();
    }
  }
  _send() {
    if (!this.node) return;
    const m = Object.assign(this.engine.params(), this._ui);
    if (this._core) this._core.set(m); else this.node.port.postMessage(m);
  }
}

root.V8Sound = V8Sound;
if (typeof module !== 'undefined' && module.exports) module.exports = { V8Sound, V8Core, V8Engine, WORKLET };
})(typeof window !== 'undefined' ? window : globalThis);
