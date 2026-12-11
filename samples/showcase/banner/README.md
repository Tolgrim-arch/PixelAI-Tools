# Repository banner

`../pixelai-tools-banner.gif`: 800 × 250, 96 frames, 80 ms per frame, infinite loop.
`../pixelai-tools-banner.png`: 1600 × 500 static cover.

The car uses `../stack_car_turntable.gif`. The dolphin is the existing
`specs/winged_dolphin_sdf.json` model rendered at yaw 90 with six frames and
scaled 3×. The monster uses `samples/monster_walk_v2.gif`, resized to 192 × 192
with nearest-neighbor sampling. No sprites were redrawn.

`background.svg` is the editable layout; `background.png` is its raster export.
The GitHub mark comes from https://github.githubassets.com/assets/GitHub-Mark-ea2971cee799.png
and is recolored white in `github.png`.

Run from the repository root to rebuild the animation:

```powershell
python -m pixelai composite --layer samples/showcase/banner/background.png --layer samples/showcase/banner/github.png:x=33:y=166 --layer samples/showcase/stack_car_turntable.gif:x=351:y=73 --layer samples/showcase/banner/dolphin.gif:x=488:y=33 --layer samples/showcase/banner/monster.gif:x=605:y=39 --width 800 --height 250 --frames 96 --fps 12 -o samples/showcase/pixelai-tools-banner.gif
```

The three source frame cycles repeat exactly at frame 96. GIF timing rounds the
requested 12 fps to 80 ms per frame (12.5 fps). The composition uses a shared
frame clock; playback speeds are adapted to that clock.

For the static cover, use `--frames 1 --scale 2` and the PNG output path.
