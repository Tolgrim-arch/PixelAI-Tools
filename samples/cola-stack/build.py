"""Build a red cola can as a 44-slice PixelAI sprite stack."""
from math import atan2, cos, pi, radians, sin, sqrt
from pathlib import Path

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.exporter import export_png
from pixelai.stack_render import render_stack_angle

OUT = Path(__file__).resolve().parent
W, H, SQUASH = 35, 44, .48
INK = "#381824"
RED = ("#63172d", "#8c1b30", "#b42437", "#d8303d", "#e94446", "#fa594f", "#ff7463")
RIM = ("#626e83", "#8594a6", "#adb9c5", "#d5dee1", "#f6f5e7")
GLYPHS = (
    (".###","#...","#...","#...","#...","#...",".###"),
    (".##.","#..#","#..#","#..#","#..#","#..#",".##."),
    ("#...","#...","#...","#...","#...","#...","####"),
    (".##.","#..#","#..#","####","#..#","#..#","#..#"),
)
LETTERS = [".".join(g[row] for g in GLYPHS) for row in range(7)]
COMPACT_GLYPHS = (
    (".##", "#..", "#..", "#..", "#..", "#..", ".##"),
    (".#.", "#.#", "#.#", "#.#", "#.#", "#.#", ".#."),
    ("#..", "#..", "#..", "#..", "#..", "#..", "###"),
    (".#.", "#.#", "#.#", "###", "#.#", "#.#", "#.#"),
)
BADGE = ("#421c34", "#36182f")
TYPE_INK = "#fff5e6"
TIGHT_GLYPHS = (
    (".##", "#..", "#..", "#..", ".##"),
    (".#.", "#.#", "#.#", "#.#", ".#."),
    ("#.", "#.", "#.", "#.", "##"),
    (".#.", "#.#", "###", "#.#", "#.#"),
)


def rgba(color):
    return (*bytes.fromhex(color.removeprefix("#")), 255)


def voxel(x, y, z, *, lettering=True):
    r = sqrt(x*x + y*y)
    a = atan2(y, x)
    rmax = {0: 14, 1: 15, 2: 16, 3: 16, 4: 16.3,
            36: 16.1, 37: 15.6, 38: 15.1, 39: 14.4,
            40: 14.4, 41: 14.6, 42: 14.1}.get(z, 16.6)
    if z == 43:
        # The raised pull tab has a punched center and a rivet.
        if abs(x) <= 3 and -6 <= y <= 4 and not (abs(x) < 2 and -4 <= y <= -1):
            if abs(x) == 3 and y in (-6, 4):
                return None
            return RIM[4 if x <= -2 or y == -6 else 2 if x >= 2 else 3]
        return None
    if r > rmax or (z == 42 and r < 12.4):
        return None

    light = cos(a - 2.45)
    if z <= 2:
        return RIM[max(0,min(4,z+1+round(light)))]
    if z >= 40:
        if r >= 12.4:
            return RIM[max(0,min(4,2 + (z-41) + round(1.4*light)))]
        if r >= 11.1:
            return RIM[1 if y > 0 else 2]
        # Dark scored opening flush with the recessed top.
        if x*x/17 + (y-7)**2/9 <= 1:
            return "#394253" if z == 41 else RIM[0]
        if abs(x) <= 1 and -4 <= y <= -1:
            return RIM[0]
        if x*x + (y-3)**2 <= 2:
            return RIM[4]
        return RIM[3 if x < -3 and y < 2 else 2]

    # Design the badge in the front view, compensating for curvature.
    label_x = round(16.6 * (pi/2 - a))
    if abs(label_x) <= 13:
        label_z = z + round(16.6 * (1 - sin(a)) * SQUASH)
        d2 = (.95*label_x)**2 + (label_z-21)**2
        if d2 <= 12**2:
            row, col = 24-label_z, x+9
            if lettering and 0 <= row < len(LETTERS) and 0 <= col < len(LETTERS[row]) and LETTERS[row][col] == "#":
                return TYPE_INK
            if d2 >= 11.15**2:
                return "#8f3046" if x < 1 and label_z >= 20 else "#601d36"
            return BADGE[x >= 0]

    t = max(0, min(6, round(2.6 + 2.15 * light)))
    if -0.18 < (a - 2.45) < .02 and 7 <= z <= 34:
        t = 6
    if z in (3, 38, 39):
        t = max(0, t - 1)
    return RED[t]


