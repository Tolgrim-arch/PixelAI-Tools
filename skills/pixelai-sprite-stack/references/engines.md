# Game Engine Integration Recipes (`pixelai stack`)

Every `pixelai stack carve` or `pixelai stack rig` export produces a horizontal slice strip PNG (`slices.png`, ground slice `z = 0` on the left, roof slice `z = count - 1` on the right) of size `(slice_width * count, slice_depth)`.

## Core Rendering Formula

For each slice `z` from `0` to `count - 1`:
1. Lift vertically by `z * spacing` pixels (screen Y decreases by `z * spacing * scale`).
2. Rotate by the asset's heading `angle` around its symmetric center `((w - 1) * 0.5, (d - 1) * 0.5)`.
3. Squash vertically by `squash` (typically `0.5`–`0.75`) for camera pitch.
4. Always disable texture filtering (nearest-neighbor) so pixel art stays razor-sharp.

---

## Web (HTML5 Canvas 2D)

```javascript
function drawSpriteStack(ctx, stripImg, slices, x, y, angleRad, scale = 4, squash = 0.5, spacing = 1.0) {
  const sw = stripImg.width / slices;
  const sh = stripImg.height;
  ctx.imageSmoothingEnabled = false;
  for (let z = 0; z < slices; z++) {
    ctx.save();
    ctx.translate(x, y - z * spacing * scale);
    ctx.scale(scale, scale * squash);
    ctx.rotate(angleRad);
    ctx.drawImage(stripImg, z * sw, 0, sw, sh, -sw * 0.5, -sh * 0.5, sw, sh);
    ctx.restore();
  }
}
```

---

## Godot 4 (`Node2D`)

```gdscript
extends Node2D

@export var strip_texture: Texture2D
@export var slice_count: int = 16
@export var spacing: float = 1.0
@export var squash: float = 0.5
@export var heading_rad: float = 0.0

var _layers: Array[Sprite2D] = []

func _ready() -> void:
    texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
    var sw := strip_texture.get_width() / slice_count
    var sh := strip_texture.get_height()
    for z in range(slice_count):
        var sp := Sprite2D.new()
        sp.texture = strip_texture
        sp.region_enabled = true
        sp.region_rect = Rect2(z * sw, 0, sw, sh)
        sp.position = Vector2(0, -z * spacing)
        sp.scale = Vector2(1.0, squash)
        sp.z_index = z
        add_child(sp)
        _layers.append(sp)

func _process(_delta: float) -> void:
    for sp in _layers:
        sp.rotation = heading_rad
```

---

## Unity (`MonoBehaviour`)

Slice `slices.png` in the Sprite Editor (`Grid By Cell Count`, `X = slice_count`, `Y = 1`, Filter Mode = `Point (no filter)`), then stack child `SpriteRenderer`s:

```csharp
using UnityEngine;

public class SpriteStackRenderer : MonoBehaviour {
    public Sprite[] slices;
    public float spacing = 0.0625f; // 1 pixel at PPU = 16
    public float squash = 0.5f;
    public float headingDeg = 0f;

    private Transform[] _layers;

    void Start() {
        _layers = new Transform[slices.Length];
        for (int z = 0; z < slices.Length; z++) {
            var go = new GameObject($"Slice_{z}");
            go.transform.SetParent(transform, false);
            go.transform.localPosition = new Vector3(0f, z * spacing, 0f);
            go.transform.localScale = new Vector3(1f, squash, 1f);
            var sr = go.AddComponent<SpriteRenderer>();
            sr.sprite = slices[z];
            sr.sortingOrder = z;
            _layers[z] = go.transform;
        }
    }

    void LateUpdate() {
        var rot = Quaternion.Euler(0f, 0f, headingDeg);
        foreach (var layer in _layers) layer.localRotation = rot;
    }
}
```

---

## React (`<canvas>` Component)

```tsx
import { useEffect, useRef } from "react";

export function SpriteStack({
  src,
  slices,
  angleDeg = 35,
  scale = 4,
  squash = 0.5,
  spacing = 1.0,
}: {
  src: string;
  slices: number;
  angleDeg?: number;
  scale?: number;
  squash?: number;
  spacing?: number;
}) {
  const ref = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const img = new Image();
    img.src = src;
    img.onload = () => {
      const canvas = ref.current;
      if (!canvas) return;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      const sw = img.width / slices;
      const sh = img.height;
      ctx.imageSmoothingEnabled = false;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const cx = canvas.width * 0.5;
      const cy = canvas.height * 0.68;
      const rad = (angleDeg * Math.PI) / 180;
      for (let z = 0; z < slices; z++) {
        ctx.save();
        ctx.translate(Math.round(cx), Math.round(cy - z * spacing * scale));
        ctx.scale(scale, scale * squash);
        ctx.rotate(rad);
        ctx.drawImage(img, z * sw, 0, sw, sh, -sw * 0.5, -sh * 0.5, sw, sh);
        ctx.restore();
      }
    };
  }, [src, slices, angleDeg, scale, squash, spacing]);

  return <canvas ref={ref} width={256} height={256} style={{ imageRendering: "pixelated" }} />;
}
```

---

## Phaser 3 (`Container`)

Load the slice strip as a spritesheet (`frameWidth = stripWidth / sliceCount`, `frameHeight = stripHeight`, `pixelArt: true` in game config):

```javascript
class StackedProp extends Phaser.GameObjects.Container {
  constructor(scene, x, y, key, sliceCount, spacing = 1, squash = 0.5) {
    super(scene, x, y);
    this.layers = [];
    for (let z = 0; z < sliceCount; z++) {
      const sp = scene.add.sprite(0, -z * spacing, key, z);
      sp.setScale(1, squash);
      this.add(sp);
      this.layers.push(sp);
    }
    scene.add.existing(this);
  }

  setHeading(rad) {
    for (const sp of this.layers) sp.setRotation(rad);
  }
}
```

---

## Articulated Multi-Part Rigs (`rig.json`)

When rendering multi-part rigs exported via `pixelai stack rig`:
- Sort all parts using their shared parent ground Y and total height `z_base + z`.
- Apply the parent's `yaw` plus the child's own `hinge_axis` offset (`yaw` for turrets/rotors, `pitch` lift for hinged lids).
