"""Report value-order problems in an explicit opaque color ramp."""

import json
from pathlib import Path

from PIL import Image, ImageDraw

from pixelai.color import parse_color, rgba_to_hex
from pixelai.palettes import get_palette


def _relative_y(color):
    # Convert encoded sRGB to linear light before computing relative Y (D65).
    def linear(channel):
        value = channel / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, color[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _lightness(y):
    return (24389 / 27) * y if y <= 216 / 24389 else 116 * y ** (1 / 3) - 16


def _gray_channel(y):
    encoded = 12.92 * y if y <= 0.0031308 else 1.055 * y ** (1 / 2.4) - 0.055
    return round(encoded * 255)


def _write_swatch(path, colors, gray, values, flagged):
    path = Path(path)
    if path.suffix.lower() != ".png":
        raise ValueError("--out requires a PNG path")
    left, cell, h = 48, 54, 28
    sheet = Image.new("RGB", (left + cell * len(colors) + 8, 94), "#20212b")
    draw = ImageDraw.Draw(sheet)
    draw.text((7, 20), "Color", fill="#f2ede0")
    draw.text((7, 56), "Value", fill="#f2ede0")
    draw.text((7, 78), "L*", fill="#f2ede0")
    for i, (color, g, lightness) in enumerate(zip(colors, gray, values, strict=True)):
        x = left + i * cell
        draw.rectangle((x, 10, x + cell - 1, 10 + h - 1), fill=color[:3])
        draw.rectangle((x, 46, x + cell - 1, 46 + h - 1), fill=(g, g, g))
        draw.text((x + 5, 78), f"{lightness:.1f}", fill="#f2ede0")
        if i in flagged:
            draw.rectangle((x - 1, 40, x + 1, 44), fill="#ffc777")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output:
        sheet.save(output, format="PNG")


def _check(args):
    if args.file and args.colors:
        raise ValueError("Supply either ordered colors or --file, not both")
    entries = json.loads(Path(args.file).read_text(encoding="utf-8-sig")) if args.file else args.colors
    if not isinstance(entries, list) or not 2 <= len(entries) <= 32 or not all(isinstance(x, str) for x in entries):
        raise ValueError("Supply 2 to 32 ordered color strings")
    if any(not 0 <= v <= 100 for v in (args.min_step, args.max_step) if v is not None):
        raise ValueError("Step bounds must be within 0 to 100 L*")
    if args.min_step is not None and args.max_step is not None and args.min_step > args.max_step:
        raise ValueError("--min-step must be <= --max-step")
    palette = get_palette(args.palette) if args.palette else None
    colors = [parse_color(entry, palette) for entry in entries]
    if any(color[3] != 255 for color in colors):
        raise ValueError("Ramp colors must be opaque; translucent colors depend on their background")
    relative_y = [_relative_y(color) for color in colors]
    lightness = [_lightness(y) for y in relative_y]
    gray = [_gray_channel(y) for y in relative_y]
    sign = 1 if args.order == "dark-to-light" else -1
    steps = []
    for i, (first, second) in enumerate(zip(lightness, lightness[1:]), start=1):
        step = (second - first) * sign
        issue = None
        if abs(step) < 1e-9:
            issue = "same_value"
        elif step < 0:
            issue = "reversed_value"
        elif args.min_step is not None and step < args.min_step:
            issue = "below_min_step"
        elif args.max_step is not None and step > args.max_step:
            issue = "above_max_step"
        steps.append({"from_index": i - 1, "to_index": i, "delta_lstar": round(step, 3), "issue": issue})
    flagged = {step["to_index"] for step in steps if step["issue"]}
    payload = {"metric": "CIELAB L* (sRGB, D65)", "order": args.order, "passed": not flagged,
               "swatches": [{"input": entry, "hex": rgba_to_hex(color), "lstar": round(l, 3),
                             "gray": f"#{g:02x}{g:02x}{g:02x}"}
                            for entry, color, l, g in zip(entries, colors, lightness, gray, strict=True)],
               "steps": steps, "limits": {"min_step": args.min_step, "max_step": args.max_step},
               "visual_review": "pending"}
    if args.out:
        _write_swatch(args.out, colors, gray, lightness, flagged)
        payload["out"] = args.out
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print("L*: " + " -> ".join(f"{l:.1f}" for l in lightness))
        for step in steps:
            if step["issue"]:
                print(f"{step['from_index']} -> {step['to_index']}: {step['issue']} ({step['delta_lstar']:+g} L*)")
        print("Review swatches in the actual sprite; the numeric check does not approve the palette.")
    return int(args.strict and bool(flagged))


def register(pal_sub):
    check = pal_sub.add_parser("check-ramp", help="Check perceived lightness order and optional step limits; show color and value swatches.")
    check.add_argument("colors", nargs="*", help="Ordered hex colors or keys from --palette.")
    check.add_argument("--file", help="Read an ordered JSON array of color strings (for example from palette ramp --save-json).")
    check.add_argument("--palette", help="Built-in palette name for resolving color keys.")
    check.add_argument("--order", choices=("dark-to-light", "light-to-dark"), default="dark-to-light")
    check.add_argument("--min-step", type=float, help="Flag positive steps below this L* difference.")
    check.add_argument("--max-step", type=float, help="Flag positive steps above this L* difference.")
    check.add_argument("-o", "--out", help="Write a new PNG with the source hues and equal-lightness gray swatches.")
    check.add_argument("--strict", action="store_true", help="Return exit code 1 if the numeric check flags a step.")
    check.add_argument("--json", action="store_true", help="Print JSON report.")
    check.set_defaults(func=_check)
