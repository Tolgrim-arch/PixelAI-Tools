"""Offline course viewer. Only pre-rendered images and numeric navigation data cross into JS."""

import json
from PIL import Image
from pixelai.tileplay_html import png
from pixelai.stack_map import FRONT


def viewer(out, c, scenes, actor, period, physics=None, jump=None, ramps=None):
    w, h = actor.rows[0][0].size
    extra = ([jump] if jump else []) + list((ramps or {}).values())
    combined = [
        row + sum([a.rows[j] for a in extra], []) for j, row in enumerate(actor.rows)
    ]
    sheet = Image.new("RGBA", (w * len(combined[0]), h * len(actor.rows)))
    for j, row in enumerate(combined):
        for i, sprite in enumerate(row):
            sheet.paste(sprite, (i * w, j * h))
    tiles = list(c.links)
    ix = {p: i for i, p in enumerate(tiles)}
    data = dict(
        frames=[png(s) for s, d in scenes],
        depth=[png(d) for s, d in scenes],
        sprite=png(sheet),
        ramps=bool(ramps),
        feet=(
            [
                [
                    [
                        (
                            im.getchannel("A").crop((i, 0, i + 1, h)).getbbox()
                            or (0, 0, 0, 0)
                        )[3]
                        for i in range(w)
                    ]
                    for im in row
                ]
                for row in combined
            ]
            if physics
            else None
        ),
        jump=jump.pivot if jump else None,
        soles=(
            [
                [(im.getbbox() or (0, 0, 0, actor.pivot[1]))[3] for im in row]
                for j, row in enumerate(combined)
            ]
            if physics
            else None
        ),
        angles=actor.angles,
        front=FRONT[actor.front],
        w=w,
        h=h,
        delay=actor.timing,
        pivot=actor.pivot,
        ms=period * 60,
        points=[[*c.point(p), c.center(p)[1]] for p in tiles],
        links=[[ix[q] for q in c.links[p]] for p in tiles],
        spawn=ix[c.path[0]],
        physics=physics,
    )
    (out / "play.html").write_text(
        PAGE.replace("__DATA__", json.dumps(data, allow_nan=False)), encoding="utf8"
    )


