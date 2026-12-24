# Rivet 23: interactive 3D car

An interactive matte black M2-style coupe that runs in the browser. Plain JavaScript and three.js r170 (local copy in `vendor/`). No build step, no npm.
The shape comes from a CAD file the user downloaded (`bimmer-m2-coupe-educational-rebuild-1`), at their request; it replaced the original fictional car. Keep it free of the maker's badges and lettering: the converter leaves them out.
Check the download's licence before putting the model online.

## Run
Needs a local server (opening index.html directly will not work): `python -m http.server 8000`, then http://localhost:8000. Or the Live Server extension.

## Target machine
Surface Pro X (SQ1 ARM chip, Adreno 680, 8 GB RAM). Performance matters: no post-processing or real-time shadows by default, pixel ratio 1.5 at most, and offer a low quality setting. Do not turn on `transmission` for glass, it draws the whole car twice.

## Files
- `index.html`, `style.css`, `main.js`: the page. `update(dt)` at the bottom of main.js runs every frame.
- `models/m2.glb`: the car on the page, about 356k triangles.
- `engine.js`: the V8's movement (crank, rods, pistons, camshafts, valves, belt, turbos), its surfaces, and the dressing of the engine bay.
- `models/engine.glb`: the V8 from `cad/v8-biturbo-*.zip`, about 68k triangles, split into moving parts with baked shadowing.
- `models/car.glb`: the original Rivet 23. Nothing uses it any more.
- `audio/v8.js`: V8 engine sound made in code, with pops and bangs. Global `V8Sound`.
- `audio/*.mp3`: two real V8 recordings, used only as a reference for tuning v8.js. The page does not load them; do not put samples of them in the sound.
- `tools/convert_m2.mjs`: builds m2.glb from the CAD (part names, materials, simplifying, hinges). Not needed to run the page.
- `cad/`: the original CAD download that m2.glb is built from. Ignored by git.
- `tools/convert_engine.mjs` and `tools/step_to_bin.cjs`: build engine.glb from the CAD. Not needed to run the page.
- `blender/`: Python scripts that built the original car. Not needed to run the page.

## Axes
Metres. +X = front of car, +Y = up, -Z = car's left, +Z = car's right. Ground is y = 0.

## Moving parts (`parts.<name>`), pivots already at the hinges
| Part | How to move it (closed = 0) |
|---|---|
| door_L | rotation.y from 0 to -1.0 (glass and mirror are part of the door) |
| door_R | rotation.y from 0 to +1.0 |
| bonnet | rotation.z from 0 to +0.9 |
| boot | rotation.z from 0 to -0.8 |
| wheel_FL/FR/RL/RR | rotation.z spins (tyre, rim and disc; calipers are in `body`) |
| steering_wheel | pivot at its centre; left-hand drive |
| engine | the V8, pivot at the crankshaft centre. Its inner parts are posed by `engine.update(dt, rpm, load)` in engine.js |

Everything else is in `body`. A part made of several materials loads as a Group holding one mesh per material.
In main.js everything except the wheels sits in a group that shakes with the engine.

## Engine
The pistons follow true crank geometry (throw 38 mm, rod 134 mm, cross-plane crank, 90 degree V) and the valves follow the firing order. It turns in slow motion on purpose: at true speed it looks frozen on a screen.
Views: `setView('car' | 'engine' | 'inside')` in main.js. The crank, pistons and valves are only drawn in 'inside'.
The camshafts, valves, belt, turbo blades, radiator, hoses, wiring, battery and coolant tank are made in engine.js, not from the CAD.

## Lights
Switch lamps by changing `emissiveIntensity` on materials, kept by name in `materials`:
headlight_drl, headlight_main, taillight_tail (on while the engine runs). taillight_indicator and lens_amber have no emissive colour set yet.
Left and right share materials, so clone them by z position to make left and right indicators separate. Add two SpotLights for the beams.

## Sound
Create it in a click handler: `const v8 = new V8Sound()`. `v8.start()`, `v8.stop()`, `v8.setThrottle(0..1)`, `v8.setView('inside'|'outside')`, `v8.setWindows(0..1)`, `v8.setVolume(0..1)`. Call `v8.update(dt)` every frame, also after stop. Read `v8.rpm` and `v8.running`. Idle 820, redline 7200.
The user dislikes clean gliding tones ("sounds like a spaceship"): keep the firings uneven and noisy, and the limiter bouncing.
Pops and bangs happen by themselves inside `V8Core`: `liftOff()` queues a run of bangs when the throttle closes above 3000 rpm after hard revving, `fireNext()` adds crackles while the revs fall and at the limiter, `bang(size)` makes one.

## Done
Click (or button) for doors, bonnet and boot; engine start/stop, throttle on W, up arrow or button, rev counter, body shake; quality setting.

## To do
1. Windows up and down (split the glass out of the doors in the converter)
2. Lights: full beam, indicators, hazards, brake, reverse, interior
3. Driver's seat camera (left-hand drive)
4. GitHub Pages for a shareable link: needs a public repository, so check the licences of both CAD models first

## GitHub
Private repository: https://github.com/bilalcodesit/rivet-23 (branch `main`). The original CAD files (`cad/`) and the reference MP3s are git-ignored, so they exist only on this computer.

## Known rough edges
The car CAD has no engine bay or boot interior: the walls are plain dark boxes. There is no gearbox or exhaust behind the engine. Car paint is `car_paint` (matte: no clearcoat); its colour is set in `tools/convert_m2.mjs`, along with `panel_edge`, which must match.
