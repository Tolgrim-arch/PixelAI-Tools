"""Exporters for pixel art canvases, spritesheets, Godot .tres, and GIF animations."""

import json
import math
from pathlib import Path
from typing import Any
from PIL import GifImagePlugin, Image, PngImagePlugin
from pixelai.canvas import Canvas
from pixelai.animation_contract import durations_ms as validate_durations, clips_by_index, grid_places


def _canvas_to_image(canvas: Canvas) -> Image.Image:
    img = Image.new("RGBA", (canvas.width, canvas.height))
    img.putdata(canvas.pixels)
    return img


def _build_pnginfo(spec_json: str | None) -> PngImagePlugin.PngInfo | None:
    if not spec_json:
        return None
    info = PngImagePlugin.PngInfo()
    info.add_text("pixelai_spec", spec_json)
    return info


def extract_spec_from_png(path: str | Path) -> dict[str, Any]:
    """Extract the embedded pixelai JSON spec from a PNG's tEXt metadata."""
    with Image.open(path) as img:
        raw = img.info.get("pixelai_spec")
    if not raw:
        raise ValueError(f"No embedded pixelai_spec found in {path}")
    return json.loads(raw)


GIF_COLORS = 255  # one more index is kept for transparency


def _flat(img: Image.Image) -> list:
    return list(getattr(img, "get_flattened_data", img.getdata)())


def _rgba_to_gif_frame(img: Image.Image) -> Image.Image:
    """Convert an RGBA image into a P-mode GIF frame with index 0 reserved for transparency.

    A frame with up to 255 colors keeps every one of them exactly: a quantizer moves
    colors that would have fit, so the GIF stops matching its PNG and flat areas flicker.
    """
    pixels = _flat(img)
    index: dict[tuple[int, int, int], int] = {}
    for r, g, b, a in pixels:
        if a >= 128 and (r, g, b) not in index:
            index[r, g, b] = len(index) + 1
    out = Image.new("P", img.size, 0)
    if len(index) <= GIF_COLORS:
        out.putpalette([0, 0, 0] + [channel for color in index for channel in color])
        out.putdata([index[r, g, b] if a >= 128 else 0 for r, g, b, a in pixels])
        return out
    rgb = img.convert("RGB").quantize(colors=GIF_COLORS, method=Image.Quantize.FASTOCTREE)
    # Shift palette indices by +1 so index 0 is dedicated to transparent
    out.putpalette([0, 0, 0] + (rgb.getpalette() or [0] * 768)[: GIF_COLORS * 3])
    out.putdata([near + 1 if pixel[3] >= 128 else 0 for near, pixel in zip(_flat(rgb), pixels)])
    return out


