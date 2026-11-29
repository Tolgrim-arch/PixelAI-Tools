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


def _apply_external_outline(img: Image.Image, outline_color: RGBA = DEFAULT_OUTLINE_COLOR) -> Image.Image:
    """Apply a crisp 1px external silhouette outline (zero internal outlines)."""
    w, h = img.size
    src = img.convert("RGBA")
    out = src.copy()
    px = src.load()
    opx = out.load()

    for y in range(h):
        for x in range(w):
            if px[x, y][3] >= 128:
                continue
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] >= 128:
                    opx[x, y] = outline_color
                    break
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
        frame = _apply_external_outline(frame, outline_color=outline_color)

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
    """Generate a self-contained HTML5 interactive sprite-stack viewer with 16-dir PNG export."""
    albedo_uri = _img_to_data_uri(strip)
    emissive_uri = _img_to_data_uri(emissive_strip) if emissive_strip is not None else ""
    sw = strip.width // slice_count
    sd = strip.height
    meta_json = json.dumps(
        {
            "sliceWidth": sw,
            "sliceDepth": sd,
            "sliceCount": slice_count,
            "hasEmissive": bool(emissive_uri),
            "hasMaterials": material_strip is not None,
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
  }}
  canvas {{
    image-rendering: pixelated;
    image-rendering: crisp-edges;
    cursor: grab;
  }}
  .controls {{
    background: var(--panel);
    border: 1px solid #2c3147;
    border-radius: 10px;
    padding: 16px;
    width: 280px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    font-size: 13px;
  }}
  label {{ display: flex; flex-direction: column; gap: 4px; color: var(--muted); }}
  .row {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  button {{
    background: #2b3148;
    color: var(--text);
    border: 1px solid #3c4463;
    border-radius: 6px;
    padding: 7px 10px;
    cursor: pointer;
    font-size: 12px;
  }}
  button:hover {{ background: #363e5c; }}
  button.primary {{ background: #2b6cb0; border-color: #4299e1; }}
</style>
</head>
<body>
<header>
  <strong>{title}</strong>
  <span style="color:var(--muted);font-size:12px;">{sw}x{sd}x{slice_count} slices · Drag to rotate</span>
</header>
<main>
  <div class="stage">
    <canvas id="view" width="420" height="420"></canvas>
  </div>
  <div class="controls">
    <div class="row">
      <button id="modeSpin" class="primary">Turntable</button>
      <button id="modeExplode">Exploded</button>
      <button id="modeScan">Slice Scan</button>
    </div>
    <label>Angle (<span id="angVal">0</span>°)
      <input id="ang" type="range" min="0" max="360" value="35" />
    </label>
    <label>Pitch / Squash (<span id="sqVal">0.50</span>)
      <input id="squash" type="range" min="0.2" max="1.0" step="0.05" value="0.5" />
    </label>
    <label>Slice Spacing (<span id="spVal">1.0</span>)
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
    <label><input id="autoSpin" type="checkbox" checked /> Auto-rotate</label>
    <label><input id="extOutline" type="checkbox" checked /> 1px External Outline</label>
    <button id="export16" class="primary">Export 16-Direction PNG Sheet</button>
  </div>
</main>
<script>
const META = {meta_json};
const ALBEDO_URI = "{albedo_uri}";
const EMISSIVE_URI = "{emissive_uri}";

const canvas = document.getElementById("view");
const ctx = canvas.getContext("2d");
ctx.imageSmoothingEnabled = false;

const img = new Image();
const emisImg = new Image();
let ready = false;
let mode = "spin";
let angle = 35;
let dragging = false;
let lastX = 0;
let scanZ = 0;

img.onload = () => {{ ready = true; requestAnimationFrame(tick); }};
img.src = ALBEDO_URI;
if (EMISSIVE_URI) emisImg.src = EMISSIVE_URI;

const el = (id) => document.getElementById(id);
el("modeSpin").onclick = () => {{ mode = "spin"; }};
el("modeExplode").onclick = () => {{ mode = "explode"; }};
el("modeScan").onclick = () => {{ mode = "scan"; }};
el("ang").oninput = (e) => {{ angle = parseFloat(e.target.value); }};

canvas.onpointerdown = (e) => {{ dragging = true; lastX = e.clientX; }};
window.onpointerup = () => {{ dragging = false; }};
window.onpointermove = (e) => {{
  if (!dragging) return;
  angle = (angle + (e.clientX - lastX) * 0.8 + 360) % 360;
  lastX = e.clientX;
  el("ang").value = Math.round(angle);
}};

function renderToCanvas(targetCtx, w, h, deg, squash, spacing, zoom, tod, maxZ) {{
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
  const cy = Math.floor(h * 0.65);
  const rad = (deg * Math.PI) / 180;
  const limit = Math.min(META.sliceCount, maxZ);

  for (let z = 0; z < limit; z++) {{
    targetCtx.save();
    targetCtx.translate(cx, Math.round(cy - z * spacing * zoom));
    targetCtx.scale(zoom, zoom * squash);
    targetCtx.rotate(rad);
    targetCtx.drawImage(img, z * sw, 0, sw, sd, -Math.floor(sw / 2), -Math.floor(sd / 2), sw, sd);
    if (tod === "night" && META.hasEmissive && emisImg.complete) {{
      targetCtx.globalCompositeOperation = "lighter";
      targetCtx.drawImage(emisImg, z * sw, 0, sw, sd, -Math.floor(sw / 2), -Math.floor(sd / 2), sw, sd);
    }}
    targetCtx.restore();
  }}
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
    renderToCanvas(tmp.getContext("2d"), cell, cell, i * 22.5, squash, spacing, 2, "day", META.sliceCount);
    octx.drawImage(tmp, (i % 4) * cell, Math.floor(i / 4) * cell);
  }}
  const a = document.createElement("a");
  a.download = "sprite_stack_16dir.png";
  a.href = out.toDataURL("image/png");
  a.click();
}};

function tick() {{
  if (ready) {{
    if (el("autoSpin").checked && !dragging) {{
      angle = (angle + 0.8) % 360;
      el("ang").value = Math.round(angle);
    }}
    const squash = parseFloat(el("squash").value);
    const baseSpacing = parseFloat(el("spacing").value);
    const spacing = mode === "explode" ? baseSpacing * 2.5 : baseSpacing;
    const zoom = parseInt(el("zoom").value, 10);
    const tod = el("tod").value;
    el("angVal").textContent = Math.round(angle);
    el("sqVal").textContent = squash.toFixed(2);
    el("spVal").textContent = spacing.toFixed(2);
    el("zmVal").textContent = zoom;
    let maxZ = META.sliceCount;
    if (mode === "scan") {{
      scanZ = (scanZ + 0.15) % (META.sliceCount + 4);
      maxZ = Math.max(1, Math.floor(scanZ));
    }}
    renderToCanvas(ctx, canvas.width, canvas.height, angle, squash, spacing, zoom, tod, maxZ);
  }}
  requestAnimationFrame(tick);
}}
</script>
</body>
</html>
"""
