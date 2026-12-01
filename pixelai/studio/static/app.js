/* PixelAI Voxel Skeleton Suite — Interactive Frontend */

const state = {
  suite: null,
  library: null,
  activeTab: "bodies",
  selectedBone: "arm_r",
  selectedColor: 1,
  currentFrame: 0,
  poseOverrides: {},
  playing: false,
  playTimer: null,
  yaw: 35,
  elev: 18,
  scale: 5,
  showOverlay: false,
};

const $ = (id) => document.getElementById(id);

function toast(msg) {
  $("statusToast").textContent = msg;
  $("statusToast").title = msg;
}

async function api(path, body = null) {
  const opts = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : { method: "GET" };
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "API error");
  return data;
}

async function init() {
  state.library = await api("/api/suite/library");
  state.suite = await api("/api/suite/state");
  if (state.suite.palette.length > 1) {
    state.selectedColor = state.suite.palette[1].voxel_value;
  }
  bindEvents();
  renderAllUI();
  await renderViewport();
  toast("Loaded " + state.suite.skeleton_name);
}

function renderAllUI() {
  if (!state.suite.bones.some(b=>b.name===state.selectedBone)) state.selectedBone=state.suite.bones[0]?.name;
  if (state.suite.voxel_colors && !state.suite.voxel_colors[state.selectedColor]) state.selectedColor=state.suite.palette[0]?.voxel_value || 1;
  $("selectedBoneLabel").textContent = window.VoxelWorkbench?.label(state.selectedBone) || state.selectedBone;
  renderBoneTree();
  renderLibrary();
  renderPalette();
  renderTimeline();
  $("clipFps").value = state.suite.clip.fps;
  window.VoxelWorkbench?.refresh();
}

function renderBoneTree() {
  const el = $("boneTree");
  el.innerHTML = "";
  const depthMap = {};
  for (const b of state.suite.bones) {
    depthMap[b.name] = b.parent ? (depthMap[b.parent] || 0) + 1 : 0;
    const row = document.createElement("div");
    row.className = "bone-item" + (b.name === state.selectedBone ? " selected" : "");
    row.style.paddingLeft = `${8 + Math.min(depthMap[b.name], 2) * 6}px`;
    const text = document.createElement("span");
    text.textContent = window.VoxelWorkbench?.label(b.name) || b.name;
    const count = document.createElement("span"); count.className = "bone-meta"; count.textContent = b.voxel_count;
    row.replaceChildren(text, count);
    row.setAttribute("role", "button"); row.tabIndex = 0;
    row.onkeydown = event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); selectBone(b.name); } };
    row.onclick = () => selectBone(b.name);
    el.appendChild(row);
  }
}

function selectBone(name) {
  state.selectedBone = name;
  $("selectedBoneLabel").textContent = window.VoxelWorkbench?.label(name) || name;
  renderBoneTree();
  syncSlidersFromCurrentPose();
  renderViewport().catch(error => toast(error.message));
}

function renderLibrary() {
  const el = $("libraryList");
  el.innerHTML = "";
  const items = state.library[state.activeTab] || [];
  const equippedNames = new Set(Object.values(state.suite.attached_items || {}).map((x) => x.name));
  state.suite.bones.filter(b=>b.part_group?.startsWith("item:")).forEach(b=>equippedNames.add(b.part_group.slice(5)));

  for (const entry of items) {
    const card = document.createElement("div");
    const isEq = state.activeTab === "items" && equippedNames.has(entry.name);
    card.className = "lib-card" + (isEq ? " equipped" : "");
    const libraryNames = {organic_adventurer:"Aventurero",organic_knight:"Caballero",organic_mage:"Mago",walk:"Caminar",idle:"Reposo",run:"Correr",attack_slash:"Ataque",sword:"Espada",shield:"Escudo",axe:"Hacha",staff:"Bastón"};
    const btnLabel = state.activeTab === "items" ? (isEq ? "Quitar" : "Añadir y editar") : state.activeTab === "bodies" ? "Cargar personaje" : "Aplicar animación";
    const title = document.createElement("span"); title.className = "lib-name"; title.textContent = libraryNames[entry.name] || entry.name.replaceAll("_"," ");
    const action = document.createElement("button"); action.className = "btn-xs " + (isEq ? "danger" : "primary"); action.textContent = btnLabel;
    card.replaceChildren(title, action);
    card.querySelector("button").onclick = async () => {
      if (state.activeTab === "bodies") {
        if (window.VoxelWorkbench?.hasChanges() && !confirm("Hay cambios sin descargar. ¿Quieres reemplazar el personaje? Puedes cancelar y descargar el proyecto primero.")) return;
        state.suite = await api("/api/suite/load-body", { name: entry.name });
        state.poseOverrides = {};
        toast("Body loaded: " + entry.name);
      } else if (state.activeTab === "items") {
        if (isEq) state.suite = await api("/api/suite/workbench", {action:"remove_item",item:entry.name});
        else {
          await api("/api/suite/equip-item", {name:entry.name});
          state.suite = await api("/api/suite/workbench", {action:"convert_items"});
        }
        toast((isEq ? "Unequipped: " : "Equipped: ") + entry.name);
      } else if (state.activeTab === "animations") {
        state.suite = await api("/api/suite/load-anim", { name: entry.name });
        state.currentFrame = 0;
        state.poseOverrides = {};
        toast("Animation loaded: " + entry.name);
        window.VoxelWorkbench?.activate("pose");
      }
      renderAllUI();
      await renderViewport();
    };
    el.appendChild(card);
  }
}

