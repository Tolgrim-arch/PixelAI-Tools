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
    loop: int = 0,
    *,
    scale: int = 1,
) -> Path:
    """Export a transparent looping GIF, optionally enlarged for gallery display."""
    if not frames:
        raise ValueError("Cannot export GIF with zero frames")
    if type(scale) is not int or not 1 <= scale <= 8:
        raise ValueError("GIF scale must be an integer from 1 to 8")
    if scale > 1 and sum(f.width * f.height for f in frames) * scale**2 > 32_000_000:
        raise ValueError("Scaled GIF preview is too large; reduce --gif-scale or the number of frames")
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = [max(20, round(t / 10) * 10) for t in validate_durations(len(frames), fps, durations_ms)]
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
            p_frames[0], info={"loop": max(0, int(loop)), "background": 0}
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
        loop=max(0, int(loop)),
        transparency=0,
        disposal=2,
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
) -> Path:
    """Pack multiple Canvases into a spritesheet PNG and optional JSON metadata."""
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
                    "tile_width": fw,
                    "tile_height": fh,
                    "columns": cols,
                    "rows": rows,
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

    resource_path = json.dumps("res://" + sheet_resource, ensure_ascii=False)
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


def _playing(durations: list[int], moment: float, length: float) -> int:
    """Frame on screen at a moment (0 to 1) of a banner in which every animation closes a whole number of loops."""
    whole = sum(durations)
    at = moment * max(1, round(length / whole)) * whole % whole
    for index, duration in enumerate(durations):
        at -= duration
        if at < 0:
            return index
    return len(durations) - 1


def export_showcase(
    sources: list[str | Path],
    out_path: str | Path,
    scale: int = 4,
    columns: int = 4,
    fps: int = 8,
) -> Path:
    """Build an Itch.io showcase sheet (.png) or animated pack banner (.gif) from sprites/GIFs."""
    from PIL import ImageDraw, ImageSequence

    out = Path(out_path).resolve()
    files: list[Path] = []
    for s in sources:
        p = Path(s)
        if p.is_dir():
            files.extend(
                sorted(
                    f
                    for f in p.iterdir()
                    if f.suffix.lower() in (".gif", ".png")
                    and not f.stem.lower().startswith("itch_showcase")
                    and f.resolve() != out
                )
            )
        elif p.exists() and p.resolve() != out:
            files.append(p)
    if not files:
        raise ValueError("No valid .png or .gif files found for showcase")

    loaded: list[list[Image.Image]] = []
    times: list[list[int]] = []
    max_w, max_h, max_frames = 16, 16, 1
    for f in files:
        with Image.open(f) as im:
            shots = [(fr.convert("RGBA"), max(20, int(fr.info.get("duration", 0) or 100))) for fr in ImageSequence.Iterator(im)]
        loaded.append([image for image, _ in shots])
        times.append([duration for _, duration in shots])
        max_w = max(max_w, shots[0][0].width)
        max_h = max(max_h, shots[0][0].height)
        max_frames = max(max_frames, len(shots))

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    cell_w = (max_w + 4) * scale
    cell_h = (max_h + 4) * scale
    bg_col = (34, 32, 42, 255)
    card_col = (46, 43, 56, 255)
    border_col = (68, 63, 82, 255)

    if out.suffix.lower() == ".gif":
        cols = max(1, min(columns, len(loaded)))
        rows = math.ceil(len(loaded) / cols)
        duration_ms = max(20, int(round(1000 / max(1, fps))))
        length = max(1000, *(sum(durations) for durations in times)) if max_frames > 1 else duration_ms
        total_t = max(1, round(length / duration_ms))
        gif_frames: list[Image.Image] = []
        for t in range(total_t):
            sheet = Image.new("RGBA", (cols * cell_w + 8, rows * cell_h + 8), bg_col)
            draw = ImageDraw.Draw(sheet)
            for idx, seq in enumerate(loaded):
                c, r = idx % cols, idx // cols
                x0, y0 = 4 + c * cell_w, 4 + r * cell_h
                draw.rectangle([x0 + 2, y0 + 2, x0 + cell_w - 3, y0 + cell_h - 3], fill=card_col, outline=border_col)
                fr = seq[_playing(times[idx], t / total_t, length)]
                up = fr.resize((fr.width * scale, fr.height * scale), Image.Resampling.NEAREST)
                px = x0 + (cell_w - up.width) // 2
                py = y0 + (cell_h - up.height) // 2
                sheet.paste(up, (px, py), up)
            gif_frames.append(_rgba_to_gif_frame(sheet))
        gif_frames[0].save(
            out, format="GIF", save_all=True, append_images=gif_frames[1:], duration=duration_ms, loop=0
        )
        return out

    # PNG contact sheet: each asset is a row showing all its animation frames
    sheet = Image.new("RGBA", (max_frames * cell_w + 8, len(loaded) * cell_h + 8), bg_col)
    draw = ImageDraw.Draw(sheet)
    for row_idx, seq in enumerate(loaded):
        for col_idx, fr in enumerate(seq):
            x0, y0 = 4 + col_idx * cell_w, 4 + row_idx * cell_h
            draw.rectangle([x0 + 2, y0 + 2, x0 + cell_w - 3, y0 + cell_h - 3], fill=card_col, outline=border_col)
            up = fr.resize((fr.width * scale, fr.height * scale), Image.Resampling.NEAREST)
            px = x0 + (cell_w - up.width) // 2
            py = y0 + (cell_h - up.height) // 2
            sheet.paste(up, (px, py), up)
    sheet.save(out, format="PNG")
    return out
