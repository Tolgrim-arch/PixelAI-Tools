"""Exact comparison and optional review sheet of decoded pixel-art exports."""

from dataclasses import dataclass
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageSequence, UnidentifiedImageError

from pixelai.visual_marks import CHANGE_COLORS, pixel_change_map


_PIXEL_LIMIT = 16_000_000
_FRAME_LIMIT = 512
_EXAMPLE_LIMIT = 4


@dataclass(frozen=True)
class VisualExport:
    format: str
    size: tuple[int, int]
    loop: int | None
    frames: tuple[tuple[Image.Image, int | None], ...]


def decode_visual(path):
    """Load bounded static PNG or composited GIF playback frames."""
    try:
        with Image.open(path, formats=("PNG", "GIF")) as image:
            fmt, size = image.format, image.size
            if fmt == "PNG" and (getattr(image, "is_animated", False) or image.get_format_mimetype() == "image/apng"):
                raise ValueError("visual-check supports static PNG only; use a GIF for animation")
            loop = image.info.get("loop") if fmt == "GIF" else None
            frames = []
            for number, frame in enumerate(ImageSequence.Iterator(image), 1):
                if number > _FRAME_LIMIT or size[0] * size[1] * number > _PIXEL_LIMIT:
                    raise ValueError("visual-check input exceeds the frame or decoded pixel budget")
                frames.append((frame.convert("RGBA"), frame.info.get("duration") if fmt == "GIF" else None))
            return VisualExport(fmt, size, loop, tuple(frames))
    except UnidentifiedImageError as exc:
        raise ValueError(f"visual-check requires a PNG or GIF: {path}") from exc
    except Image.DecompressionBombError as exc:
        raise ValueError(f"visual-check input exceeds the decoded pixel budget: {path}") from exc