function renderPalette() {
  const el = $("paletteSwatches");
  el.innerHTML = "";
  for (const sw of state.suite.palette) {
    const d = document.createElement("div");
    d.className = "swatch" + (Math.floor((sw.voxel_value - 1) / 16) === Math.floor((state.selectedColor - 1) / 16) ? " active" : "");
    d.style.background = sw.hex;
    d.title = sw.name;
    d.setAttribute("role", "button"); d.setAttribute("aria-label", "Color " + sw.name); d.tabIndex = 0;
    d.onclick = () => {
      state.selectedColor = sw.voxel_value;
      renderPalette();
    };
    d.onkeydown = event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); d.click(); } };
    el.appendChild(d);
  }
}

function renderTimeline() {
  const track = $("timelineTrack");
  track.innerHTML = "";
  const count = state.suite.clip.frame_count;
  const kfFrames = new Set((state.suite.clip.keyframes || []).map((k) => k.frame));
  $("frameIndicator").textContent = `Fotograma ${state.currentFrame + 1} de ${count}`;

  for (let i = 0; i < count; i++) {
    const cell = document.createElement("div");
    cell.className = "frame-cell" + (i === state.currentFrame ? " active" : "");
    cell.innerHTML = `<span>${i + 1}</span><span class="kf-dot">${kfFrames.has(i) ? "◆" : "·"}</span>`;
    cell.title = kfFrames.has(i) ? "Pose guardada en este fotograma" : "Fotograma interpolado. Puedes guardar una nueva pose.";
    cell.onclick = async () => {
      state.currentFrame = i;
      state.poseOverrides = {};
      renderTimeline();
      await renderViewport();
    };
    track.appendChild(cell);
  }
}

let lastRenderedPose = {};
let renderSequence = 0;

function syncSlidersFromCurrentPose() {
  const p = state.poseOverrides[state.selectedBone] || lastRenderedPose[state.selectedBone] || {};
  const setS = (id, val, suffix = "") => {
    $(id).value = val || 0;
    $(id + "Val").textContent = (val || 0) + suffix;
  };
  setS("rotX", Math.round(p.rx || 0), "°");
  setS("rotY", Math.round(p.ry || 0), "°");
  setS("rotZ", Math.round(p.rz || 0), "°");
  setS("posX", p.tx || 0);
  setS("posY", p.ty || 0);
  setS("posZ", p.tz || 0);
}

async function renderViewport() {
  const sequence = ++renderSequence;
  const res = await api("/api/suite/render-frame", {
    frame: state.currentFrame,
    yaw: state.yaw,
    elev: state.elev,
    scale: state.scale,
    width: 48,
    height: 48,
    pose_overrides: state.poseOverrides,
    rest_pose: window.VoxelWorkbench?.isModeling() || false,
  });
  if (sequence !== renderSequence) return;
  $("renderImg").src = res.image;
  lastRenderedPose = res.pose || {};
  syncSlidersFromCurrentPose();
  drawSkeletonOverlay(res.overlay || [], res.width, res.height);
  window.VoxelWorkbench?.refresh(res.transforms);
}

