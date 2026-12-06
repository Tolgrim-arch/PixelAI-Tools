"""Conservative, review-only color repairs on one reference pixel grid."""

from PIL import Image

from pixelai.visual_check import VisualExport, compare_visual, write_visual_review


_MAX_RGB_DISTANCE2 = 48**2
_OFFSETS = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))


def repair_interior_pixels(image, background=None):
    """Replace near-color flecks only in strongly supported opaque interiors."""
    before = image.convert("RGBA")
    after = before.copy()
    src, out = before.load(), after.load()
    blocked = background.load() if background is not None else None
    width, height = before.size
    count = 0
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            current, target = src[x, y], src[x, y - 1]
            if current == target or current[3] != 255 or target[3] != 255:
                continue
            if sum((a - b)**2 for a, b in zip(current[:3], target[:3], strict=True)) > _MAX_RGB_DISTANCE2:
                continue
            neighbors = [(x + dx, y + dy) for dx, dy in _OFFSETS]
            if blocked is not None and (blocked[x, y] or any(blocked[xy] for xy in neighbors)):
                continue
            if any(src[x + dx, y + dy] != target for dx, dy in ((-1, 0), (1, 0), (0, 1))):
                continue
            ring = [src[xy] for xy in neighbors]
            if current in ring or any(color[3] != 255 for color in ring) or ring.count(target) < 7:
                continue
            out[x, y] = target
            count += 1
    return after, count


def propose_repairs(image, mask_path, proposal_path, sheet_path):
    if mask_path.is_file():
        with Image.open(mask_path) as mask:
            proposal, changed = repair_interior_pixels(image, mask)
    else:
        proposal, changed = repair_interior_pixels(image)
    if not changed:
        return {"status": "no_candidates", "changed_pixels": 0}
    proposal.save(proposal_path, "PNG")
    before = VisualExport("PNG", image.size, None, ((image, None),))
    after = VisualExport("PNG", proposal.size, None, ((proposal, None),))
    changes = compare_visual(before, after)
    sheet = write_visual_review(before, after, changes, sheet_path)
    examples = next(issue["examples"] for issue in changes["issues"] if issue["kind"] == "pixels")
    return {
        "status": "review_required", "changed_pixels": changed, "examples": examples,
        "sheet_written": sheet["written"],
    }