def raw_pixels(im):
    return getattr(im, "get_flattened_data", im.getdata)()


def save_gif(frames):
    key = (0, 0, 0, 0)
    palette = [key, *sorted({p for f in frames for p in raw_pixels(f) if p[3]})]
    assert len(palette) <= 256
    lookup = {p: i for i,p in enumerate(palette)}
    w, h = frames[0].size
    indexed = []
    for frame in frames:
        modep = Image.new("P", (w,h))
        modep.putpalette([c for rgba_pixel in palette for c in rgba_pixel[:3]])
        modep.putdata([lookup.get(p,0) for p in raw_pixels(frame)])
        indexed.append(modep.resize((w*4,h*4), Image.Resampling.NEAREST))
    durations = [420] + [100] * (len(frames) - 1)
    indexed[0].save(OUT/"turntable.gif",save_all=True,append_images=indexed[1:],
                    duration=durations,loop=0,disposal=2,transparency=0,optimize=False)
    with Image.open(OUT/"turntable.gif") as gif:
        assert gif.n_frames == len(frames)
        for i, frame in enumerate(frames):
            gif.seek(i)
            assert gif.info["duration"] == durations[i]
            assert gif.convert("RGBA").resize((w,h), Image.Resampling.NEAREST).tobytes() == frame.tobytes()


