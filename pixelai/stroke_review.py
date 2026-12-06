"""Advisory step cadence of ordered, rasterized one-pixel strokes."""

from collections import Counter, defaultdict
from itertools import groupby, pairwise

from PIL import Image, ImageDraw

from pixelai.contour_steps import length_findings
from pixelai.stroke_context import StrokeContext

_TRACE, _SIGNAL, _PIN = "#6be5f4", "#ff9574", "#f6d46c"
_MAX_SUGGESTED_MOVES = 8
_REVIEW_LIMIT = 200_000  # Across selected frames of one recipe.


def _spans(points, axis, closed):
    """Yield monotone fragments whose major axis advances exactly one pixel."""
    minor = 1 - axis

    def edge(a, b):
        if a is None or b is None:
            return (0, 0)
        advance, depth = b[axis] - a[axis], b[minor] - a[minor]
        return (advance, depth) if abs(advance) == 1 and abs(depth) <= 1 else (0, 0)

    if closed:
        # Start at a true split for this axis, not the recipe's first waypoint.
        # Append that shared endpoint so both sides see the closing edge.
        directions = [edge(a, b)[0] for a, b in pairwise([*points, points[0]])]
        pivot = next((i for i, d in enumerate(directions) if not d or d != directions[i-1]), 0)
        points = points[pivot:] + points[:pivot+1]
    span, direction, depth_direction = [], 0, 0
    for a, b in pairwise(points):
        advance, depth = edge(a, b)
        if not advance or advance != direction or (depth and depth_direction not in (0, depth)):
            if span:
                yield span
            span, direction, depth_direction = [], advance, 0
        if advance:
            if not span:
                span.append(a)
            span.append(b)
            if depth:
                depth_direction = depth
    if span:
        yield span


