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


def _pixel_changes(expected, actual):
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
            examples.append({"at": [x, y], "expected": list(a), "actual": list(b)})
    return total, examples


def compare_visual(expected, actual):
    """Compare a baseline and candidate without treating hidden RGB as art."""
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
            count, examples = _pixel_changes(eimage, aimage)
            changed += count
            if count:
                issues.append({"kind": "pixels", "frame": index, "changed_pixels": count, "examples": examples})
    return {"matches": not issues, "compared_frames": min(len(expected.frames), len(actual.frames)),
            "changed_pixels": changed, "issues": issues}


def describe_visual(report):
    if report["matches"]:
        return "Visual match (visible pixels and playback timing)."
    lines = ["Visual check failed:"]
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


def _review_sheet(expected, actual, report, output):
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

    w, h = expected.size
    padding, header, footer = 10, 52, 30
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
    marks, _ = pixel_change_map(before, after)
    paper = Image.new("RGBA", before.size, "#e9e5dd")
    panels = [Image.alpha_composite(paper, im).convert("RGB") for im in (before, after)] + [marks]
    sheet = Image.new("RGB", (width, height), "#22242e")
    draw = ImageDraw.Draw(sheet)
    draw.text((padding, 8), f"Frame {frame} | {count} changed pixel(s)", fill="#ffffff")
    for col, (panel, label) in enumerate(zip(panels, ("Reference", "Current", "Pixel changes"), strict=True)):
        x = padding + col * (cell + padding)
        draw.text((x, 31), f"{label} / 1x", fill="#ffffff")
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
    report = compare_visual(expected, actual)
    if args.sheet:
        report["sheet"] = _review_sheet(expected, actual, report, args.sheet)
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
    command.set_defaults(func=_run)
