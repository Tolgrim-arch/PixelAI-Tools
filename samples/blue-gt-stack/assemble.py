"""Animate the original Cobalt GT voxels as eight independently moving parts."""
from collections import defaultdict
from math import hypot
from pathlib import Path

from PIL import Image

from build import AXLES, D, H, W, rgba
from pixelai.stack_render import _apply_external_outline, render_stack_angle

OUT = Path(__file__).resolve().parent
SIZE = (120, 96)
ANGLE = 247.5
INK = rgba("142039")
BACKDROP = rgba("40526a")
SQUASH = .58
# (screen x, screen y, first frame, travel frames). Parts don't change shape.
MOTION = {
    "floor": (0, 16, 12, 9),
    "shell": (0, -16, 33, 12),
    "cockpit": (6, -31, 49, 12),
    "wing": (-13, -25, 58, 12),
    "front_left": (30, 19, 24, 11),
    "front_right": (26, -11, 19, 11),
    "rear_left": (-23, 17, 26, 11),
    "rear_right": (-28, -5, 21, 11),
}


def part(x, y, z):
    width = abs(x - 14.5)
    axle = min(AXLES, key=lambda a: abs(y-a))
    if 8.5 <= width <= 14.5 and (y-axle)**2 + (z-5)**2 <= 28:
        end = "front" if axle == AXLES[0] else "rear"
        side = "left" if x < W/2 else "right"
        return f"{end}_{side}"
    if y >= 43 and z >= 10:
        return "wing"
    if z >= 10 and 19 <= y <= 37:
        return "cockpit"
    return "floor" if z <= 4 else "shell"


def layers_of_parts(strip):
    pieces = defaultdict(lambda: Image.new("RGBA", (W, D)))
    for z in range(H):
        for y in range(D):
            for x in range(W):
                c = strip.getpixel((z*W+x, y))
                if c[3]:
                    pieces[part(x,y,z), z].putpixel((x,y), c)
    assert {name for name, _ in pieces} == MOTION.keys()
    assert sum(p.getchannel("A").histogram()[255] for p in pieces.values()) == 11280
    return pieces


def offset(motion, frame):
    x, y, begin, travel = motion
    t = max(0., min(1., (frame-begin)/travel))
    ease = 1 - t*t*(3 - 2*t)
    return round(x*ease), round(y*ease)


def stages(strip):
    native = render_stack_angle(strip, H, ANGLE, squash=SQUASH, outline_color=INK)
    dx = (SIZE[0]-native.width)//2
    dy = (SIZE[1]-native.height)//2+3
    cx = dx + native.width*.5
    cy = dy + native.height - hypot(W,D)*SQUASH*.5 - 3
    layers = []
    for (name,z), image in layers_of_parts(strip).items():
        rotated = image.rotate(ANGLE, resample=Image.Resampling.NEAREST, expand=True)
        w, h = rotated.size
        h = round(h*SQUASH)
        plane = rotated.resize((w,h), Image.Resampling.NEAREST)
        layers.append((name,z,plane,round(cx-w*.5),round(cy-h*.5-z)))
    return layers, (dx,dy)


def assembly_frame(layers, tick):
    positioned = [(z-oy, z, name, plane, x+ox, y+oy)
                  for name,z,plane,x,y in layers
                  for ox,oy in [offset(MOTION[name],tick)]]
    # Render at native resolution. Lifted parts pass over the lower ones;
    # intersecting parts settle back to the original per-layer ordering.
    result = Image.new("RGBA", SIZE)
    for _,_,_,plane,x,y in sorted(positioned, key=lambda item: item[:3]):
        result.alpha_composite(plane,(x,y))
    return _apply_external_outline(result, outline_color=INK)


def render_assembly(strip):
    layers, origin = stages(strip)
    frames = [assembly_frame(layers,t) for t in range(71)]
    orbit = []
    for i in range(33):
        car = render_stack_angle(strip,H,ANGLE+i*11.25,squash=SQUASH,outline_color=INK)
        padded = Image.new("RGBA", SIZE)
        padded.alpha_composite(car,origin)
        orbit.append(padded)
    assert frames[-1].tobytes() == orbit[0].tobytes()
    assert orbit[0].tobytes() == orbit[-1].tobytes()
    return frames, orbit


def write_gif(frames, durations, path):
    flattened = []
    for frame in frames:
        ax, ay, bx, by = frame.getbbox()
        assert min(ax,ay,SIZE[0]-bx,SIZE[1]-by) >= 2, (ax,ay,bx,by)
        layer = Image.new("RGBA", SIZE, BACKDROP)
        layer.alpha_composite(frame)
        flattened.append(layer.convert("RGB"))
    palette = sorted({p for frame in flattened for p in getattr(frame, "get_flattened_data", frame.getdata)()})
    assert len(palette) <= 256
    lut = {p:i for i,p in enumerate(palette)}
    output = []
    for frame in flattened:
        indexed = Image.new("P", SIZE)
        indexed.putpalette([channel for p in palette for channel in p])
        indexed.putdata([lut[p] for p in getattr(frame, "get_flattened_data", frame.getdata)()])
        output.append(indexed.resize((SIZE[0]*3,SIZE[1]*3),Image.Resampling.NEAREST))
    output[0].save(path, save_all=True, append_images=output[1:],
                   duration=durations, loop=0, optimize=False)
    # Pillow can merge identical consecutive frames. Verify that no color
    # or timing changed, including the holds and the final revolution.
    expected = []
    for frame, ms in zip(flattened, durations, strict=True):
        raw = frame.tobytes()
        if expected and expected[-1][0] == raw:
            expected[-1][1] += ms
        else:
            expected.append([raw,ms])
    with Image.open(path) as gif:
        assert gif.n_frames == len(expected)
        for i,(raw,ms) in enumerate(expected):
            gif.seek(i)
            assert gif.info["duration"] == ms
            assert gif.convert("RGB").resize(SIZE,Image.Resampling.NEAREST).tobytes() == raw


if __name__ == "__main__":
    with Image.open(OUT/"slices.png") as image:
        assembly, orbit = render_assembly(image.convert("RGBA"))
    write_gif(assembly + orbit[1:], [60]*70+[540]+[90]*31+[1100], OUT/"assembly.gif")
