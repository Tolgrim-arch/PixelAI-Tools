"""A self-contained test surface using only the generated map and sprite pixels."""

import base64
import io
import json
from PIL import Image
from pixelai.stack_map import FRONT


def png(image):
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode(
        "ascii"
    )


def write_viewer(out, scene, base, solid, actor, n, spawn):
    w, h = actor.rows[0][0].size
    atlas = Image.new("RGBA", (w * len(actor.timing), h * len(actor.rows)))
    for j, row in enumerate(actor.rows):
        for i, frame in enumerate(row):
            atlas.paste(frame, (i * w, j * h))
    overlay = Image.new("RGBA", scene.size, "#ee525b")
    overlay.putalpha(solid)
    data = dict(
        images=list(map(png, [scene, base, overlay, atlas])),
        angles=actor.angles,
        front=FRONT[actor.front],
        tile=n,
        spawn=spawn,
        pivot=actor.pivot,
        w=w,
        h=h,
        delay=actor.timing,
        r=actor.shadow,
    )
    (out / "play.html").write_text(
        PAGE.replace("__DATA__", json.dumps(data)), encoding="utf8"
    )


PAGE = """<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PixelAI · Prueba de terreno</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101c23;color:#e7f2e4;font:15px system-ui,sans-serif}
main{width:min(96%,940px);margin:3vh auto}header,footer,nav{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
header,footer{justify-content:space-between;margin:14px 0}b{color:#a4e69f;letter-spacing:.1em;font-size:13px}
h1{margin:0;font-size:clamp(19px,3vw,28px)}output{font:14px monospace;color:#bfdddb}
canvas{display:block;width:100%;image-rendering:pixelated;touch-action:none;background:#342b49;outline:1px solid #47615c}
button{font:inherit;font-weight:600;color:#dcece4;border:1px solid #415d60;padding:9px 13px;border-radius:6px;background:#243a41;cursor:pointer}
button[aria-pressed=true],button:hover{background:#b8ee93;color:#102820}p{color:#acc5c5;line-height:1.5}
</style>
<main>
<header><div><b>PIXELAI / TILEPLAY</b><h1>Prueba de terreno</h1></div><output></output></header>
<canvas aria-label="Mapa de prueba"></canvas>
<footer><nav><button id="grid">Cuadrícula</button><button id="blocks">Colisiones</button>
<button id="raw">Terreno limpio</button><button id="zoom">Seguir</button></nav><button id="reset">Volver al inicio</button></footer>
<p>Muévete con WASD, las flechas o manteniendo pulsado un punto del mapa. En rojo verás dónde se bloquea el paso. El terreno limpio muestra las baldosas sin el personaje ni la decoración.</p>
</main>
<script>
const data=__DATA__,canvas=document.querySelector('canvas'),ctx=canvas.getContext('2d');
const modes={},keys=new Set(),load=url=>new Promise(resolve=>{
 const im=new Image();im.onload=()=>resolve(im);im.src=url;
});
let [x,y]=data.spawn,target=null,heading=270,clock=0;
for(const id of ['grid','blocks','raw','zoom']){
 const button=document.getElementById(id);
 button.setAttribute('aria-pressed','false');
 button.onclick=()=>button.setAttribute('aria-pressed',modes[id]=!modes[id]);
}
document.querySelector('#reset').onclick=()=>{[x,y]=data.spawn;heading=270;clock=0;target=null};
onkeydown=e=>{if(e.key.startsWith('Arrow'))e.preventDefault();keys.add(e.key.toLowerCase())};
onkeyup=e=>keys.delete(e.key.toLowerCase());
onblur=()=>{keys.clear();target=null};
function aim(e){
 const rect=canvas.getBoundingClientRect();
 target=[(e.clientX-rect.left)/rect.width*canvas.width+left,(e.clientY-rect.top)/rect.height*canvas.height+topY];
}
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);aim(e)};
canvas.onpointermove=e=>{if(target)aim(e)};
canvas.onlostpointercapture=()=>target=null;
let left=0,topY=0;
Promise.all(data.images.map(load)).then(([map,raw,mask,poses])=>{
 const W=map.width,H=map.height,step=data.tile;
 canvas.width=W;canvas.height=H;ctx.drawImage(mask,0,0);
 const hits=ctx.getImageData(0,0,W,H).data;
 const free=(u,v)=>u>=2&&v>=2&&u<W-2&&v<H-2&&!hits[4*(Math.round(v)*W+Math.round(u))+3];
 const total=data.delay.reduce((a,b)=>a+b,0);
 let last=performance.now();
 function tick(now){
  const dt=Math.min(50,now-last);last=now;
  let dx=Number(keys.has('d')||keys.has('arrowright'))-Number(keys.has('a')||keys.has('arrowleft'));
  let dy=Number(keys.has('s')||keys.has('arrowdown'))-Number(keys.has('w')||keys.has('arrowup'));
  if(target){dx=target[0]-x;dy=target[1]-y;if(Math.hypot(dx,dy)<2)dx=dy=0}
  const len=Math.hypot(dx,dy),oldX=x,oldY=y;
  if(len&&!modes.raw){
   heading=Math.atan2(-dy,dx)*180/Math.PI;
   const dist=dt*step*.003,sub=Math.ceil(dist);
   for(let i=0;i<sub;i++){
    const u=x+dx/len*dist/sub,v=y+dy/len*dist/sub;
    if(free(u,y))x=u;if(free(x,v))y=v;
   }
  }
  clock=x===oldX&&y===oldY?0:(clock+dt)%total;
  const width=modes.zoom?W/2:W,height=modes.zoom?Math.floor(H/2):H;
  if(canvas.width!==width){canvas.width=width;canvas.height=height}
  left=Math.max(0,Math.min(W-width,Math.round(x-width/2)));
  topY=Math.max(0,Math.min(H-height,Math.round(y-height/2)));
  ctx.clearRect(0,0,width,height);ctx.drawImage(modes.raw?raw:map,-left,-topY);
  if(modes.blocks){ctx.globalAlpha=.55;ctx.drawImage(mask,-left,-topY);ctx.globalAlpha=1}
  if(modes.grid){
   ctx.fillStyle='#ffffff70';
   for(let u=-left;u<width;u+=step)ctx.fillRect(u,0,1,height);
   for(let v=-topY;v<height;v+=step)ctx.fillRect(0,v,width,1);
  }
  let row=0,best=Infinity,t=clock,i=0;
  data.angles.forEach((a,j)=>{let diff=Math.abs(((a-heading-data.front)%360+540)%360-180);if(diff<best){best=diff;row=j}});
  while(i<data.delay.length-1&&t>=data.delay[i])t-=data.delay[i++];
  const u=Math.round(x)-left,v=Math.round(y)-topY;
  if(!modes.raw){
   ctx.fillStyle='#1f293b60';ctx.beginPath();ctx.ellipse(u,v,data.r,data.r/3,0,0,Math.PI*2);ctx.fill();
   ctx.drawImage(poses,i*data.w,row*data.h,data.w,data.h,u-data.pivot[0],v-data.pivot[1],data.w,data.h);
  }
  document.querySelector('output').textContent=step+' px / celda · X '+Math.floor(x/step)+' · Y '+Math.floor(y/step);
  requestAnimationFrame(tick);
 }
 requestAnimationFrame(tick);
});
</script></html>"""
