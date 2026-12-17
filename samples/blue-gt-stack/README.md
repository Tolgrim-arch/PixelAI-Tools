# Cobalt GT #07

![Cobalt GT #07 from three angles, at 3× and native size](preview.png)

An original blue GT racer built from **17 bottom-to-top layers**, each **30×54** pixels. The low splitter, raked glass, vented hood, flared arches and raised rear wing are part of the volume. The paint includes off-center ice stripes and a race-number panel; the wheels have separate tread, rim, spokes, hub and caliper colors.

- [Editable slice strip](slices.png)
- [16-direction sprite sheet](directions.png) and [frame metadata](directions.json)
- [32-frame turntable](turntable.gif)
- [Exploded assembly and full turntable](assembly.gif)

Rebuild from the repository root with PixelAI-Tools installed:

```sh
PYTHONPATH=. python samples/blue-gt-stack/build.py
PYTHONPATH=. python samples/blue-gt-stack/assemble.py
pixelai stack qa samples/blue-gt-stack/slices.png --slices 17 --strict
```

The recipe uses PixelAI's native nearest-neighbor stack renderer with a dark navy outline. The turntable is shown at 2× and preserves the authored palette.

The assembly uses the same voxels, separated into the floor, bodywork, cockpit, rear wing and four wheels. The car snaps back to its original stack before completing one full revolution.
