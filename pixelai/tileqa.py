"""Spatial tile diagnostics and legal Wang neighborhoods for visual review."""

import json
from pathlib import Path
import random
import tempfile

from PIL import Image, ImageChops, ImageDraw

from pixelai.tile_junctions import review_crossings, wang_mask
from pixelai.tile_seam_profile import edge_delta, pair_span_profile, save_seam_profile


def _edge_deltas(first, second, axis):
    if axis == "horizontal":
        pairs = [(first.getpixel((first.width-1, y)), second.getpixel((0, y))) for y in range(first.height)]
    else:
        pairs = [(first.getpixel((x, first.height-1)), second.getpixel((x, 0))) for x in range(first.width)]
    return [edge_delta(a, b) for a, b in pairs]


def legal_neighbor(first, second, axis):
    if axis == "horizontal":
        return bool(first & 2) == bool(second & 1) and bool(first & 4) == bool(second & 8)
    return bool(first & 8) == bool(second & 1) and bool(first & 4) == bool(second & 2)


_BORDER_DEPTH = 2


def _border_signature(tile, axis, trailing):
    """Exact visible RGBA of the border and its adjacent pixels."""
    w, h = tile.size
    if axis == "horizontal":
        box = (w - _BORDER_DEPTH, 0, w, h) if trailing else (0, 0, _BORDER_DEPTH, h)
    else:
        box = (0, h - _BORDER_DEPTH, w, h) if trailing else (0, 0, w, _BORDER_DEPTH)
    data = bytearray(tile.crop(box).tobytes())
    for i in range(0, len(data), 4):
        if data[i + 3] == 0:
            data[i:i + 3] = b"\0\0\0"
    return bytes(data)


def _group_ranked_borders(tiles, ranked, comparisons):
    """Keep the first ranked representative of each ordered, exact border pair."""
    signatures = {(axis, index, trailing): _border_signature(tile, axis, trailing)
                  for axis in ("horizontal", "vertical") for index, tile in enumerate(tiles)
                  for trailing in (False, True)}
    groups = {}
    for seam in ranked:
        axis, first, second = seam["axis"], seam["first"], seam["second"]
        key = (axis, signatures[axis, first, True], signatures[axis, second, False])
        if key not in groups:
            groups[key] = {**seam, "same_border_pairs": []}
        groups[key]["same_border_pairs"].append(
            {"first": first, "second": second, "comparison": comparisons[axis, first, second]}
        )
    return list(groups.values())


