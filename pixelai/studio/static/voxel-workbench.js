/* Editable cube geometry and rig workspace, paired with the Python pixel renderer. */
(() => {
  const names = {root: "Raíz", pelvis: "Cadera", torso: "Torso", head: "Cabeza", arm_r: "Brazo derecho", arm_l: "Brazo izquierdo", forearm_r: "Antebrazo derecho", forearm_l: "Antebrazo izquierdo", thigh_r: "Muslo derecho", thigh_l: "Muslo izquierdo", shin_r: "Pierna derecha", shin_l: "Pierna izquierda"};
  const label = name => names[name] || name;
  const area = document.querySelector(".viewport-area");
  const controls = document.createElement("section");
  controls.className = "voxel-workbench";
  controls.innerHTML = `
    <div class="workbench-header"><div><h2>Editor de vóxeles</h2><p>Modifica el volumen a la izquierda. El resultado pixelart se actualiza a la derecha.</p></div>
      <div><p id="voxelSaveState">Modelo cargado · Descarga el proyecto para conservarlo</p><button class="btn-sm" id="blankVoxel">Nuevo modelo vacío</button></div></div>
    <div class="workbench-tabs" role="group" aria-label="Etapa de trabajo">
      <button class="btn-sm active" data-stage="model">1 · Modelar vóxeles</button>
      <button class="btn-sm" data-stage="rig">2 · Crear esqueleto</button>
      <button class="btn-sm" data-stage="pose">3 · Posar y animar</button>
    </div>
    <div class="voxel-tools" role="group" aria-label="Herramientas de vóxeles">
      <button class="btn-sm" data-voxel-tool="select">Seleccionar parte</button>
      <button class="btn-sm active" data-voxel-tool="add">Añadir bloque</button>
      <button class="btn-sm" data-voxel-tool="erase">Borrar bloque</button>
      <button class="btn-sm" data-voxel-tool="paint">Pintar bloque</button>
      <button class="btn-sm" data-voxel-tool="fill">Rellenar color</button>
      <button class="btn-sm" data-voxel-tool="picker">Tomar color</button>
      <button class="btn-sm" data-voxel-tool="box">Crear caja</button>
      <button class="btn-sm" data-voxel-tool="bind" hidden>Vincular a hueso</button>
      <button class="btn-sm" id="mirrorVoxels">Simetría X de la parte</button>
    </div>
    <label id="boxOptions" class="box-options" hidden>Altura de la caja, en vóxeles <input id="boxHeight" type="number" min="1" max="32" value="4"></label>
    <p id="voxelInstruction" class="tool-instruction" role="status"></p>
    <div class="volume-layout"><section class="volume-view"><div class="view-heading"><strong>Volumen 3D editable</strong><button class="btn-xs" id="centerVolume">Centrar</button><label><input type="checkbox" id="isolatePart"> Aislar parte</label></div>
      <canvas id="volumeCanvas" aria-label="Editor de cubos 3D. Haz clic para editar; botón derecho para girar." tabindex="0"></canvas>
      <div class="volume-footer"><span id="voxelCount"></span><span>Girar · botón derecho | Zoom · rueda</span></div>
    </section><section id="pixelPreviewPane"><h3>Vista previa pixelart</h3><p>Render del mismo modelo con la cámara de exportación.</p></section></div>
    <section id="rigEditor" hidden><h3>Huesos y articulaciones</h3><p>Selecciona un hueso en la lista. Arrastra los puntos del esqueleto 3D para mover su inicio o extremo. Para crear uno, elige «Dibujar hueso» y marca dos puntos sobre el volumen.</p>
      <div class="rig-actions"><button class="btn-sm" id="drawBone">Dibujar hueso</button><label>Nombre<input id="boneName" value="hueso_nuevo"></label><label>Padre<select id="boneParent"></select></label><button class="btn-sm" id="applyBone">Aplicar articulación</button><button class="btn-sm danger" id="deleteBone">Eliminar y transferir vóxeles al padre</button></div>
      <div class="rig-coordinates"><fieldset><legend>Inicio de la articulación</legend><label>X<input id="jointX" type="number" step="0.5"></label><label>Y<input id="jointY" type="number" step="0.5"></label><label>Z<input id="jointZ" type="number" step="0.5"></label></fieldset><fieldset><legend>Extremo del hueso</legend><label>X<input id="tailX" type="number" step="0.5"></label><label>Y<input id="tailY" type="number" step="0.5"></label><label>Z<input id="tailZ" type="number" step="0.5"></label></fieldset></div>
      <p id="bindingStatus">Herramienta «Vincular a hueso»: selecciona bloques, elige el hueso de destino y pulsa Vincular.</p><button id="applyBinding" class="btn-sm primary">Vincular selección al hueso activo</button>
    </section>`;
  const oldStage = area.querySelector(".viewport-stage");
  const oldCamera = area.querySelector(".viewport-controls");
  area.append(controls);
  const $ = id => document.getElementById(id);
  $("pixelPreviewPane").append(oldStage, oldCamera);
  document.querySelector(".right-panel").prepend($("rigEditor"));
  const canvas = $("volumeCanvas"), ctx = canvas.getContext("2d");
  let stage = "model", tool = "add", yaw = -.65, pitch = .45, zoom = 15;
  let center = [0, 0, 12], faces = [], handles = [], hovered = null, transforms = null;
  let gesture = null, drawingBone = false, boneStart = null, boxStart = null, busy = false;
  let pending = [], selection = new Map(), draft = new Map();
  let fittedModel = null;
  let dirty = false;
  const instructions = {
    select: "Haz clic en un bloque para seleccionar la parte que lo contiene.",
    add: "Haz clic sobre una cara para añadir un vóxel. Arrastra para dibujar. En un modelo vacío, haz clic en la cuadrícula del suelo.",
    erase: "Haz clic o arrastra sobre los bloques que quieres borrar. Deshacer recupera el trazo completo.",
    paint: "Elige un color en la paleta y haz clic o arrastra sobre los vóxeles que quieres pintar.",
    fill: "Elige un color y haz clic en un bloque. Se recolorea el volumen conectado del mismo color en esa parte.",
    picker: "Haz clic en un vóxel para usar su color en el pincel.",
    box: "Elige la altura y marca dos esquinas sobre el suelo o el modelo. Se construirá una caja con volumen en la parte activa.",
    bind: "Haz clic o arrastra para seleccionar vóxeles. Después elige el hueso de destino y pulsa «Vincular selección».",
  };
  function updateInstruction(text) { $("voxelInstruction").textContent = text || instructions[tool]; }
  function activeBone() { return state.suite?.bones.find(b => b.name === state.selectedBone) || state.suite?.bones[0]; }
  function transform(point, bone) {
    const matrix = stage === "pose" ? transforms?.[bone] : null;
    return matrix ? matrix.slice(0, 3).map(row => row[0] * point[0] + row[1] * point[1] + row[2] * point[2] + row[3]) : point;
  }
  function project(point) {
    const [x, y, z] = point.map((v, i) => v - center[i]);
    const depth = x * Math.sin(yaw) + y * Math.cos(yaw);
    return [canvas.width / 2 + (x * Math.cos(yaw) - y * Math.sin(yaw)) * zoom,
      canvas.height / 2 - (depth * Math.sin(pitch) + z * Math.cos(pitch)) * zoom,
      -depth * Math.cos(pitch) + z * Math.sin(pitch)];
  }
  function cursor(event) { const rect = canvas.getBoundingClientRect(); return [(event.clientX - rect.left) * canvas.width / rect.width, (event.clientY - rect.top) * canvas.height / rect.height]; }
  function ground(point) {
    const u = (point[0] - canvas.width / 2) / zoom;
    const depth = (center[2] * Math.cos(pitch) - (point[1] - canvas.height / 2) / zoom) / Math.sin(pitch);
    return [Math.round(center[0] + u * Math.cos(yaw) + depth * Math.sin(yaw)), Math.round(center[1] - u * Math.sin(yaw) + depth * Math.cos(yaw)), 0];
  }
  function path(points) { const shape = new Path2D(); points.forEach((p, i) => i ? shape.lineTo(p[0], p[1]) : shape.moveTo(p[0], p[1])); shape.closePath(); return shape; }
  const cubeFaces = [
    {normal: [1, 0, 0], vertices: [[.5,-.5,-.5],[.5,.5,-.5],[.5,.5,.5],[.5,-.5,.5]], light: .83},
    {normal: [-1, 0, 0], vertices: [[-.5,-.5,-.5],[-.5,-.5,.5],[-.5,.5,.5],[-.5,.5,-.5]], light: .7},
    {normal: [0, 1, 0], vertices: [[-.5,.5,-.5],[-.5,.5,.5],[.5,.5,.5],[.5,.5,-.5]], light: .86},
    {normal: [0, -1, 0], vertices: [[-.5,-.5,-.5],[.5,-.5,-.5],[.5,-.5,.5],[-.5,-.5,.5]], light: .93},
    {normal: [0, 0, 1], vertices: [[-.5,-.5,.5],[.5,-.5,.5],[.5,.5,.5],[-.5,.5,.5]], light: 1.1},
    {normal: [0, 0, -1], vertices: [[-.5,-.5,-.5],[-.5,.5,-.5],[.5,.5,-.5],[.5,-.5,-.5]], light: .6},
  ];
  function draw() {
    if (!state.suite) return;
    const rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(160, Math.round(rect.width)); canvas.height = Math.max(160, Math.round(rect.height));
    ctx.fillStyle = "#222831"; ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.lineWidth = 1; ctx.strokeStyle = "#39434e";
    for (let i = -16; i <= 16; i++) {
      for (const points of [[[i,-16,0],[i,16,0]],[[-16,i,0],[16,i,0]]]) {
        const [a,b] = points.map(project); ctx.beginPath(); ctx.moveTo(a[0],a[1]); ctx.lineTo(b[0],b[1]); ctx.stroke();
      }
    }
    faces = []; handles = [];
    const view = [-Math.sin(yaw)*Math.cos(pitch), -Math.cos(yaw)*Math.cos(pitch), Math.sin(pitch)];
    let count = 0;
    for (const bone of state.suite.bones) {
      count += bone.voxels.length;
      if ($("isolatePart").checked && bone.name !== state.selectedBone) continue;
      const voxels = new Map(bone.voxels.map(v => [v.slice(0,3).join(","), v]));
      if (bone.name === state.selectedBone) for (const [key, value] of draft) { if (value) voxels.set(key, value); else voxels.delete(key); }
      for (const voxel of voxels.values()) {
        const coordinate = voxel.slice(0, 3);
        const swatch = state.suite.palette.find(p => p.ramp_index === Math.floor((voxel[3] - 1) / 16));
        const color = state.suite.voxel_colors?.[voxel[3]] || swatch?.hex || "#c4a68a";
        for (const face of cubeFaces) {
          const neighbor = coordinate.map((v,i) => v + face.normal[i]).join(",");
          if (voxels.has(neighbor)) continue;
          const points = face.vertices.map(vertex => project(transform(coordinate.map((v,i) => v + vertex[i]), bone.name)));
          const matrix=stage==="pose"?transforms?.[bone.name]:null;
          const normal=matrix?matrix.slice(0,3).map(row=>row[0]*face.normal[0]+row[1]*face.normal[1]+row[2]*face.normal[2]):face.normal;
          if (normal.reduce((sum,v,i)=>sum+v*view[i],0)<=0) continue;
          const rgb = [1,3,5].map(i => Math.min(255, Math.round(parseInt(color.slice(i,i+2),16)*face.light)));
          faces.push({shape: path(points), depth: points.reduce((sum,p) => sum+p[2],0)/4, bone: bone.name, coordinate, normal: face.normal, color: `rgb(${rgb.join(",")})`});
        }
      }
    }
    faces.sort((a,b) => a.depth-b.depth);
    for (const face of faces) {
      ctx.fillStyle = face.color; ctx.fill(face.shape);
      ctx.strokeStyle = face.bone === state.selectedBone ? "#12192288" : "#12192255"; ctx.lineWidth = .65; ctx.stroke(face.shape);
      if (selection.has(face.bone+":"+face.coordinate.join(","))) { ctx.fillStyle = "#55c8ff88"; ctx.fill(face.shape); }
    }
    if (hovered && stage !== "pose") { ctx.fillStyle = tool === "erase" ? "#ff536a88" : "#ffffff55"; ctx.fill(hovered.shape); ctx.strokeStyle = "#ffe49a"; ctx.lineWidth = 2; ctx.stroke(hovered.shape); }
    if (hovered && stage === "model" && tool === "add") {
      const destination = hovered.coordinate.map((v,i)=>v+hovered.normal[i]);
      for (const face of cubeFaces) {
        if (face.normal.reduce((sum,v,i)=>sum+v*view[i],0)<=0) continue;
        const shape = path(face.vertices.map(vertex=>project(destination.map((v,i)=>v+vertex[i]))));
        ctx.fillStyle="#ffe29644"; ctx.fill(shape); ctx.strokeStyle="#ffe296"; ctx.lineWidth=1; ctx.stroke(shape);
      }
    }
    if (stage !== "model") for (const bone of state.suite.bones) {
      const start = project(transform(bone.joint, bone.name)), end = project(transform(bone.tail, bone.name));
      const selected = bone.name === state.selectedBone;
      ctx.strokeStyle = selected ? "#ffe296" : "#80d2ef"; ctx.lineWidth = selected ? 4 : 2;
      ctx.beginPath(); ctx.moveTo(start[0],start[1]); ctx.lineTo(end[0],end[1]); ctx.stroke();
      for (const [kind,p] of [["joint",start],["tail",end]]) {
        ctx.beginPath(); ctx.arc(p[0],p[1],selected?6:4,0,Math.PI*2); ctx.fillStyle = selected ? "#ffe296" : "#e1f5ff"; ctx.fill();
        handles.push({bone:bone.name,kind,point:p});
      }
    }
    $("voxelCount").textContent = `${count} vóxeles · Parte activa: ${label(activeBone()?.name || "")}`;
  }
  function hit(point, surfaces=faces) { return [...surfaces].reverse().find(face => ctx.isPointInPath(face.shape, ...point)); }
  function syncBone() {
    const bone = activeBone(); if (!bone) return;
    $("boneName").value = bone.name;
    $("boneParent").replaceChildren(new Option("Sin padre", ""));
    for (const item of state.suite.bones) if (item.name !== bone.name) $("boneParent").append(new Option(label(item.name),item.name));
    $("boneParent").value = bone.parent || "";
    ["X","Y","Z"].forEach((axis,i) => { $("joint"+axis).value = bone.joint[i]; $("tail"+axis).value = bone.tail[i]; });
  }
  function refresh(matrices) {
    if (matrices) transforms = matrices;
    if (!state.suite) return;
    if (!state.suite.bones.some(b => b.name === state.selectedBone)) state.selectedBone = state.suite.bones[0]?.name;
    syncBone(); draw();
    if (fittedModel !== state.suite.skeleton_name && canvas.clientWidth) {
      fittedModel = state.suite.skeleton_name;
      $("centerVolume").click();
    }
  }
  async function commit(payload) {
    if (busy) return;
    busy = true; canvas.classList.add("saving");
    try {
      state.suite = await api("/api/suite/workbench", payload);
      if (payload.action === "create_bone") state.selectedBone = payload.bone;
      if (payload.action === "update_bone" && payload.new_name) state.selectedBone = payload.new_name;
      draft.clear(); selection.clear(); state.poseOverrides = {};
      $("bindingStatus").textContent="Selecciona vóxeles con «Vincular a hueso» y elige su destino en la lista de partes.";
      renderAllUI(); await renderViewport(); toast("Cambios aplicados al modelo");
      $("voxelSaveState").textContent="Cambios sin descargar · Usa Descargar proyecto para conservarlos";
      dirty=true;
    } catch(error) {
      draft.clear(); state.suite = await api("/api/suite/state"); renderAllUI(); updateInstruction(error.message); toast(error.message);
    } finally { busy = false; canvas.classList.remove("saving"); draw(); }
  }
  function chooseBone(name) { state.selectedBone = name; selectBone(name); syncBone(); draw(); }
  function editAt(point) {
    const face = hit(point,gesture?.surfaces || faces);
    if (tool === "picker") {
      if (face) { const source = state.suite.bones.find(b=>b.name===face.bone); const voxel=source.voxels.find(v=>v.slice(0,3).join(",")===face.coordinate.join(",")); state.selectedColor=voxel[3]; renderPalette(); updateInstruction("Color tomado. Selecciona «Pintar bloque» o «Añadir bloque» para usarlo."); }
      return;
    }
    if (tool === "select") { if (face) chooseBone(face.bone); return; }
    if (tool === "bind") {
      if (face) { selection.set(face.bone+":"+face.coordinate.join(","), {bone:face.bone,coord:face.coordinate}); $("bindingStatus").textContent = `${selection.size} vóxeles seleccionados. Elige el hueso de destino y pulsa Vincular.`; draw(); }
      return;
    }
    let bone = activeBone(); if (!bone) return;
    if (face && face.bone !== bone.name) {
      if (pending.length) return;
      chooseBone(face.bone); bone = activeBone();
      if (gesture) gesture.bone = bone.name;
    }
    if (!face && !["add","box"].includes(tool)) return;
    const coordinate = face ? (["add","box"].includes(tool) ? face.coordinate.map((v,i) => v+face.normal[i]) : face.coordinate) : ground(point);
    if (coordinate.some(v => !Number.isFinite(v) || Math.abs(v)>128)) return;
    if (tool === "box") {
      if (!boxStart) { boxStart = coordinate; updateInstruction("Primera esquina marcada. Haz clic para indicar la esquina opuesta."); }
      else { const start = boxStart; boxStart = null; const end=[...coordinate]; end[2]=start[2]+Math.max(1,Math.min(32,Number($("boxHeight").value)||4))-1; commit({bone:bone.name, operations:[{type:"box",coord:start,end,value:state.selectedColor}]}); updateInstruction(); }
      return;
    }
    const type = {add:"paint",erase:"erase",paint:"repaint",fill:"fill"}[tool];
    const key = coordinate.join(",");
    if (pending.some(op => op.coord.join(",") === key)) return;
    pending.push({type,coord:coordinate,value:state.selectedColor});
    draft.set(key,tool === "erase" ? null : [...coordinate,state.selectedColor]); draw();
  }
  canvas.oncontextmenu = event => event.preventDefault();
  canvas.onpointerdown = event => {
    if (busy) return;
    const point = cursor(event); canvas.setPointerCapture(event.pointerId);
    if (event.button === 2 || event.button === 1 || event.altKey) { gesture = {type:"orbit",point,yaw,pitch}; return; }
    if (stage === "rig") {
      if (drawingBone) {
        const face = hit(point), coordinate = face?.coordinate || ground(point);
        if (!boneStart) { boneStart = coordinate; updateInstruction("Ahora marca el extremo del hueso."); }
        else { const name = $("boneName").value.trim() || `hueso_${state.suite.bones.length}`; commit({action:"create_bone",bone:name,parent:$("boneParent").value,joint:boneStart,tail:coordinate}); boneStart = null; drawingBone = false; }
        return;
      }
      const handle = tool === "bind" ? null : [...handles].reverse().find(h => Math.hypot(h.point[0]-point[0],h.point[1]-point[1])<10);
      if (handle) { chooseBone(handle.bone); gesture = {type:"joint",handle,point,original:[...activeBone()[handle.kind]]}; return; }
      if (tool !== "bind") { const face = hit(point); if (face) chooseBone(face.bone); return; }
    }
    if (stage === "pose") { const handle = [...handles].reverse().find(h => Math.hypot(h.point[0]-point[0],h.point[1]-point[1])<10); if (handle) chooseBone(handle.bone); return; }
    gesture = {type:"paint",bone:state.selectedBone,surfaces:faces.slice(),last:point}; pending = []; editAt(point);
  };
  canvas.onpointermove = event => {
    const point = cursor(event);
    if (gesture?.type === "orbit") { yaw = gesture.yaw + (point[0]-gesture.point[0])*.01; pitch = Math.max(.15,Math.min(1.4,gesture.pitch+(point[1]-gesture.point[1])*.008)); hovered = null; draw(); return; }
    if (gesture?.type === "joint") {
      const dx=(point[0]-gesture.point[0])/zoom, dz=-(point[1]-gesture.point[1])/(zoom*Math.cos(pitch));
      activeBone()[gesture.handle.kind] = [gesture.original[0]+dx*Math.cos(yaw),gesture.original[1]-dx*Math.sin(yaw),gesture.original[2]+dz].map(v=>Math.round(v*2)/2);
      syncBone(); draw(); return;
    }
    hovered = hit(point);
    if (gesture?.type === "paint" && !["box","fill","select","picker"].includes(tool)) {
      const previous=gesture.last;
      const steps=Math.min(64,Math.max(1,Math.ceil(Math.hypot(point[0]-previous[0],point[1]-previous[1])/(zoom*.5))));
      for(let step=1;step<=steps;step++) editAt(previous.map((value,i)=>value+(point[i]-value)*step/steps));
      gesture.last=point;
    }
    else draw();
  };
  async function finish() {
    const previous = gesture; gesture = null;
    if (previous?.type === "joint") { const bone=activeBone(); await commit({action:"update_bone",bone:bone.name,parent:bone.parent,joint:bone.joint,tail:bone.tail}); }
    if (pending.length) { const operations=pending; pending=[]; await commit({bone:previous?.bone || state.selectedBone,operations}); }
  }
  canvas.onpointerup = finish;
  canvas.onpointercancel = () => {
    if (gesture?.type === "joint") activeBone()[gesture.handle.kind] = gesture.original;
    gesture=null; pending=[]; draft.clear(); refresh();
  };
  canvas.onwheel = event => { event.preventDefault(); zoom = Math.max(4,Math.min(45,zoom*Math.exp(-event.deltaY*.001))); draw(); };
  canvas.addEventListener("keydown",event => { if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase()==="z") { event.preventDefault(); $(event.shiftKey?"redoVoxel":"undoVoxel").click(); } });
  canvas.addEventListener("keydown",event=>{ if(event.key==="Escape") {drawingBone=false;boneStart=null;boxStart=null;selection.clear();updateInstruction();draw();} });
  document.querySelectorAll("[data-voxel-tool]").forEach(button => button.onclick = () => {
    tool=button.dataset.voxelTool; boxStart=null;
    $("boxOptions").hidden=tool!=="box";
    document.querySelectorAll("[data-voxel-tool]").forEach(b=>b.classList.toggle("active",b===button));
    updateInstruction();
  });
  document.querySelectorAll("[data-stage]").forEach(button => button.onclick = async () => {
    if (state.playing) $("btnPlay").click();
    stage=button.dataset.stage; hovered=null;
    $("boxOptions").hidden=true;
    document.querySelector(".timeline").hidden=stage!=="pose";
    controls.dataset.stage=stage;
    $("rigEditor").hidden=stage!=="rig";
    document.querySelector(".voxel-tools").hidden=stage==="pose";
    document.querySelectorAll("[data-voxel-tool]").forEach(b=>{ b.hidden=stage==="rig" ? !["select","bind"].includes(b.dataset.voxelTool) : b.dataset.voxelTool==="bind"; });
    $("mirrorVoxels").hidden=stage!=="model";
    if (stage==="rig") tool="select";
    else if (tool==="bind") tool="select";
    document.querySelectorAll("[data-voxel-tool]").forEach(b=>b.classList.toggle("active",b.dataset.voxelTool===tool));
    document.querySelector(".right-panel .panel-section").hidden=stage!=="pose";
    document.querySelectorAll("[data-stage]").forEach(b=>b.classList.toggle("active",b===button));
    updateInstruction(stage==="rig"?"Edita los puntos del esqueleto y vincula bloques a los huesos.":stage==="pose"?"Selecciona un hueso, ajusta su rotación en el panel derecho y guarda la pose en la línea de tiempo.":instructions[tool]);
    await renderViewport(); refresh(); $("centerVolume").click();
  });
  $("drawBone").onclick=()=>{
    drawingBone=true; boneStart=null; $("boneName").value=`hueso_${state.suite.bones.length}`;
    $("boneParent").replaceChildren(new Option("Sin padre", ""));
    state.suite.bones.forEach(b=>$("boneParent").append(new Option(label(b.name),b.name)));
    $("boneParent").value=state.selectedBone;
    updateInstruction("Marca el inicio del nuevo hueso haciendo clic sobre el volumen o el suelo.");
  };
  $("applyBone").onclick=()=>{ const bone=activeBone(); commit({action:"update_bone",bone:bone.name,new_name:$("boneName").value,parent:$("boneParent").value,joint:["X","Y","Z"].map(a=>Number($("joint"+a).value)),tail:["X","Y","Z"].map(a=>Number($("tail"+a).value))}); };
  $("deleteBone").onclick=()=>{ const bone=activeBone(); if (!bone.parent) { updateInstruction("La raíz se conserva. Selecciona un hueso con padre para transferir sus bloques y eliminarlo."); return; } commit({action:"delete_bone",bone:bone.name,target:bone.parent}); };
  $("applyBinding").onclick=()=>commit({action:"assign",bone:state.selectedBone,selection:[...selection.values()]});
  $("mirrorVoxels").onclick=()=>commit({bone:state.selectedBone,operations:[{type:"mirror",axis:"x"}]});
  $("addVoxelColor").onclick=()=>commit({action:"color",color:$("newVoxelColor").value}).then(()=>{state.selectedColor=state.suite.palette.at(-1).voxel_value;renderPalette();});
  $("isolatePart").onchange=draw;
  $("centerVolume").onclick=()=>{ const voxels=state.suite.bones.flatMap(b=>b.voxels); if (voxels.length) { const min=[0,1,2].map(i=>Math.min(...voxels.map(v=>v[i]))),max=[0,1,2].map(i=>Math.max(...voxels.map(v=>v[i]))); center=min.map((v,i)=>(v+max[i])/2); zoom=Math.max(4,Math.min(24,(canvas.height-50)/Math.max(...max.map((v,i)=>v-min[i]+1)))); } else { center=[0,0,0]; zoom=20; } draw(); };
  $("blankVoxel").onclick=()=>{ if (confirm("¿Crear un modelo vacío? Guarda antes el proyecto si quieres conservarlo. También puedes deshacer esta acción.")) commit({action:"new"}).then(()=>{center=[0,0,0];draw();}); };
  window.VoxelWorkbench={refresh,label,hasChanges:()=>dirty,getStage:()=>stage,changed:()=>{dirty=true;$("voxelSaveState").textContent="Cambios sin descargar";},saved:()=>{dirty=false;$("voxelSaveState").textContent="Proyecto descargado";},isModeling:()=>stage!=="pose",activate:name=>document.querySelector(`[data-stage="${name}"]`)?.click()};
  new ResizeObserver(draw).observe(canvas);
  document.querySelector(".right-panel .panel-section").hidden=true;
  document.querySelector(".timeline").hidden=true;
  controls.dataset.stage="model";
  updateInstruction();
  if (state.suite) refresh();
})();