PAGE = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tileplay · PixelAI</title>
<style>
body{background:#141623;color:#f7eecf;font:16px system-ui;margin:0}
main{max-width:880px;width:95%;margin:3vh auto}header,footer{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:14px 0}
b{color:#c0ed82;letter-spacing:.13em;margin-right:auto}canvas{background:#202039;width:100%;display:block;image-rendering:pixelated;touch-action:none}
button{padding:9px 15px;background:#30344b;border:1px solid #535b77;color:#fff6d9;font:inherit;border-radius:7px}
button:active,button[aria-pressed=true]{background:#b4e77e;color:#141623}p{color:#b2c3ce}
</style><main><header><b>PIXELAI / TILEPLAY</b><button id="graph">Rutas</button><button id="restart">Reiniciar</button></header>
<canvas></canvas><p id="hint">Selecciona un destino en el mapa o muévete con WASD y las flechas.</p><footer></footer></main>
<script>
const d=__DATA__,canvas=document.querySelector('canvas'),ctx=canvas.getContext('2d');
const load=src=>new Promise(resolve=>{let i=new Image();i.onload=()=>resolve(i);i.src=src});
const keys=new Set();let show=false,route=[],place=d.spawn,step=0,heading=0,walk=0;
let [x,y,z]=d.points[place],vy=0,grounded=true;
function reset(){place=d.spawn;route=[];step=0;[x,y,z]=d.points[place];vy=0;grounded=true;walk=0;impact=0;keys.clear()}
document.querySelector('#graph').onclick=e=>e.target.setAttribute('aria-pressed',show=!show);
document.querySelector('#restart').onclick=reset;
onkeydown=e=>{if(e.key.startsWith('Arrow')||e.code==='Space')e.preventDefault();keys.add(e.key.toLowerCase())};
onkeyup=e=>keys.delete(e.key.toLowerCase());onblur=()=>keys.clear();
if(d.physics){
 document.querySelector('#graph').textContent='Colisiones';
 document.querySelector('#hint').textContent='Flechas o A/D para moverte. Espacio para saltar. Cruza las pendientes y los huecos.';
 for(const [text,key] of [['◀','a'],['▶','d'],['Saltar',' ']]){
  let b=document.createElement('button');b.textContent=text;b.style.touchAction='none';
  b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);keys.add(key)};b.onlostpointercapture=()=>keys.delete(key);document.querySelector('footer').append(b);
 }
}
canvas.onpointerdown=e=>{
 if(d.physics)return;
 const r=canvas.getBoundingClientRect(),u=(e.clientX-r.left)*canvas.width/r.width,v=(e.clientY-r.top)*canvas.height/r.height;
 let goal=0,dist=Infinity;
 d.points.forEach(([a,b],i)=>{let k=Math.hypot(a-u,b-v);if(k<dist){dist=k;goal=i}});
 const start=step?route[0]:place,Q=[start],prev=new Map([[start,null]]);
 for(let p of Q)for(let q of d.links[p])if(!prev.has(q)){Q.push(q);prev.set(q,p)}
 if(!prev.has(goal))return;
 route=[];while(goal!==start){route.unshift(goal);goal=prev.get(goal)}
 if(step)route.unshift(start);
};
const pressed=(a,b)=>Number(keys.has(a)||keys.has(b));
let impact=0;
function move(dt){
 const dx=pressed('d','arrowright')-pressed('a','arrowleft'),dy=pressed('s','arrowdown')-pressed('w','arrowup');
 if(d.physics){
  const g=d.physics;
  for(let i=0;i<dt;i+=5){
   let t=Math.min(5,dt-i)/60;
   if(grounded&&(keys.has(' ')||dy<0)){vy=-g.jump;grounded=false}
   const u=Math.max(1,Math.min(canvas.width-2,x+g.speed*t*dx));
   if(g.floor[Math.round(u)]>=y-g.step)x=u;
   const floor=g.floor[Math.round(x)];
   vy+=g.gravity*t;
   if((grounded&&floor<=y+g.step)||(y<=floor+g.step&&y+vy*t>=floor&&vy>=0)){
    if(!grounded)impact=150; y=floor;vy=0;grounded=true
   }else{y+=vy*t;grounded=false}
   if(y>canvas.height+12){reset();return}
  }
  if(dx)heading=dx>0?0:180;walk=dx&&grounded?walk+dt:0;return;
 }
 if(!step&&(dx||dy)){
  let best=.4;route=[];
  for(let q of d.links[place]){
   let a=d.points[q][0]-x,b=d.points[q][1]-y,k=(a*dx+b*dy)/Math.hypot(a,b);
   if(k>best){best=k;route=[q]}
  }
 }
 if(!route.length){walk=0;return}
 const a=d.points[place],b=d.points[route[0]];
 heading=Math.atan2(a[1]-b[1],b[0]-a[0])*180/Math.PI;
 step=Math.min(1,step+dt/275);walk+=dt;
 [x,y,z]=a.map((v,i)=>v+(b[i]-v)*step);
 if(step===1){place=route.shift();step=0}
}
Promise.all([...d.frames,...d.depth,d.sprite].map(load)).then(images=>{
 const W=canvas.width=images[0].width,H=canvas.height=images[0].height,actor=images.pop(),L=d.frames.length;
 const depths=images.slice(L).map(im=>{ctx.drawImage(im,0,0);return ctx.getImageData(0,0,W,H).data});
 let last=performance.now(),period=d.delay.reduce((x,y)=>x+y);
 function tick(now){
  impact=Math.max(0,impact-(now-last));move(Math.min(50,now-last));last=now;
  let t=Math.floor(now/d.ms)%L;ctx.drawImage(images[t],0,0);
  if(show){
   ctx.strokeStyle='#fff6a9b0';ctx.beginPath();
   if(d.physics)d.physics.floor.forEach((v,i)=>ctx.lineTo(i,v));
   else d.links.forEach((links,i)=>links.forEach(j=>{ctx.moveTo(...d.points[i]);ctx.lineTo(...d.points[j])}));
   ctx.stroke()
  }
  let col=0,age=walk%period,row=0,best=Infinity;
  while(col<d.delay.length-1&&age>=d.delay[col])age-=d.delay[col++];
  d.angles.forEach((a,j)=>{let diff=Math.abs(((a-heading-d.front)%360+540)%360-180);if(diff<best){best=diff;row=j}});
  let pivot=d.pivot;
  if(d.jump&&(!grounded||impact>0)){
   pivot=d.jump;
   col=d.delay.length+(grounded?(impact>78?6:7):1+Math.max(0,Math.min(4,Math.floor(2.5*(1+vy/d.physics.jump)))));
  }

  if(d.jump&&grounded&&!impact&&walk){
    const stride=(heading===0?1:-1)*x/(d.w*.8);
    col=Math.floor(((stride%1+1)%1)*d.delay.length);
  }
  if(d.ramps && grounded && !impact && walk){
    const f=d.physics.floor,k=Math.round(x),dir=heading===0?1:-1,s=(f[k-1]-f[k+1])*dir;
    if(Math.abs(s)===1||Math.abs(s)===2)col=d.delay.length+(s>0?8:16)+Math.floor(((dir*k/(d.w*.31))%1+1)%1*8);
  }
  let u=Math.round(x)-pivot[0],v=Math.round(y)-pivot[1];
  if(d.physics&&grounded){
   const f=d.physics.floor,k=Math.round(x);
   let limit=Infinity;
   d.feet[row][col].forEach((bottom,i)=>{
    const q=u+i;
    if(bottom&&Math.abs(f[q]-f[k])<=Math.abs(q-k)+1)limit=Math.min(limit,f[q]-bottom);
   });
   v=Number.isFinite(limit)?limit:Math.round(y)-d.soles[row][col];
  }
  ctx.drawImage(actor,col*d.w,row*d.h,d.w,d.h,u,v,d.w,d.h);
  for(let j=Math.max(0,v);j<Math.min(H,v+d.h);j++)for(let i=Math.max(u,0);i<Math.min(W,u+d.w);i++)
   if(depths[t][4*(j*W+i)]>z*254/H)ctx.drawImage(images[t],i,j,1,1,i,j,1,1);
  requestAnimationFrame(tick)
 }
 requestAnimationFrame(tick);
});
</script></html>"""
