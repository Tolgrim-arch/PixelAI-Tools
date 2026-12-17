"""Pad the completed assembly GIF to a square without resampling frames."""
from pathlib import Path
from PIL import Image, ImageSequence

root = Path(__file__).resolve().parent
src = root / "veta-magenta-capas-y-dos-giros.gif"
dst = root / "veta-magenta-capas-1x1.gif"
with Image.open(src) as original:
    w,h=original.size
    side=max(w,h)
    pos=((side-w)//2,(side-h)//2)
    images=[]
    durations=[]
    palette=original.getpalette()
    back=original.getpixel((0,0))
    assert isinstance(back,int)
    for i,frame in enumerate(ImageSequence.Iterator(original)):
        canvas=Image.new("P",(side,side),back)
        canvas.putpalette(palette)
        canvas.paste(frame.convert("RGB").quantize(palette=canvas,dither=Image.Dither.NONE),pos)
        images.append(canvas)
        durations.append(frame.info["duration"])

images[0].save(dst,save_all=True,append_images=images[1:],duration=durations,
               optimize=False,disposal=1)
with Image.open(src) as original,Image.open(dst) as square:
    assert square.size==(554,554) and square.n_frames==original.n_frames==106
    assert "loop" not in square.info
    for i in range(square.n_frames):
        original.seek(i);square.seek(i)
        assert square.info["duration"]==original.info["duration"]
        assert original.convert("RGB").tobytes()==square.convert("RGB").crop(
            (pos[0],pos[1],pos[0]+w,pos[1]+h)).tobytes(),i
print("554x554; all 106 source frames, colors and durations match")
