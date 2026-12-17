"""Build a red cola can as a 44-slice PixelAI sprite stack."""
from math import atan2, cos, pi, sin, sqrt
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


def rgba(color):
    return (*bytes.fromhex(color.removeprefix("#")), 255)


def voxel(x, y, z):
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
            if 0 <= row < len(LETTERS) and 0 <= col < len(LETTERS[row]) and LETTERS[row][col] == "#":
                return "#fff5e6"
            if d2 >= 11.15**2:
                return "#8f3046" if x < 1 and label_z >= 20 else "#601d36"
            return "#421c34" if x < 0 else "#36182f"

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


def main():
    canvas = Canvas(W*H, W)
    for z in range(H):
        for y in range(W):
            for x in range(W):
                pigment = voxel(x-W//2, y-W//2, z)
                if pigment:
                    canvas.set_pixel(z*W+x, y, rgba(pigment))
    export_png(canvas, OUT/"slices.png")

    with Image.open(OUT/"slices.png") as strip:
        frames = [render_stack_angle(strip, H, 360*i/32, squash=SQUASH,
                                     outline_color=rgba(INK)) for i in range(32)]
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


if __name__ == "__main__":
    main()
