"""Resolve subpixel idle motion per rigid part before compositing a small slot."""

from collections import defaultdict
from statistics import mean

from PIL import Image

from pixelai.stack_compact import PORCELAIN
from pixelai.stack_render import _apply_external_outline
from pixelai.stack_face import draw


def supports_idle(data, size, clip, poses):
    """Use shared part footprints only for subpixel motion on the compact rig."""
    if not (
        size
        and 24 <= size < 40
        and clip == "idle"
        and data.get("name") == "compact"
        and data.get("frame_size") == [48, 64]
        and data.get("rounded_voxels")
        and data.get("ground_margin") == 20
        and data.get("idle_sampling", "stable") == "stable"
    ):
        return False
    for joint in poses[0]:
        values = [p[joint] for p in poses]
        # Preserve full per-frame geometry for edited cycles with broad swings.
        if max(values) - min(values) > (2 if joint == "breath" else 16):
            return False
    return True


def reduce_part(samples, width, scale, x0, bottom, size, name):
    centers = []
    for surface in samples:
        centers.append(
            (
                mean(k % width + 0.5 for k in surface),
                mean(k // width + 0.5 for k in surface),
            )
        )
    mx, my = map(mean, zip(*centers))
    tx = (mx - x0) * scale + size / 2
    ty = (my - bottom) * scale + size - 1
    if name == "head":
        tx = round(tx)
        ty = round(ty * 2) / 2
    # Preserve the hand/hip gap when a half-pixel of air would disappear.
    if name.endswith("forearm"):
        tx += (tx - size / 2) * 0.105
    bins = defaultdict(list)
    for surface, (cx, cy) in zip(samples, centers):
        for k, (depth, color) in surface.items():
            # Integrate coverage on the destination grid relative to the moving center.
            x = (k % width - cx + 0.5) * scale + tx - 0.5
            y = (k // width - cy + 0.5) * scale + ty - 0.5
            for i in (int(x), int(x) + 1):
                for j in (int(y), int(y) + 1):
                    weight = (1 - abs(i - x)) * (1 - abs(j - y))
                    if weight > 0:
                        bins[i, j].append((weight, depth, color))
    pixels = {}
    for xy, points in bins.items():
        mass = sum(w for w, d, c in points)
        if mass * scale**2 < (0.37 if name.endswith("arm") else 0.48) * len(samples):
            continue
        z = sum(w * d for w, d, c in points) / mass
        weights = defaultdict(float)
        for weight, _, color in points:
            weights[color] += weight
        color = max(weights, key=weights.get)
        pixels[xy] = (z, color)

    def shift(values, threshold):
        # Filter the centroid track, not the final pixels. Wrap at the loop
        # boundary and keep the deliberately single-frame blink independent.
        if len(values) >= 8:
            values = [
                sum(
                    w * values[(i + j) % len(values)]
                    for j, w in zip(range(-2, 3), (1, 4, 6, 4, 1))
                )
                / 16
                for i in range(len(values))
            ]
        lo, hi = min(values), max(values)
        if name.endswith(("foot", "shin", "thigh")) and (hi - lo) * scale < 0.75:
            return [0] * len(values)
        if (hi - lo) * scale < threshold:
            return [0] * len(values)
        if (hi - lo) * scale < 1.5:
            mid = (lo + hi) / 2
            return [int(v > mid) for v in values]
        center = mean(values)
        return [round((v - center) * scale) for v in values]

    shifts = list(
        zip(shift([c[0] for c in centers], 0.78), shift([c[1] for c in centers], 0.26))
    )
    if pixels:
        if name.endswith("foot"):
            # A planted foot needs a flat sole and a readable toe.
            y = max(b for a, b in pixels)
            cols = [a for a, b in pixels]
            for x in set(cols):
                if (x, y) not in pixels:
                    pixels[x, y] = pixels[x, max(b for a, b in pixels if a == x)]
        miny = min(y for x, y in pixels)
        if miny > 1 and max(dy for dx, dy in shifts) > 0:
            shifts = [(dx, dy - 1) for dx, dy in shifts]
        if name == "head":
            minx = min(x for x, y in pixels)
            maxx = max(x for x, y in pixels)
            # Remove single-scanline bumps on the sides of the round head.
            widths = defaultdict(list)
            for x, y in pixels:
                widths[y].append(x)
            for y, xs in widths.items():
                if y - 1 in widths and y + 1 in widths:
                    if len(xs) > max(len(widths[y - 1]), len(widths[y + 1])) + 1:
                        for edge in (min(xs), max(xs)):
                            del pixels[edge, y]
            # Balance round volumes around the projected center.
            for (x, y), (z, col) in list(pixels.items()):
                other = (minx + maxx - x, y)
                if other not in pixels:
                    pixels[other] = (z, col)

    return pixels, shifts


def align_transitions(parts, head, period):
    """Bring isolated one-frame joint offsets onto the nearest body beat."""
    if period < 12 or head not in parts:
        return
    # Prioritize head lift over smaller, nearly coincident wrist movements.
    beats = set()
    for name in [head] + sorted(parts.keys() - {head}):
        shifts = parts[name][1]
        changes = [k for k in range(period) if shifts[k] != shifts[k - 1]]
        for k in changes:
            if k in beats:
                continue
            if (k - 1) % period in beats:
                shifts[k - 1] = shifts[k]
            elif (k + 1) % period in beats:
                shifts[k] = shifts[k - 1]
            else:
                beats.add(k)


def reduce_cycle(layers, width, period, head, deferred, size, tone, x0, bottom, scale):
    frames = []
    for start in range(0, len(layers), period):
        cycle = layers[start : start + period]
        parts = {}
        for name in cycle[0]:
            samples = [f[name] for f in cycle]
            if all(samples):
                parts[name] = reduce_part(samples, width, scale, x0, bottom, size, name)
        # A one-pixel inhale must cross the grid on the same frame at both
        # ends of the neck. The forearms retain independent timing.
        if head in parts:
            head_track = parts[head][1]
            # From behind, torso pitch can cancel the projected head lift.
            # Recover it from the actual breathing joint, not a frame counter.
            if len({dy for dx, dy in head_track}) == 1 and "breath" in parts:
                offset = 1 if min(y for x, y in parts[head][0]) == 1 else 0
                breath = parts["breath"][1]
                head_track[:] = [
                    (dx, dy + offset) for (dx, _), (_, dy) in zip(head_track, breath)
                ]
            for name in ("neck", "spine", "torso", "breath", "left_arm", "right_arm"):
                if name in parts:
                    pixels, track = parts[name]
                    parts[name] = pixels, [
                        (dx, dy) for (dx, _), (_, dy) in zip(track, head_track)
                    ]
        align_transitions(parts, head, period)
        orientations = deferred[start : start + period]
        # Use a consistent eye layout for small yaw oscillations within one view.
        front = mean(o[1] for o in orientations)
        lateral = mean(o[2] for o in orientations)
        for index in range(period):
            frame = Image.new("RGBA", (size, size))
            visible = Image.new("L", frame.size)
            depth = {}
            owners = {}
            for name, (pixels, shifts) in parts.items():
                dx, dy = shifts[index]
                for (x, y), (z, color) in pixels.items():
                    xy = x + dx, y + dy
                    if not (1 <= xy[0] < size - 1 and 1 <= xy[1] < size - 1):
                        return None
                    if z >= depth.get(xy, -1e9):
                        owners[xy] = name
                        depth[xy] = z
                        frame.putpixel(xy, color)
                        visible.putpixel(xy, int(name == head))
            shade(frame, owners, depth, parts, index)
            face = deferred[start + index][3]
            draw(frame, visible, front, lateral, face)
            frames.append(_apply_external_outline(frame, tone=tone))
    return frames


def shade(frame, owners, depth, parts, index):
    """Screen-space porcelain light with a contact shadow across depth jumps."""
    palette = PORCELAIN
    size_mid = frame.width - 1

    def group_name(part):
        if "_" in part:
            return part.split("_")[0] + ("arm" if part.endswith("arm") else "leg")
        return "head" if part == "head" else "body"

    # Use the full limb bounds for lighting. A passing hand should not
    # change the gradient all the way down the leg it partly occludes.
    bounds = defaultdict(list)
    for name, (pixels, shifts) in parts.items():
        dx, dy = shifts[index]
        bounds[group_name(name)].extend((x + dx, y + dy) for x, y in pixels)
    groups = defaultdict(list)
    group_at = {}
    for pos, part in owners.items():
        group = group_name(part)
        groups[group].append(pos)
        group_at[pos] = group
    for group, points in groups.items():
        lo = min(x for x, y in bounds[group])
        hi = max(x for x, y in bounds[group])
        top = min(y for x, y in bounds[group])
        bottom = max(y for x, y in bounds[group])
        for x, y in points:
            col = frame.getpixel((x, y))
            if col not in palette:
                continue
            u = (x - lo + 0.5) / (hi - lo + 1)
            t = (y - top + 0.5) / (bottom - top + 1)
            value = 5.6 - 2.1 * u - 1.25 * t
            if group == "head":
                value = 6.4 - 2.5 * u - 2.3 * t
            elif group == "body":
                value -= 0.8 if t < 0.33 else 0
            elif group.endswith("arm"):
                value -= 0.4
            elif group.endswith("leg"):
                value -= 0.5
            neighbors = ((x - 1, y), (x, y - 1), (x + 1, y), (x, y + 1))
            if any(
                group_at.get(p, group) != group and depth[p] > depth[x, y] + 1.8
                for p in neighbors
            ):
                value -= 1.55
            if group.endswith("leg") and owners[x, y].endswith("foot"):
                value += 0.25
            if group.endswith("arm") and y == bottom:
                value -= 1
            if group.endswith("arm") and (
                (lo + hi < size_mid and x == hi) or (lo + hi >= size_mid and x == lo)
            ):
                value -= 0.9

            frame.putpixel((x, y), palette[max(0, min(5, int(value)))])
