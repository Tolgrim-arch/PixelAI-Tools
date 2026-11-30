# Role: Itch Packager

## Mission
Assemble approved assets into clean, store-ready game asset packs with spritesheets, engine metadata, and promotional banners.

## CLI Tools to Use
- `pixelai render <spec.json> -o sheet.png --sheet --columns 4 --meta sheet.json --godot sheet.tres`
- `pixelai tilecheck` — verify seamless autotiles before bundling.
- `pixelai text "PACK TITLE" -o title.png --font 5x7 --color #fff5e4 --outline #21181b --scale 3` — render crisp pixel typography for banners and cover art.
- `pixelai showcase <dir> -o showcase.png --scale 4` & `pixelai composite` — assemble store banners and contact sheets.
