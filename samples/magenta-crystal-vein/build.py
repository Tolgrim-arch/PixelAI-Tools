"""An original natural magenta crystal cluster rendered with PixelAI."""
from collections import Counter
from dataclasses import dataclass
from math import cos, sin, pi, hypot
from pathlib import Path

from PIL import Image
from pixelai.canvas import Canvas
from pixelai.exporter import export_png
from pixelai.stack_render import render_stack_angle

OUT = Path(__file__).resolve().parent
W, D, H = 34, 30, 31
SQUASH = .48
PALETTE = tuple(bytes.fromhex(c) for c in (
    "351941","51215e","6b2683","8f239e","b025ae",
    "d134b3","ee54bf","f987cf","ffc0db","ffe3c6"
))
ROCK = tuple(bytes.fromhex(c) for c in ("342542","442d54","574063","70486d"))
INK = bytes.fromhex("231932")
SIDES = (1.00,.91,1.09,.96,1.03,.93)
INK_STOPS = ((46,28,67),(66,34,96),(91,42,117),(118,50,128),(144,64,139))

@dataclass(frozen=True)
class Crystal:
    x: float
    y: float
    z: int
    height: int
    width: float
    lean_x: float
    lean_y: float
    roll: float
    taper: float
    offset: int = 0

    def sample(self,x,y,z):
        local = z-self.z
        if not 0 <= local < self.height:
            return None
        t=local/(self.height-1)
        roof=max(0,(t-self.taper)/(1-self.taper))
        # Broad prism for most of the growth; three unequal tip planes
        # taper toward a slightly off-center termination.
        radius=self.width*(1-.87*roof)*(1-.10*(1-t))
        dx=x-(self.x+self.lean_x*t+.65*roof)
        dy=y-(self.y+self.lean_y*t-.35*roof)
        normals=[self.roll+k*pi/3 for k in range(6)]
        faces=[(dx*cos(a)+dy*sin(a))/SIDE for a,SIDE in zip(normals,SIDES)]
        face=max(range(6),key=faces.__getitem__)
        if faces[face] > radius:
            return None
        u=-dx*sin(normals[face])+dy*cos(normals[face])
        light=cos(normals[face]-1.93)
        n=round(3.9+2.5*light)+self.offset
        if roof:
            n+=1+(light>.1)
            if roof>.58 and u<1.2:
                n+=1
        if t<.20:
            n-=2 if t<.09 else 1
        # Sparse veins and ridges, not full bands around the cluster.
        front=faces[face]/radius
        if light>.1 and front>.80:
            if .40<t<.73 and -.9 < u + 1.3*t < .25:
                n+=1
            if .64<t<.76 and .75<u<2.2:
                n+=1
        if abs(u) > .65*radius and front>.83 and light<.20:
            n-=1
        # Small warm mineral glint on the shoulder of the main prism.
        if self.height==31 and light>.70 and front>.75 and .71<t<.84 and -1.7<u<.1:
            n=9 if .75<t<.79 and -.9<u<.0 else 8
        return PALETTE[min(9,max(1,n))]

CRYSTALS = (
    Crystal(18,12,2,16,3.2,3.1,-5.4,.34,.68,-1),
    Crystal(16,15,0,31,5.25,-5.9,-1.6,.17,.74),
    Crystal(13,16,2,14,3.20,-8.0,2.2,-.24,.65),
    Crystal(20,16,1,17,3.30,5.7,.4,.43,.73),
    Crystal(17,19,2,10,3.1,-.8,4.8,.57,.64,-1),
)

def rgba(c):
    return (*c,255)

