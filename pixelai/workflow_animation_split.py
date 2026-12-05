"""Extract fixed GIF regions and verify each exported playback timeline."""

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageFilter, ImageSequence

from pixelai.grid_reconstruct import flat_background_mask, two_stage_reconstruct
from pixelai.reference_palette import clean_palette, visible_rgb_count
from pixelai.workflow_grid_review import manual_crop_grid, write_grid_review


def _box(rect, size, label):
    if not isinstance(rect, list) or len(rect) != 4 or any(type(v) is not int for v in rect):
        raise ValueError(f"{label} needs [X, Y, W, H]")
    x, y, w, h = rect
    if min(x, y) < 0 or min(w, h) < 1 or x + w > size[0] or y + h > size[1]:
        raise ValueError(f"{label} does not fit the canvas")
    return x, y, x + w, y + h


def _regions(path, size):
    regions = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(regions, dict) or not 1 <= len(regions) <= 64:
        raise ValueError("--regions needs an object with 1 to 64 named rectangles")
    specs = {}
    for name, value in regions.items():
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", name) or name == "report":
            raise ValueError("region name must use lowercase letters, digits, underscores or hyphens")
        patch = None
        native = None
        if isinstance(value, dict):
            if "crop" not in value or set(value) - {"crop", "matte_patch", "native_size", "restore_matte_cells"}:
                raise ValueError(f"region {name} needs crop and optional matte_patch, native_size or restore_matte_cells")
            rect = value["crop"]
            box = _box(rect, size, f"region {name}")
            if "matte_patch" in value:
                matte = value["matte_patch"]
                if not isinstance(matte, dict) or set(matte) != {"rect", "color"}:
                    raise ValueError(f"region {name} needs matte_patch rect and color")
                patch_box = _box(matte["rect"], tuple(rect[2:]), f"matte_patch for {name}")
                color = matte["color"]
                if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                    raise ValueError(f"matte_patch for {name} needs a #RRGGBB color")
                patch = patch_box, color
            if "native_size" in value:
                target = value["native_size"]
                if (not isinstance(target, list) or len(target) != 2
                        or any(type(n) is not int or not 0 < n <= dim for n, dim in zip(target, rect[2:], strict=True))):
                    raise ValueError(f"native_size for {name} needs [W,H] no larger than the source crop")
                native = tuple(target)
        else:
            box = _box(value, size, f"region {name}")
        specs[name] = box, patch, native
    return regions, specs


def _display_digest(image):
    # Hidden RGB is not visible and is not guaranteed to round-trip across formats.
    rgba = image.convert("RGBA")
    if rgba.getchannel("A").getextrema()[0] == 0:
        hidden = rgba.getchannel("A").point([255] + [0] * 255)
        rgba.paste((0, 0, 0, 0), (0, 0, *rgba.size), hidden)
    return hashlib.sha256(rgba.tobytes()).digest()


def _timeline(frames, durations):
    runs = []
    for frame, ms in zip(frames, durations, strict=True):
        digest = _display_digest(frame)
        if runs and runs[-1][0] == digest:
            runs[-1] = (digest, runs[-1][1] + ms)
        else:
            runs.append((digest, ms))
    return runs


def _verified_output(path, expected, size, loop):
    with Image.open(path) as result:
        if result.size != size or result.info.get("loop") != loop:
            return None
        n = result.n_frames
        frames, durations = [], []
        for frame in ImageSequence.Iterator(result):
            frames.append(frame.convert("RGBA"))
            durations.append(frame.info.get("duration", 0))
        return n if _timeline(frames, durations) == expected else None


def _encode(frames, duration, loop, path):
    size = frames[0].size
    timeline = _timeline(frames, duration)
    if len(timeline) == 1:
        # A region with no motion is a static sprite, not a flattened animation.
        filename = path.with_suffix(".png")
        frames[0].save(filename, "PNG")
        with Image.open(filename) as still:
            if still.size != size or _display_digest(still) != timeline[0][0]:
                raise ValueError(f"{path.name}: static sprite failed pixel verification")
        return filename, "PNG", 1
    options = {"save_all": True, "append_images": frames[1:], "duration": duration}
    gif = path.with_suffix(".gif")
    loop_option = {} if loop is None else {"loop": loop}
    frames[0].save(gif, "GIF", **options, **loop_option, optimize=False, disposal=2)
    if (n := _verified_output(gif, timeline, size, loop)) is not None:
        return gif, "GIF", n
    gif.unlink()

    # Infinite looping is unambiguous across GIF and APNG.
    if loop == 0:
        png = path.with_suffix(".png")
        frames[0].save(png, "PNG", **options, default_image=False, loop=0, disposal=0, blend=0)
        if (n := _verified_output(png, timeline, size, 0)) is not None:
            return png, "APNG", n
    raise ValueError(f"{path.name}: no export preserved pixels and playback; no bundle saved")


