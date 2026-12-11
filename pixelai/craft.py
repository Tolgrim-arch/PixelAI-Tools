"""Built-in PixelBot art profile and deterministic render checks."""

import json
from functools import lru_cache

from pixelai.canvas import Canvas
from pixelai.resources import library_root

PROFILE_ID = "pixelbot_craft"


@lru_cache(maxsize=1)
def profile() -> dict:
    return json.loads(
        (library_root() / "styles" / "pixelbot-craft.json").read_text(encoding="utf-8")
    )


def is_enabled(spec: dict) -> bool:
    return str(spec.get("style_profile", "")).strip().lower() == PROFILE_ID


def apply_defaults(spec: dict) -> dict:
    if not is_enabled(spec):
        if "craft" in spec:
            raise ValueError(f"craft options require style_profile={PROFILE_ID!r}")
        return spec
    return {"style": "ext_outline", "palette": profile()["palette_name"], **spec}


def settings(spec: dict) -> dict | None:
    if not is_enabled(spec):
        return None
    options = spec.get("craft", {})
    if not isinstance(options, dict):
        raise ValueError("craft must be an object")
    unknown = options.keys() - {"max_colors", "pixel_perfect", "lock_canvas_size", "lock_silhouette", "subpixel_budget"}
    if unknown:
        raise ValueError(f"Unknown craft option(s): {', '.join(sorted(unknown))}")
    checks = {**profile()["checks"], **options}
    for key, minimum in (("max_colors", 1), ("subpixel_budget", 0)):
        if key in checks and (type(checks[key]) is not int or checks[key] < minimum):
            raise ValueError(f"craft.{key} must be an integer >= {minimum}")
    for key in ("pixel_perfect", "lock_canvas_size", "lock_silhouette"):
        if key in checks and type(checks[key]) is not bool:
            raise ValueError(f"craft.{key} must be a boolean")
    if checks.get("lock_canvas_size"):
        checks["expected_size"] = (int(spec["width"]), int(spec["height"]))
    return checks


def review(frames: list[Canvas], names: list[str], checks: dict | None) -> None:
    if not checks or not frames:
        return
    expected_size = checks.get("expected_size")
    colors = set()
    pixel_perfect = checks.get("pixel_perfect")
    for frame, name in zip(frames, names, strict=True):
        size = (frame.width, frame.height)
        if expected_size is not None and size != expected_size:
            raise ValueError(
                f"PixelBot Craft ({name}): craft.lock_canvas_size expects "
                f"{expected_size[0]}x{expected_size[1]}, got {size[0]}x{size[1]}"
            )
        for idx, pixel in enumerate(frame.pixels):
            alpha = pixel[3]
            if pixel_perfect and alpha not in (0, 255):
                x, y = idx % frame.width, idx // frame.width
                raise ValueError(
                    f"PixelBot Craft ({name}): pixel-perfect output requires alpha 0 or 255; "
                    f"got {alpha} at ({x}, {y}). Use opaque bridge colors instead of alpha AA. "
                    "Set craft.pixel_perfect=false only for intentional translucency."
                )
            if alpha:
                colors.add(pixel)
    if len(colors) > checks["max_colors"]:
        frames[0].warnings.append(
            f"PixelBot Craft: {len(colors)} visible colors across the animation or sprite "
            f"exceeds the budget of {checks['max_colors']}."
        )
    budget = checks.get("subpixel_budget")
    if not checks.get("lock_silhouette") and budget is None:
        return
    first = frames[0]
    first_alpha = bytes(px[3] for px in first.pixels)
    for frame, name in zip(frames[1:], names[1:]):
        if (frame.width, frame.height) != (first.width, first.height):
            raise ValueError(f"PixelBot Craft ({name}): canvas size changed from the first frame")
        if bytes(px[3] for px in frame.pixels) != first_alpha:
            raise ValueError(f"PixelBot Craft ({name}): alpha silhouette changed from the first frame")
        if budget is not None:
            changed = sum(a[3] > 0 and a[:3] != b[:3] for a, b in zip(first.pixels, frame.pixels))
            if changed > budget:
                raise ValueError(
                    f"PixelBot Craft ({name}): {changed} color changes from the first frame "
                    f"exceed subpixel_budget={budget}"
                )


def guide() -> str:
    cfg = profile()
    lines = [
        "Original 16/32/64 sprites: use the creation contract documented in docs/original-small-sprites.md.",
        "Create a blank recipe; never copy sample/output geometry or deliver a recolor without an explicit request.",
        "Strict creation requires fresh:true, style:lineless, auto_pad:false and creation:{subject,appearance,lighting,grounded}.",
        "Appearance is solid, flat, ethereal or emissive. Lighting is none or directional. Flat/ethereal/emissive require none.",
        "Strict creation accepts drawing primitives and rejects preset generators, imports, profiles and automatic post/FX.",
        "16px: silhouette and one identifying cue. 32px: pose and material planes. 64px: large masses, medium clusters, sparse accents.",
        "Inspect silhouette, then focal features, then finished pixels at 1x. A ghost does not automatically need solid-object shading or a ground shadow.",
        "The following legacy craft profile is a separate workflow; do not combine it with strict creation:",
        "# PixelBot Craft",
        f'Activate with "style_profile": "{PROFILE_ID}".',
        f'Default palette: {cfg["palette_name"]}. An explicit palette overrides it.',
        "Sprite construction order:",
        "1. Build and check a flat, unoutlined silhouette at 1x.",
        "2. Add one-pixel outer contours and inner rims where needed; preserve the body and its open gaps.",
        "3. Add material, lights, shadows, and details after the outlined form reads at 1x.",
        "Thin teeth and tips need an actual body pixel before the border goes around them.",
        "Default outline: one pixel, light-directed, exterior only, auto-padded across frames.",
        'Set "style": "lineless" to keep a hand-drawn outline without adding another one.',
        f'Default color budget: {cfg["checks"]["max_colors"]} visible colors (warning, never quantization).',
        'Default "craft.pixel_perfect": true. Render and validate reject partial alpha on final pixels.',
        'Use "craft.pixel_perfect": false only for intentional translucency (e.g. glow, smoke, glass).',
        'Use "craft.lock_canvas_size": true for fixed-size tiles or sprites; keep margins inside the canvas.',
        'Use "craft": {"lock_silhouette": true, "subpixel_budget": 4} for color-only animation.',
        "The subpixel budget compares each frame to the first and also locks its alpha mask.",
    ]
    lines.append("Art direction (review by eye; render checks do not judge composition):")
    lines.extend(f"- {rule}" for rule in cfg["art_direction"])
    lines.append("Review before delivery:")
    lines.append("- For animation: run render --qa-strict --qa-sheet review.png, then inspect actual playback at 1x.")
    lines.extend(f"- {step}" for step in cfg["review_workflow"])
    lines.append("Reproducible PixelBot references (paths relative to the repository):")
    lines.extend(f"- {name}: {path}" for name, path in cfg["references"].items())
    lines.append("Shared ramps:")
    lines.extend(f"- {material}: {', '.join(ramp)}" for material, ramp in cfg["ramps"].items())
    return "\n".join(lines)