def material(x,y,z):
    rock=((x-17.2)/8.15)**2+((y-15.7)/6.15)**2
    color=None
    # Narrow, broken host rock at the root; thickness varies by location.
    rock_h=2.5+((x*13+y*19)%7)/6
    if z<=rock_h and rock<=1.05-0.12*z:
        color=ROCK[min(3,(z+((x//2+y//3)%3))//2)]
    for crystal in CRYSTALS:
        sample=crystal.sample(x,y,z)
        if sample is not None:
            color=sample
    return color

def stack():
    canvas=Canvas(W*H,D)
    for z in range(H):
        for y in range(D):
            for x in range(W):
                color=material(x,y,z)
                if color is not None:
                    canvas.set_pixel(z*W+x,y,rgba(color))
    return export_png(canvas,OUT/"veta-magenta-capas.png")

def outline(frame):
    result=frame.copy()
    edge=rgba(INK)
    for y in range(1, frame.height-1):
        for x in range(1, frame.width-1):
            if frame.getpixel((x,y))!=edge:continue
            q=[]
            for dx,dy,w in ((1,0,3),(-1,0,3),(0,1,3),(0,-1,3),
                            (1,1,1),(1,-1,1),(-1,1,1),(-1,-1,1),
                            (2,0,1),(-2,0,1),(0,2,1),(0,-2,1)):
                if not (0<=x+dx<frame.width and 0<=y+dy<frame.height):continue
                c=frame.getpixel((x+dx,y+dy))
                if c[3] and c!=edge:q.extend([c[:3]]*w)
            if not q:continue
            if max(c[0] for c in q)<125 and sum(c in ROCK for c in q)>len(q)*.45:
                c=(49,35,65)
            else:
                light=sum(.40*r+.36*g+.24*b for r,g,b in q)/len(q)
                c=INK_STOPS[max(0,min(4,round((light-52)/43)))]
            result.putpixel((x,y),rgba(c))
    return result

def frames(path):
    with Image.open(path) as im:
        images=[outline(render_stack_angle(im,H,i*11.25,squash=SQUASH,
                    outline_color=rgba(INK))) for i in range(32)]
    # Anchor the contact row. Only integer translations, no pixel resampling.
    bottom=Counter(f.getbbox()[3] for f in images).most_common(1)[0][0]
    shifted=[]
    for f in images:
        g=Image.new("RGBA",f.size)
        g.alpha_composite(f,(0,bottom-f.getbbox()[3]))
        shifted.append(g)
    boxes=[f.getbbox() for f in shifted]
    crop=(min(b[0] for b in boxes)-2,min(b[1] for b in boxes)-2,
          max(b[2] for b in boxes)+2,bottom+2)
    return [f.crop(crop) for f in shifted]

def pixels(im):
    return getattr(im,"get_flattened_data",im.getdata)()

def write_gif(images):
    palette=[(0,0,0,0),*sorted({p for f in images for p in pixels(f) if p[3]})]
    lut={p:i for i,p in enumerate(palette)}
    w,h=images[0].size
    result=[]
    for f in images:
        p=Image.new("P",(w,h))
        p.putpalette([c for col in palette for c in col[:3]])
        p.putdata([lut.get(q,0) for q in pixels(f)])
        result.append(p.resize((w*5,h*5),Image.Resampling.NEAREST))
    gif=OUT/"veta-magenta-360.gif"
    periods=[350]+[90]*31
    result[0].save(gif,save_all=True,append_images=result[1:],duration=periods,
        loop=0,transparency=0,disposal=2,optimize=False)
    with Image.open(gif) as f:
        assert f.n_frames==32 and f.info["loop"]==0
        for i,image in enumerate(images):
            f.seek(i)
            assert f.info["duration"]==periods[i]
            assert f.convert("RGBA").resize((w,h),Image.Resampling.NEAREST).tobytes()==image.tobytes()
            assert image.getbbox()[3]==h-2

def review(images):
    w,h=images[0].size
    panel=Image.new("RGBA",((w+3)*4+3,(h+3)*2+3),"#3c354d")
    panel.paste("#d9ccd1",(0,h+6,panel.width,panel.height))
    for j,i in enumerate(range(0,32,4)):
        panel.alpha_composite(images[i],(3+(j%4)*(w+3),3+(j//4)*(h+3)))
    panel.resize((panel.width*4,panel.height*4),Image.Resampling.NEAREST).save(OUT/"review.png")

if __name__=="__main__":
    seq=frames(stack())
    write_gif(seq)
