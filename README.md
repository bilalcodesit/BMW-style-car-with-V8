# BMW style car with V8

An interactive 3D car in the browser. Click the doors, bonnet and boot to open them, start the engine, and hold W (or the up arrow) to rev it.

## Run it
On Windows, double-click `Start website.bat`. Close its window to stop. Or do it by hand:

1. Open this folder in VS Code.
2. Open the terminal (Terminal > New Terminal) and type `python -m http.server 8000`
3. Go to http://localhost:8000 in Chrome.

Double-clicking index.html will not work, because browsers block 3D files opened that way.

Built with three.js (MIT licence, in `vendor/three/LICENSE`).