def _source_trace(seam, size, mode):
    """Translate native tile coordinates to the unchanged input image."""
    w, h = size
    grid = ([[index % 4, index // 4] for index in (seam["first"], seam["second"])]
            if mode == "wang16" else [[0, 0], [0, 0]])
    rects = [[col * w, row * h, w, h] for col, row in grid]
    horizontal = seam["axis"] == "horizontal"
    trace = {
        "tiles_col_row": grid,
        "tile_rects": rects,
        "peak_points": [[rect[0] + point[0], rect[1] + point[1]]
                        for rect, point in zip(rects, seam["tile_pixel_pair"], strict=True)],
    }
    if "span_profile" in seam:
        edge_length = h if horizontal else w
        spans = []
        for span in seam["span_profile"]["spans"]:
            start, length = span["start"], span["length"]
            first_length = min(length, edge_length - start)
            segments = [(start, first_length)]
            if first_length < length:
                segments.append((0, length - first_length))
            pairs = []
            for offset, count in segments:
                ax, ay = rects[0][:2]
                bx, by = rects[1][:2]
                if horizontal:
                    pairs.append([[ax + w - 1, ay + offset, 1, count], [bx, by + offset, 1, count]])
                else:
                    pairs.append([[ax + offset, ay + h - 1, count, 1], [bx + offset, by, count, 1]])
            spans.append(pairs)
        trace["span_edge_rect_pairs"] = spans
    return trace


def _focus_sheet(tiles, focus, destination, *, rank_by_span):
    """Keep diagnostic ticks outside the artwork, with unfiltered native pixels inside."""
    if not focus:
        sheet = Image.new("RGBA", (300, 46), "#22242e")
        draw = ImageDraw.Draw(sheet)
        draw.text((10, 7), "No standout seam spans" if rank_by_span else "No measurable edge jumps", fill="#ede9df")
        draw.text((10, 25), "Inspect the native mosaic for repetition and flow.", fill="#bcd2f2")
        sheet.save(destination)
        return
    w, h = tiles[0].size
    scale, padding, label_height = 4, 10, 52
    native_width = max(2 * w, 28)
    gutter = 22
    cols = min(3, len(focus))
    cell_w = max(205, native_width + gutter + w * 2 * scale + padding * 2)
    row_starts = [0]
    for i in range(0, len(focus), cols):
        height = h * (2 if any(seam["axis"] == "vertical" for seam in focus[i:i+cols]) else 1)
        row_starts.append(row_starts[-1] + height * scale + padding * 2 + label_height)
    size = cols * cell_w, row_starts[-1]
    if size[0] * size[1] > 16_000_000:
        raise ValueError("Focus sheet too large; reduce --focus or use smaller tiles")
    sheet = Image.new("RGBA", size, "#22242e")
    draw = ImageDraw.Draw(sheet)
    for index, seam in enumerate(focus):
        x = (index % cols) * cell_w + padding
        y = row_starts[index // cols] + padding
        axis, first, second = seam["axis"], seam["first"], seam["second"]
        score = (f"{seam['span_profile']['longest_span']} px span" if rank_by_span
                 else f"peak {seam['peak_edge_delta']:g}")
        draw.text((x, y - 6), f"{axis[0].upper()} {first} > {second} | {score}", fill="#ede9df")
        first_cell, second_cell = seam["source_trace"]["tiles_col_row"]
        draw.text((x, y + 11), f"C{first_cell[0]} R{first_cell[1]}  >  C{second_cell[0]} R{second_cell[1]}",
                  fill="#bcd2f2")
        zoom_x = x + native_width + gutter
        draw.text((x, y + 27), "1x", fill="#ede9df")
        draw.text((zoom_x, y + 27), "4x", fill="#ede9df")
        if "same_border_pairs" in seam:
            count = len(seam["same_border_pairs"])
            draw.text((zoom_x + 30, y + 27), f"{count} {'pair' if count == 1 else 'pairs'}", fill="#bcd2f2")
        y += label_height
        horizontal = axis == "horizontal"
        pair_w, pair_h = (w * 2, h) if horizontal else (w, h * 2)
        for pair_x, zoom in ((x, 1), (zoom_x, scale)):
            next_x = pair_x + w * zoom if horizontal else pair_x
            next_y = y if horizontal else y + h * zoom
            for index, tx, ty in ((first, pair_x, y), (second, next_x, next_y)):
                tile = tiles[index]
                if zoom != 1:
                    tile = tile.resize((w * zoom, h * zoom), Image.Resampling.NEAREST)
                sheet.alpha_composite(tile, dest=(tx, ty))
        seam["native_rect"] = [x, y, pair_w, pair_h]
        x = zoom_x
        if rank_by_span:
            length = h if horizontal else w
            for span in seam["span_profile"]["spans"]:
                for i in range(span["length"]):
                    begin = ((span["start"] + i) % length) * scale
                    end = begin + scale - 1
                    if horizontal:
                        for tx in (x - 4, x + 2*w*scale + 3):
                            draw.line((tx, y + begin, tx, y + end), fill="#f6d46c", width=2)
                    else:
                        for ty in (y - 4, y + 2*h*scale + 3):
                            draw.line((x + begin, ty, x + end, ty), fill="#f6d46c", width=2)
        elif seam["peak_edge_delta"] > 0:
            offset = seam["peak_offset"] * scale + scale // 2
            if horizontal:
                ticks = [(x-6, y+offset, x-2, y+offset), (x+2*w*scale+1, y+offset, x+2*w*scale+5, y+offset)]
            else:
                ticks = [(x+offset, y-6, x+offset, y-2), (x+offset, y+2*h*scale+1, x+offset, y+2*h*scale+5)]
            for tick in ticks:
                draw.line(tick, fill="#7be4ff", width=2)
        seam["focus_rect"] = [x, y, w * scale * (2 if horizontal else 1), h * scale * (1 if horizontal else 2)]
    sheet.save(destination)


def _save_with_zoom(image, bundle, stem, zoom=4):
    native, enlarged = f"{stem}.png", f"{stem}_{zoom}x.png"
    image.save(bundle / native)
    image.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST).save(bundle / enlarged)
    return {"image": native, "zoom_image": enlarged, "zoom": zoom}


def _centered_seams(texture, bundle):
    # A cyclic half-tile shift puts right|left and bottom|top inside the
    # crop. No seam overlay: inspect the line or cluster itself, not a guide.
    dx, dy = texture.width // 2, texture.height // 2
    offset = ImageChops.offset(texture, dx, dy)
    return offset, {
        **_save_with_zoom(offset, bundle, "seam_center"),
        "offset": [dx, dy],
        "seam_right_column": dx or None,
        "seam_bottom_row": dy or None,
    }


def _split_wang_atlas(texture, tile_size):
    return [texture.crop(((i % 4) * tile_size, (i // 4) * tile_size,
                          (i % 4 + 1) * tile_size, (i // 4 + 1) * tile_size)) for i in range(16)]


def diagnose_tiles(source, output, mode="repeat", tile_size=None, seed=42, focus=None, *,
                   center_seams=False, seam_profile=False, focus_by=None, focus_distinct=False,
                   corner_focus=None, corner_color=False, corner_against=None):
    if mode not in ("repeat", "wang16"):
        raise ValueError("Tile diagnostic mode must be repeat or wang16")
    if mode != "repeat" and (center_seams or seam_profile):
        option = "--seam-profile" if seam_profile else "--center-seams"
        raise ValueError(f"{option} requires repeat mode; use --focus for legal Wang16 pairs")
    if focus is not None and (type(focus) is not int or not 1 <= focus <= 16):
        raise ValueError("--focus requires a count from 1 to 16")
    if focus_by not in (None, "peak", "span"):
        raise ValueError("--focus-by must be peak or span")
    if focus_by is not None and focus is None:
        raise ValueError("--focus-by requires --focus N")
    if focus_distinct and (mode != "wang16" or focus is None):
        raise ValueError("--focus-distinct requires --mode wang16 and --focus N")
    if corner_focus is not None and (mode != "wang16" or type(corner_focus) is not int or not 1 <= corner_focus <= 16):
        raise ValueError("--corner-focus requires --mode wang16 and a count from 1 to 16")
    if corner_color and corner_focus is None:
        raise ValueError("--corner-color requires --corner-focus N")
    if corner_against is not None and corner_focus is None:
        raise ValueError("--corner-against requires --corner-focus N")
    rank_by_span = focus_by == "span"
    reference_tiles = None
    with Image.open(source) as image:
        texture = image.convert("RGBA")
    if mode == "wang16":
        if type(tile_size) is not int or tile_size < 4 or texture.size != (tile_size * 4, tile_size * 4):
            raise ValueError("wang16 requires a 4x4 atlas and explicit tile_size >= 4")
        tiles = _split_wang_atlas(texture, tile_size)
        if corner_against is not None:
            with Image.open(corner_against) as baseline:
                if baseline.size != texture.size:
                    raise ValueError("--corner-against requires the same atlas dimensions and tile order")
                reference_tiles = _split_wang_atlas(baseline.convert("RGBA"), tile_size)
        rng = random.Random(seed)
        corners = [[rng.randrange(2) for _ in range(9)] for _ in range(9)]
        masks = [[wang_mask(corners, x, y) for x in range(8)] for y in range(8)]
    else:
        tiles, masks = [texture], [[0] * 8 for _ in range(8)]
    width, height = tiles[0].size
    mosaic = Image.new("RGBA", (width * 8, height * 8))
    for y, row in enumerate(masks):
        for x, mask in enumerate(row):
            mosaic.paste(tiles[mask], (x * width, y * height))
    seams, peaks = [], []
    for axis in ("horizontal", "vertical"):
        for first in range(len(tiles)):
            for second in range(len(tiles)):
                if mode == "repeat" or legal_neighbor(first, second, axis):
                    deltas = _edge_deltas(tiles[first], tiles[second], axis)
                    seam = {"axis": axis, "first": first, "second": second,
                            "mean_edge_delta": round(sum(deltas) / len(deltas), 3)}
                    seams.append(seam)
                    if focus is not None and any(deltas):
                        offset = max(range(len(deltas)), key=deltas.__getitem__)
                        pair = [[width-1, offset], [0, offset]] if axis == "horizontal" else [[offset, height-1], [offset, 0]]
                        candidate = {**seam, "peak_edge_delta": round(deltas[offset], 3),
                                     "peak_offset": offset, "tile_pixel_pair": pair}
                        if rank_by_span:
                            profile = pair_span_profile(tiles[first], tiles[second],
                                                        horizontal=axis == "horizontal", periodic=mode == "repeat")
                            if not profile.get("longest_span"):
                                continue
                            candidate["span_profile"] = profile
                        peaks.append(candidate)
    report = {"schema_version": 1, "mode": mode, "seed": seed, "status": "needs_visual_review",
              "tile_dimensions": [width, height], "sampled_masks": masks, "legal_seams": seams,
              "warning": "Edge deltas are diagnostic, not a seamlessness verdict; inspect structural and material continuity.",
              "unverified": ["visual continuity", "repetition quality", "temporal seams", "blob47 coverage"]}
    destination = Path(output).resolve()
    if destination.exists():
        raise ValueError("Tile diagnostic output directory already exists")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pixelai-tiles-", dir=destination.parent) as temporary:
        bundle = Path(temporary) / "bundle"
        bundle.mkdir()
        _save_with_zoom(mosaic, bundle, "mosaic")
        if center_seams or seam_profile:
            shifted, centered = _centered_seams(texture, bundle)
            report["centered_seams"] = centered
            if seam_profile:
                report["seam_profile"] = save_seam_profile(texture, shifted, centered["offset"],
                                                           bundle / "seam_profile.png")
        for axis in ("horizontal", "vertical"):
            comparisons = [seam for seam in seams if seam["axis"] == axis]
            cell_w, cell_h = (width * 2, height) if axis == "horizontal" else (width, height * 2)
            columns = min(8, len(comparisons))
            rows = (len(comparisons) + columns - 1) // columns
            sheet = Image.new("RGBA", (columns * (cell_w + 2) + 2, rows * (cell_h + 2) + 2), "#303038")
            filename = f"pairs_{axis}.png"
            for index, seam in enumerate(comparisons):
                x, y = 2 + (index % columns) * (cell_w + 2), 2 + (index // columns) * (cell_h + 2)
                sheet.paste(tiles[seam["first"]], (x, y))
                sheet.paste(tiles[seam["second"]], (x + width, y) if axis == "horizontal" else (x, y + height))
                seam["comparison"] = {"image": filename, "rect": [x, y, cell_w, cell_h]}
            sheet.save(bundle / filename)
        if focus is not None:
            # Stable sort keeps axis/tile order when both criteria tie.
            if rank_by_span:
                peaks.sort(key=lambda item: (-item["span_profile"]["longest_span"],
                                             -item["span_profile"]["flagged_offsets"],
                                             -item["peak_edge_delta"]))
            else:
                peaks.sort(key=lambda item: (-item["peak_edge_delta"], -item["mean_edge_delta"]))
            if focus_distinct:
                comparisons = {(s["axis"], s["first"], s["second"]): s["comparison"] for s in seams}
                ranked = _group_ranked_borders(tiles, peaks, comparisons)
            else:
                ranked = peaks
            focused = ranked[:focus]
            for seam in focused:
                seam["source_trace"] = _source_trace(seam, (width, height), mode)
            filename = "seam_focus.png"
            _focus_sheet(tiles, focused, bundle / filename, rank_by_span=rank_by_span)
            report["focus"] = {"image": filename, "zoom": 4, "ranked_pairs": focused}
            if focus_distinct:
                report["focus"]["grouping"] = {
                    "pixels_deep_per_tile": _BORDER_DEPTH,
                    "eligible_pairs": len(peaks),
                    "distinct_borders": len(ranked),
                }
            if rank_by_span:
                report["focus"]["ranked_by"] = "span"
                if min(width, height) < 3:
                    report["focus"]["note"] = "Span ranking needs at least three pixels across a seam."
        if corner_focus is not None:
            report["corner_focus"] = review_crossings(tiles, corner_focus, bundle / "corner_focus.png",
                                                         include_color=corner_color, reference_tiles=reference_tiles)
        from pixelai.guided_review import tile_steps
        report["review_steps"] = tile_steps(report)
        (bundle / "seams.json").write_text(json.dumps(report, indent=2))
        bundle.rename(destination)
    return {**report, "output": str(destination)}


def register(sub):
    parser = sub.add_parser("tilecheck", help="Create a repetition mosaic and seam diagnostics, including all legal Wang16 edge pairs.")
    parser.add_argument("source")
    parser.add_argument("--output", required=True)
    parser.add_argument("--mode", choices=("repeat", "wang16"), default="repeat")
    parser.add_argument("--tile-size", type=int)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--focus", type=int, metavar="N",
                        help="Review up to N seams (1-16) at 1x and 4x, with input-image coordinates.")
    parser.add_argument("--focus-by", choices=("peak", "span"),
                        help="With --focus, rank by the strongest jump (default) or longest standout run.")
    parser.add_argument("--focus-distinct", action="store_true",
                        help="Wang16 with --focus: show one representative per matching border pair.")
    parser.add_argument("--corner-focus", type=int, metavar="N",
                        help="Wang16: review up to N (1-16) isolated alpha pixels where four tiles meet.")
    parser.add_argument("--corner-color", action="store_true",
                        help="With --corner-focus, also flag opaque color spots against a consistent neighborhood.")
    parser.add_argument("--corner-against", metavar="ATLAS",
                        help="With --corner-focus, compare against an earlier Wang16 atlas with the same grid.")
    parser.add_argument("--center-seams", action="store_true",
                        help="Repeat mode only: place both wraps inside an unmarked native tile and 4x zoom.")
    parser.add_argument("--seam-profile", action="store_true",
                        help="Repeat mode only: mark runs of jumps stronger than nearby texture; includes --center-seams.")
    parser.add_argument("--json", action="store_true")

    def run(args):
        print(json.dumps(diagnose_tiles(args.source, args.output, args.mode, args.tile_size, args.seed, args.focus,
                                        center_seams=args.center_seams, seam_profile=args.seam_profile,
                                        focus_by=args.focus_by, focus_distinct=args.focus_distinct,
                                        corner_focus=args.corner_focus, corner_color=args.corner_color,
                                        corner_against=args.corner_against)))
        return 0

    parser.set_defaults(func=run)
