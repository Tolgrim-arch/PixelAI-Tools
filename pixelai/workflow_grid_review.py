"""Read-only geometry review for a selected GIF reference crop."""

from PIL import Image, ImageDraw

from pixelai.grid_detect import GridDetectionResult
from pixelai.grid_reconstruct import render_grid_overlay


def manual_crop_grid(size, native):
    cols, rows = native
    width, height = size
    return GridDetectionResult(width / cols, height / rows, cols, rows, 0, 0, "native_size", "manual")


def _edge_contacts(image, crop, canvas):
    """Describe visible cells along the crop rim; contact alone isn't clipping."""
    x, y, right, bottom = crop
    width, height = image.size
    alpha = image.getchannel("A")
    sides = (
        ("left", (0, 0, 1, height), x == 0),
        ("top", (0, 0, width, 1), y == 0),
        ("right", (width - 1, 0, width, height), right == canvas[0]),
        ("bottom", (0, height - 1, width, height), bottom == canvas[1]),
    )
    result = {}
    for name, rect, at_source_edge in sides:
        values = alpha.crop(rect).tobytes()
        spans = []
        start = None
        for at, visible in enumerate(values + b"\0"):
            if visible and start is None:
                start = at
            elif not visible and start is not None:
                spans.append([start, at])
                start = None
        if spans:
            result[name] = {
                "visible_cells": sum(end - start for start, end in spans),
                "spans": spans,
                "at_source_edge": at_source_edge,
            }
    return result


def _mark_contacts(draw, x, y, w, h, scale, contacts):
    for side, contact in contacts.items():
        for start, stop in contact["spans"]:
            lo, hi = start * scale, stop * scale - 1
            if side in ("left", "right"):
                col = x - 3 if side == "left" else x + w + 1
                line = (col, y + lo, col, y + hi)
            else:
                row = y - 3 if side == "top" else y + h + 1
                line = (x + lo, row, x + hi, row)
            draw.line(line, fill="#ffbd72", width=2)


def write_grid_review(directory, source, repaired, *, native, frame, crop, canvas, patched=False):
    grid = manual_crop_grid(source.size, native)
    report = {
        "status": "review_required",
        "source_size": list(source.size),
        "native_size": list(native),
        "step": [round(grid.step_x, 4), round(grid.step_y, 4)],
        "offset": [0, 0],
        "source_frame": frame,
        "source_includes_matte_patch": patched,
        "next_step": "Check that the cuts follow real pixel edges. If they drift, adjust the crop or native_size.",
    }
    contacts = _edge_contacts(repaired, crop, canvas)
    if contacts:
        outer = [side for side, data in contacts.items() if data["at_source_edge"]]
        inner = [side for side, data in contacts.items() if not data["at_source_edge"]]
        guidance = []
        if inner:
            guidance.append("Try a wider crop on " + ", ".join(inner) + " without changing the grid scale.")
        if outer:
            guidance.append("At the source edge on " + ", ".join(outer) + "; look for an uncropped source if details are missing.")
        report["crop_edge_review"] = {
            "status": "possible_clipping",
            "sides": contacts,
            "next_step": " ".join(guidance),
        }
    if source.width * source.height > 4_000_000 or max(native) > 512:
        return {**report, "status": "sheet_budget_exceeded",
                "next_step": "Review a smaller representative crop on the same grid."}

    directory.mkdir(parents=True)
    render_grid_overlay(source, grid, snap_cuts=False).save(directory / "grid.png")
    w, h = native
    zoom = min(4, max(1, 256 // max(native)))
    display = w * zoom, h * zoom
    pad = 12
    col = max(185, display[0] + 2 * pad)
    top, second = 54, 54 + display[1] + 30
    sheet = Image.new("RGB", (3 * col, second + h + (40 if contacts else 20)), "#242830")
    draw = ImageDraw.Draw(sheet)
    draw.text((pad, 8), f"GIF frame {frame} | {source.width}x{source.height} -> {w}x{h} | "
                        f"step {grid.step_x:.2f}, {grid.step_y:.2f}px", fill="#f8f6ee")
    draw.text((pad, top - 17), "Source crop (patched)" if patched else "Source crop", fill="#f8f6ee")
    panel = Image.new("RGBA", display, "#eeeadd")
    panel.alpha_composite(source.resize(display, Image.Resampling.LANCZOS))
    sheet.paste(panel.convert("RGB"), (pad, top))
    enlarged = repaired.resize(display, Image.Resampling.NEAREST)
    for i, (label, color) in enumerate((("Light", "#eeeadd"), ("Dark", "#141b26")), 1):
        x = pad + i * col
        draw.text((x, top - 17), f"{label} | {zoom}x", fill="#f8f6ee")
        draw.text((x, second - 17), f"{label} | 1x", fill="#f8f6ee")
        for image, y, scale in ((enlarged, top, zoom), (repaired, second, 1)):
            panel = Image.new("RGBA", image.size, color)
            panel.alpha_composite(image)
            sheet.paste(panel.convert("RGB"), (x, y))
            _mark_contacts(draw, x, y, image.width, image.height, scale, contacts)
    if contacts:
        draw.text((pad, second + h + 16), "Amber marks: visible cells touch the crop rim. Check for missing pixels.",
                  fill="#ffbd72")
    sheet.save(directory / "review.png")
    return {**report, "overlay": "grid.png", "comparison": "review.png", "display_zoom": zoom}
