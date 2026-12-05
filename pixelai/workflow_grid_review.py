"""Read-only geometry review for a selected GIF reference crop."""

from PIL import Image, ImageDraw

from pixelai.grid_detect import GridDetectionResult
from pixelai.grid_reconstruct import render_grid_overlay


def manual_crop_grid(size, native):
    cols, rows = native
    width, height = size
    return GridDetectionResult(width / cols, height / rows, cols, rows, 0, 0, "native_size", "manual")


def write_grid_review(directory, source, repaired, *, native, frame, patched=False):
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
    sheet = Image.new("RGB", (3 * col, second + h + 20), "#242830")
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
        for image, y in ((enlarged, top), (repaired, second)):
            panel = Image.new("RGBA", image.size, color)
            panel.alpha_composite(image)
            sheet.paste(panel.convert("RGB"), (x, y))
    sheet.save(directory / "review.png")
    return {**report, "overlay": "grid.png", "comparison": "review.png", "display_zoom": zoom}
