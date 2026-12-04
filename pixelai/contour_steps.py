"""Advisory cadence review for one user-selected silhouette flank."""

from itertools import groupby, pairwise

from PIL import Image, ImageDraw


_SIDES = ("top", "bottom", "left", "right")
_TRACE = "#6be5f4"
_FINDING = "#ff9574"


def parse_step_selection(raw):
    side, *values = raw
    if side not in _SIDES:
        raise ValueError("--steps side must be top, bottom, left or right")
    try:
        box = tuple(map(int, values))
    except ValueError as exc:
        raise ValueError("--steps requires integer X Y W H") from exc
    x, y, w, h = box
    if min(x, y) < 0 or min(w, h) < 1:
        raise ValueError("--steps requires a nonnegative origin and positive width and height")
    return side, box


def _trace(frame, side, box):
    x, y, w, h = box
    if x+w > frame.width or y+h > frame.height:
        raise ValueError("--steps selection must fit in every selected frame")
    horizontal = side in ("top", "bottom")
    start, length = (x, w) if horizontal else (y, h)
    minimum, maximum = (y, y+h) if horizontal else (x, x+w)
    depth = range(frame.height if horizontal else frame.width)
    if side in ("bottom", "right"):
        depth = depth[::-1]

    def point(a, b):
        return (a, b) if horizontal else (b, a)

    points, gaps = [], []
    for a in range(start, start+length):
        for b in depth:
            px, py = point(a, b)
            if frame.pixels[py*frame.width+px][3]:
                if minimum <= b < maximum:
                    points.append((px, py))
                else:
                    gaps.append(a)
                break
        else:
            gaps.append(a)
    return points, gaps, 1 if horizontal else 0


def _length_findings(lengths):
    """Mark interior outliers; endpoint runs can be truncated by the selection."""
    groups = []
    for n, items in groupby(enumerate(lengths[1:-1], 1), key=lambda item: item[1]):
        groups.append((n, [i for i, _ in items]))
    for (a, _), (n, indices), (b, _) in zip(groups, groups[1:], groups[2:]):
        if n > max(a, b) or n < min(a, b):
            yield {
                "kind": "long_run" if n > max(a, b) else "short_run",
                "run_indices": indices, "neighbor_lengths": [a, b],
            }


def analyze_steps(frame, side, box):
    """Trace the outermost visible point and assess one monotone, unit-step flank."""
    points, gaps, depth_axis = _trace(frame, side, box)
    result = {"side": side, "box": list(box), "status": "reviewed", "runs": [], "findings": []}
    if gaps:
        result.update(status="reselect", reason="missing_outline", missing_at=gaps)
        return result
    runs = [list(group) for _, group in groupby(points, key=lambda p: p[depth_axis])]
    result["runs"] = [{"start": list(run[0]), "end": list(run[-1]), "length": len(run)} for run in runs]
    depths = [run[0][depth_axis] for run in runs]
    deltas = [b-a for a, b in pairwise(depths)]
    for i, delta in enumerate(deltas):
        if abs(delta) != 1:
            result.update(status="reselect", reason="depth_jump", at=list(runs[i+1][0]), delta=delta)
            return result
        if delta != deltas[0]:
            result.update(status="reselect", reason="direction_change", at=list(runs[i+1][0]))
            return result
    if len(runs) == 1:
        result["status"] = "flat"
    elif len(runs) < 5:
        result.update(status="insufficient", reason="need_more_complete_runs")
    else:
        result["findings"] = list(_length_findings([len(run) for run in runs]))
    return result


def step_overlay(mask, report, zoom):
    """Draw review marks on a separate sheet, never on the source sprite."""
    visible = mask.point([34] * 255 + [84])
    image = Image.merge("RGB", (visible,) * 3)
    draw = ImageDraw.Draw(image)
    x, y, w, h = report["box"]
    draw.rectangle((x, y, x+w-1, y+h-1), outline="#8991aa")
    flagged = {i for finding in report["findings"] for i in finding["run_indices"]}
    for i, run in enumerate(report["runs"]):
        draw.line((tuple(run["start"]), tuple(run["end"])), fill=_FINDING if i in flagged else _TRACE)
    if "at" in report:
        draw.point(tuple(report["at"]), fill=_FINDING)
    return image.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST)
