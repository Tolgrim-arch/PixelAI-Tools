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
    unknown = options.keys() - {"max_colors", "lock_silhouette", "subpixel_budget"}
    if unknown:
        raise ValueError(f"Unknown craft option(s): {', '.join(sorted(unknown))}")
    checks = {**profile()["checks"], **options}
    for key, minimum in (("max_colors", 1), ("subpixel_budget", 0)):
        if key in checks and (type(checks[key]) is not int or checks[key] < minimum):
            raise ValueError(f"craft.{key} must be an integer >= {minimum}")
    if "lock_silhouette" in checks and type(checks["lock_silhouette"]) is not bool:
        raise ValueError("craft.lock_silhouette must be a boolean")
    return checks


def review(frames: list[Canvas], names: list[str], checks: dict | None) -> None:
    if not checks or not frames:
        return
    colors = {pixel for frame in frames for pixel in frame.pixels if pixel[3]}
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
        "# PixelBot Craft",
        f'Activate with "style_profile": "{PROFILE_ID}".',
        f'Default palette: {cfg["palette_name"]}. An explicit palette overrides it.',
        "Default outline: one pixel, light-directed, exterior only, auto-padded across frames.",
        'Set "style": "lineless" to keep a hand-drawn outline without adding another one.',
        f'Default color budget: {cfg["checks"]["max_colors"]} visible colors (warning, never quantization).',
        'Use "craft": {"lock_silhouette": true, "subpixel_budget": 4} for color-only animation.',
        "The subpixel budget compares each frame to the first and also locks its alpha mask.",
    ]
    lines.extend(f"- {rule}" for rule in cfg["art_direction"])
    lines.append("Shared ramps:")
    lines.extend(f"- {material}: {', '.join(ramp)}" for material, ramp in cfg["ramps"].items())
    return "\n".join(lines)
