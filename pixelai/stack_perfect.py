"""Palette-preserving corrections on native stack projections, before ink."""

from collections import Counter
import json
import sys

from PIL import Image

MODES = ("off", "conservative", "auto", "strict", "diagnose")
CLEAR = (0, 0, 0, 0)


def options(parser):
    parser.add_argument(
        "--pixel-perfect",
        choices=MODES,
        default="off",
        help="Repair native PNG/GIF projections before outlining. Diagnose reports candidates without editing.",
    )


def start(args):
    mode = getattr(args, "pixel_perfect", "off")
    return PixelPass(mode) if mode != "off" else None


class PixelPass:
    """One export's counters and policy. Never mix views in a temporal window."""

    def __init__(self, mode):
        if mode not in MODES:
            raise ValueError("Unknown pixel-perfect mode")
        self.mode = mode
        self.counts = Counter()
        self.edits = Counter()
        self.frames = 0

    def report(self):
        return dict(
            mode=self.mode,
            frames=self.frames,
            candidates=dict(self.counts),
            edits=dict(self.edits),
        )

    def finish(self, result, args):
        result["pixel_perfect"] = self.report()
        if not args.json:
            print(json.dumps({"pixel_perfect": self.report()}), file=sys.stderr)

    def accept(self, kind, minimum="auto"):
        self.counts[kind] += 1
        if self.mode == "diagnose" or MODES.index(self.mode) < MODES.index(minimum):
            return False
        self.edits[kind] += 1
        return True

    def resize(self, source, size):
        """Recover missed opaque coverage without mixing RGB or expanding glass."""
        output = source.resize(size, Image.Resampling.NEAREST)
        w, h = size
        if self.mode == "off" or (source.width <= w and source.height <= h):
            return output
        alpha = source.getchannel("A")
        if sum(alpha.histogram()[1:255]):
            return output
        coverage = alpha.resize(size, Image.Resampling.BOX)
        pix = output.load()
        native = output.getchannel("A")
        for y in range(h):
            for x in range(w):
                if pix[x, y][3]:
                    continue
                weight = coverage.getpixel((x, y))
                if weight < 128:
                    continue
                # Use a real source color, with deterministic scan-order ties.
                x0, x1 = x * source.width // w, ((x + 1) * source.width + w - 1) // w
                y0, y1 = y * source.height // h, ((y + 1) * source.height + h - 1) // h
                colors = Counter(
                    c
                    for j in range(y0, y1)
                    for i in range(x0, x1)
                    if (c := source.getpixel((i, j)))[3] == 255
                )
                minimum = "conservative" if weight >= 192 else "auto"
                if weight == 128:
                    # Half coverage is ambiguous near a solid boundary. Retain
                    # thin strokes if nearest sampling missed the entire run.
                    neighbors = [
                        native.getpixel((u, v))
                        for u, v in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                        if 0 <= u < w and 0 <= v < h
                    ]
                    if any(neighbors):
                        minimum = "strict"
                if colors and self.accept("lost_coverage", minimum):
                    pix[x, y] = colors.most_common(1)[0][0]
        return output

    def close_seams(self, image, samples, visible):
        """Only bridge projected voids backed by a nearby voxel center."""
        pixels = image.load()
        edits = []
        for (x, y), (_, color, marked) in samples.items():
            if pixels[x, y][3] or color[3] != 255:
                continue
            cross = [
                pixels[x + i, y + j] for i, j in ((-1, 0), (1, 0), (0, -1), (0, 1))
            ]
            if (
                all(c[3] == 255 for c in cross)
                and color in cross
                and self.accept("voxel_seam")
            ):
                edits.append((x, y, color, marked))
        for x, y, color, marked in edits:
            pixels[x, y] = color
            if visible is not None:
                visible[y * image.width + x] = marked

    def frame(self, image):
        return self.cycle([image])[0]

    def cycle(self, images):
        """All decisions use immutable neighbors, including at the loop seam."""
        if self.mode == "off":
            return images
        self.frames += len(images)
        result = []
        for n, image in enumerate(images):
            out = image.copy()
            prev = images[n - 1].load()
            following = images[(n + 1) % len(images)].load()
            earlier = images[(n - 2) % len(images)].load()
            later = images[(n + 2) % len(images)].load()
            pixels = image.load()
            box = image.getbbox()

            if box:
                l, t, r, b = box
                for y in range(max(1, t - 1), min(image.height - 1, b + 1)):
                    for x in range(max(1, l - 1), min(image.width - 1, r + 1)):
                        old = prev[x, y]
                        transient = (
                            len(images) >= 4
                            and old == following[x, y]
                            and pixels[x, y] != old
                            and old in (earlier[x, y], later[x, y])
                        )
                        if not transient and self.mode not in ("strict", "diagnose"):
                            continue
                        change = candidate(
                            pixels, x, y, image.size, prev, following, transient
                        )
                        if change:
                            kind, minimum, ink = change
                            if ink is None:
                                self.counts[kind] += 1
                            elif self.accept(kind, minimum):
                                out.putpixel((x, y), ink)
            result.append(out)
        return result


RING = ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1))


def candidate(pixels, x, y, size, prev, following, transient):
    """Return (reason, minimum strength, replacement) for a single site."""
    color = pixels[x, y]
    ring = [pixels[x + i, y + j] for i, j in RING]
    if color[3] not in (0, 255) or any(c[3] not in (0, 255) for c in ring):
        return
    solid = [c for c in ring if c[3]]
    count = len(solid)
    old = prev[x, y]
    if transient and old[3] in (0, 255):
        quiet = sum(
            prev[x + i, y + j][3]
            == following[x + i, y + j][3]
            == pixels[x + i, y + j][3]
            for i, j in RING
        )
        if quiet >= 7:
            if not color[3] and old in solid and count >= 5:
                return "edge_gap", "conservative" if count == 8 else "auto", old
            if color[3] and not old[3]:
                if not count:
                    return "orphan", "strict", CLEAR
                if count <= 3 and color in solid:
                    return "edge_spike", "auto", CLEAR
            if (
                color[3]
                and old[3]
                and solid.count(old) >= 4
                and max(abs(a - b) for a, b in zip(color, old)) <= 24
            ):
                return "shade_flash", "auto", old

    if not color[3] and count == 8:
        fill, votes = Counter(solid).most_common(1)[0]
        if votes >= 5:
            return "pinhole", "strict", fill
    if color[3] and not count:
        return "isolated_mark", "strict", None
    if count not in (3, 5) or len(set(solid)) != 1:
        return
    bump = count == 3 and color == solid[0]
    dent = count == 5 and not color[3]
    if not (bump or dent):
        return
    ink = CLEAR if bump else solid[0]
    for side in range(4):
        aligned = (ring[side], ring[4 + side], ring[4 + (side - 1) % 4])
        if all(bool(c[3]) == bump for c in aligned):
            return "uneven_edge", "strict", ink

    # Require two steps of evidence on each side of a broken 45-degree edge.
    if 2 <= x < size[0] - 2 and 2 <= y < size[1] - 2:
        for dx, dy in RING[4:]:
            if all(
                pixels[x + i, y + j][3] == 255 * int(dx * i + dy * j >= int(bump))
                for i in range(-2, 3)
                for j in range(-2, 3)
                if i or j
            ):
                return "diagonal", "strict", ink
