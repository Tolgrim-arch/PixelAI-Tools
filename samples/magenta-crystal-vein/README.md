# Magenta crystal vein

[![Square animation of 31 crystal slices settling into a vein, followed by two full turns](veta-magenta-capas-1x1.gif)](veta-magenta-capas-1x1.gif)

Uneven crystal points grow from a shared mineral base. The square GIF
shows all **31 horizontal slices** before they settle from bottom to top.
The finished vein then completes two 360° turns and comes to rest.

- [Square assembly and two-turn GIF (554 × 554)](veta-magenta-capas-1x1.gif)
- [32-frame turntable](veta-magenta-360.gif)
- [Editable 31-layer strip (34 × 30 px per slice)](veta-magenta-capas.png)

Rebuild from the repository root with PixelAI-Tools installed:

```sh
PYTHONPATH=. python samples/magenta-crystal-vein/build.py
PYTHONPATH=. python samples/magenta-crystal-vein/assembly.py
python samples/magenta-crystal-vein/square.py
pixelai stack qa samples/magenta-crystal-vein/veta-magenta-capas.png --slices 31 --strict
```
