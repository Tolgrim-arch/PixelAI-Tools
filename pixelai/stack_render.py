"""Sprite-stack renderer, multi-directional baker, QA check sheet, and HTML viewer.

Renders horizontal slice strips bottom-to-top using nearest-neighbor rotation,
camera pitch squash, and vertical lift, adhering to PixelAI-Tools' aesthetic
standard (lineless interior + 1px external silhouette outline by default, or
pure lineless when requested).
"""

from __future__ import annotations

import base64
import io
import json
import math
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw

from pixelai.stack_core import ExtractedViews, RGBA, _clamp_u8

DEFAULT_OUTLINE_COLOR: RGBA = (24, 18, 28, 255)


def _split_strip(strip: Image.Image, slice_count: int) -> List[Image.Image]:
    if slice_count <= 0:
        raise ValueError("slice_count must be positive.")
    w, h = strip.size
    if w % slice_count != 0:
        raise ValueError(
            f"Slice strip width ({w}) is not divisible by slice_count ({slice_count})."
        )
    sw = w // slice_count
    rgba = strip.convert("RGBA")
    return [rgba.crop((i * sw, 0, (i + 1) * sw, h)) for i in range(slice_count)]


# RGB multipliers preserve local shading. Warm and cool have similar luma.
_OUTLINE_RAMPS = {
    "neutral": (0.59, 0.59, 0.59),
    "warm": (0.61, 0.46, 0.40),
    "cool": (0.39, 0.49, 0.64),
}
OUTLINE_MODES = ("classic", *_OUTLINE_RAMPS)


def _apply_external_outline(
    img: Image.Image, outline_color: RGBA = DEFAULT_OUTLINE_COLOR, *, tone: str = "classic"
) -> Image.Image:
    """Apply a crisp 1px external silhouette outline (zero internal outlines)."""
    w, h = img.size
    src = img.convert("RGBA")
    out = src.copy()
    px = src.load()
    opx = out.load()
    if tone not in OUTLINE_MODES:
        raise ValueError(f"Unknown outline {tone!r}. Choose from {OUTLINE_MODES}")
    ramp = _OUTLINE_RAMPS.get(tone)
    inks = {}

    for y in range(h):
        for x in range(w):
            if px[x, y][3] >= 128:
                continue
            # Use the darkest touching surface at seams, independent of scan order.
            best = None
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] >= 128:
                    if ramp is None:
                        opx[x, y] = outline_color
                        break
                    r, g, b, _ = px[nx, ny]
                    candidate = (54 * r + 183 * g + 19 * b, r, g, b)
                    if best is None or candidate < best:
                        best = candidate
            if best is not None:
                if best not in inks:
                    inks[best] = tuple(round(v * f) for v, f in zip(best[1:], ramp)) + (255,)
                opx[x, y] = inks[best]
    return out


def _compute_frame_canvas_size(
    slice_w: int,
    slice_d: int,
    slice_count: int,
    squash: float,
    spacing: float,
    pad: int = 4,
) -> Tuple[int, int]:
    diag = int(math.ceil(math.hypot(slice_w, slice_d)))
    frame_w = diag + pad * 2
    stack_lift = int(math.ceil(max(0, slice_count - 1) * spacing))
    frame_h = int(math.ceil(diag * max(0.15, squash))) + stack_lift + pad * 2
    return max(8, frame_w), max(8, frame_h)


