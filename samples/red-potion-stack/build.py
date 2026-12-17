"""Build a red potion sprite stack and render a pixel-stable turntable."""
import math
from collections import Counter
from pathlib import Path
from PIL import Image
from pixelai.canvas import Canvas
from pixelai.stack_render import render_stack_angle

OUT = Path(__file__).resolve().parent
N, H = 24, 26
SQUASH = .40
GLASS = ("#42435f", "#626987", "#8396b9", "#aec7d9", "#d0e5ec", "#f1f8f1")
LIQUID = ("#3d172d", "#671936", "#9b213f", "#c7324e", "#ed4a61", "#ff7a81")
CORK = ("#472837", "#6f433e", "#a77051", "#ce986f", "#ead0a0")
EDGE = "#231d30"


def rgba(hex_color):
    return (*bytes.fromhex(hex_color[1:]), 255)


def section(z, knots):
    for (za,ca,ra),(zb,cb,rb) in zip(knots,knots[1:]):
        if za <= z <= zb:
            t = (z-za)/(zb-za)
            return ca+(cb-ca)*t, ra+(rb-ra)*t
    raise ValueError(z)


def create_stack():
    # Model the rounded flask separately from its angled neck and cork.
    profile=(
        (0,-.65,5.3),(1,-.65,6.7),(3,-.6,8.0),(6,-.5,9.15),
        (9,-.35,9.25),(12,-.15,8.9),(15,.3,7.95),
        (17,1.15,6.4),(19,2.3,4.7),(20,3.05,3.5),
        (21,3.52,3.7),(22,3.7,4.1),(23,3.8,2.65),
        (24,4.0,2.75),(25,4.1,2.45),
    )
    knots=profile

    channels={name:Canvas(N*H,N) for name in ("glass","liquid","air","light")}
    liquid_z=14
    for z in range(H):
        center, radius=section(z,knots)
        depth=radius*(.98 if z <= 18 else .97)
        for y in range(N):
            for x in range(N):
                sx=x-(N-1)/2-center
                sy=y-(N-1)/2+.1
                u,v=sx/radius,sy/depth
                r2=u*u+v*v
                if r2 > 1: continue
                norm=math.sqrt(r2)
                key=.62*(-u)+.75*v
                a=math.atan2(v,u)
                t=lambda lo,hi,value: max(lo,min(hi,round(value)))
                q=(z*N+x,y)
                if z>=23:
                    tier=t(0,4,2+1.3*key+(.7 if z==25 else 0))
                    if x%3==0 and z==24: tier=max(1,tier-1)
                    color=CORK[tier]
                elif z>=21:
                    color=GLASS[t(1,5,2.8+1.7*key+.7*(z==22))]
                else:
                    color=GLASS[t(0,4,2.0+1.45*key+(.9 if z<=2 else 0))]
                channels["glass"].set_pixel(*q,rgba(color))
                if 2 <= z <= liquid_z and (sx/(radius-1.25))**2+(sy/(depth-1.25))**2<=1:
                    if z==liquid_z:
                        color=LIQUID[5 if .47<key and norm>.52 else 3 if v>-.43 else 2]
                    else:
                        tier=t(0,4,2.05+1.35*key+(z-9)*.14)
                        if z < 5: tier=max(0,tier-1)
                        color=LIQUID[tier]
                    channels["liquid"].set_pixel(*q,rgba(color))
                if liquid_z <= z <= 20 and (sx/(radius-1.35))**2+(sy/(depth-1.35))**2<=1:
                    channels["air"].set_pixel(*q,(255,255,255,255))
                if .85<norm and (
                    (1.65<a<2.12 and 15<=z<=18)
                    or (1.92<a<2.22 and 11<=z<=14)
                    or (-.50<a<-.23 and 7<=z<=10)
                ):
                    channels["light"].set_pixel(*q,rgba(GLASS[5 if z>=11 else 3]))
    result={}
    for name,canvas in channels.items():
        im=Image.new("RGBA",(N*H,N))
        im.putdata(canvas.pixels)
        result[name]=im
    return result


def pixels(im):
    return getattr(im,"get_flattened_data",im.getdata)()