function drawSkeletonOverlay(bones, w, h) {
  const svg = $("skeletonOverlay");
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.innerHTML = "";
  if (!state.showOverlay) return;

  for (const b of bones) {
    const isSel = b.name === state.selectedBone;
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", b.x0);
    line.setAttribute("y1", b.y0);
    line.setAttribute("x2", b.x1);
    line.setAttribute("y2", b.y1);
    line.setAttribute("stroke", isSel ? "#ffb84d" : "#4f9cff");
    line.setAttribute("stroke-width", isSel ? "2.5" : "1.5");
    line.setAttribute("stroke-opacity", "0.85");
    svg.appendChild(line);

    const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    dot.setAttribute("cx", b.x0);
    dot.setAttribute("cy", b.y0);
    dot.setAttribute("r", isSel ? "4.5" : "3");
    dot.setAttribute("fill", isSel ? "#ffb84d" : "#ffffff");
    dot.setAttribute("stroke", "#15171e");
    dot.setAttribute("stroke-width", "1.2");
    dot.setAttribute("class", "joint-dot");
    dot.onclick = () => {
      selectBone(b.name);
      drawSkeletonOverlay(bones, w, h);
    };
    svg.appendChild(dot);
  }
}

function bindEvents() {
  $("closeDiagnostics").onclick = () => $("diagnosticsDialog").close();
  $("studioDiagnostics").onclick = async () => {
    const result = await api("/api/diagnostics");
    $("doctorResults").textContent = result.doctor.checks.map(check => `${check.ok ? "OK" : "FAIL"} ${check.name}: ${check.detail}`).join("\n");
    $("diagnosticCommand").replaceChildren();
    for (const name of Object.keys(result.commands)) { const option = document.createElement("option"); option.value = option.textContent = name; $("diagnosticCommand").append(option); }
    $("diagnosticCommand").onchange = () => { $("commandHelp").textContent = result.commands[$("diagnosticCommand").value]; };
    $("diagnosticCommand").onchange(); $("diagnosticsDialog").showModal();
  };
  for (const [id, redo] of [["undoVoxel", false], ["redoVoxel", true]]) {
    $(id).onclick = async () => { state.suite = await api("/api/suite/undo", {redo}); state.poseOverrides = {}; renderAllUI(); await renderViewport(); window.VoxelWorkbench?.changed(); };
  }
  $("saveVoxelProject").onclick = async () => {
    const project = await api("/api/suite/project", {});
    project.view = {frame:state.currentFrame,pose:state.poseOverrides,yaw:state.yaw,elev:state.elev,scale:state.scale,stage:window.VoxelWorkbench?.getStage() || "model"};
    StudioUI.saveJSON(project, "skeleton-project.json");
    window.VoxelWorkbench?.saved();
  };
  $("openVoxelProject").onchange = async event => {
    try {
      const file = event.target.files[0]; if (!file) return;
      const project = JSON.parse(await file.text());
      if (window.VoxelWorkbench?.hasChanges() && !confirm("¿Abrir este proyecto y reemplazar los cambios actuales? Descarga primero el proyecto actual si quieres conservarlo.")) return;
      state.suite = project.skeleton ? await api("/api/suite/project", {project}) : await api("/api/suite/workbench", {action:"import",document:project});
      if (Object.keys(state.suite.attached_items).length) state.suite=await api("/api/suite/workbench", {action:"convert_items"});
      state.poseOverrides = project.view?.pose || {};
      state.currentFrame = Math.max(0,Math.min(state.suite.clip.frame_count-1,project.view?.frame || 0));
      for (const key of ["yaw","elev","scale"]) if (Number.isFinite(project.view?.[key])) state[key]=project.view[key];
      window.VoxelWorkbench?.activate(project.view?.stage || "model");
      renderAllUI(); await renderViewport(); window.VoxelWorkbench?.saved();
    } catch(error) { toast(error.message); }
  };
  window.addEventListener("unhandledrejection", event => { toast(event.reason?.message || "Operation failed"); });
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll(".tab").forEach((x) => x.classList.remove("active"));
      btn.classList.add("active");
      state.activeTab = btn.dataset.tab;
      renderLibrary();
    };
  });

  document.querySelectorAll("[data-cam]").forEach((btn) => {
    btn.onclick = async () => {
      document.querySelectorAll("[data-cam]").forEach((x) => x.classList.remove("active"));
      btn.classList.add("active");
      const [y, e] = btn.dataset.cam.split(",").map(Number);
      state.yaw = y;
      state.elev = e;
      $("camYaw").value = y;
      $("camYawVal").textContent = y + "°";
      $("camElev").value = e;
      $("camElevVal").textContent = e + "°";
      await renderViewport();
    };
  });

  $("toggleOverlay").onchange = async (e) => {
    state.showOverlay = e.target.checked;
    await renderViewport();
  };

  $("camYaw").oninput = async (e) => {
    state.yaw = Number(e.target.value);
    $("camYawVal").textContent = state.yaw + "°";
    await renderViewport();
  };
  $("camElev").oninput = async (e) => {
    state.elev = Number(e.target.value);
    $("camElevVal").textContent = state.elev + "°";
    await renderViewport();
  };
  $("camScale").oninput = async (e) => {
    state.scale = Number(e.target.value);
    $("camScaleVal").textContent = state.scale + "x";
    await renderViewport();
  };

  const onBoneSlider = async () => {
    const pose = {
      rx: Number($("rotX").value),
      ry: Number($("rotY").value),
      rz: Number($("rotZ").value),
      tx: Number($("posX").value),
      ty: Number($("posY").value),
      tz: Number($("posZ").value),
    };
    state.poseOverrides[state.selectedBone] = pose;
    window.VoxelWorkbench?.changed();
    await renderViewport();
  };
  ["rotX", "rotY", "rotZ", "posX", "posY", "posZ"].forEach((id) => {
    $(id).oninput = onBoneSlider;
  });

  $("btnResetBone").onclick = async () => {
    state.poseOverrides[state.selectedBone] = { rx: 0, ry: 0, rz: 0, tx: 0, ty: 0, tz: 0 };
    await renderViewport();
  };

  $("btnVoxAdd").onclick = async () => {
    await api("/api/suite/edit-voxel", {
      bone: state.selectedBone,
      x: Number($("voxX").value),
      y: Number($("voxY").value),
      z: Number($("voxZ").value),
      action: "add",
      color: state.selectedColor,
    });
    state.suite = await api("/api/suite/state");
    renderBoneTree();
    await renderViewport();
    toast("Added voxel to " + state.selectedBone);
  };

  $("btnVoxErase").onclick = async () => {
    await api("/api/suite/edit-voxel", {
      bone: state.selectedBone,
      x: Number($("voxX").value),
      y: Number($("voxY").value),
      z: Number($("voxZ").value),
      action: "erase",
    });
    state.suite = await api("/api/suite/state");
    renderBoneTree();
    await renderViewport();
    toast("Erased voxel from " + state.selectedBone);
  };

  $("btnSetKey").onclick = async () => {
    const merged = { ...lastRenderedPose, ...state.poseOverrides };
    const res = await api("/api/suite/keyframe", {
      frame: state.currentFrame,
      action: "set",
      bones: merged,
      fps: Number($("clipFps").value),
    });
    state.suite.clip = res.clip;
    state.poseOverrides = {};
    renderTimeline();
    toast("Saved keyframe at frame " + state.currentFrame);
    window.VoxelWorkbench?.changed();
  };

  $("btnDelKey").onclick = async () => {
    const res = await api("/api/suite/keyframe", {
      frame: state.currentFrame,
      action: "delete",
    });
    state.suite.clip = res.clip;
    renderTimeline();
    await renderViewport();
    toast("Deleted keyframe at frame " + state.currentFrame);
  };

  $("btnPlay").onclick = () => {
    state.playing = !state.playing;
    $("btnPlay").textContent = state.playing ? "Pausar" : "Reproducir";
    if (state.playing) {
      const fps = Math.max(1, Number($("clipFps").value) || 8);
      const tick = async () => {
        if (!state.playing) return;
        state.currentFrame = (state.currentFrame + 1) % state.suite.clip.frame_count;
        renderTimeline();
        try { await renderViewport(); } catch (error) { toast(error.message); state.playing = false; $("btnPlay").textContent = "Play"; }
        if (state.playing) state.playTimer = setTimeout(tick, Math.round(1000 / fps));
      };
      state.playTimer = setTimeout(tick, Math.round(1000 / fps));
    } else if (state.playTimer) {
      clearInterval(state.playTimer);
      state.playTimer = null;
    }
  };

  $("btnSaveAsset").onclick = async () => {
    const name = $("saveName").value.trim();
    const kind = $("saveKind").value;
    const res = await api("/api/suite/save-asset", { kind, name });
    state.library = res.library;
    renderLibrary();
    toast("Saved " + kind + " -> " + res.saved);
  };

  const doExport = async (kind) => {
    const res = await api("/api/suite/export", {
      kind,
      frame: state.currentFrame,
      yaw: state.yaw,
      elev: state.elev,
      scale: state.scale,
      pose_overrides: state.poseOverrides,
      rest_pose: window.VoxelWorkbench?.isModeling() || false,
    });
    if (res.download) StudioUI.saveDataURL(res.download, res.filename);
    toast("Archivo exportado: " + res.exported);
  };
  $("btnExportPng").onclick = () => doExport("png");
  $("btnExportSheet").onclick = () => doExport("sheet");
  $("btnExportGif").onclick = () => doExport("gif");
}

init().catch((err) => toast("Error: " + err.message));
