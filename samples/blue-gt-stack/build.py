"""Build an original #07 GT as native voxel slices, then render it with PixelAI."""
import json
from pathlib import Path

from PIL import Image, ImageDraw

from pixelai.canvas import Canvas
from pixelai.color import bayer2_threshold
from pixelai.exporter import export_png
from pixelai.stack_render import render_stack_angle

W, D, H = 30, 54, 17
OUT = Path(__file__).parent
BLUE = ("132651", "193c76", "2056a1", "276cc3", "3285dc", "59abec", "95d6ff")
GLASS = ("152b47", "204360", "294c6a", "305774", "4a7a93")
TIRE = ("151c2b", "232d3e", "323e50")
METAL = ("3d5170", "637c9a", "9fb8c7", "d5e0e4")
WHITE = ("869fb6", "b8d2df", "e1f5ec")
CARBON = ("19253a", "22334c", "334760")
AXLES = (12, 40)
FONT = ("1110111", "1010001", "1010010", "1010100", "1110100")


def rgba(h):
    return (*bytes.fromhex(h), 255)


def profile(y, points):
    for (a, u), (b, v) in zip(points, points[1:]):
        if a <= y <= b:
            return u + (v-u) * (y-a)/(b-a)
    return points[0][1] if y < points[0][0] else points[-1][1]


def voxel(x, y, z):
    sx = x - 14.5
    ax = abs(sx)
    ydist = min(abs(y-a) for a in AXLES)
    wheel = ydist**2 + (z-5)**2
    half = profile(y, ((2, 9.2), (6, 11.7), (12, 13.9), (18, 12.5),
                       (25, 11.4), (33, 12.0), (40, 14.2), (47, 13.5), (50, 11.7)))
    deck = profile(y, ((2, 7), (8, 9), (15, 10), (20, 10), (34, 9),
                       (40, 10), (47, 9), (50, 8)))

    # Four tires with recessed hubs, spokes, centerlocks and brake calipers.
    if 8.5 <= ax <= 14.5 and wheel <= 28:
        if ax < 13.5 or wheel > 20:
            return TIRE[2 if z >= 7 else 1 if z in (2, 3, 6) else 0]
        if wheel >= 14:
            return METAL[2 if z >= 5 else 0]
        dy = y - min(AXLES, key=lambda a: abs(y-a))
        dz = z - 5
        if wheel <= 2:
            return METAL[3] if wheel == 0 else METAL[0]
        if dy == 0 or abs(dy) == abs(dz) or dz == 0:
            return METAL[2 if dz >= 0 else 1]
        return "e0773c" if dy == 2 and dz in (1, 2) else CARBON[0]

    # Low chassis, flared wheel arches, flat floor and front splitter.
    if 2 <= y <= 50 and 3 <= z <= deck and ax <= half - (1 if z >= 9 else 0):
        if ax >= 9.5 and wheel <= 32 and z <= 9:
            return None
        if z <= 4:
            if y >= 47 and (abs(ax-2.5)<.8 or abs(ax-5.5)<.8 or abs(ax-8.5)<.8):
                return CARBON[2]
            return CARBON[1 if z == 4 else 0]
        if y <= 5 and z <= 7:
            if ax < 5.5 or (6.5 <= ax <= 9.5 and z == 6):
                return "151f32" if (x+z)%4 else "2a3b54"
        if 4 <= y <= 7 and 7.5 <= ax <= 9.5 and z == int(deck):
            return "c5ecff" if ax <= 8.5 else "7bcbf5"
        if y >= 48 and ax >= 6.5 and z >= 7:
            return "ff7366" if z == 8 else "b13354"
        if y >= 49 and z in (5,6) and abs(ax-7.5) <= 1:
            return METAL[2] if z == 6 else CARBON[0]
        if 12 <= y <= 17 and 4.5 <= ax <= 6.5 and z == int(deck):
            return CARBON[0 if y%2 else 2]
        if z == int(deck) and sx in (-2.5, -1.5, .5):
            return WHITE[2 if sx < 0 else 1]
        if ax > half-1.15 and 20 <= y <= 26 and 5 <= z <= 9:
            return WHITE[1] if FONT[9-z][y-20] == "0" else "143460"
        if ax > half-1.2 and 29 <= y <= 33 and z in (6,7):
            return CARBON[0 if y%2 else 2]
        tier = 1 if z <= 5 else 2 if z <= 6 else 3 if z <= 8 else 4
        if ax > half-1.3 and 6 <= y <= 46 and z == 7:
            tier += 1
        if 17 <= y <= 33 and z == 6 and bayer2_threshold(x, y) < .24:
            tier += 1
        if sx < 0 and z >= 8:
            tier += 1
        return BLUE[min(tier, 6)]

    if y in (1, 2, 3) and ax <= 11.5 and z in (3, 4):
        return CARBON[2 if z == 4 else 0]

    # Compact greenhouse: raked windshield, coupe roof and rear window.
    front, rear = 19+(z-10), 37-(z-10)
    if 10 <= z <= 16 and front <= y <= rear and ax <= 8.5-(z-10)*.57:
        rim = 8.5-(z-10)*.57
        if z <= 11 and y >= 34:
            return BLUE[3 if sx > 0 else 4]
        roof = z >= 15 and front+2 <= y <= rear-1
        pillar = y in (front+3, rear-1) and ax >= rim-1.7
        if roof or pillar:
            return WHITE[2] if roof and sx in (-2.5, -1.5, .5) else BLUE[5 if sx < 0 else 4]
        light = 3 if sx < 0 else 2
        if y == front and -5 < sx < -2:
            light += 1
        if ax >= rim-1 and y in (22,23):
            light = min(light+1,4)
        return GLASS[light]
    if z in (10,11) and 21 <= y <= 23 and 9.5 <= ax <= 11.5:
        return BLUE[5] if z == 11 else CARBON[1]

    # Rear aerofoil: two stanchions, a dark blade and blue endplates.
    if 43 <= y <= 46 and ax in (5.5, 6.5) and 10 <= z <= 14:
        return CARBON[2 if y == 43 else 0]
    if 43 <= y <= 48 and ax <= 13.5 and z in (14,15):
        if ax >= 12.5:
            return BLUE[4 if z == 15 else 2]
        return CARBON[2 if y == 43 or z == 15 else 0]
    if 44 <= y <= 49 and ax >= 12.5 and ax <= 13.5 and 13 <= z <= 16:
        return BLUE[5 if z == 16 else 3]
    if y in (48,49) and ax <= 11.5 and z == 16:
        return BLUE[3]
    return None


