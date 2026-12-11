"""Readable PNG evidence for animation-check findings."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from pixelai.animation_qa import _split_delta, _visible


def _font(name, size):
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        try:
            return ImageFont.load_default(size=size)
        except TypeError:  # Pillow 10.0
            return ImageFont.load_default()


_TRANSLATIONS = {
    "empty_frame": "Cuadro vacío", "duration_missing": "Duración ausente",
    "duplicate_frame": "Cuadro duplicado", "timing_spike": "Pausa atípica",
    "partial_alpha": "Transparencia parcial",
    "border_pop": "Contacto súbito con el borde", "stray_pixel": "Píxel aislado",
    "silhouette_pop": "Salto de silueta", "palette_flicker": "Parpadeo de color",
    "rough_loop_seam": "Empalme brusco en bucle",
    "foot_slip": "Apoyo desplazado", "foot_off_ground": "Pie fuera del suelo",
    "socket_gap": "Separación entre anclajes", "disconnected_sockets": "Partes desconectadas",
    "missing_socket": "Anclaje ausente", "socket_off_sprite": "Anclaje fuera del dibujo",
    "pose_jump": "Salto entre poses", "ground_jump": "Salto del ancla de suelo",
}
# The JSON contains all results. Cap the sheet's height for large reports.
_MAX_ROWS = 18


_SEAM_COLORS = {"removed": "#FF906F", "added": "#6BE5F4", "modified": "#F6D46C"}
_SEAM_LABELS = {"removed": "salen", "added": "entran", "modified": "cambian"}


def _seam_map(before, after):
    """Render a bounded shared-grid map; never round a relative pivot shift."""
    dx, dy = (a - b for a, b in zip(before.pivot, after.pivot, strict=True))
    if dx != int(dx) or dy != int(dy):
        return None, False

    old, new = _visible(before), _visible(after)
    changes = _split_delta(old, new)
    colors = {point: _SEAM_COLORS[kind] for kind, points in changes.items() for point in points}
    union = old.keys() | new.keys()
    min_x, max_x = min(x for x, _ in union), max(x for x, _ in union)
    min_y, max_y = min(y for _, y in union), max(y for _, y in union)
    w, h = round(max_x-min_x)+1, round(max_y-min_y)+1
    shown_w, shown_h = min(170, w), min(78, h)
    # Center a necessary native-size crop on the median changed location, not
    # on the frame center (which may be transparent or contain no changes).
    def offset(axis, minimum, extent, shown):
        points = sorted(point[axis] for point in colors)
        center = round(points[len(points)//2] - minimum) if points else extent//2
        return max(0, min(extent-shown, center-shown//2))

    left = offset(0, min_x, w, shown_w)
    top = offset(1, min_y, h, shown_h)
    native = Image.new("RGB", (shown_w, shown_h), "#182422")
    draw = ImageDraw.Draw(native)
    for x, y in union:
        u, v = round(x-min_x)-left, round(y-min_y)-top
        if 0 <= u < shown_w and 0 <= v < shown_h:
            draw.point((u, v), fill=colors.get((x, y), "#536762"))
    zoom = min(6, 170//shown_w, 78//shown_h)
    return native.resize((shown_w*zoom, shown_h*zoom), Image.Resampling.NEAREST), (w, h) != (shown_w, shown_h)


def _draw_seam_panel(image, draw, before, after, counts, y, head, detail, mono):
    x = 400
    draw.rounded_rectangle((x, y+22, x+182, y+148), radius=8,
                           fill="#24302E", outline="#4D605A")
    tile, cropped = _seam_map(before, after)
    title = "Cambios final → inicio" if not cropped else "Cambios · recorte"
    draw.text((x+9, y+26), title, font=head, fill="#E8EEE5")
    if tile is None:
        draw.text((x+9, y+61), "Pivotes en rejillas distintas.\nConsulta los recuentos.", font=detail, fill="#BCD0C8")
    else:
        image.paste(tile, (x+(182-tile.width)//2, y+47+(78-tile.height)//2))
    for idx, (key, label) in enumerate(_SEAM_LABELS.items()):
        u = x+9+idx*56
        draw.text((u, y+126), label, font=mono, fill=_SEAM_COLORS[key])
        draw.text((u, y+136), str(counts[key]), font=mono, fill=_SEAM_COLORS[key])


def write_sheet(report, clips, output: Path):
    """Render nearest-neighbor visual evidence. Rules for other assets stay textual."""
    by_name = {clip.name: clip for clip in clips}
    selected = report["issues"][:_MAX_ROWS]
    rows = [(f, by_name.get(f.get("clip")) if "frame_index" in f else None) for f in selected]
    if not rows:
        rows = [(None, c) for c in clips[:_MAX_ROWS]]
    panel_w, panel_h, row_h = 182, 126, 164
    image = Image.new("RGB", (600, 109 + row_h * len(rows)), "#141C1E")
    d = ImageDraw.Draw(image)
    title = _font("DejaVuSans-Bold.ttf", 22)
    head = _font("DejaVuSans-Bold.ttf", 14)
    detail = _font("DejaVuSans.ttf", 11)
    mono = _font("DejaVuSansMono.ttf", 10)
    d.text((18, 15), "DETECTOR DE FALLOS · PIXELBOT", fill="#F1F3E5", font=title)
    counts = report["summary"]
    errors, warnings = counts["error"], counts["warning"]
    err_label, warn_label = ("error" if errors == 1 else "errores"), ("aviso" if warnings == 1 else "avisos")
    d.text((19, 47), f"{errors} {err_label} / {warnings} {warn_label}   ·   perfil {report['profile']}",
           fill="#B7C8C3", font=head)
    d.text((19, 66), "Cuadros ampliados sin suavizado. El recuadro brillante indica qué revisar.",
           fill="#A2B6B0", font=detail)
    for row, (finding, clip) in enumerate(rows):
        y = 88 + row * row_h
        if finding:
            color = "#F79382" if finding["severity"] == "error" else "#F1C782"
            code = finding["code"]
            label = _TRANSLATIONS.get(code, code)
        else:
            color, label = "#B9E58D", "Sin hallazgos automáticos"
        name = clip.name if clip else (finding.get("clip") or "reglas")
        suffix = f" [{finding['frame_index']}]" if finding and "frame_index" in finding else ""
        d.text((19, y), f"{name[:26]}{suffix}  ·  {label}", font=head, fill=color)
        if not clip:
            d.rounded_rectangle((18, y+23, 581, y+145), radius=8, fill="#253231", outline="#55645F")
            m = finding["metrics"]
            d.text((30, y+37), f"Regla: {str(m.get('check', ''))[:48]}", fill="#E8EEE5", font=head)
            d.text((30, y+62), f"Celda: {finding.get('frame_id', '?')}   ·   {finding['code']}",
                   fill=color, font=mono)
            if "distance_px" in m or "changed_pixels" in m:
                k = "distance_px" if "distance_px" in m else "changed_pixels"
                d.text((30, y+84), f"{m[k]} px (límite: {m.get('limit', '?')})", fill="#B7C8C3", font=detail)
            continue
        focus = finding["frame_index"] if finding else 0
        indices = (finding.get("neighbor_indices", []) if finding else [])
        if len(indices) == 2:
            choice = [indices[0], focus, indices[1]]
        elif len(indices) == 1:
            choice = [indices[0], focus, None]
        else:
            choice = [(focus-1 if focus > 0 else None), focus,
                      (focus+1 if focus+1 < len(clip.frames) else None)]
        present = [clip.frames[i].image.size for i in choice if i is not None]
        # Shared integer zoom, never warp a single frame. Large frames are cropped at 1x.
        zoom = max(1, min(6, 170 // max(w for w, _ in present), 98 // max(h for _, h in present)))
        for col, i in enumerate(choice):
            if i is None:
                continue
            f = clip.frames[i]
            x = 18 + col * 191
            d.rounded_rectangle((x, y+22, x+panel_w, y+22+panel_h), radius=8,
                                fill="#24302E", outline=color if i == focus else "#4D605A",
                                width=2 if i == focus else 1)
            w, h = f.image.size
            left, top = max(0, (w-170)//2), max(0, (h-98)//2)
            tile = f.image.crop((left, top, min(w, left+170), min(h, top+98)))
            z = tile.resize((tile.width*zoom, tile.height*zoom), Image.Resampling.NEAREST)
            sx = x + (panel_w-z.width)//2
            sy = y+26+(99-z.height)//2
            image.paste(z, (sx, sy), z)
            if finding and i == focus and finding["code"] == "stray_pixel":
                for px, py in finding["metrics"]["pixels"]:
                    xx, yy = round(px)-left, round(py)-top
                    if 0 <= xx < tile.width and 0 <= yy < tile.height:
                        u, v = sx+xx*zoom, sy+yy*zoom
                        d.rectangle((u-1, v-1, u+zoom, v+zoom), outline=color, width=1)
            cut = " · recorte" if tile.size != f.image.size else ""
            d.text((x+9, y+130), f"{i}   {f.duration} ms   {zoom}×{cut}", font=mono, fill="#BCD0C8")
        if finding and finding["code"] == "rough_loop_seam":
            _draw_seam_panel(image, d, clip.frames[indices[0]], clip.frames[focus],
                             finding["metrics"]["changed_pixels_by_kind"], y, head, detail, mono)
    extra = max(0, len(report["issues"]) - len(selected))
    if extra:
        d.text((18, image.height-15), f"+{extra} hallazgos en el JSON", font=mono, fill="#A2B6B0")
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, optimize=True)