def _crop(composite, box, patch):
    result = composite.crop(box)
    if patch is not None:
        patch_box, color = patch
        result.paste(color, patch_box)
    return result


def _fit_still_grid(crop, native):
    if native is None or crop.size == native:
        return crop
    grid = manual_crop_grid(crop.size, native)
    return two_stage_reconstruct(crop, grid, snap_cuts=False, color_mode="center")


def _exact_still_grid(crop, native):
    """Return native cells only if nearest-neighbor recreates every source pixel."""
    if native is None or native == crop.size:
        return None
    reduced = crop.resize(native, Image.Resampling.NEAREST)
    restored = reduced.resize(crop.size, Image.Resampling.NEAREST)
    if ImageChops.difference(crop, restored).getbbox(alpha_only=False) is None:
        return reduced
    return None


def _matte_fringe(image, color, backdrop):
    """Find exposed samples consistent with a matte-contaminated edge blend."""
    w, h = image.size
    px, bg = image.load(), backdrop.load()
    fringe = []
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            current = px[x, y]
            if current[3] != 255 or bg[x, y]:
                continue
            mixed = [c - m for c, m in zip(current[:3], color, strict=True)]
            if sum(c * c for c in mixed) > 95**2:
                continue
            def looks_mixed(dx, dy):
                if not bg[x + dx, y + dy] or bg[x - dx, y - dy]:
                    return False
                for reach in (1, 2):
                    xx, yy = x - reach * dx, y - reach * dy
                    if not (0 <= xx < w and 0 <= yy < h) or bg[xx, yy]:
                        break
                    core = px[xx, yy]
                    if core[3] != 255:
                        break
                    solid = [c - m for c, m in zip(core[:3], color, strict=True)]
                    strength = sum(c * c for c in solid)
                    if strength < 65**2:
                        continue
                    coverage = sum(a * b for a, b in zip(mixed, solid, strict=True)) / strength
                    if 0 < coverage <= .68 and sum((a - coverage * b)**2 for a, b in zip(mixed, solid, strict=True)) <= 28**2:
                        return True
                return False

            if any(looks_mixed(dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                fringe.append((x, y))
    return fringe


def _clean_still(crop, limit, name, clean_fringe=False, native=None, exact_matte_only=False):
    # On a proven nearest-neighbor grid, a faint cell is source art, not evidence
    # of interpolation. Strip only the exact border-connected matte color.
    exact = _exact_still_grid(crop, native)
    matte_cleanup = "estimated_fringe" if clean_fringe else "tolerant_color"
    source_size = crop.size
    tolerance = 34 if clean_fringe else 22
    if exact_matte_only:
        matte_cleanup = "exact_color_only"
        tolerance = 0.5
        clean_fringe = False
    if exact is not None:
        matte_cleanup = "exact_grid_color"
        clean_fringe = False
        tolerance = 0.5  # RGB is integral: only identical pixels can match.
        # The backdrop detector needs at least three samples along both axes.
        if min(exact.size) >= 3:
            crop = exact
    color, matte = flat_background_mask(crop, conservative=True, tolerance=tolerance)
    fringe = []
    cleared = matte.count(255)
    if cleared:
        mask = Image.frombytes("L", crop.size, bytes(matte))
        if mask.size != source_size:
            # Fractional nearest-neighbor enlargements give cells unequal areas.
            cleared = mask.resize(source_size, Image.Resampling.NEAREST).histogram()[255]
        if clean_fringe:
            fringe = _matte_fringe(crop, color, mask)
        crop.paste((0, 0, 0, 0), (0, 0, *crop.size), mask)
        for at in fringe:
            crop.putpixel(at, (0, 0, 0, 0))
        if clean_fringe:
            width, height = crop.size
            px = crop.load()
            dots = []
            for y in range(1, height - 1):
                for x in range(1, width - 1):
                    pixel = px[x, y]
                    if pixel[3] != 255 or sum((a - b)**2 for a, b in zip(pixel[:3], color, strict=True)) > 95**2:
                        continue
                    if not any(px[x + dx, y + dy][3] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy):
                        dots.append((x, y))
            for at in dots:
                crop.putpixel(at, (0, 0, 0, 0))
            fringe.extend(dots)
    else:
        w, h = crop.size
        alpha = crop.getchannel("A")
        rim = (alpha.crop((0, 0, w, 1)), alpha.crop((0, h - 1, w, h)),
               alpha.crop((0, 0, 1, h)), alpha.crop((w - 1, 0, w, h)))
        if any(edge.getbbox() is not None for edge in rim):
            raise ValueError(f"{name}: no flat backdrop or transparent margin; adjust the region")
    if exact is None:
        crop = _fit_still_grid(crop, native)
    elif crop.size != native:
        # Narrow exact grids detected their backdrop at source scale.
        crop = crop.resize(native, Image.Resampling.NEAREST)
    if crop.getchannel("A").getbbox() is None:
        raise ValueError(f"{name}: no visible subject after clearing the backdrop and fitting the grid")
    cleaned = clean_palette(crop, limit, None)
    alpha = cleaned.getchannel("A").tobytes()
    raw_before, raw_after = crop.tobytes(), cleaned.tobytes()
    changed = sum(a > 0 and raw_before[i:i+3] != raw_after[i:i+3]
                  for i, a in zip(range(0, len(raw_before), 4), alpha, strict=True))
    return cleaned, {
        "grid": "source_pixels", "matte_cleanup": matte_cleanup,
        "cleared_pixels": cleared, "fringe_pixels_removed": len(fringe),
        "colors_before": visible_rgb_count(crop),
        "colors_after": visible_rgb_count(cleaned), "foreground_pixels_recolored": changed,
        "alpha_box": list(cleaned.getchannel("A").getbbox()),
    }


def _matte_cells(regions, boxes, compare_matte):
    selected = {}
    for name, spec in regions.items():
        if not isinstance(spec, dict) or "restore_matte_cells" not in spec:
            continue
        native = boxes[name][2]
        if not compare_matte or native is None:
            raise ValueError(f"{name}: restore_matte_cells requires --compare-matte and native_size")
        points = spec["restore_matte_cells"]
        if not isinstance(points, list) or not 1 <= len(points) <= 256:
            raise ValueError(f"{name}: restore_matte_cells needs 1 to 256 [x,y] cells")
        seen = set()
        for point in points:
            if (not isinstance(point, list) or len(point) != 2
                    or any(type(value) is not int or not 0 <= value < size
                           for value, size in zip(point, native, strict=True))):
                raise ValueError(f"{name}: restore_matte_cells must fit the native grid")
            key = tuple(point)
            if key in seen:
                raise ValueError(f"{name}: duplicate restore_matte_cells coordinate {key}")
            seen.add(key)
        selected[name] = [tuple(point) for point in points]
    return selected


def _restore_matte_cells(baseline, candidate, cells, limit, name):
    proposal = baseline.copy()
    for at in cells:
        pixel = candidate.getpixel(at)
        if baseline.getpixel(at)[3] or pixel[3] != 255:
            raise ValueError(f"{name}: cell {at} must be transparent in the cleaned PNG and opaque in the matte candidate")
        proposal.putpixel(at, pixel)
    if visible_rgb_count(proposal) > limit:
        raise ValueError(f"{name}: selected cells exceed the palette limit; increase --output-colors without recoloring the PNG")
    return proposal


def _compare_matte(bundle, name, original, baseline, metrics, limit, native, cells=()):
    """Export a less aggressive alternative strictly as a review aid."""
    from pixelai.visual_check import VisualExport, compare_visual, write_visual_review

    if metrics["matte_cleanup"] == "exact_grid_color":
        if cells:
            raise ValueError(f"{name}: exact-grid cleanup has no matte differences to restore")
        return {"status": "already_exact"}
    try:
        candidate, alternative = _clean_still(original, limit, name, native=native, exact_matte_only=True)
    except ValueError as exc:
        if cells:
            raise ValueError(f"{name}: no alternative is available for restore_matte_cells") from exc
        return {"status": "unavailable", "reason": str(exc)}
    restored = _restore_matte_cells(baseline, candidate, cells, limit, name) if cells else None
    expected = VisualExport("PNG", baseline.size, None, ((baseline, None),))
    actual = VisualExport("PNG", candidate.size, None, ((candidate, None),))
    comparison = compare_visual(expected, actual)
    if comparison["matches"]:
        return {"status": "identical", "changed_pixels": 0}

    directory = bundle / "_matte_review" / name
    directory.mkdir(parents=True)
    candidate_path = directory / "candidate.png"
    review = write_visual_review(expected, actual, comparison, directory / "changes.png",
                                 labels=("Normal cleanup", "Exact matte", "Pixel changes"))
    candidate.save(candidate_path, "PNG")
    candidate_alpha, baseline_alpha = candidate.getchannel("A"), baseline.getchannel("A")
    gained_alpha = ImageChops.subtract(candidate_alpha, baseline_alpha)
    # A pixel outside the baseline's one-cell neighborhood is worth checking first
    # for a detached accent. This still does not identify art vs. blur.
    distant_alpha = ImageChops.subtract(candidate_alpha, baseline_alpha.filter(ImageFilter.MaxFilter(3)))
    distant_samples = []
    for i, opacity in enumerate(distant_alpha.tobytes()):
        if opacity:
            distant_samples.append([i % baseline.width, i // baseline.width])
            if len(distant_samples) == 12:
                break
    report = {
        "status": "review_required",
        "candidate": candidate_path.relative_to(bundle).as_posix(),
        "sheet": Path(review["path"]).relative_to(bundle).as_posix() if review["written"] else None,
        "changed_pixels": comparison["changed_pixels"],
        "pixels_with_more_alpha": sum(gained_alpha.histogram()[1:]),
        "examples": comparison["issues"][0]["examples"],
        "outside_outline_samples": distant_samples,
        "cleanup": alternative["matte_cleanup"],
        "next_step": "Compare against the source at 1x. The candidate may retain halos; keep only intentional details.",
    }
    if restored is not None:
        restored_path = directory / "restored.png"
        restored.save(restored_path, "PNG")
        restored_visual = VisualExport("PNG", restored.size, None, ((restored, None),))
        changes = compare_visual(expected, restored_visual)
        sheet = write_visual_review(expected, restored_visual, changes, directory / "restored-changes.png",
                                    labels=("Normal cleanup", "Selected cells", "Pixel changes"))
        report["restoration"] = {
            "file": restored_path.relative_to(bundle).as_posix(),
            "sheet": Path(sheet["path"]).relative_to(bundle).as_posix() if sheet["written"] else None,
            "cells": cells,
            "changed_pixels": changes["changed_pixels"],
            "next_step": "Review the selected-cell PNG at 1x. The normal cleanup is unchanged.",
        }
    return report


def run(args):
    source, dest = Path(args.image), Path(args.output)
    if dest.exists() or dest.is_symlink():
        raise ValueError("split-animation needs a new output directory")
    color_limit = args.still_colors if args.still_colors is not None else 48
    if args.still is None and (args.still_colors is not None or args.clean_matte_fringe or args.require_reconstructed_grid):
        raise ValueError("static cleanup options require --still")
    if not 2 <= color_limit <= 64:
        raise ValueError("--still-colors must be from 2 to 64")
    with Image.open(source, formats=("GIF",)) as gif:
        size = gif.size
        regions, boxes = _regions(args.regions, size)
        compare_matte = getattr(args, "compare_matte", False)
        review_grid = getattr(args, "review_grid", False)
        matte_cells = _matte_cells(regions, boxes, compare_matte)
        n, loop = gif.n_frames, gif.info.get("loop")
        if not 2 <= n <= 512 or n * size[0] * size[1] > 80_000_000:
            raise ValueError("split-animation requires 2-512 frames and at most 80 million decoded source pixels")
        if args.still is not None and not 0 <= args.still < n:
            raise ValueError("--still must be a zero-based frame index inside the GIF")
        selected_count = n if args.still is None else 1
        if selected_count * sum((r - x) * (b - y) for (x, y, r, b), _, _ in boxes.values()) > 24_000_000:
            raise ValueError("split-animation crop batch exceeds 24 million pixels; split into smaller batches")
        if args.require_reconstructed_grid:
            unresolved = [name for name, ((x, y, r, b), _, native) in boxes.items()
                          if native is None or native == (r - x, b - y)]
            if unresolved:
                raise ValueError("a smaller reconstructed grid is required for: " + ", ".join(unresolved))
        if args.still is None and any(native is not None for _, _, native in boxes.values()):
            raise ValueError("per-region native_size requires --still; playback crops never resample")
        pieces = {name: [] for name in regions}
        durations = []
        if args.still is not None:
            gif.seek(args.still)
            composite = gif.convert("RGBA")
            for name, (box, patch, native) in boxes.items():
                pieces[name].append(_crop(composite, box, patch))
        else:
            for frame in ImageSequence.Iterator(gif):
                ms = frame.info.get("duration")
                if not isinstance(ms, int) or ms <= 0:
                    raise ValueError("positive frame durations are required for exact timeline verification")
                durations.append(ms)
                composite = frame.convert("RGBA")
                for name, (box, patch, _) in boxes.items():
                    pieces[name].append(_crop(composite, box, patch))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pixelai-split-", dir=dest.parent) as temp:
        bundle = Path(temp) / "bundle"
        bundle.mkdir()
        outputs = {}
        for name, frames in pieces.items():
            selection = regions[name]
            if args.still is not None:
                original = frames[0].copy() if compare_matte or review_grid else None
                image, metrics = _clean_still(frames[0], color_limit, name,
                                              clean_fringe=args.clean_matte_fringe, native=boxes[name][2])
                path = bundle / f"{name}.png"
                image.save(path, "PNG")
                fmt, count = "PNG", 1
                verification = "static_reference"
            else:
                path, fmt, count = _encode(frames, durations, loop, bundle / name)
                verification = "static_pixels" if fmt == "PNG" else "exact_playback"
            outputs[name] = {"file": path.name, "format": fmt,
                             "crop": selection["crop"] if isinstance(selection, dict) else selection,
                             "frames": count, "verification": verification}
            if args.still is not None:
                if boxes[name][2] is not None:
                    metrics["grid"] = "manual_native_size"
                    metrics["grid_review"] = ("reconstructed_check_at_1x" if frames[0].size != image.size
                                              else "source_size_requested_no_resample")
                else:
                    metrics["grid_review"] = "source_scale_not_reconstructed"
                metrics["output_size"] = list(image.size)
                outputs[name]["cleanup"] = metrics
                if review_grid:
                    subdir = bundle / "_grid_review" / name
                    geometry = write_grid_review(subdir, original, image, native=boxes[name][2],
                                                 frame=args.still, crop=boxes[name][0], canvas=size,
                                                 patched=boxes[name][1] is not None)
                    for key in ("overlay", "comparison"):
                        if key in geometry:
                            geometry[key] = (subdir / geometry[key]).relative_to(bundle).as_posix()
                    outputs[name]["geometry_review"] = geometry
                if compare_matte:
                    outputs[name]["matte_comparison"] = _compare_matte(
                        bundle, name, original, image, metrics, color_limit, boxes[name][2], matte_cells.get(name, ()))
            if isinstance(selection, dict) and "matte_patch" in selection:
                outputs[name]["matte_patch"] = selection["matte_patch"]
        report = {"source": source.name, "source_size": list(size), "source_frames": n,
                  "source_loop": loop, "outputs": outputs}
        if args.still is not None:
            report["source_frame"] = args.still
            report["color_limit"] = color_limit
        else:
            report["duration_ms"] = sum(durations)
        (bundle / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if dest.exists() or dest.is_symlink():
            raise ValueError("split-animation needs a new output directory")
        bundle.rename(dest)
    if args.json:
        print(json.dumps(report))
    else:
        print(f"Extracted {len(outputs)} verified regions to {dest}")
    return 0


def register(sub):
    command = sub.add_parser("split-animation", help="Extract and verify fixed regions from an animated GIF.")
    command.add_argument("image", help="Local animated GIF.")
    command.add_argument("--regions", required=True, help="JSON object mapping names to [X,Y,W,H] source rectangles.")
    command.add_argument("-o", "--output", required=True, help="New output directory.")
    command.add_argument("--still", type=int, metavar="FRAME",
                         help="Extract a chosen zero-based frame as cleaned transparent PNGs at source scale.")
    command.add_argument("--still-colors", type=int, metavar="N",
                         help="Maximum final visible colors with --still (2-64, default 48).")
    command.add_argument("--clean-matte-fringe", action="store_true",
                         help="With --still, remove exposed edge pixels consistent with a matte color blend.")
    command.add_argument("--require-reconstructed-grid", action="store_true",
                         help="With --still, reject the batch if any region remains on its source grid.")
    command.add_argument("--json", action="store_true", help="Print the extraction report.")
    command.set_defaults(func=run)
