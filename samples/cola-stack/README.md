# Red cola can sprite stack

[![Red can with a white COLA label, silver rim, and pull tab](preview.png)](turntable.gif)

A red soda can built from **44 bottom-to-top slices**, each **35 × 35** pixels.
The dark round badge and white pixel lettering are baked into the curved
surface. The recessed aluminum lid, rolled rims, and pull tab are part of
the stack, not an overlay.

- [360° turntable (32 frames at 4×)](turntable.gif)
- [Transparent front view at native size](front.png)
- [Editable slice strip](slices.png)

Rebuild from the repository root with PixelAI-Tools installed:

```sh
PYTHONPATH=. python samples/cola-stack/build.py
pixelai stack qa samples/cola-stack/slices.png --slices 44 --strict
```