def render_stack_angle(
    strip: Image.Image,
    slice_count: int,
    angle_deg: float = 0.0,
    squash: float = 0.5,
    spacing: float = 1.0,
    scale: int = 1,
    style: str = "ext_outline",
    outline_color: RGBA = DEFAULT_OUTLINE_COLOR,
    normal_strip: Optional[Image.Image] = None,
    emissive_strip: Optional[Image.Image] = None,
    material_strip: Optional[Image.Image] = None,
    light_dir: Optional[Tuple[float, float, float]] = None,
    ambient: float = 0.55,
    canvas_size: Optional[Tuple[int, int]] = None,
    outline: str = "classic",
) -> Image.Image:
    """Render a slice strip at a specific yaw angle (degrees) using nearest-neighbor stacking."""
    slices = _split_strip(strip, slice_count)
    sw, sd = slices[0].size
    norm_slices = _split_strip(normal_strip, slice_count) if normal_strip is not None else None
    emis_slices = _split_strip(emissive_strip, slice_count) if emissive_strip is not None else None
    mat_slices = _split_strip(material_strip, slice_count) if material_strip is not None else None

    if canvas_size is None:
        fw, fh = _compute_frame_canvas_size(sw, sd, slice_count, squash, spacing)
    else:
        fw, fh = canvas_size

    frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    rad = math.radians(angle_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)

    # Normalize light direction and half-vector for specular highlights if provided
    l_vec: Optional[Tuple[float, float, float]] = None
    h_vec: Optional[Tuple[float, float, float]] = None
    if light_dir is not None and norm_slices is not None:
        lx, ly, lz = light_dir
        lmag = math.sqrt(lx * lx + ly * ly + lz * lz) or 1.0
        l_vec = (lx / lmag, ly / lmag, lz / lmag)
        # Camera view vector for orthographic pitched stack: (0, -0.5, 0.866)
        hx, hy, hz = l_vec[0], l_vec[1] - 0.5, l_vec[2] + 0.866
        hmag = math.sqrt(hx * hx + hy * hy + hz * hz) or 1.0
        h_vec = (hx / hmag, hy / hmag, hz / hmag)

    # Ground contact center near bottom-center of frame
    diag = math.hypot(sw, sd)
    base_cx = fw * 0.5
    base_cy = fh - (diag * max(0.15, squash)) * 0.5 - 3.0

    for z in range(slice_count):
        sl = slices[z]
        if sl.getbbox() is None:
            continue

        # Optional per-slice directional lighting using normal + material maps
        if l_vec is not None and norm_slices is not None:
            nsl = norm_slices[z]
            esl = emis_slices[z] if emis_slices is not None else None
            msl = mat_slices[z] if mat_slices is not None else None
            lit = sl.copy()
            lpx = lit.load()
            npx = nsl.load()
            epx = esl.load() if esl is not None else None
            mpx = msl.load() if msl is not None else None
            for sy in range(sd):
                for sx in range(sw):
                    r, g, b, a = lpx[sx, sy]
                    if a < 128:
                        continue
                    if epx is not None and epx[sx, sy][3] >= 128:
                        continue  # Emissive pixels stay self-lit
                    nr, ng, nb, na = npx[sx, sy]
                    if na >= 128:
                        nx = (nr / 255.0) * 2.0 - 1.0
                        ny = (ng / 255.0) * 2.0 - 1.0
                        nz = (nb / 255.0) * 2.0 - 1.0
                        # Rotate normal in XY by yaw angle
                        rnx = nx * cos_a - ny * sin_a
                        rny = nx * sin_a + ny * cos_a
                        ndotl = max(0.0, rnx * l_vec[0] + rny * l_vec[1] + nz * l_vec[2])
                        shade = ambient + (1.0 - ambient) * ndotl * 1.15
                        sr, sg, sb = r * shade, g * shade, b * shade
                        if mpx is not None and h_vec is not None and mpx[sx, sy][3] >= 128:
                            _, rough_u8, metal_u8, _ = mpx[sx, sy]
                            rough = rough_u8 / 255.0
                            metal = metal_u8 / 255.0
                            smoothness = max(0.0, 1.0 - rough)
                            ndoth = max(0.0, rnx * h_vec[0] + rny * h_vec[1] + nz * h_vec[2])
                            spec_exp = 6.0 + smoothness * 28.0
                            spec = (ndoth ** spec_exp) * smoothness * (0.35 + 0.55 * metal)
                            if spec > 0.01:
                                spec_boost = spec * 255.0
                                sr += spec_boost * (0.4 + 0.6 * (r / 255.0) * metal + (1.0 - metal) * 0.6)
                                sg += spec_boost * (0.4 + 0.6 * (g / 255.0) * metal + (1.0 - metal) * 0.6)
                                sb += spec_boost * (0.4 + 0.6 * (b / 255.0) * metal + (1.0 - metal) * 0.6)
                        lpx[sx, sy] = (_clamp_u8(sr), _clamp_u8(sg), _clamp_u8(sb), a)
            sl = lit

        rot = sl.rotate(angle_deg, resample=Image.Resampling.NEAREST, expand=True)
        rw, rh = rot.size
        sq_h = max(1, int(round(rh * max(0.15, squash))))
        squashed = rot.resize((rw, sq_h), Image.Resampling.NEAREST)

        paste_x = int(round(base_cx - rw * 0.5))
        paste_y = int(round(base_cy - sq_h * 0.5 - z * spacing))
        frame.alpha_composite(squashed, (paste_x, paste_y))

    if style == "ext_outline":
        frame = _apply_external_outline(frame, outline_color=outline_color, tone=outline)

    if scale > 1:
        frame = frame.resize((frame.width * scale, frame.height * scale), Image.Resampling.NEAREST)

    return frame


def bake_directions_sheet(
    strip: Image.Image,
    slice_count: int,
    directions: int = 16,
    cols: Optional[int] = None,
    squash: float = 0.5,
    spacing: float = 1.0,
    scale: int = 1,
    style: str = "ext_outline",
    normal_strip: Optional[Image.Image] = None,
    emissive_strip: Optional[Image.Image] = None,
    material_strip: Optional[Image.Image] = None,
    light_dir: Optional[Tuple[float, float, float]] = None,
    outline: str = "classic",
) -> Tuple[Image.Image, Dict[str, Any]]:
    """Bake a multi-directional spritesheet PNG (e.g. 16 angles) and metadata dict."""
    n = max(1, int(directions))
    grid_cols = cols if (cols is not None and cols > 0) else int(math.ceil(math.sqrt(n)))
    grid_rows = int(math.ceil(n / float(grid_cols)))

    sw = strip.width // slice_count
    sd = strip.height
    base_size = _compute_frame_canvas_size(sw, sd, slice_count, squash, spacing)

    frames: List[Image.Image] = []
    angles: List[float] = []
    for i in range(n):
        ang = (360.0 * i) / float(n)
        angles.append(round(ang, 2))
        frames.append(
            render_stack_angle(
                strip,
                slice_count=slice_count,
                angle_deg=ang,
                squash=squash,
                spacing=spacing,
                scale=scale,
                style=style,
                outline=outline,
                normal_strip=normal_strip,
                emissive_strip=emissive_strip,
                material_strip=material_strip,
                light_dir=light_dir,
                canvas_size=base_size,
            )
        )

    fw, fh = frames[0].size
    sheet = Image.new("RGBA", (fw * grid_cols, fh * grid_rows), (0, 0, 0, 0))
    for i, fr in enumerate(frames):
        r = i // grid_cols
        c = i % grid_cols
        sheet.paste(fr, (c * fw, r * fh), fr)

    meta: Dict[str, Any] = {
        "directions": n,
        "cols": grid_cols,
        "rows": grid_rows,
        "frame_width": fw,
        "frame_height": fh,
        "slice_width": sw,
        "slice_depth": sd,
        "slices": slice_count,
        "squash": squash,
        "spacing": spacing,
        "scale": scale,
        "style": style,
        "angles_deg": angles,
    }
    if style == "ext_outline":
        meta["outline"] = outline
    return sheet, meta


