"""Read-only review of isolated binary-alpha pixels at legal Wang16 crossings."""

from itertools import product

from PIL import Image, ImageDraw


def wang_mask(corners, x, y):
    return corners[y][x] + 2 * corners[y][x + 1] + 4 * corners[y + 1][x + 1] + 8 * corners[y + 1][x]


def _legal_crossings():
    for bits in product((0, 1), repeat=9):
        corners = (bits[:3], bits[3:6], bits[6:])
        yield tuple(wang_mask(corners, x, y) for y in range(2) for x in range(2))


def _source_coords(x, y, w, h):
    return 2 * (y >= 0) + (x >= 0), x % w, y % h


def _isolated_pixels(tiles, masks):
    """Require the full ring of eight neighbors to have the opposite binary alpha."""
    w, h = tiles[0].size

    def alpha(x, y):
        quadrant, tx, ty = _source_coords(x, y, w, h)
        return tiles[masks[quadrant]].getpixel((tx, ty))[3]

    for x, y in ((-1, -1), (0, -1), (-1, 0), (0, 0)):
        value = alpha(x, y)
        if value not in (0, 255):
            continue
        if all(alpha(x + dx, y + dy) == 255 - value
               for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy):
            q, tx, ty = _source_coords(x, y, w, h)
            yield ("hole" if value == 0 else "speck"), masks[q], tx, ty, x, y


def _crossing_crop(tiles, masks, radius):
    w, h = tiles[0].size
    boxes = ((w - radius, h - radius, w, h), (0, h - radius, radius, h),
             (w - radius, 0, w, radius), (0, 0, radius, radius))
    art = Image.new("RGBA", (2 * radius, 2 * radius))
    for i, (mask, box) in enumerate(zip(masks, boxes, strict=True)):
        art.paste(tiles[mask].crop(box), (i % 2 * radius, i // 2 * radius))
    return art


def _save_sheet(tiles, findings, radius, destination):
    zoom, card_w, card_h = 4, 192, 132
    cols = min(3, max(1, len(findings)))
    rows = (max(1, len(findings)) + cols - 1) // cols
    sheet = Image.new("RGBA", (max(290, cols * card_w), 32 + rows * card_h), "#22242e")
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 10), "Wang16 crossings | isolated alpha pixels", fill="#ede9df")
    if not findings:
        draw.text((12, 43), "No isolated binary-alpha corners found.", fill="#bcd2f2")
        draw.text((12, 61), "Still check colors and shapes in the mosaic.", fill="#ede9df")
    for i, item in enumerate(findings):
        x, y = 12 + i % cols * card_w, 33 + i // cols * card_h
        xx, yy = item["atlas_pixel"]
        draw.text((x, y), f"{item['kind']} at ({xx}, {yy}) | tile {item['tile']}", fill="#f6d46c")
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
        draw.line((left - 7, top + py, left - 3, top + py), fill="#f6d46c", width=2)
        draw.line((left + px, top + panel.height + 2, left + px, top + panel.height + 6), fill="#f6d46c", width=2)
        item["zoom_rect"] = [left, top, panel.width, panel.height]
    sheet.save(destination)


def review_crossings(tiles, limit, destination):
    w, h = tiles[0].size
    radius = min(8, w, h)
    groups = {}
    total = flagged = 0
    for masks in _legal_crossings():
        total += 1
        findings = list(_isolated_pixels(tiles, masks))
        flagged += bool(findings)
        for kind, tile, x, y, dx, dy in findings:
            key = kind, tile, x, y
            if key not in groups:
                groups[key] = {"kind": kind, "tile": tile, "tile_pixel": [x, y],
                               "atlas_pixel": [tile % 4 * w + x, tile // 4 * h + y],
                               "masks": list(masks), "junction_offset": [dx, dy], "arrangement_count": 0}
            groups[key]["arrangement_count"] += 1
    ranked = sorted(groups.values(), key=lambda item: (-item["arrangement_count"], item["tile"], item["tile_pixel"]))
    shown = ranked[:limit]
    _save_sheet(tiles, shown, radius, destination)
    return {"image": destination.name, "zoom": 4, "crop_radius": radius,
            "legal_arrangements": total, "flagged_arrangements": flagged,
            "distinct_atlas_pixels": len(ranked), "findings": shown,
            "warning": "Only isolated binary-alpha corner pixels are flagged; inspect before editing."}