def export_png(
    canvas: Canvas, path: str | Path, spec_json: str | None = None
) -> Path:
    """Export a single Canvas to a lossless RGBA PNG file (with optional embedded spec)."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _canvas_to_image(canvas).save(
        out_path, format="PNG", pnginfo=_build_pnginfo(spec_json)
    )
    return out_path


def export_gif(
    frames: list[Canvas],
    path: str | Path,
    fps: int = 8,
    durations_ms: list[int] | None = None,
    loop: int | None = 0,
    *,
    scale: int = 1,
) -> Path:
    """Export a transparent GIF. A loop of None plays once, zero repeats forever."""
    if not frames:
        raise ValueError("Cannot export GIF with zero frames")
    if type(scale) is not int or not 1 <= scale <= 8:
        raise ValueError("GIF scale must be an integer from 1 to 8")
    if scale > 1 and sum(f.width * f.height for f in frames) * scale**2 > 32_000_000:
        raise ValueError("Scaled GIF preview is too large; reduce --gif-scale or the number of frames")
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = [max(20, round(t / 10) * 10) for t in validate_durations(len(frames), fps, durations_ms)]
    repeats = {} if loop is None else {"loop": max(0, int(loop))}
    p_frames = [_rgba_to_gif_frame(_canvas_to_image(f)) for f in frames]
    if scale > 1:
        # Replicate palette indices after native quantization. Scaling first can
        # change the quantizer's choice of colors for an otherwise identical GIF.
        p_frames = [f.resize((f.width * scale, f.height * scale), Image.Resampling.NEAREST)
                    for f in p_frames]
    # A fully transparent frame after disposal=2 can make Pillow's delta
    # encoder emit a second global header instead of an image record.
    # Write full frames with local palettes when a deliberate empty beat exists.
    if len(p_frames) > 1 and any(f.getbbox() is None for f in p_frames):
        header, _ = GifImagePlugin.getheader(
            p_frames[0], info={**repeats, "background": 0}
        )
        with out_path.open("wb") as stream:
            stream.writelines(header)
            for index, (frame, duration) in enumerate(zip(p_frames, duration_ms)):
                stream.writelines(GifImagePlugin.getdata(
                    frame, duration=duration, transparency=0, disposal=2,
                    include_color_table=index > 0,
                ))
            stream.write(b";")
        return out_path
    p_frames[0].save(
        out_path,
        format="GIF",
        save_all=True,
        append_images=p_frames[1:],
        duration=duration_ms,
        **repeats,
        transparency=0,
        disposal=2,
        optimize=False,  # Pillow would drop an unused index 0 and move the rest, so a color that is seen would become transparent
    )
    return out_path


def export_spritesheet(
    frames: list[Canvas],
    path: str | Path,
    frame_names: list[str] | None = None,
    columns: int | None = None,
    meta_path: str | Path | None = None,
    spec_json: str | None = None,
    durations_ms: list[int] | None = None,
    clips: dict | None = None,
    feet: list[int] | None = None,
) -> Path:
    """Pack multiple Canvases into a spritesheet PNG and optional JSON metadata. ``feet`` is the point of a cell that stands on the map."""
    if not frames:
        raise ValueError("Cannot export spritesheet with zero frames")
    fw, fh = frames[0].width, frames[0].height
    timings = validate_durations(len(frames), values=durations_ms) if durations_ms is not None else None
    named_clips = clips_by_index(len(frames), clips) if clips is not None else None
    if named_clips is not None:
        from pixelai.animation_score import source_records, validate_scores
        validate_scores(named_clips, source_records(frames, timings or validate_durations(len(frames))))
    places, cols, rows = grid_places(len(frames), columns, clips)

    sheet = Image.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))
    meta_frames = []
    for idx, frame in enumerate(frames):
        x, y = places[idx][0] * fw, places[idx][1] * fh
        sheet.paste(_canvas_to_image(frame), (x, y))
        name = (
            frame_names[idx]
            if frame_names and idx < len(frame_names)
            else f"frame_{idx}"
        )
        frame_meta = {"name": name, "x": x, "y": y, "w": fw, "h": fh}
        if timings is not None:
            frame_meta["duration_ms"] = timings[idx]
        if frame.attachments:
            frame_meta["attachments"] = frame.attachments
        meta_frames.append(frame_meta)

    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="PNG", pnginfo=_build_pnginfo(spec_json))

    if meta_path:
        mp = Path(meta_path)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(
            json.dumps(
                {
                    **({"image": out_path.name} if out_path.resolve().parent == mp.resolve().parent else {}),
                    "tile_width": fw,
                    "tile_height": fh,
                    "columns": cols,
                    "rows": rows,
                    **({"feet": feet} if feet else {}),
                    "frames": meta_frames,
                    **({"clips": named_clips} if named_clips is not None else {}),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return out_path


def export_godot_tres(
    sheet_path: str | Path,
    tres_path: str | Path,
    frames: list[Canvas],
    frame_names: list[str] | None = None,
    columns: int | None = None,
    fps: int = 8,
    durations_ms: list[int] | None = None,
    clips: dict | None = None,
    *,
    portable: bool = False,
) -> Path:
    """Export a Godot 4 SpriteFrames .tres resource referencing the spritesheet PNG."""
    if not frames:
        raise ValueError("Cannot export Godot .tres with zero frames")
    fw, fh = frames[0].width, frames[0].height
    timings = validate_durations(len(frames), fps, durations_ms)
    named_clips = clips_by_index(len(frames), clips)
    from pixelai.animation_score import source_records, validate_scores
    validate_scores(named_clips, source_records(frames, timings))
    places, _, _ = grid_places(len(frames), columns, clips)
    sheet = Path(sheet_path).resolve()
    out = Path(tres_path)
    for directory in out.resolve().parents:
        if (directory / "project.godot").is_file():
            if not sheet.is_relative_to(directory):
                raise ValueError("Godot spritesheet must be inside the project containing the .tres")
            sheet_resource = sheet.relative_to(directory).as_posix()
            break
    else:
        sheet_resource = sheet.name

    if portable and sheet.parent != out.resolve().parent:
        raise ValueError("Keep a portable SpriteFrames resource beside its sheet")
    resource_path = json.dumps(sheet.name if portable else "res://" + sheet_resource, ensure_ascii=False)
    lines = [
        f'[gd_resource type="SpriteFrames" load_steps={len(frames) + 2} format=3]',
        "",
        f'[ext_resource type="Texture2D" path={resource_path} id="1_tex"]',
        "",
    ]
    frame_refs = []
    for idx in range(len(frames)):
        x, y = places[idx][0] * fw, places[idx][1] * fh
        sub_id = f"AtlasTexture_{idx}"
        lines.extend([
            f'[sub_resource type="AtlasTexture" id="{sub_id}"]',
            'atlas = ExtResource("1_tex")',
            f"region = Rect2({x}, {y}, {fw}, {fh})",
            "",
        ])
        weight = timings[idx] * fps / 1000 if durations_ms is not None else 1.0
        frame_refs.append(f'{{"duration": {weight}, "texture": SubResource("{sub_id}")}}')

    _ = frame_names
    animations = []
    for name, clip in named_clips.items():
        refs = ", ".join(frame_refs[i] for i in clip["frames"])
        animations.append("{\n" + f'"frames": [{refs}],\n"loop": {str(clip["loop"]).lower()},\n"name": &{json.dumps(name)},\n"speed": {float(fps)}\n' + "}")
    lines.extend(["[resource]", "animations = [" + ",\n".join(animations) + "]", ""])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def export_layers(
    layers: list[tuple[str, Canvas]], layers_dir: str | Path
) -> list[Path]:
    """Export named layers as individual numbered PNG files for Aseprite/Photoshop editing."""
    out_dir = Path(layers_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for idx, (name, canvas) in enumerate(layers):
        safe_name = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name)
        p = out_dir / f"{idx:02d}_{safe_name}.png"
        export_png(canvas, p)
        paths.append(p)
    return paths