def render_turntable_gif(
    strip: Image.Image,
    slice_count: int,
    out_path: str,
    frames: int = 24,
    fps: int = 12,
    squash: float = 0.5,
    spacing: float = 1.0,
    scale: int = 2,
    style: str = "ext_outline",
    normal_strip: Optional[Image.Image] = None,
    emissive_strip: Optional[Image.Image] = None,
    material_strip: Optional[Image.Image] = None,
    light_dir: Optional[Tuple[float, float, float]] = None,
    outline: str = "classic",
) -> Dict[str, Any]:
    """Render and save a 360-degree animated GIF turntable."""
    n = max(4, int(frames))
    sw = strip.width // slice_count
    sd = strip.height
    base_size = _compute_frame_canvas_size(sw, sd, slice_count, squash, spacing)

    rendered: List[Image.Image] = []
    for i in range(n):
        ang = (360.0 * i) / float(n)
        rendered.append(
            render_stack_angle(
                strip,
                slice_count=slice_count,
                angle_deg=ang,
                squash=squash,
                spacing=spacing,
                scale=scale,
                style=style,
                outline=outline,
                normal_strip=normal_strip,
                emissive_strip=emissive_strip,
                material_strip=material_strip,
                light_dir=light_dir,
                canvas_size=base_size,
            )
        )

    duration_ms = max(20, int(round(1000.0 / max(1, fps))))
    rendered[0].save(
        out_path,
        save_all=True,
        append_images=rendered[1:],
        duration=duration_ms,
        loop=0,
        disposal=2,
    )
    return {
        "frames": n,
        "fps": fps,
        "width": rendered[0].width,
        "height": rendered[0].height,
        "path": out_path,
    }