def make_strip(*, lettering=True):
    canvas = Canvas(W*H, W)
    for z in range(H):
        for y in range(W):
            for x in range(W):
                pigment = voxel(x-W//2, y-W//2, z, lettering=lettering)
                if pigment:
                    canvas.set_pixel(z*W+x, y, rgba(pigment))
    return canvas


def glyph_pixels(glyphs):
    left, groups = 0, []
    for glyph in glyphs:
        groups.append([(left+x,y) for y,row in enumerate(glyph)
                       for x,dot in enumerate(row) if dot == "#"])
        left += len(glyph[0])+1
    return groups


def hint_label(frame, angle, front_center):
    """Place intact pixel glyphs on the rotating badge, not on the silhouette."""
    mask_colors = set(map(rgba, BADGE))
    mask = {(x,y) for y in range(frame.height) for x in range(frame.width)
            if frame.getpixel((x,y)) in mask_colors}
    rad = radians(angle)
    cx, cy = front_center
    cx += 16.6 * sin(rad)
    cy += 16.6 * (cos(rad)-1) * SQUASH
    wide = glyph_pixels(GLYPHS)
    compact = glyph_pixels(COMPACT_GLYPHS)
    tight = glyph_pixels(TIGHT_GLYPHS)

    def place(groups, left, top):
        return [[(left+x, top+y) for x,y in group] for group in groups]

    # Fit a complete word near the projected center without dropping strokes.
    # At oblique angles, use a hand-drawn 3-column font instead of resampling.
    positions = sorted(((dx,dy) for dx in range(-4,5) for dy in range(-4,5)),
                       key=lambda d: (d[0]**2+d[1]**2, abs(d[0])))
    for groups, half_width, half_height in ((wide, 9, 3), (compact, 7, 3), (tight, 7, 2)):
        if abs(angle) > 57:
            break
        for dx,dy in positions:
            placed = place(groups, round(cx)-half_width+dx, round(cy)-half_height+dy)
            if all(p in mask for group in placed for p in group):
                result = frame.copy()
                for group in placed:
                    for p in group:
                        result.putpixel(p, rgba(TYPE_INK))
                return result

    # Near the side, let the word go behind the curved edge. Do not leave
    # stray single-pixel pieces of a letter.
    result = frame.copy()
    placed = place(tight, round(cx)-7, round(cy)-2)
    for group in placed:
        visible = [p for p in group if p in mask]
        if len(visible) == len(group):
            for p in visible:
                result.putpixel(p, rgba(TYPE_INK))
    return result


def render_frames(original, clean):
    def render(strip, degree):
        return render_stack_angle(strip, H, degree, squash=SQUASH, outline_color=rgba(INK))
    frames = [render(original, 0)]
    front_ink = [(x,y) for y in range(frames[0].height) for x in range(frames[0].width)
                 if frames[0].getpixel((x,y)) == rgba(TYPE_INK)]
    center = tuple((min(values)+max(values))/2 for values in zip(*front_ink))
    for i in range(1, 32):
        angle = (i * 11.25 + 180) % 360 - 180
        # Preserve the exact original alpha and all artwork outside the badge.
        blank = render(clean, i * 11.25)
        adjusted = hint_label(blank, angle, center)
        assert blank.getchannel("A").tobytes() == adjusted.getchannel("A").tobytes()
        frames.append(adjusted)
    return frames


def main():
    export_png(make_strip(), OUT/"slices.png")

    # Keep the on-disk asset printable with the standard stack renderer.
    # The working decal-free strip is only used to bake the hinted animation.
    clean = Image.new("RGBA", (W * H, W))
    clean.putdata(make_strip(lettering=False).pixels)
    with Image.open(OUT/"slices.png") as strip:
        frames = render_frames(strip, clean)
        raw = [render_stack_angle(strip, H, i * 11.25, squash=SQUASH,
                                  outline_color=rgba(INK)) for i in range(32)]
    for i,(old,new) in enumerate(zip(raw, frames, strict=True)):
        assert old.getchannel("A").tobytes() == new.getchannel("A").tobytes()
        assert all(a == b or rgba(TYPE_INK) in (a,b)
                   for a,b in zip(raw_pixels(old),raw_pixels(new),strict=True))
        if min(i,32-i) <= 4:
            counts = {sum(map(len,glyph_pixels(font)))
                      for font in (GLYPHS,COMPACT_GLYPHS,TIGHT_GLYPHS)}
            assert sum(p == rgba(TYPE_INK) for p in raw_pixels(new)) in counts
    rects = [f.getbbox() for f in frames]
    crop = (min(b[0] for b in rects)-2, min(b[1] for b in rects)-2,
            max(b[2] for b in rects)+2, max(b[3] for b in rects)+2)
    frames = [f.crop(crop) for f in frames]
    frames[0].save(OUT/"front.png")
    save_gif(frames)

    w, h = frames[0].size
    preview = Image.new("RGB", (w*12+20, h*4+24), "#292437")
    for i,(idx,bg) in enumerate(zip((0,3,16,29),("#e3d9cf","#4e4560","#e3d9cf","#4e4560"),strict=True)):
        f = frames[idx]
        card = Image.new("RGBA", f.size, bg)
        card.alpha_composite(f)
        pos = (4+i*(w*3+4), 4)
        preview.paste(card.resize((w*3,h*3),Image.Resampling.NEAREST),pos)
        preview.paste(card,(pos[0]+w,pos[1]+h*3+8))
    preview.save(OUT/"preview.png")

    angles = (28, 30, 0, 2, 4)
    comparison = Image.new("RGBA", ((w+3)*len(angles)+3, (h+3)*2+3), "#3d485b")
    for row, sequence in enumerate((raw, frames)):
        for col, i in enumerate(angles):
            frame = sequence[i].crop(crop) if row == 0 else sequence[i]
            comparison.alpha_composite(frame, (3+col*(w+3), 3+row*(h+3)))
    comparison.convert("RGB").resize((comparison.width*3, comparison.height*3),
                                     Image.Resampling.NEAREST).save(OUT/"lettering-review.png")


if __name__ == "__main__":
    main()