def selective_outline(frame):
    # Freeze the outline mask before sampling so palette changes never
    # propagate into the glass, the fluid, or the clear part of the flask.
    edge=rgba(EDGE)
    liquid=set(map(rgba,LIQUID))
    cork=set(map(rgba,CORK))
    cool=((39,40,62),(89,108,143))
    warm=((61,29,53),(126,54,82))
    amber=((69,40,46),(141,92,69))
    kernel=[(x,y,1/(x*x+y*y)) for y in range(-3,4) for x in range(-3,4)
            if 1 <= x*x+y*y <= 10]
    output=frame.copy()
    for y in range(frame.height):
        for x in range(frame.width):
            if frame.getpixel((x,y))!=edge:
                continue
            weight=red=brown=brightness=0.
            for dx,dy,w in kernel:
                xx,yy=x+dx,y+dy
                if not (0<=xx<frame.width and 0<=yy<frame.height): continue
                c=frame.getpixel((xx,yy))
                if not c[3] or c==edge: continue
                weight+=w
                red+=w*(c in liquid)
                brown+=w*(c in cork)
                brightness+=w*(.24*c[0]+.57*c[1]+.19*c[2])
            if not weight: continue
            a=min(1,round(brown/weight*4)/4)
            b=min(1-a,round(min(1,red/weight*1.35)*4)/4)
            # Glass-to-wine and glass-to-cork use intermediate inks. The
            # shading bin follows nearby pixels rather than a global cutoff.
            k=max(0,min(1,round((brightness/weight-54)/138*5)/5))
            def ramp(pair,i):
                return pair[0][i]+k*(pair[1][i]-pair[0][i])
            ink=tuple(round((1-a-b)*ramp(cool,i)+a*ramp(amber,i)+b*ramp(warm,i))
                      for i in range(3))
            output.putpixel((x,y),(*ink,255))
    return output

def render(channels):
    raw=[]
    for i in range(32):
        def layer(name,outline=False):
            return render_stack_angle(channels[name],H,i*11.25,squash=SQUASH,
                style="ext_outline" if outline else "raw", outline_color=rgba(EDGE))
        glass=layer("glass",True)
        liquid=layer("liquid")
        air=layer("air")
        clear=glass.copy()
        colors=set(map(rgba,GLASS[:5]))
        for y in range(1,glass.height-1):
            for x in range(1,glass.width-1):
                p=(x,y)
                if (air.getpixel(p)[3] and not liquid.getpixel(p)[3]
                    and all(glass.getpixel((x+dx,y+dy)) in colors
                            for dx,dy in ((0,0),(-1,0),(1,0),(0,1),(0,-1)))):
                    clear.putpixel(p,(0,0,0,0))
        clear.alpha_composite(liquid)
        clear.alpha_composite(layer("light"))
        raw.append(selective_outline(clear))
    boxes=[f.getbbox() for f in raw]
    crop=(min(b[0] for b in boxes)-2,min(b[1] for b in boxes)-2,
          max(b[2] for b in boxes)+2,max(b[3] for b in boxes)+2)
    return lock_floor([f.crop(crop) for f in raw])


def lock_floor(frames):
    # One-pixel rasterization overshoot on the base is not a vertical pose.
    # Keep the most common contact row and touch only the exposed rim.
    bottoms = [frame.getbbox()[3] for frame in frames]
    floor, _ = Counter(bottoms).most_common(1)[0]
    assert all(floor <= bottom <= floor + 1 for bottom in bottoms)
    aligned = []
    for frame,bottom in zip(frames,bottoms,strict=True):
        if bottom == floor:
            aligned.append(frame)
            continue
        fixed = frame.copy()
        for x in range(frame.width):
            spill = frame.getpixel((x,floor))
            if spill[3]:
                if frame.getpixel((x,floor-1))[3]:
                    fixed.putpixel((x,floor-1),spill)
                fixed.putpixel((x,floor),(0,0,0,0))
        assert fixed.getbbox()[3] == floor
        aligned.append(fixed)
    return aligned


def gif(frames):
    palette=[(0,0,0,0),*sorted({c for f in frames for c in pixels(f) if c[3]})]
    lookup={p:i for i,p in enumerate(palette)}
    w,h=frames[0].size
    indexed=[]
    for f in frames:
        idx=Image.new("P",(w,h))
        idx.putpalette([v for c in palette for v in c[:3]])
        idx.putdata([lookup.get(p,0) for p in pixels(f)])
        indexed.append(idx.resize((w*5,h*5),Image.Resampling.NEAREST))
    path=OUT/"turntable.gif"
    durations=[360]+[100]*31
    indexed[0].save(path,save_all=True,append_images=indexed[1:],duration=durations,
                    loop=0,transparency=0,disposal=2,optimize=False)
    with Image.open(path) as im:
        assert im.n_frames==32 and im.info["loop"]==0
        for i,f in enumerate(frames):
            im.seek(i)
            assert im.info["duration"]==durations[i]
            assert im.convert("RGBA").resize((w,h),Image.Resampling.NEAREST).tobytes()==f.tobytes()


if __name__ == "__main__":
    gif(render(create_stack()))