def build_strip():
    strip = Canvas(W*H, D)
    for z in range(H):
        for y in range(D):
            for x in range(W):
                h = voxel(x, y, z)
                if h:
                    strip.set_pixel(z*W+x, y, rgba(h))
    return export_png(strip, OUT / "slices.png")


def render():
    with Image.open(build_strip()) as strip:
        frames = [render_stack_angle(strip, H, i*360/32, squash=.58, spacing=1,
                                     outline_color=rgba("142039"))
                  for i in range(32)]
    w,h = frames[0].size
    sheet = Image.new("RGBA", (w*4,h*4))
    for i, frame in enumerate(frames[::2]):
        sheet.paste(frame,(i%4*w,i//4*h))
    sheet.save(OUT/"directions.png")
    palette = [(0,0,0,0), *sorted({p for f in frames for p in getattr(f, "get_flattened_data", f.getdata)() if p[3]})]
    lut = {p:i for i,p in enumerate(palette)}
    indexed = []
    for frame in frames:
        p = Image.new("P",(w,h))
        p.putpalette([c for px in palette for c in px[:3]])
        p.putdata([lut[q] for q in getattr(frame, "get_flattened_data", frame.getdata)()])
        indexed.append(p.resize((w*2,h*2),Image.Resampling.NEAREST))
    indexed[0].save(OUT/"turntable.gif",save_all=True,append_images=indexed[1:],
                    duration=80,loop=0,transparency=0,disposal=2,optimize=False)
    meta = dict(frame_width=w,frame_height=h,cols=4,rows=4,
                slices=H,slice_width=W,slice_depth=D,squash=.58,spacing=1,
                directions=16,angles_deg=[i*22.5 for i in range(16)])
    (OUT/"directions.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8")
    view = Image.new("RGB",(w*9, h*4+34),"#151d2d")
    draw = ImageDraw.Draw(view)
    draw.text((8,5),"COBALT GT  /  #07  /  3x + native views",fill="#bce9fa")
    for j,i in enumerate((14,6,22)):
        panel = Image.new("RGBA",(w,h),"#263546")
        panel.alpha_composite(frames[i])
        view.paste(panel.resize((w*3,h*3),Image.Resampling.NEAREST),(j*w*3,22))
        preview = Image.new("RGBA",(w,h),"#e2dfd5")
        preview.alpha_composite(frames[i])
        view.paste(preview,(j*w*3+w,26+h*3))
    view.save(OUT/"preview.png")


if __name__ == "__main__":
    render()
