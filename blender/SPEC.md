# Original wide-body track coupe "Rivet 23" - shared spec
Fictional car. Everything must be an ORIGINAL design: no real maker's badge, name, signature grille, lamp or wheel design, no known character.
Units metres. +X = front, +Y = car's left, +Z up, ground z=0. Front axle x=1.35, rear axle x=-1.30.
Length 4.40 (x -2.20..2.20), half width 0.93-0.98 at fenders, roof 1.34, bonnet about 0.75-0.92, sill 0.17.
Cabin interior: x -1.0..0.75, half width 0.66, floor z 0.22, beltline 0.93.
Look: realistic, cleanly made, modern motorsport. White, cobalt blue (.02,.08,.65), hot pink (.9,.05,.35), yellow (1,.72,.02), carbon black.

## Python part contract
Write /home/claude/car/parts/<name>.py with `build()` that creates objects using bpy + `from common import *` (read common.py) and returns the list of objects.
- Runs in Blender 5.3 as the `bpy` module (python3). No bpy.ops where data API works. Never call reset(), never add cameras/lights/world in build().
- Build at the stated origin/orientation and stay in the stated size box. Prefix object and material names with the part name.
- Real modelled detail with small bevels (they catch reflections), no booleans on dense meshes, triangle budget as stated.
- Moving pieces are separate objects with origin at their pivot.
- Test ONLY with: cd /home/claude/car && flock /tmp/render.lock python3 test_part.py <name> [azimuth elevation]   then Read previews/<name>.png. The lock matters: 2 CPU cores shared by all. Max 4 renders in total.
- Edit only your own files. Do not install anything, publish anything or use the user's computer or browser.
- You may use ONE subagent as a reviewer of your preview image (not to render or edit). It must not spawn agents.
- Final answer: under 60 words: file, object names that move, any caveat.

## Wrap textures (wrap_a/b/c)
Write parts/<name>.py that is a plain cairo script (pip package cairocffi, or PIL if missing) saving wraps/<name>.png, 4096 wide x 3240 high.
Left-right: car x -2.4 (left) to +2.4 (right, front). Up-down: v=s from +1.9 (top row) to -1.9 (bottom), where s = sign(y)*(|y| + max(0, 1.0 - z)).
So the horizontal centre band (|s|<0.75) is bonnet/roof/boot seen from above, the bands 0.95<|s|<1.75 are the two sides hanging down (sill at |s| about 1.75). Bonnet x 0.8..2.0, roof x -1.0..0.1, doors x -0.45..0.75, wheels centred x 1.35 and -1.30 at |s| 1.55 radius 0.4.
Shapes should flow across the shoulders (|s| about 0.9). Large confident shapes. Look at the PNG itself, no 3D render needed.
