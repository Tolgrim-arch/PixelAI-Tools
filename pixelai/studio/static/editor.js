/* Raster and stacking document workspace. Source JSON remains editable. */
(() => {
  const host = document.createElement("main");
  host.className = "editor-workspace";
  host.hidden = true;
  host.innerHTML = `
    <aside class="panel"><section class="panel-section">
      <h3>Document</h3>
      <label class="field">Open PNG / JSON<input id="documentFile" type="file" accept=".png,.json"></label>
      <button id="newDocument" class="btn-sm">New 32 × 32</button>
      <button id="saveDocument" class="btn-sm">Save project</button>
      <h3>Tools</h3><div id="rasterTools" class="tool-grid">
        <button class="btn-sm active" data-tool="pencil">Pencil (B)</button>
        <button class="btn-sm" data-tool="eraser">Eraser (E)</button>
        <button class="btn-sm" data-tool="picker">Picker (I)</button>
      </div>
      <label class="field">Color<input id="paintColor" type="color" value="#e7b465"></label>
      <button id="undoEdit" class="btn-sm">Undo</button><button id="redoEdit" class="btn-sm">Redo</button>
      <h3>Layers</h3><div id="rasterLayers"></div>
      <button id="addLayer" class="btn-sm">Add layer</button>
      <label class="field">Zoom<input id="rasterZoom" type="range" min="1" max="16" value="8"></label>
      <label class="field"><input id="onionSkin" type="checkbox"> Onion skin</label>
    </section></aside>
    <section class="editor-center"><div class="editor-stage"><canvas id="rasterCanvas" width="32" height="32"></canvas></div>
      <div class="editor-transport"><button id="rasterPlay" class="btn-sm">Play</button>
      <button id="duplicateFrame" class="btn-sm">Duplicate frame</button>
      <button id="moveFrame" class="btn-sm">Move frame left</button>
      <label>Duration (ms) <input id="frameDuration" type="number" min="20" max="5000" value="100"></label></div>
      <div id="rasterFrames" class="timeline-track"></div>
    </section>
    <aside class="panel"><section class="panel-section">
      <h3>PixelAI source / operations</h3>
      <label class="field">Operation<select id="operationKind"></select></label>
      <p id="operationSummary"></p><div id="operationFields"></div>
      <button id="insertOperation" class="btn-sm">Add operation to source</button>
      <label class="field">Source JSON<textarea id="sourceSpec" spellcheck="false" rows="16" aria-label="PixelAI source JSON"></textarea></label>
      <button id="previewSource" class="btn-sm">Preview source</button>
      <button id="applySource" class="btn-sm primary">Apply preview</button>
      <h3>Stack preview</h3>
      <label class="field">Articulated rig manifest path<input id="stackManifest" placeholder="Optional local rig.json"></label>
      <label class="field">Part angles (JSON)<input id="stackPartAngles" value="{}"></label>
      <label class="field">Slice count<input id="stackSlices" type="number" min="1" value="8"></label>
      <label class="field">Edit slice (0-based)<input id="stackSlice" type="number" min="0" value="0"></label>
      <label class="field">Yaw<input id="stackYaw" type="range" min="-180" max="180" value="35"></label>
      <label class="field">Slice spacing<input id="stackSpacing" type="number" min="0" max="8" step="0.25" value="1"></label>
      <label class="field">Camera squash<input id="stackSquash" type="number" min="0.15" max="1" step="0.05" value="0.5"></label>
      <label class="field">Turntable frames<input id="stackFrames" type="number" min="1" max="64" value="8"></label>
      <button id="previewStack" class="btn-sm">Render stack</button>
      <img id="operationPreview" alt="Operation preview" hidden>
      <h3>Export</h3><label class="field">Output path<input id="rasterExportPath" value="output/studio.png"></label>
      <div class="export-btns"><button class="btn-sm" data-export="png">PNG</button><button class="btn-sm" data-export="gif">GIF</button><button class="btn-sm" data-export="sheet">Sheet</button></div>
    </section></aside>`;
  document.querySelector(".timeline").before(host);
  const el = id => document.getElementById(id);
  const canvas = el("rasterCanvas"), context = canvas.getContext("2d");
  let mode = "voxel", tool = "pencil", frame = 0, layer = 0, painting = false, playing = false;
  let documentState = blank(), undo = [], redo = [], previewImages = [], request = 0;
  function blank() { return {format: "pixelai-studio-1", width: 32, height: 32, duration: 100, frames: [{layers: [{name: "Layer 1", visible: true, pixels: Array(4096).fill(0)}]}]}; }
  const copy = value => structuredClone(value);
  function remember() { undo.push(copy(documentState)); if (undo.length > 60) undo.shift(); redo = []; }
  function composite(index) {
    const out = document.createElement("canvas"); out.width = documentState.width; out.height = documentState.height;
    const ctx = out.getContext("2d");
    for (const item of documentState.frames[index].layers) {
      if (!item.visible) continue;
      const temp = document.createElement("canvas"); temp.width = out.width; temp.height = out.height;
      temp.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(item.pixels), out.width, out.height), 0, 0);
      ctx.drawImage(temp, 0, 0);
    }
    return out;
  }
  function draw() {
    canvas.width = documentState.width; canvas.height = documentState.height;
    const slices = Number(el("stackSlices").value);
    const slicing = mode === "stack" && slices > 0 && documentState.width % slices === 0;
    if (slicing) canvas.width = documentState.width / slices;
    canvas.style.width = `${canvas.width * Number(el("rasterZoom").value)}px`;
    canvas.style.height = `${canvas.height * Number(el("rasterZoom").value)}px`;
    if (el("onionSkin").checked && frame > 0 && mode !== "stack") { context.globalAlpha = .25; context.drawImage(composite(frame - 1), 0, 0); }
    context.globalAlpha = 1;
    const slice = Math.max(0, Math.min(slices - 1, Number(el("stackSlice").value) || 0));
    if (slicing) context.drawImage(composite(frame), slice * canvas.width, 0, canvas.width, canvas.height, 0, 0, canvas.width, canvas.height);
    else context.drawImage(composite(frame), 0, 0);
    el("frameDuration").value = documentState.frames[frame].duration || documentState.duration;
    el("rasterLayers").replaceChildren();
    documentState.frames[frame].layers.forEach((item, index) => {
      const row = document.createElement("div"); row.className = "layer-row";
      const check = document.createElement("input"); check.type = "checkbox"; check.checked = item.visible; check.setAttribute("aria-label", `Show ${item.name}`);
      check.onchange = () => { remember(); item.visible = check.checked; draw(); };
      const button = document.createElement("button"); button.className = "btn-sm" + (layer === index ? " active" : ""); button.textContent = item.name;
      button.onclick = () => { layer = index; draw(); }; row.append(check, button); el("rasterLayers").append(row);
    });
    el("rasterFrames").replaceChildren();
    documentState.frames.forEach((_, index) => { const button = document.createElement("button"); button.className = "frame-cell" + (index === frame ? " active" : ""); button.textContent = index + 1; button.onclick = () => { frame = index; layer = 0; draw(); }; el("rasterFrames").append(button); });
  }
  function paint(event, refresh = true) {
    const rect = canvas.getBoundingClientRect();
    const x = Math.floor((event.clientX - rect.left) * canvas.width / rect.width), y = Math.floor((event.clientY - rect.top) * canvas.height / rect.height);
    if (x < 0 || y < 0 || x >= canvas.width || y >= canvas.height) return;
    const slices = Number(el("stackSlices").value);
    const slice = Math.max(0, Math.min(slices - 1, Number(el("stackSlice").value) || 0));
    const sourceX = x + (mode === "stack" && canvas.width !== documentState.width ? slice * canvas.width : 0);
    const pixels = documentState.frames[frame].layers[layer].pixels, offset = (y * documentState.width + sourceX) * 4;
    if (tool === "picker") { const rgba = composite(frame).getContext("2d").getImageData(sourceX, y, 1, 1).data; el("paintColor").value = "#" + [...rgba].slice(0, 3).map(v => v.toString(16).padStart(2, "0")).join(""); return; }
    const color = el("paintColor").value;
    const rgba = tool === "eraser" ? [0, 0, 0, 0] : [parseInt(color.slice(1, 3), 16), parseInt(color.slice(3, 5), 16), parseInt(color.slice(5, 7), 16), 255];
    pixels.splice(offset, 4, ...rgba); if (refresh) draw();
  }
  let lastPointer = null;
  canvas.onpointerdown = event => {
    if (tool !== "picker") remember();
    painting = true;
    lastPointer = [event.clientX, event.clientY];
    canvas.setPointerCapture(event.pointerId);
    paint(event);
  };
  canvas.onpointermove = event => {
    if (!painting) return;
    const dx = event.clientX - lastPointer[0], dy = event.clientY - lastPointer[1];
    const steps = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy))));
    for (let step = 1; step <= steps; step++) paint({clientX: lastPointer[0] + dx * step / steps, clientY: lastPointer[1] + dy * step / steps}, false);
    draw();
    lastPointer = [event.clientX, event.clientY];
  };
  canvas.onpointerup = canvas.onpointercancel = () => { painting = false; lastPointer = null; };
  function guarded(fn) { return async (...args) => { try { await fn(...args); } catch (error) { toast(error.message); } }; }
  document.querySelectorAll("[data-mode]").forEach(button => button.onclick = () => {
    mode = button.dataset.mode; host.hidden = mode === "voxel"; el("voxelWorkspace").hidden = mode !== "voxel";
    document.querySelector(".cam-presets").hidden = mode !== "voxel";
    document.querySelector(".badge").textContent = mode === "voxel" ? "Voxel · Skeleton" : mode === "stack" ? "Sprite stacking" : "Pixel art 2D";
    document.querySelector(".timeline").hidden = mode !== "voxel";
    if (state.playing) el("btnPlay").click(); playing = false;
    document.querySelectorAll("[data-mode]").forEach(b => b.classList.toggle("active", b === button)); draw();
  });
  document.querySelectorAll("[data-tool]").forEach(button => button.onclick = () => { tool = button.dataset.tool; document.querySelectorAll("[data-tool]").forEach(b => b.classList.toggle("active", b === button)); });
  el("undoEdit").onclick = () => { if (undo.length) { redo.push(copy(documentState)); documentState = undo.pop(); frame = Math.min(frame, documentState.frames.length - 1); layer = 0; draw(); } };
  el("redoEdit").onclick = () => { if (redo.length) { undo.push(copy(documentState)); documentState = redo.pop(); frame = Math.min(frame, documentState.frames.length - 1); layer = 0; draw(); } };
  el("newDocument").onclick = () => { remember(); documentState = blank(); frame = layer = 0; draw(); };
  el("addLayer").onclick = () => { remember(); const count = documentState.frames[frame].layers.length; documentState.frames.forEach(f => f.layers.push({name: `Layer ${count + 1}`, visible: true, pixels: Array(documentState.width * documentState.height * 4).fill(0)})); layer = count; draw(); };
  el("duplicateFrame").onclick = () => { remember(); documentState.frames.splice(frame + 1, 0, copy(documentState.frames[frame])); frame++; draw(); };
  el("moveFrame").onclick = () => { if (frame) { remember(); const frames = documentState.frames; [frames[frame - 1], frames[frame]] = [frames[frame], frames[frame - 1]]; frame--; draw(); } };
  el("frameDuration").onchange = () => { remember(); documentState.frames[frame].duration = Math.max(20, Math.min(5000, Number(el("frameDuration").value) || 100)); draw(); };
  el("rasterZoom").oninput = el("onionSkin").onchange = draw;
  el("stackSlices").onchange = el("stackSlice").onchange = draw;
  el("rasterPlay").onclick = () => { playing = !playing; el("rasterPlay").textContent = playing ? "Pause" : "Play"; const tick = () => { if (!playing) return; frame = (frame + 1) % documentState.frames.length; draw(); setTimeout(tick, documentState.frames[frame].duration || documentState.duration); }; if (playing) setTimeout(tick, documentState.frames[frame].duration || documentState.duration); };
  async function loadImages(images) {
    const loaded = await Promise.all(images.map(async src => { const img = new Image(); img.src = src; await img.decode(); const c = document.createElement("canvas"); c.width = img.width; c.height = img.height; c.getContext("2d").drawImage(img, 0, 0); return c; }));
    const width = loaded[0].width, height = loaded[0].height;
    if (!loaded.every(c => c.width === width && c.height === height)) throw new Error("Frame dimensions must match");
    remember(); documentState = {format: "pixelai-studio-1", width, height, duration: 100, frames: loaded.map(c => ({layers: [{name: "Image", visible: true, pixels: Array.from(c.getContext("2d").getImageData(0, 0, width, height).data)}]}))}; frame = layer = 0; draw();
  }
  el("documentFile").onchange = guarded(async event => {
    const file = event.target.files[0]; if (!file) return;
    if (file.name.toLowerCase().endsWith(".png")) { const url = URL.createObjectURL(file); try { await loadImages([url]); } finally { URL.revokeObjectURL(url); } return; }
    const value = JSON.parse(await file.text());
    if (value.format === "pixelai-studio-1") { if (!value.frames?.length || value.width < 1 || value.height < 1 || value.frames.some(f => !f.layers?.length || f.layers.some(l => l.pixels.length !== value.width * value.height * 4))) throw new Error("Invalid Studio project"); remember(); documentState = value; el("sourceSpec").value = value.source || el("sourceSpec").value; frame = layer = 0; draw(); }
    else { el("sourceSpec").value = JSON.stringify(value, null, 2); el("previewSource").click(); }
  });
  const settings = ["stackSlices", "stackSlice", "stackYaw", "stackSpacing", "stackSquash", "stackFrames", "stackManifest", "stackPartAngles"];
  el("saveDocument").onclick = () => {
    const stack = Object.fromEntries(settings.map(id => [id, el(id).value]));
    const project = {...documentState, source: el("sourceSpec").value, mode, stack};
    const blob = new Blob([JSON.stringify(project, null, 2)], {type: "application/json"});
    const url = URL.createObjectURL(blob), link = document.createElement("a");
    link.href = url; link.download = "pixelai-studio.json"; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  el("documentFile").addEventListener("change", guarded(async event => {
    const file = event.target.files[0]; if (!file?.name.endsWith(".json")) return;
    const project = JSON.parse(await file.text());
    if (project.format !== "pixelai-studio-1") return;
    for (const id of settings) if (project.stack?.[id] !== undefined) el(id).value = project.stack[id];
    if (["raster", "stack"].includes(project.mode)) document.querySelector(`[data-mode="${project.mode}"]`).click();
    draw();
  }));
  el("previewSource").onclick = guarded(async () => { const id = ++request; const result = await api("/api/document/preview", {spec: JSON.parse(el("sourceSpec").value)}); if (id !== request) return; previewImages = result.images; el("operationPreview").src = result.images[0]; el("operationPreview").hidden = false; toast(`${result.images.length} frame(s) rendered`); });
  el("applySource").onclick = guarded(async () => { if (!previewImages.length) throw new Error("Preview source first"); await loadImages(previewImages); });
  async function stackPreview() {
    return api("/api/document/preview", {mode: "stack", manifest: el("stackManifest").value.trim(), part_angles: JSON.parse(el("stackPartAngles").value), image: composite(frame).toDataURL(), slices: Number(el("stackSlices").value), yaw: Number(el("stackYaw").value), spacing: Number(el("stackSpacing").value), squash: Number(el("stackSquash").value), frames: Number(el("stackFrames").value)});
  }
  el("previewStack").onclick = guarded(async () => { const result = await stackPreview(); el("operationPreview").src = result.images[0]; el("operationPreview").hidden = false; toast(`${result.images.length} stack views rendered`); });
  document.querySelectorAll("[data-export]").forEach(button => button.onclick = guarded(async () => {
    const images = mode === "stack" ? (await stackPreview()).images : documentState.frames.map((_, i) => composite(i).toDataURL());
    const durations = mode === "stack" ? images.map(() => documentState.duration) : documentState.frames.map(item => item.duration || documentState.duration);
    const result = await api("/api/document/export", {kind: button.dataset.export, path: el("rasterExportPath").value, images, frame: mode === "stack" ? 0 : frame, duration: documentState.duration, durations});
    toast(`Exported ${result.exported}`);
  }));
  document.addEventListener("keydown", event => { if (mode === "voxel" || /INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) return; if (event.ctrlKey && event.key === "z") { event.preventDefault(); el(event.shiftKey ? "redoEdit" : "undoEdit").click(); } const tools = {b: "pencil", e: "eraser", i: "picker"}; if (tools[event.key]) document.querySelector(`[data-tool="${tools[event.key]}"]`).click(); });
  el("sourceSpec").value = JSON.stringify({width: 32, height: 32, palette: "cozy24", ops: []}, null, 2);
  let operations = {};
  function operationForm() {
    const entry = operations[el("operationKind").value];
    el("operationSummary").textContent = entry.summary;
    el("operationFields").replaceChildren();
    const optional = document.createElement("details"); optional.className = "optional-fields";
    const summary = document.createElement("summary"); summary.textContent = "Additional parameters"; optional.append(summary);
    const fields = {...(entry.example || {})};
    for (const key of [...(entry.required || []), ...(entry.optional || [])]) {
      if (!(key in fields)) fields[key] = "";
    }
    for (const [key, value] of Object.entries(fields)) {
      if (key === "op") continue;
      const label = document.createElement("label"); label.className = "field"; label.textContent = key;
      const input = document.createElement("input"); input.dataset.parameter = key;
      input.value = typeof value === "string" ? value : JSON.stringify(value);
      input.dataset.valueType = typeof value; input.dataset.optional = String(!(key in (entry.example || {}))); label.append(input);
      if (input.dataset.optional === "true") optional.append(label); else el("operationFields").append(label);
    }
    if (optional.children.length > 1) el("operationFields").append(optional);
  }
  el("operationKind").onchange = operationForm;
  el("insertOperation").onclick = guarded(async () => {
    const source = JSON.parse(el("sourceSpec").value), op = {op: el("operationKind").value};
    el("operationFields").querySelectorAll("input").forEach(input => {
      if (input.dataset.optional === "true" && input.value === "") return;
      let value = input.value;
      if (input.dataset.valueType !== "string" || input.dataset.optional === "true") { try { value = JSON.parse(input.value); } catch { value = input.value; } }
      op[input.dataset.parameter] = value;
    });
    const post = op.op.startsWith("post/"); op.op = op.op.replace(/^post\//, "");
    const target = post ? "post" : "ops"; source[target] = [...(source[target] || []), op]; el("sourceSpec").value = JSON.stringify(source, null, 2); el("previewSource").click();
  });
  api("/api/document/operations").then(result => {
    operations = result.operations;
    for (const name of Object.keys(operations).sort()) { const option = document.createElement("option"); option.value = option.textContent = name; el("operationKind").append(option); }
    operationForm();
  }).catch(error => toast(error.message));
  api("/api/project").then(async project => {
    if (project.file_path && project.spec?.ops) {
      document.querySelector('[data-mode="raster"]').click();
      el("sourceSpec").value = JSON.stringify(project.spec, null, 2);
      const result = await api("/api/document/preview", {spec: project.spec});
      await loadImages(result.images);
    }
  }).catch(error => toast(error.message));
  draw();
})();
