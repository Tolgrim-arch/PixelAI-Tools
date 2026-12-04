"""Advisory context checks for a hypothetical stroke move in drawing coordinates."""


def _orthogonal(point):
    x, y = point
    return (x-1, y), (x+1, y), (x, y-1), (x, y+1)


class StrokeContext:
    """Sample the selected candidate in the live drawing stage, without painting it."""

    def __init__(self, canvas, trace, ink, moves):
        self.footprint = set(trace)
        self.ink = ink
        self.moves = [(tuple(m["from"]), tuple(m["to"])) for m in moves]
        self.at_stroke = {}
        self.blocked = set()
        for _, p in self.moves:
            x, y = p
            self.at_stroke[p] = canvas.get_pixel(x, y)
            if not canvas.in_bounds(x, y) or not canvas._can_write(y*canvas.width+x, ink[3], canvas.current_z):
                self.blocked.add(p)

    def inspect(self, canvas, background):
        notices = []

        def is_paint(color):
            return bool(color[3]) and color != background

        def caution(kind, at, **data):
            notices.append({"kind": kind, "at": list(at), **data})

        targets = {dest for _, dest in self.moves}
        for source, dest in self.moves:
            if dest in self.blocked:
                caution("target_blocked", dest)
            before, after = self.at_stroke[dest], canvas.get_pixel(*dest)
            if is_paint(before) or is_paint(after):
                caution("target_occupied", dest, at_stroke=list(before), after_ops=list(after))
            visible = canvas.get_pixel(*source)
            if visible != self.ink:
                caution("source_changed_after_stroke", source, visible=list(visible))
            for neighbor in _orthogonal(dest):
                if neighbor in targets or neighbor in self.footprint:
                    continue
                color = canvas.get_pixel(*neighbor)
                if is_paint(color) and not any(p in self.footprint for p in _orthogonal(neighbor)):
                    caution("new_side_contact", dest, neighbor=list(neighbor), visible=list(color))
        return {"status": "review", "scope": "drawing_stage_visible_context", "warnings": notices}