def _rebalance(runs, i, axis, occupied):
    """Try the smallest boundary shift that makes four lengths monotone."""
    left, first, second, right = map(len, runs[i-1:i+3])
    total = first + second
    lo, hi = ((max(left, total-right), min(total//2, right, total-left)) if left <= right
              else (max((total+1)//2, right, total-left), min(left, total-right)))
    if lo > hi:
        return None
    target = min(max(first, lo), hi)
    shift = target - first
    if not 1 <= abs(shift) <= _MAX_SUGGESTED_MOVES:
        return None
    pair = runs[i:i+2]
    if shift < 0:
        sources, depth = pair[0][target:], pair[1][0][1-axis]
    else:
        sources, depth = pair[1][:shift], pair[0][0][1-axis]
    window = {p for run in runs[i-1:i+3] for p in run}

    def external(point):
        x, y = point
        return any((q := (x+dx, y+dy)) in occupied and q not in window
                   for dx in (-1, 0, 1) for dy in (-1, 0, 1))

    moves = []
    for point in sources:
        dest = (point[0], depth) if axis == 0 else (depth, point[1])
        if dest in occupied or external(point) or external(dest):
            return None
        moves.append({"from": list(point), "to": list(dest)})
    return {"kind": "redistribute_adjacent_steps", "axis": "xy"[axis],
            "span": [list(pair[0][0]), list(pair[1][-1])],
            "before_lengths": [first, second], "target_lengths": [target, total-target],
            "moves": moves}


def analyze_stroke(trace, keep=(), closed=False):
    """Return reports in authored coordinates, with gaps and pins as boundaries."""
    counts = Counter(p for p in trace if p is not None)
    pins = set(keep) & counts.keys()
    points = [p if p is not None and p not in pins and counts[p] == 1 else None for p in trace]
    checked, findings, suggestions = 0, [], []
    can_suggest = len(counts) == len(trace)  # No gaps/retraces anywhere on this stroke.
    if len(points) >= 5:
        for axis in (0, 1):
            for span in _spans(points, axis, closed):
                if span[0][axis] > span[-1][axis]:
                    span.reverse()
                runs = [list(g) for _, g in groupby(span, key=lambda p: p[1-axis])]
                if len(runs) < 5:
                    continue  # Do not guess on short sections or straight lines.
                checked += 1
                kinds = {}
                for finding in length_findings([len(r) for r in runs]):
                    a, b = finding["neighbor_lengths"]
                    for i in finding["run_indices"]:
                        run = runs[i]
                        kinds[i] = finding["kind"]
                        findings.append({"kind": finding["kind"], "axis": "xy"[axis],
                                         "at": list(run[(len(run)-1)//2]),
                                         "start": list(run[0]), "end": list(run[-1]),
                                         "length": len(run), "neighbor_lengths": [min(a, b), max(a, b)]})
                if can_suggest:
                    for i, kind in sorted(kinds.items()):
                        if i+1 in kinds and kinds[i+1] != kind:
                            candidate = _rebalance(runs, i, axis, counts)
                            if candidate is not None:
                                suggestions.append(candidate)
    suggestions.sort(key=lambda item: (item["axis"], item["span"]))
    findings.sort(key=lambda f: (f["axis"], f["at"]))
    return {"trace_pixels": len(counts), "checked_spans": checked,
            "pins": [list(p) for p in sorted(pins)], "findings": findings, "suggestions": suggestions}


class StrokeReview:
    """Collect optional drawing-stage geometry; never add metadata to the sprite."""

    def __init__(self, indices, option=None):
        self.indices = None if indices is None else set(indices)
        self.size = (0, 0)
        self.option = option
        self.background = (0, 0, 0, 0)
        self._pending = {}
        self._context = {}
        self._cost = 0
        self._frames = defaultdict(list)
        self._options = defaultdict(list)

    def selects(self, index):
        return self.indices is None or index in self.indices

    def record(self, frame, op_index, kind, trace, keep, closed, ink, canvas):
        self._cost += 1 + len(trace)
        if self._cost > _REVIEW_LIMIT:
            raise ValueError("--stroke-steps review is too large; narrow the selection with --frame")
        report = analyze_stroke(trace, keep, closed)
        report.update(op_index=op_index, op=kind, closed=closed)
        self._frames[frame].append((trace, report))
        for suggestion in report["suggestions"]:
            options = self._options[frame]
            options.append((trace, ink, op_index, suggestion))
            suggestion["option"] = len(options)
            if self.option == len(options):
                self._pending[frame] = StrokeContext(canvas, trace, ink, suggestion["moves"])

    def finish(self, frame, canvas):
        pending = self._pending.pop(frame, None)
        if pending is not None:
            self._context[frame] = pending.inspect(canvas, self.background)

    def option_images(self, frame, number):
        """Rasterize one hypothetical isolated stroke into two throwaway RGBA images."""
        options = self._options.get(frame, ())
        if number > len(options):
            return None, None, {"status": "option_unavailable", "option": number,
                                "available_options": len(options)}
        trace, ink, op_index, suggestion = options[number-1]
        moves = {tuple(move["from"]): tuple(move["to"]) for move in suggestion["moves"]}

        def image(points):
            canvas = Image.new("RGBA", self.size)
            ImageDraw.Draw(canvas).point(points, fill=ink)
            return canvas

        before = image(trace)
        after = image([moves.get(p, p) for p in trace])
        report = {"status": "preview_only", "option": number, "op_index": op_index,
                  "available_options": len(options), "moved_pixels": len(moves)}
        if number == self.option and frame in self._context:
            report["context"] = self._context[frame]
        return before, after, report

    def panel(self, frame, zoom):
        image = Image.new("RGB", self.size, "#22242e")
        draw = ImageDraw.Draw(image)
        records = self._frames.get(frame, ())
        for trace, _ in records:
            pixels = [p for p in trace if p is not None]
            if pixels:
                draw.point(pixels, fill=_TRACE)
        reports = [report for _, report in records]
        for report in reports:
            for finding in report["findings"]:
                draw.line((tuple(finding["start"]), tuple(finding["end"])), fill=_SIGNAL)
        for report in reports:
            if report["pins"]:
                draw.point([tuple(p) for p in report["pins"]], fill=_PIN)
        return image.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST), reports
