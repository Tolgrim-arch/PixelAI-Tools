"""Read-only review of isolated alpha and opaque color pixels at legal Wang16 crossings."""

from itertools import combinations, product

from PIL import Image, ImageDraw

from pixelai.tile_seam_profile import edge_delta


_RING_OFFSETS = tuple((dx, dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy)
_COLOR_RULE = {"max_ring_delta": 10, "min_center_delta": 16, "min_excess_over_ring": 12}


def wang_mask(corners, x, y):
    return corners[y][x] + 2 * corners[y][x + 1] + 4 * corners[y + 1][x + 1] + 8 * corners[y + 1][x]


def _legal_crossings():
    for bits in product((0, 1), repeat=9):
        corners = (bits[:3], bits[3:6], bits[6:])
        yield tuple(wang_mask(corners, x, y) for y in range(2) for x in range(2))


def _source_coords(x, y, w, h):
    return 2 * (y >= 0) + (x >= 0), x % w, y % h


def _color_evidence(center, ring):
    """Use a tight ring so material boundaries are not treated like isolated dots."""
    if center[3] != 255 or any(p[3] != 255 for p in ring):
        return None
    colors = sorted(set(ring))
    if center in colors:
        return None
    nearest = min(edge_delta(center, p) for p in colors)
    if nearest < _COLOR_RULE["min_center_delta"]:
        return None
    ring_delta = max((edge_delta(a, b) for a, b in combinations(colors, 2)), default=0)
    if ring_delta > _COLOR_RULE["max_ring_delta"] or nearest < ring_delta + _COLOR_RULE["min_excess_over_ring"]:
        return None
    return {"nearest_color_delta": round(nearest, 3), "ring_color_delta": round(ring_delta, 3)}


def _isolated_pixels(tiles, masks, include_color):
    """Inspect the full ring of eight neighbors for an isolated pixel."""
    w, h = tiles[0].size

    def pixel(x, y):
        quadrant, tx, ty = _source_coords(x, y, w, h)
        return tiles[masks[quadrant]].getpixel((tx, ty))

    for x, y in ((-1, -1), (0, -1), (-1, 0), (0, 0)):
        center = pixel(x, y)
        value = center[3]
        if value not in (0, 255):
            continue
        ring = [pixel(x + dx, y + dy) for dx, dy in _RING_OFFSETS]
        if all(p[3] == 255 - value for p in ring):
            kind, evidence = ("hole" if value == 0 else "speck"), None
        elif include_color and (evidence := _color_evidence(center, ring)):
            kind = "color_outlier"
        else:
            continue
        q, tx, ty = _source_coords(x, y, w, h)
        yield kind, masks[q], tx, ty, x, y, evidence


def _crossing_crop(tiles, masks, radius):
    w, h = tiles[0].size
    boxes = ((w - radius, h - radius, w, h), (0, h - radius, radius, h),
             (w - radius, 0, w, radius), (0, 0, radius, radius))
    art = Image.new("RGBA", (2 * radius, 2 * radius))
    for i, (mask, box) in enumerate(zip(masks, boxes, strict=True)):
        art.paste(tiles[mask].crop(box), (i % 2 * radius, i // 2 * radius))
    return art


def _save_sheet(tiles, findings, radius, destination, include_color):
    zoom, card_w, card_h = 4, 192, 132
    cols = min(3, max(1, len(findings)))
    rows = (max(1, len(findings)) + cols - 1) // cols
    sheet = Image.new("RGBA", (max(290, cols * card_w), 32 + rows * card_h), "#22242e")
    draw = ImageDraw.Draw(sheet)
    title = "Wang16 crossings | alpha and color" if include_color else "Wang16 crossings | isolated alpha pixels"
    draw.text((12, 10), title, fill="#ede9df")
    if not findings:
        summary = "No isolated corner pixels found." if include_color else "No isolated binary-alpha corners found."
        draw.text((12, 43), summary, fill="#bcd2f2")
        draw.text((12, 61), "Still check colors and shapes in the mosaic.", fill="#ede9df")
    for i, item in enumerate(findings):
        x, y = 12 + i % cols * card_w, 33 + i // cols * card_h
        xx, yy = item["atlas_pixel"]
        is_color = item["kind"] == "color_outlier"
        marker, label = ("#7be4ff", "color spot") if is_color else ("#f6d46c", item["kind"])
        draw.text((x, y), f"{label} at ({xx}, {yy}) | tile {item['tile']}", fill=marker)
        a, b, c, d = item["masks"]
        draw.text((x, y + 15), f"Tiles {a},{b}/{c},{d} | {item['arrangement_count']} cases", fill="#bcd2f2")
        art = _crossing_crop(tiles, item["masks"], radius)
        size = 2 * radius
        top = y + 45
        draw.text((x, top - 15), "1x light / dark", fill="#ede9df")
        for j, color in enumerate(("#ebe4d6", "#35404a")):
            panel = Image.new("RGBA", (size, size), color)
            panel.alpha_composite(art)
            sheet.paste(panel, (x + j * (size + 5), top))
        left = x + 96
        draw.text((left, top - 15), "4x", fill="#ede9df")
        panel = Image.new("RGBA", (size * zoom, size * zoom), "#ebe4d6")
        panel.alpha_composite(art.resize(panel.size, Image.Resampling.NEAREST))
        sheet.paste(panel, (left, top))
        px, py = ((radius + offset) * zoom + zoom // 2 for offset in item["junction_offset"])
        draw.line((left - 7, top + py, left - 3, top + py), fill=marker, width=2)
        draw.line((left + px, top + panel.height + 2, left + px, top + panel.height + 6), fill=marker, width=2)
        item["zoom_rect"] = [left, top, panel.width, panel.height]
    sheet.save(destination)


def _scan_crossings(tiles, include_color):
    w, h = tiles[0].size
    groups = {}
    total = flagged = 0
    for masks in _legal_crossings():
        total += 1
        findings = list(_isolated_pixels(tiles, masks, include_color))
        flagged += bool(findings)
        for kind, tile, x, y, dx, dy, evidence in findings:
            key = kind, tile, x, y
            if key not in groups:
                groups[key] = {"kind": kind, "tile": tile, "tile_pixel": [x, y],
                               "atlas_pixel": [tile % 4 * w + x, tile // 4 * h + y],
                               "masks": list(masks), "junction_offset": [dx, dy], "arrangements": set()}
                if evidence is not None:
                    groups[key]["color_evidence"] = evidence
            groups[key]["arrangements"].add(masks)
    return groups, total, flagged


def _changes(before, after):
    counts = dict(resolved=0, introduced=0, scope_changed=0, unchanged=0)
    changes = []
    for key in sorted(before.keys() | after.keys()):
        old, new = before.get(key), after.get(key)
        old_cases = old["arrangements"] if old else set()
        new_cases = new["arrangements"] if new else set()
        gained, lost = new_cases - old_cases, old_cases - new_cases
        if not gained and not lost:
            counts["unchanged"] += 1
            continue
        status = "resolved" if new is None else "introduced" if old is None else "scope_changed"
        counts[status] += 1
        finding = new if new is not None else old
        changes.append({"status": status, "kind": key[0], "atlas_pixel": finding["atlas_pixel"],
                        "junction_offset": finding["junction_offset"], "cases_before": len(old_cases),
                        "cases_after": len(new_cases), "new_cases": len(gained), "cleared_cases": len(lost),
                        "example_type": "new" if gained else "cleared",
                        "example_masks": list(min(gained or lost))})
    changes.sort(key=lambda f: (-bool(f["new_cases"]), -(f["new_cases"] + f["cleared_cases"]), f["atlas_pixel"]))
    return counts, changes


def _save_changes_sheet(before_tiles, after_tiles, changes, radius, destination):
    size, zoom = 2 * radius, 4
    sheet = Image.new("RGBA", (302, 29 + 118 * max(1, len(changes))), "#22242e")
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 8), "Wang16 crossings | before and after", fill="#ede9df")
    if not changes:
        draw.text((12, 40), "No change in the detected crossing warnings.", fill="#bcd2f2")
        draw.text((12, 58), "This does not compare every pixel or judge the art.", fill="#ede9df")
    for i, change in enumerate(changes):
        y = 29 + i * 118
        px, py = change["atlas_pixel"]
        status = change["status"].replace("_", " ")
        tint = "#f6d46c" if change["example_type"] == "new" else "#7be4ff"
        draw.text((12, y), f"{status} | ({px}, {py}) | {change['kind'].replace('_', ' ')}", fill=tint)
        before, after = change["cases_before"], change["cases_after"]
        a, b, c, d = change["example_masks"]
        draw.text((12, y + 13), f"{before} > {after} cases | tiles {a},{b}/{c},{d}", fill="#bcd2f2")
        top = y + 41
        rects = {}
        for label, tiles, native_x, zoom_x in (("before", before_tiles, 14, 113), ("after", after_tiles, 64, 208)):
            art = _crossing_crop(tiles, change["example_masks"], radius)
            for x, scale in ((native_x, 1), (zoom_x, zoom)):
                draw.text((x, top - 14), f"{label} {scale}x", fill="#ede9df")
                side = size * scale
                panel = Image.new("RGBA", (side, side), "#ebe4d6")
                panel.alpha_composite(art if scale == 1 else art.resize(panel.size, Image.Resampling.NEAREST))
                sheet.paste(panel, (x, top))
                if scale == zoom:
                    dx, dy = ((radius + offset) * zoom + zoom // 2 for offset in change["junction_offset"])
                    draw.line((x - 7, top + dy, x - 3, top + dy), fill=tint, width=2)
                    draw.line((x + dx, top + side + 2, x + dx, top + side + 6), fill=tint, width=2)
                    rects[label] = [x, top, side, side]
        change["example_zoom_rects"] = rects
    sheet.save(destination)


def review_crossings(tiles, limit, destination, *, include_color=False, reference_tiles=None):
    radius = min(8, *tiles[0].size)
    groups, total, flagged = _scan_crossings(tiles, include_color)
    ranked = [{k: v for k, v in group.items() if k != "arrangements"} |
              {"arrangement_count": len(group["arrangements"])} for group in groups.values()]
    ranked.sort(key=lambda item: (-item["arrangement_count"], item["tile"], item["tile_pixel"]))
    shown = ranked[:limit]
    _save_sheet(tiles, shown, radius, destination, include_color)
    report = {"image": destination.name, "zoom": 4, "crop_radius": radius,
            "legal_arrangements": total, "flagged_arrangements": flagged,
            "distinct_atlas_pixels": len(ranked), "findings": shown,
            "warning": "Only isolated binary-alpha corner pixels are flagged; inspect before editing."}
    if include_color:
        report["color_rule"] = dict(_COLOR_RULE)
        report["warning"] = "Only isolated alpha and opaque color outliers are flagged; inspect before editing."
    if reference_tiles is not None:
        before, _, flagged_before = _scan_crossings(reference_tiles, include_color)
        counts, changes = _changes(before, groups)
        comparison_file = destination.with_name("corner_changes.png")
        _save_changes_sheet(reference_tiles, tiles, changes[:limit], radius, comparison_file)
        report["comparison"] = {"image": comparison_file.name, "counts": counts,
                                "flagged_before": flagged_before, "flagged_after": flagged,
                                "examples_shown": min(limit, len(changes)), "changes": changes}
    return report