def _pixel_changes(expected, actual, origin=(0, 0)):
    first, second = expected.tobytes(), actual.tobytes()
    if first == second:
        return 0, []
    total, examples = 0, []
    for i in range(0, len(first), 4):
        a, b = first[i:i+4], second[i:i+4]
        if a == b or not (a[3] or b[3]):
            continue
        total += 1
        if len(examples) < _EXAMPLE_LIMIT:
            y, x = divmod(i//4, expected.width)
            examples.append({"at": [x + origin[0], y + origin[1]], "expected": list(a), "actual": list(b)})
    return total, examples


def _region_box(size, region):
    x, y, width, height = region
    if x < 0 or y < 0 or width <= 0 or height <= 0 or x + width > size[0] or y + height > size[1]:
        raise ValueError(f"--region must fit inside the {size[0]}x{size[1]} reference canvas and have positive size")
    return x, y, x + width, y + height


def compare_visual(expected, actual, *, region=None):
    """Compare playback globally and visible pixels on the canvas or in a region."""
    box = _region_box(expected.size, region) if region is not None else None
    issues = []
    for kind, a, b in (
        ("format", expected.format, actual.format), ("size", list(expected.size), list(actual.size)),
        ("loop", expected.loop, actual.loop), ("frame_count", len(expected.frames), len(actual.frames)),
    ):
        if a != b:
            issues.append({"kind": kind, "expected": a, "actual": b})
    changed = 0 if expected.size == actual.size else None
    for index, ((eimage, et), (aimage, at)) in enumerate(zip(expected.frames, actual.frames)):
        if et != at:
            issues.append({"kind": "duration_ms", "frame": index, "expected": et, "actual": at})
        if changed is not None:
            if box is not None:
                eimage, aimage = eimage.crop(box), aimage.crop(box)
            count, examples = _pixel_changes(eimage, aimage, box[:2] if box else (0, 0))
            changed += count
            if count:
                issues.append({"kind": "pixels", "frame": index, "changed_pixels": count, "examples": examples})
    report = {"matches": not issues, "compared_frames": min(len(expected.frames), len(actual.frames)),
              "changed_pixels": changed, "issues": issues}
    if box is not None:
        report["region"] = list(region)
    return report


def _region_label(region):
    x, y, w, h = region
    return f"Pixel region: ({x},{y}), {w}x{h}"


def describe_visual(report):
    region = report.get("region")
    lines = [_region_label(region)] if region is not None else []
    if report["matches"]:
        scope = "region pixels" if region is not None else "visible pixels"
        return "\n".join(lines + [f"Visual match ({scope} and playback timing)."])
    lines.append("Visual check failed:")
    for issue in report["issues"][:10]:
        kind = issue["kind"]
        frame = f"frame {issue['frame']} " if "frame" in issue else ""
        if kind == "pixels":
            points = ", ".join(
                f"({x},{y}) {ex['expected']} -> {ex['actual']}"
                for ex in issue["examples"] for x, y in [ex["at"]]
            )
            lines.append(f"{frame}{issue['changed_pixels']} pixel(s) changed: {points}")
        else:
            lines.append(f"{frame}{kind}: expected {issue['expected']}, got {issue['actual']}")
    if len(report["issues"]) > 10:
        lines.append("Use --json for the complete list.")
    return "\n".join(lines)


def write_visual_review(expected, actual, report, output, *, labels=("Reference", "Current", "Pixel changes")):
    """Write a review of the shared frame with the most changed pixels."""
    path = Path(output)
    if path.suffix.lower() != ".png":
        raise ValueError("--sheet needs a .png output path")
    if expected.size != actual.size:
        return {"written": False, "reason": "canvas sizes differ"}

    pixel_issues = (issue for issue in report["issues"] if issue["kind"] == "pixels")
    # max() keeps the earliest frame on a tie because issues are in frame order.
    issue = max(pixel_issues, key=lambda issue: issue["changed_pixels"], default=None)
    if issue is None:
        return {"written": False, "reason": "no changed pixels in comparable frames"}
    frame, count = issue["frame"], issue["changed_pixels"]

    region = report.get("region")
    w, h = region[2:] if region is not None else expected.size
    padding, header, footer = 10, 70 if region is not None else 52, 30
    for zoom in (4, 3, 2, 1):
        cell = max(98, w * zoom)
        width = 3 * cell + 4 * padding
        height = header + h + footer
        if zoom > 1:
            height += 24 + h * zoom
        if width * height <= _PIXEL_LIMIT:
            break
    else:
        return {"written": False, "reason": "review sheet exceeds the pixel budget"}

    before, after = expected.frames[frame][0], actual.frames[frame][0]
    if region is not None:
        box = _region_box(expected.size, region)
        before, after = before.crop(box), after.crop(box)
    marks, _ = pixel_change_map(before, after)
    paper = Image.new("RGBA", before.size, "#e9e5dd")
    panels = [Image.alpha_composite(paper, im).convert("RGB") for im in (before, after)] + [marks]
    sheet = Image.new("RGB", (width, height), "#22242e")
    draw = ImageDraw.Draw(sheet)
    draw.text((padding, 8), f"Frame {frame} | {count} changed pixel(s)", fill="#ffffff")
    if region is not None:
        draw.text((padding, 26), _region_label(region), fill="#ffffff")
    for col, (panel, label) in enumerate(zip(panels, labels, strict=True)):
        x = padding + col * (cell + padding)
        draw.text((x, header - 21), f"{label} / 1x", fill="#ffffff")
        sheet.paste(panel, (x, header))
        if zoom > 1:
            y = header + h + 24
            draw.text((x, y - 18), f"{zoom}x", fill="#ffffff")
            sheet.paste(panel.resize((w * zoom, h * zoom), Image.Resampling.NEAREST), (x, y))
    for col, (label, color) in enumerate(CHANGE_COLORS.items()):
        x, y = padding + col * (cell + padding), height - 20
        draw.rectangle((x, y + 2, x + 7, y + 9), fill=color)
        draw.text((x + 12, y), label.title(), fill="#ffffff")
    # Exclusive creation also protects reference/candidate files and aliases.
    with path.open("xb") as output_file:
        sheet.save(output_file, format="PNG")
    return {"written": True, "path": str(path), "frame": frame, "zoom": zoom}


def _run(args):
    expected, actual = decode_visual(args.against), decode_visual(args.actual)
    report = compare_visual(expected, actual, region=args.region)
    if args.sheet:
        report["sheet"] = write_visual_review(expected, actual, report, args.sheet)
    if args.json:
        print(json.dumps(report))
    else:
        print(describe_visual(report))
        if args.sheet:
            sheet = report["sheet"]
            if sheet["written"]:
                print(f"Review sheet (frame {sheet['frame']}): {sheet['path']}")
            else:
                print(f"No review sheet: {sheet['reason']}.")
    return 0 if report["matches"] else 1


def register(sub):
    command = sub.add_parser("visual-check", help="Require an exact visual match to a saved PNG or GIF.")
    command.add_argument("actual", help="Current static PNG or animated GIF.")
    command.add_argument("--against", required=True, help="Reference export at the intended scale and timing.")
    command.add_argument("--json", action="store_true", help="Report mismatched frames and pixel coordinates as JSON.")
    command.add_argument("--sheet", metavar="OUT.png",
                         help="Save a new PNG showing the frame with the most changed pixels at 1x and integer zoom.")
    command.add_argument("--region", nargs=4, type=int, metavar=("X", "Y", "W", "H"),
                         help="Compare pixels only in this native rectangle; still check playback and canvas globally.")
    command.set_defaults(func=_run)
