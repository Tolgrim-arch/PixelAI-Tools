# Red potion sprite stack

![Red potion flask rotating 360 degrees on a fixed baseline](turntable.gif)

A **32-frame turntable at 5×**, rendered from 26 layers. The glass, red liquid,
clear space and reflections are projected separately. The outline shifts
from slate blue at the glass to wine red near the liquid and brown at the
cork. A one-pixel base correction keeps all frames on the same contact row
without moving the flask.

Rebuild from the repository root with PixelAI-Tools installed:

```sh
PYTHONPATH=. python samples/red-potion-stack/build.py
```

The recipe contains the volume and materials. It does not require an input image.
