"""Show all native slices, collapse them vertically, then make two turns."""
from pathlib import Path
from math import hypot
from PIL import Image, ImageSequence

from build import H, W, D, SQUASH, INK, OUT, outline, rgba
from pixelai.stack_render import (
    _apply_external_outline, _compute_frame_canvas_size, render_stack_angle,
)

NEAREST=Image.Resampling.NEAREST
BACKGROUND=(70,59,83,255)
SOURCE=OUT/"veta-magenta-capas.png"


def make_planes(strip):
    fw,fh=_compute_frame_canvas_size(W,D,H,SQUASH,1)
    cy=fh-hypot(W,D)*SQUASH*.5-3
    ph=round(D*SQUASH)
    x=round((fw-W)*.5)
    planes=[]
    for i in range(H):
        sl=strip.crop((i*W,0,(i+1)*W,D)).resize((W,ph),NEAREST)
        assert sl.getbbox(),i
        planes.append((sl,x,round(cy-ph*.5-i)))
    return fw,fh,planes


def gaps(planes):
    extra=[0]
    for (lower,_,y0),(upper,_,y1) in zip(planes,planes[1:]):
        # Raw slices remain at least 3 rows apart; their outlines add one
        # pixel each, leaving at least one fully clear native row.
        gap=y1+upper.getbbox()[3]-(y0+lower.getbbox()[1])+3
        extra.append(max(0,gap))
    return extra


def pose(fw,fh,planes,offsets,headroom):
    im=Image.new("RGBA",(fw,fh+headroom))
    for (layer,x,y),off in zip(planes,offsets,strict=True):
        im.alpha_composite(layer,(x,y+headroom-off))
    return outline(_apply_external_outline(im,rgba(INK)))


def smooth(v):
    v=max(0.,min(1.,v))
    return v*v*(3-2*v)


def spread_offset(extra,t):
    offsets=[0]
    for j,gap in enumerate(extra[1:]):
        phase=smooth((t-.57*j/(H-2))/.43)
        offsets.append(offsets[-1]+round((1-phase)*gap))
    return offsets


def runs(alpha):
    lines=[alpha.crop((0,y,alpha.width,y+1)).getbbox() is not None for y in range(alpha.height)]
    return sum(v and not(last) for v,last in zip(lines,[False,*lines[:-1]],strict=True))


def make_video():
    with Image.open(SOURCE) as src:
        strip=src.convert("RGBA")
    fw,fh,planes=make_planes(strip)
    extra=gaps(planes)
    headroom=sum(extra)
    open_pose=pose(fw,fh,planes,spread_offset(extra,0),headroom)
    closed_pose=pose(fw,fh,planes,[0]*H,headroom)
    assert runs(open_pose.getchannel("A"))==H
    raw=outline(render_stack_angle(strip,H,0,squash=SQUASH,outline_color=rgba(INK)))
    assert raw.crop(raw.getbbox()).tobytes()==closed_pose.crop(closed_pose.getbbox()).tobytes()

    with Image.open(OUT/"veta-magenta-360.gif") as gif:
        seq=[f.convert("RGBA").resize((f.width//5,f.height//5),NEAREST)
             for f in ImageSequence.Iterator(gif)]
    assert len(seq)==32
    assert seq[0].crop(seq[0].getbbox()).tobytes()==raw.crop(raw.getbbox()).tobytes()
    opened=open_pose.getbbox()
    scene_w=256
    scene_h=2*(opened[3]-opened[1])+34
    front=closed_pose.getbbox()
    orbit_front=seq[0].getbbox()
    orbit_floor=round((scene_h+(front[3]-front[1])*8)/2)

    def fit(im,cx,cy,scale):
        frame=Image.new("RGBA",(scene_w,scene_h),BACKGROUND)
        x,y=round((scene_w/2)-cx*scale),round(cy)
        bx=im.getbbox()
        assert min(x+bx[0]*scale,y+bx[1]*scale,scene_w-x-bx[2]*scale,
                   scene_h-y-bx[3]*scale)>=4,(scale,bx,(x,y),scene_h)
        frame.alpha_composite(im.resize((im.width*scale,im.height*scale),NEAREST),(x,y))
        return frame

    assembly=[]
    ticks=49
    for tick in range(ticks):
        t=tick/(ticks-1)
        f=pose(fw,fh,planes,spread_offset(extra,t),headroom)
        left,top,right,bottom=f.getbbox()
        # Use an integral camera scale at every beat to retain the pixel grid.
        # Pull in as the tower gets shorter, with the silhouette centered.
        lim_h=max(2,(scene_h-30)//(bottom-top))
        lim_w=max(2,(scene_w-24)//(right-left))
        desired=2+int(6*smooth((t-.54)/.45))
        scale=min(8,lim_h,lim_w,desired)
        floor=round((scene_h+(bottom-top)*scale)/2)
        assembly.append(fit(f,(left+right)/2,floor-bottom*scale,scale))

    cx=(orbit_front[0]+orbit_front[2])/2
    orbit=[fit(f,cx,orbit_floor-orbit_front[3]*8,8) for f in seq]
    assert assembly[-1].tobytes()==orbit[0].tobytes()
    assert len({im.tobytes() for im in orbit})==32
    # 64 angular steps after the assembled hold, ending at the start angle.
    full=assembly+[orbit[i%32] for i in range(1,65)]
    periods=[60]*len(assembly)+[80]*64
    periods[0]=1450
    periods[len(assembly)-1]=620
    periods[-1]=1100
    return full,periods,len(assembly)


def save(full,periods,assembly_count):
    rgb=[im.convert("RGB") for im in full]
    palette=sorted({c for im in rgb for _,c in im.getcolors(256)})
    assert len(palette)<=256
    table=Image.new("P",(1,1))
    table.putpalette([c for pix in palette for c in pix])
    indexed=[im.quantize(palette=table,dither=Image.Dither.NONE) for im in rgb]
    path=OUT/"veta-magenta-capas-y-dos-giros.gif"
    indexed[0].save(path,save_all=True,append_images=indexed[1:],duration=periods,
                    optimize=False,disposal=1)
    expected=[]
    for im,ms in zip(rgb,periods,strict=True):
        key=im.tobytes()
        if expected and expected[-1][0]==key:
            expected[-1][1]+=ms
        else:
            expected.append([key,ms])
    # GIF timings are expressed in hundredths, so use multiples of 10.
    with Image.open(path) as gif:
        assert "loop" not in gif.info
        assert gif.n_frames==len(expected),(gif.n_frames,len(expected))
        for i,(key,ms) in enumerate(expected):
            gif.seek(i)
            assert gif.info["duration"]==ms,(i,gif.info["duration"],ms)
            assert gif.convert("RGB").tobytes()==key
    assert all(a.tobytes()==b.tobytes() for a,b in zip(full[-64:-32],full[-32:],strict=True))
    assert full[-1].tobytes()==full[assembly_count-1].tobytes()

    w,h=full[0].size
    print(f"{path.name} · {len(expected)} frames · {sum(periods)/1000:.2f}s · {w}×{h}")

if __name__=="__main__":
    full,periods,assembly_count=make_video()
    save(full,periods,assembly_count)