def render_check_sheet(
    views: Optional[ExtractedViews],
    strip: Image.Image,
    slice_count: int,
    squash: float = 0.5,
    spacing: float = 1.0,
    style: str = "ext_outline",
    outline: str = "classic",
) -> Image.Image:
    """Render a diagnostic QA contact sheet: 4 views + 8-angle 360° sweep + exploded view."""
    sweep_frames = [
        render_stack_angle(
            strip,
            slice_count=slice_count,
            angle_deg=i * 45.0,
            squash=squash,
            spacing=spacing,
            scale=2,
            style=style,
            outline=outline,
        )
        for i in range(8)
    ]
    exploded = render_stack_angle(
        strip,
        slice_count=slice_count,
        angle_deg=35.0,
        squash=squash,
        spacing=max(2.0, spacing * 2.5),
        scale=2,
        style=style,
        outline=outline,
    )

    cell_w = max(f.width for f in sweep_frames) + 12
    cell_h = max(f.height for f in sweep_frames) + 20
    pad = 12

    top_row_h = 0
    top_row_w = 0
    if views is not None:
        v_list = [views.top, views.side, views.front, views.back]
        top_row_h = max(v.height * 2 for v in v_list) + 28
        top_row_w = sum(v.width * 2 + 24 for v in v_list) + pad * 2

    sweep_w = cell_w * 4 + pad * 2
    sweep_h = cell_h * 2 + pad * 2
    total_w = max(sweep_w + exploded.width + pad * 2, top_row_w, 320)
    total_h = top_row_h + sweep_h + pad * 2

    canvas = Image.new("RGBA", (total_w, total_h), (28, 30, 38, 255))
    draw = ImageDraw.Draw(canvas)

    y_cur = pad
    if views is not None:
        labels = [("TOP", views.top), ("SIDE", views.side), ("FRONT", views.front), ("BACK", views.back)]
        x_cur = pad
        for label, vim in labels:
            up = vim.resize((vim.width * 2, vim.height * 2), Image.Resampling.NEAREST)
            draw.text((x_cur, y_cur), label, fill=(210, 218, 232, 255))
            canvas.alpha_composite(up, (x_cur, y_cur + 14))
            x_cur += up.width + 24
        y_cur += top_row_h

    for idx, fr in enumerate(sweep_frames):
        r = idx // 4
        c = idx % 4
        x0 = pad + c * cell_w
        y0 = y_cur + r * cell_h
        draw.text((x0, y0), f"{idx * 45}deg", fill=(170, 182, 200, 255))
        canvas.alpha_composite(fr, (x0, y0 + 14))

    ex_x = sweep_w + pad
    draw.text((ex_x, y_cur), "EXPLODED", fill=(240, 200, 120, 255))
    canvas.alpha_composite(exploded, (ex_x, y_cur + 14))

    native_1x = render_stack_angle(
        strip,
        slice_count=slice_count,
        angle_deg=35.0,
        squash=squash,
        spacing=spacing,
        scale=1,
        style=style,
        outline=outline,
    )
    tile_w = max(native_1x.width + 12, 44)
    tile_h = max(native_1x.height + 12, 44)
    tile_y = y_cur + 14 + exploded.height + 12
    if tile_y + tile_h + 18 <= total_h:
        draw.text((ex_x, tile_y), "1:1 LIGHT / DARK", fill=(180, 195, 215, 255))
        ty = tile_y + 14
        draw.rectangle([ex_x, ty, ex_x + tile_w - 1, ty + tile_h - 1], fill=(232, 236, 242, 255))
        canvas.alpha_composite(
            native_1x,
            (ex_x + (tile_w - native_1x.width) // 2, ty + (tile_h - native_1x.height) // 2),
        )
        dx = ex_x + tile_w + 8
        if dx + tile_w <= total_w:
            draw.rectangle([dx, ty, dx + tile_w - 1, ty + tile_h - 1], fill=(20, 23, 32, 255))
            canvas.alpha_composite(
                native_1x,
                (dx + (tile_w - native_1x.width) // 2, ty + (tile_h - native_1x.height) // 2),
            )

    return canvas


def _img_to_data_uri(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def generate_interactive_viewer_html(
    strip: Image.Image,
    slice_count: int,
    normal_strip: Optional[Image.Image] = None,
    emissive_strip: Optional[Image.Image] = None,
    material_strip: Optional[Image.Image] = None,
    title: str = "PixelAI Sprite Stack Viewer",
) -> str:
    """Generate a self-contained HTML5 interactive sprite-stack viewer.

    Includes normal/material-aware lighting, Time of Day (Day/Sunset/Night),
    Weather (Rain/Snow with normZ snow-cap accumulation), Play modes
    (Turntable, Exploded, Slice Scan, Wind, Shatter), drag-and-drop PNG
    slice strip loading, 16-direction PNG export, and 360-degree WebM capture.
    """
    albedo_uri = _img_to_data_uri(strip)
    normal_uri = _img_to_data_uri(normal_strip) if normal_strip is not None else ""
    emissive_uri = _img_to_data_uri(emissive_strip) if emissive_strip is not None else ""
    material_uri = _img_to_data_uri(material_strip) if material_strip is not None else ""
    sw = strip.width // slice_count
    sd = strip.height
    meta_json = json.dumps(
        {
            "sliceWidth": sw,
            "sliceDepth": sd,
            "sliceCount": slice_count,
            "hasNormals": bool(normal_uri),
            "hasEmissive": bool(emissive_uri),
            "hasMaterials": bool(material_uri),
        }
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title}</title>
<style>
  :root {{
    --bg: #14161f;
    --panel: #1e2130;
    --text: #e6eaf2;
    --muted: #9aa4b8;
    --accent: #63b3ed;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: system-ui, -apple-system, sans-serif;
    display: flex;
    flex-direction: column;
    min-height: 100vh;
  }}
  header {{
    padding: 12px 20px;
    background: var(--panel);
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid #2c3147;
  }}
  main {{
    flex: 1;
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    padding: 16px;
    align-items: flex-start;
    justify-content: center;
  }}
  .stage {{
    background: #0e1017;
    border: 1px solid #2c3147;
    border-radius: 10px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    align-items: center;
    position: relative;
  }}
  .stage.dragover {{
    border-color: var(--accent);
    box-shadow: 0 0 0 2px rgba(99, 179, 237, 0.35);
  }}
  canvas {{
    image-rendering: pixelated;
    image-rendering: crisp-edges;
    cursor: grab;
  }}
  .hint {{
    margin-top: 8px;
    font-size: 11px;
    color: var(--muted);
  }}
  .controls {{
    background: var(--panel);
    border: 1px solid #2c3147;
    border-radius: 10px;
    padding: 16px;
    width: 300px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    font-size: 13px;
  }}
  label {{ display: flex; flex-direction: column; gap: 4px; color: var(--muted); }}
  .row {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  button {{
    background: #2b3148;
    color: var(--text);
    border: 1px solid #3c4463;
    border-radius: 6px;
    padding: 6px 9px;
    cursor: pointer;
    font-size: 12px;
  }}
  button:hover {{ background: #363e5c; }}
  button.primary {{ background: #2b6cb0; border-color: #4299e1; }}
  button.active {{ background: #3182ce; border-color: #63b3ed; }}
  select {{
    background: #141722;
    color: var(--text);
    border: 1px solid #3c4463;
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 12px;
  }}
</style>
</head>
<body>
<header>
  <strong>{title}</strong>
  <span id="metaInfo" style="color:var(--muted);font-size:12px;">{sw}x{sd}x{slice_count} slices · Drag to rotate · Shift+drag sun</span>
</header>
<main>
  <div class="stage" id="dropZone">
    <canvas id="view" width="440" height="440"></canvas>
    <div class="hint" id="stageHint">Drop any horizontal slice-strip PNG here to inspect</div>
  </div>
  <div class="controls">
    <div class="row">
      <button id="modeSpin" class="active">Turntable</button>
      <button id="modeExplode">Exploded</button>
      <button id="modeScan">Slice Scan</button>
      <button id="modeWind">Wind</button>
      <button id="modeShatter">Shatter</button>
      <button id="modeDrive">Play (Drive)</button>
      <button id="modeScene">Scene</button>
    </div>
    <div class="row" id="sceneTools" style="display:none;">
      <button id="addPropBtn">+ Add Prop</button>
      <button id="clearPropsBtn">Reset Scene</button>
      <input id="propFile" type="file" accept="image/png" style="display:none;" />
    </div>
    <label>Angle (<span id="angVal">35</span>°)
      <input id="ang" type="range" min="0" max="360" value="35" />
    </label>
    <label>Sun Azimuth (<span id="sunVal">45</span>°)
      <input id="sun" type="range" min="0" max="360" value="45" />
    </label>
    <label>Pitch / Squash (<span id="sqVal">0.50</span>)
      <input id="squash" type="range" min="0.2" max="1.0" step="0.05" value="0.5" />
    </label>
    <label>Slice Spacing (<span id="spVal">1.00</span>)
      <input id="spacing" type="range" min="0.5" max="4.0" step="0.25" value="1.0" />
    </label>
    <label>Zoom (<span id="zmVal">4</span>x)
      <input id="zoom" type="range" min="2" max="10" step="1" value="4" />
    </label>
    <label>Time of Day
      <select id="tod">
        <option value="day">Day</option>
        <option value="sunset">Sunset</option>
        <option value="night">Night (Emissive Glow)</option>
      </select>
    </label>
    <label>Weather
      <select id="weather">
        <option value="none">Clear</option>
        <option value="rain">Rain (Streaks &amp; Ripples)</option>
        <option value="snow">Snow (normZ Accumulation)</option>
      </select>
    </label>
    <label><input id="autoSpin" type="checkbox" checked /> Auto-rotate</label>
    <label><input id="groundShadow" type="checkbox" checked /> Projected Ground Shadow</label>
    <div class="row">
      <button id="export16" class="primary">Export 16-Dir PNG</button>
      <button id="recordWebm">Record 360° WebM</button>
    </div>
  </div>
</main>
<script>
const META = {meta_json};
const ALBEDO_URI = "{albedo_uri}";
const NORMAL_URI = "{normal_uri}";
const EMISSIVE_URI = "{emissive_uri}";
const MATERIAL_URI = "{material_uri}";

const canvas = document.getElementById("view");
const ctx = canvas.getContext("2d");
ctx.imageSmoothingEnabled = false;

const img = new Image();
const normImg = new Image();
const emisImg = new Image();
const matImg = new Image();

let ready = false;
let mode = "spin";
let angle = 35;
let sunDeg = 45;
let dragging = false;
let shiftDragging = false;
let lastX = 0;
let scanZ = 0;
let tSec = 0;
let shatterPhase = 0;

let litCanvas = null;
let litKey = "";
let albedoData = null;
let normalData = null;
let materialData = null;

const el = (id) => document.getElementById(id);

function extractImageData(image) {{
  const c = document.createElement("canvas");
  c.width = image.width;
  c.height = image.height;
  const cx = c.getContext("2d");
  cx.drawImage(image, 0, 0);
  return cx.getImageData(0, 0, c.width, c.height);
}}

function refreshSourceBuffers() {{
  albedoData = extractImageData(img);
  normalData = (META.hasNormals && normImg.complete && normImg.width === img.width) ? extractImageData(normImg) : null;
  materialData = (META.hasMaterials && matImg.complete && matImg.width === img.width) ? extractImageData(matImg) : null;
  litKey = "";
}}

function getLitStrip(sunAngleDeg, tod, weather) {{
  if (!albedoData || (!normalData && weather !== "snow" && tod === "day")) return img;
  const qSun = Math.round(sunAngleDeg / 10) * 10;
  const key = `${{qSun}}_${{tod}}_${{weather}}_${{albedoData.width}}`;
  if (litCanvas && litKey === key) return litCanvas;
  litKey = key;
  if (!litCanvas) litCanvas = document.createElement("canvas");
  litCanvas.width = albedoData.width;
  litCanvas.height = albedoData.height;
  const lctx = litCanvas.getContext("2d");
  const out = lctx.createImageData(albedoData.width, albedoData.height);
  const src = albedoData.data;
  const dst = out.data;
  const nrm = normalData ? normalData.data : null;
  const mat = materialData ? materialData.data : null;

  const sRad = (qSun * Math.PI) / 180;
  const lx = Math.cos(sRad) * 0.72;
  const ly = Math.sin(sRad) * 0.72;
  const lz = tod === "sunset" ? 0.35 : 0.68;
  const ambient = tod === "night" ? 0.36 : (tod === "sunset" ? 0.52 : 0.64);
  const tintR = tod === "sunset" ? 1.12 : (tod === "night" ? 0.78 : 1.0);
  const tintG = tod === "sunset" ? 0.92 : (tod === "night" ? 0.85 : 1.0);
  const tintB = tod === "sunset" ? 0.86 : (tod === "night" ? 1.15 : 1.0);

  for (let i = 0; i < src.length; i += 4) {{
    const a = src[i + 3];
    if (a === 0) continue;
    let r = src[i];
    let g = src[i + 1];
    let b = src[i + 2];
    let nz = 0.7;
    let shade = 1.0;
    let spec = 0.0;
    if (nrm && nrm[i + 3] > 0) {{
      const nx = (nrm[i] / 255) * 2 - 1;
      const ny = (nrm[i + 1] / 255) * 2 - 1;
      nz = (nrm[i + 2] / 255) * 2 - 1;
      const ndl = Math.max(0, nx * lx + ny * ly + nz * lz);
      let rough = 0.7;
      let metal = 0.0;
      if (mat && mat[i + 3] > 0) {{
        rough = mat[i + 1] / 255;
        metal = mat[i + 2] / 255;
      }}
      shade = ambient + (1.0 - ambient) * ndl;
      const hx = lx, hy = ly, hz = lz + 1.0;
      const hlen = Math.hypot(hx, hy, hz) || 1;
      const ndh = Math.max(0, (nx * hx + ny * hy + nz * hz) / hlen);
      const shininess = 4 + (1 - rough) * 28;
      spec = Math.pow(ndh, shininess) * (0.25 + 0.65 * (1 - rough)) * (1 + metal * 0.6);
    }}
    if (weather === "snow" && nz > 0.62) {{
      const snowMix = Math.min(0.85, (nz - 0.62) * 2.2);
      r = r * (1 - snowMix) + 242 * snowMix;
      g = g * (1 - snowMix) + 247 * snowMix;
      b = b * (1 - snowMix) + 255 * snowMix;
    }}
    dst[i] = Math.min(255, Math.max(0, Math.round(r * shade * tintR + spec * 220)));
    dst[i + 1] = Math.min(255, Math.max(0, Math.round(g * shade * tintG + spec * 220)));
    dst[i + 2] = Math.min(255, Math.max(0, Math.round(b * shade * tintB + spec * 235)));
    dst[i + 3] = a;
  }}
  lctx.putImageData(out, 0, 0);
  return litCanvas;
}}

img.onload = () => {{
  ready = true;
  refreshSourceBuffers();
  requestAnimationFrame(tick);
}};
normImg.onload = () => {{ if (ready) refreshSourceBuffers(); }};
matImg.onload = () => {{ if (ready) refreshSourceBuffers(); }};

img.src = ALBEDO_URI;
if (NORMAL_URI) normImg.src = NORMAL_URI;
if (EMISSIVE_URI) emisImg.src = EMISSIVE_URI;
if (MATERIAL_URI) matImg.src = MATERIAL_URI;

const modeButtons = ["modeSpin", "modeExplode", "modeScan", "modeWind", "modeShatter", "modeDrive", "modeScene"];
const keysDown = new Set();
const driveState = {{ x: 0, y: 0, speed: 0, heading: 35, dust: [] }};
const sceneProps = [];

window.addEventListener("keydown", (e) => {{
  const k = e.key.toLowerCase();
  if (["w", "a", "s", "d", "arrowup", "arrowdown", "arrowleft", "arrowright"].includes(k)) {{
    keysDown.add(k);
    if (mode === "drive") e.preventDefault();
  }}
}});
window.addEventListener("keyup", (e) => {{ keysDown.delete(e.key.toLowerCase()); }});

function addScenePropFromFile(file) {{
  if (!file || !file.type.startsWith("image/")) return;
  const reader = new FileReader();
  reader.onload = (ev) => {{
    const pImg = new Image();
    pImg.onload = () => {{
      const pDepth = pImg.height;
      const estSlices = Math.max(1, Math.round(pImg.width / Math.max(1, pDepth)));
      const pWidth = Math.max(1, Math.floor(pImg.width / estSlices));
      const idx = sceneProps.length;
      const ox = ((idx % 3) - 1) * 90 + (idx > 2 ? 35 : 0);
      const oy = (Math.floor(idx / 3) - 0.5) * 60;
      sceneProps.push({{ img: pImg, sw: pWidth, sd: pDepth, count: estSlices, x: ox, y: oy, angle: (idx * 55) % 360 }});
    }};
    pImg.src = ev.target.result;
  }};
  reader.readAsDataURL(file);
}}

function setMode(nextMode, activeId) {{
  mode = nextMode;
  if (nextMode === "shatter") shatterPhase = 0;
  if (nextMode === "drive") {{
    driveState.heading = angle;
    el("autoSpin").checked = false;
  }}
  el("sceneTools").style.display = nextMode === "scene" ? "flex" : "none";
  el("stageHint").textContent =
    nextMode === "drive"
      ? "Use WASD or Arrow keys to drive · Drag to orbit"
      : nextMode === "scene"
      ? "Scene Diorama: click + Add Prop or drop PNGs to place Y-sorted props"
      : "Drop any horizontal slice-strip PNG here to inspect";
  modeButtons.forEach((id) => el(id).classList.toggle("active", id === activeId));
}}
el("modeSpin").onclick = () => setMode("spin", "modeSpin");
el("modeExplode").onclick = () => setMode("explode", "modeExplode");
el("modeScan").onclick = () => setMode("scan", "modeScan");
el("modeWind").onclick = () => setMode("wind", "modeWind");
el("modeShatter").onclick = () => setMode("shatter", "modeShatter");
el("modeDrive").onclick = () => setMode("drive", "modeDrive");
el("modeScene").onclick = () => setMode("scene", "modeScene");
el("addPropBtn").onclick = () => el("propFile").click();
el("clearPropsBtn").onclick = () => {{ sceneProps.length = 0; }};
el("propFile").onchange = (e) => {{
  const f = e.target.files && e.target.files[0];
  if (f) addScenePropFromFile(f);
  e.target.value = "";
}};
el("ang").oninput = (e) => {{ angle = parseFloat(e.target.value); driveState.heading = angle; }};
el("sun").oninput = (e) => {{ sunDeg = parseFloat(e.target.value); }};

canvas.onpointerdown = (e) => {{ dragging = true; shiftDragging = e.shiftKey; lastX = e.clientX; }};
window.onpointerup = () => {{ dragging = false; shiftDragging = false; }};
window.onpointermove = (e) => {{
  if (!dragging) return;
  const dx = e.clientX - lastX;
  lastX = e.clientX;
  if (shiftDragging) {{
    sunDeg = (sunDeg + dx * 0.9 + 360) % 360;
    el("sun").value = Math.round(sunDeg);
  }} else {{
    angle = (angle + dx * 0.8 + 360) % 360;
    el("ang").value = Math.round(angle);
  }}
}};

const dropZone = el("dropZone");
dropZone.addEventListener("dragover", (e) => {{ e.preventDefault(); dropZone.classList.add("dragover"); }});
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
dropZone.addEventListener("drop", (e) => {{
  e.preventDefault();
  dropZone.classList.remove("dragover");
  const file = e.dataTransfer.files && e.dataTransfer.files[0];
  if (!file || !file.type.startsWith("image/")) return;
  const reader = new FileReader();
  reader.onload = () => {{
    const dropped = new Image();
    dropped.onload = () => {{
      const guessed = Math.max(1, Math.round(dropped.width / Math.max(1, dropped.height)));
      META.sliceCount = guessed;
      META.sliceWidth = Math.max(1, Math.floor(dropped.width / guessed));
      META.sliceDepth = dropped.height;
      META.hasNormals = false;
      META.hasEmissive = false;
      META.hasMaterials = false;
      img.src = reader.result;
      el("metaInfo").textContent = `${{META.sliceWidth}}x${{META.sliceDepth}}x${{META.sliceCount}} slices (dropped)`;
    }};
    dropped.src = reader.result;
  }};
  reader.readAsDataURL(file);
}});

function drawWeather(targetCtx, w, h, weather, t) {{
  if (weather === "rain") {{
    targetCtx.strokeStyle = "rgba(155, 205, 255, 0.45)";
    targetCtx.lineWidth = 1;
    for (let i = 0; i < 42; i++) {{
      const rx = ((i * 73 + t * 240) % (w + 40)) - 20;
      const ry = ((i * 97 + t * 480) % (h + 40)) - 20;
      targetCtx.beginPath();
      targetCtx.moveTo(rx, ry);
      targetCtx.lineTo(rx - 4, ry + 12);
      targetCtx.stroke();
    }}
    const rippleR = ((t * 28) % 24) + 4;
    targetCtx.strokeStyle = "rgba(155, 205, 255, 0.25)";
    targetCtx.beginPath();
    targetCtx.ellipse(w * 0.5, h * 0.72, rippleR * 1.8, rippleR * 0.6, 0, 0, Math.PI * 2);
    targetCtx.stroke();
  }} else if (weather === "snow") {{
    targetCtx.fillStyle = "rgba(240, 248, 255, 0.85)";
    for (let i = 0; i < 48; i++) {{
      const sx = ((i * 59 + Math.sin(t * 1.5 + i) * 18) % w + w) % w;
      const sy = ((i * 83 + t * 55) % h);
      targetCtx.fillRect(Math.round(sx), Math.round(sy), 2, 2);
    }}
  }}
}}

function drawStackInstance(targetCtx, stripSrc, sw, sd, count, cx, cy, deg, squash, spacing, zoom, tod, maxZ, showShadow, allowEmissive) {{
  const rad = (deg * Math.PI) / 180;
  const limit = Math.min(count, maxZ);
  if (showShadow) {{
    const sRad = (sunDeg * Math.PI) / 180;
    const shX = cx - Math.cos(sRad) * 10;
    const shY = cy + 6;
    targetCtx.save();
    targetCtx.fillStyle = tod === "night" ? "rgba(0,0,0,0.45)" : "rgba(0,0,0,0.28)";
    targetCtx.beginPath();
    targetCtx.ellipse(shX, shY, sw * zoom * 0.48, sd * zoom * squash * 0.48, 0, 0, Math.PI * 2);
    targetCtx.fill();
    targetCtx.restore();
  }}
  for (let z = 0; z < limit; z++) {{
    let ox = 0;
    let oy = 0;
    if (mode === "wind") {{
      const ratio = z / Math.max(1, count - 1);
      ox = Math.sin(tSec * 3.2 + z * 0.15) * ratio * ratio * zoom * 2.2;
    }} else if (mode === "shatter") {{
      const burst = Math.sin(Math.min(Math.PI, shatterPhase));
      const hash = Math.sin(z * 12.9898) * 43758.5453;
      const frac = hash - Math.floor(hash);
      const dir = frac * Math.PI * 2;
      ox = Math.cos(dir) * burst * zoom * 10;
      oy = -Math.abs(Math.sin(dir)) * burst * zoom * 12;
    }}
    targetCtx.save();
    targetCtx.translate(Math.round(cx + ox), Math.round(cy + oy - z * spacing * zoom));
    targetCtx.scale(zoom, zoom * squash);
    targetCtx.rotate(rad);
    targetCtx.drawImage(stripSrc, z * sw, 0, sw, sd, -Math.floor(sw / 2), -Math.floor(sd / 2), sw, sd);
    if (allowEmissive && tod === "night" && META.hasEmissive && emisImg.complete) {{
      targetCtx.globalCompositeOperation = "lighter";
      targetCtx.drawImage(emisImg, z * sw, 0, sw, sd, -Math.floor(sw / 2), -Math.floor(sd / 2), sw, sd);
    }}
    targetCtx.restore();
  }}
}}

function renderToCanvas(targetCtx, w, h, deg, squash, spacing, zoom, tod, weather, maxZ, showShadow) {{
  targetCtx.imageSmoothingEnabled = false;
  targetCtx.clearRect(0, 0, w, h);
  if (tod === "night") {{
    targetCtx.fillStyle = "#080b14";
    targetCtx.fillRect(0, 0, w, h);
  }} else if (tod === "sunset") {{
    targetCtx.fillStyle = "#241624";
    targetCtx.fillRect(0, 0, w, h);
  }}
  const sw = META.sliceWidth;
  const sd = META.sliceDepth;
  const cx = Math.floor(w / 2);
  const cy = Math.floor(h * 0.66);
  const stripSource = getLitStrip(sunDeg, tod, weather);

  if (mode === "drive") {{
    const gridStep = Math.max(16, zoom * 8);
    const ox = ((-driveState.x % gridStep) + gridStep) % gridStep;
    const oy = ((-driveState.y * squash % (gridStep * squash)) + gridStep * squash) % (gridStep * squash);
    targetCtx.save();
    targetCtx.strokeStyle = tod === "night" ? "rgba(99,179,237,0.16)" : "rgba(255,255,255,0.09)";
    targetCtx.lineWidth = 1;
    for (let gx = ox; gx < w; gx += gridStep) {{
      targetCtx.beginPath();
      targetCtx.moveTo(Math.round(gx), 0);
      targetCtx.lineTo(Math.round(gx), h);
      targetCtx.stroke();
    }}
    for (let gy = oy; gy < h; gy += Math.max(8, gridStep * squash)) {{
      targetCtx.beginPath();
      targetCtx.moveTo(0, Math.round(gy));
      targetCtx.lineTo(w, Math.round(gy));
      targetCtx.stroke();
    }}
    for (const p of driveState.dust) {{
      targetCtx.fillStyle = `rgba(210, 218, 232, ${{Math.max(0, p.life * 0.6)}})`;
      targetCtx.fillRect(Math.round(cx + (p.x - driveState.x)), Math.round(cy + (p.y - driveState.y) * squash), Math.max(2, zoom), Math.max(2, zoom));
    }}
    targetCtx.restore();
    drawStackInstance(targetCtx, stripSource, sw, sd, META.sliceCount, cx, cy, deg, squash, spacing, zoom, tod, maxZ, showShadow, true);
  }} else if (mode === "scene") {{
    const items = [
      {{ strip: stripSource, sw, sd, count: META.sliceCount, x: cx, y: cy, angle: deg, emissive: true }},
    ];
    for (const p of sceneProps) {{
      items.push({{ strip: p.img, sw: p.sw, sd: p.sd, count: p.count, x: cx + p.x, y: cy + p.y * squash, angle: (p.angle + deg * 0.25) % 360, emissive: false }});
    }}
    items.sort((a, b) => a.y - b.y);
    for (const it of items) {{
      drawStackInstance(targetCtx, it.strip, it.sw, it.sd, it.count, it.x, it.y, it.angle, squash, spacing, zoom, tod, it.count, showShadow, it.emissive);
    }}
  }} else {{
    drawStackInstance(targetCtx, stripSource, sw, sd, META.sliceCount, cx, cy, deg, squash, spacing, zoom, tod, maxZ, showShadow, true);
  }}
  drawWeather(targetCtx, w, h, weather, tSec);
}}

el("export16").onclick = () => {{
  const squash = parseFloat(el("squash").value);
  const spacing = parseFloat(el("spacing").value);
  const cell = 96;
  const out = document.createElement("canvas");
  out.width = cell * 4;
  out.height = cell * 4;
  const octx = out.getContext("2d");
  octx.imageSmoothingEnabled = false;
  for (let i = 0; i < 16; i++) {{
    const tmp = document.createElement("canvas");
    tmp.width = cell;
    tmp.height = cell;
    renderToCanvas(tmp.getContext("2d"), cell, cell, i * 22.5, squash, spacing, 2, "day", "none", META.sliceCount, false);
    octx.drawImage(tmp, (i % 4) * cell, Math.floor(i / 4) * cell);
  }}
  const a = document.createElement("a");
  a.download = "sprite_stack_16dir.png";
  a.href = out.toDataURL("image/png");
  a.click();
}};

el("recordWebm").onclick = () => {{
  if (typeof MediaRecorder === "undefined" || !canvas.captureStream) {{
    alert("WebM recording is not supported in this browser.");
    return;
  }}
  const btn = el("recordWebm");
  btn.disabled = true;
  btn.textContent = "Recording 360°...";
  const stream = canvas.captureStream(30);
  const chunks = [];
  const recorder = new MediaRecorder(stream, {{ mimeType: "video/webm" }});
  recorder.ondataavailable = (e) => {{ if (e.data.size > 0) chunks.push(e.data); }};
  recorder.onstop = () => {{
    const blob = new Blob(chunks, {{ type: "video/webm" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.download = "sprite_stack_360.webm";
    a.href = url;
    a.click();
    URL.revokeObjectURL(url);
    btn.disabled = false;
    btn.textContent = "Record 360° WebM";
  }};
  recorder.start();
  setTimeout(() => recorder.stop(), 4000);
}};

function tick() {{
  if (ready) {{
    tSec += 0.016;
    if (mode === "shatter") shatterPhase = (shatterPhase + 0.04) % (Math.PI * 1.4);
    if (mode === "drive") {{
      const accel = (keysDown.has("w") || keysDown.has("arrowup") ? 0.28 : 0) - (keysDown.has("s") || keysDown.has("arrowdown") ? 0.22 : 0);
      const steer = (keysDown.has("d") || keysDown.has("arrowright") ? 1 : 0) - (keysDown.has("a") || keysDown.has("arrowleft") ? 1 : 0);
      driveState.speed = Math.max(-2.6, Math.min(4.2, (driveState.speed + accel) * 0.94));
      if (Math.abs(driveState.speed) > 0.05) {{
        driveState.heading = (driveState.heading + steer * 2.6 * Math.sign(driveState.speed) + 360) % 360;
      }} else if (steer !== 0) {{
        driveState.heading = (driveState.heading + steer * 1.4 + 360) % 360;
      }}
      const hRad = (driveState.heading * Math.PI) / 180;
      driveState.x += -Math.sin(hRad) * driveState.speed;
      driveState.y += Math.cos(hRad) * driveState.speed;
      angle = driveState.heading;
      el("ang").value = Math.round(angle);
      if (Math.abs(driveState.speed) > 0.7 && Math.random() < 0.45) {{
        driveState.dust.push({{ x: driveState.x + (Math.random() - 0.5) * 6, y: driveState.y + (Math.random() - 0.5) * 6, life: 1.0 }});
      }}
      for (let i = driveState.dust.length - 1; i >= 0; i--) {{
        driveState.dust[i].life -= 0.04;
        if (driveState.dust[i].life <= 0) driveState.dust.splice(i, 1);
      }}
    }} else if (el("autoSpin").checked && !dragging) {{
      angle = (angle + 0.8) % 360;
      el("ang").value = Math.round(angle);
    }}
    const squash = parseFloat(el("squash").value);
    const baseSpacing = parseFloat(el("spacing").value);
    const spacing = mode === "explode" ? baseSpacing * 2.5 : baseSpacing;
    const zoom = parseInt(el("zoom").value, 10);
    const tod = el("tod").value;
    const weather = el("weather").value;
    const showShadow = el("groundShadow").checked;
    el("angVal").textContent = Math.round(angle);
    el("sunVal").textContent = Math.round(sunDeg);
    el("sqVal").textContent = squash.toFixed(2);
    el("spVal").textContent = spacing.toFixed(2);
    el("zmVal").textContent = zoom;
    let maxZ = META.sliceCount;
    if (mode === "scan") {{
      scanZ = (scanZ + 0.15) % (META.sliceCount + 4);
      maxZ = Math.max(1, Math.floor(scanZ));
    }}
    renderToCanvas(ctx, canvas.width, canvas.height, angle, squash, spacing, zoom, tod, weather, maxZ, showShadow);
  }}
  requestAnimationFrame(tick);
}}
</script>
</body>
</html>
"""
