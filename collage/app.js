// Bower Collage: Cut, Arrange, Treat, Export on one canvas.
// Content is drawn in its own pixels (a photo's, or the building render's) through one view
// transform, so pointer maths is the same in every step.
const F = window.BowerFilters;
const $ = s => document.querySelector(s);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k != null)); return e; };
const cv = $("#cv"), ctx = cv.getContext("2d");
const left = $("#left"), right = $("#right"), stage = $("#stage");
const PAPERS = { Warm: [236, 233, 226], White: [246, 245, 241], Newsprint: [229, 226, 214], "Pale green": [225, 232, 216] };
const SHAPES = { "4:5": [4, 5], "1:1": [1, 1], "3:2": [3, 2], "16:9": [16, 9], "As drawn": null };

/* ---------- small helpers ---------- */
let toastT;
function toast(msg, bad) { const t = $("#toast"); t.textContent = msg; t.className = "show" + (bad ? " bad" : ""); clearTimeout(toastT); toastT = setTimeout(() => (t.className = ""), bad ? 4200 : 2600); }
let busyN = 0;
function status(msg, busy) { const s = $("#status"); s.textContent = msg || ""; s.classList.toggle("busy", !!busy); }
async function busy(msg, fn) { busyN++; status(msg, true); try { return await fn(); } finally { if (--busyN === 0) status(""); } }
async function api(path, body, raw) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", body: raw ? body : JSON.stringify(body) });
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).error || m; } catch {} throw new Error(m); }
  return r;
}
const getJSON = p => api(p).then(r => r.json());
const img = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error("could not load " + src)); i.src = src; });
const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "cut";
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
const tip = t => ($("#tip span").textContent = t || "");
function empty(title, text) { const e = $("#empty"); e.classList.toggle("show", !!title); e.innerHTML = title ? `<div><b>${title}</b>${text || ""}</div>` : ""; }
function slider(label, min, max, step, value, fmt, oninput, onchange) {
  const out = el("span", { textContent: fmt(value) });
  const r = el("input", { type: "range", min, max, step, value });
  r.oninput = () => { out.textContent = fmt(+r.value); oninput(+r.value); };
  if (onchange) r.onchange = () => onchange(+r.value);
  return el("div", { className: "row" }, el("label", {}, label, out), r);
}
function seg(options, value, onpick) {
  const s = el("div", { className: "seg" });
  for (const [v, label] of options) {
    const b = el("button", { textContent: label, className: v === value ? "on" : "" });
    b.onclick = () => { s.querySelectorAll("button").forEach(x => x.classList.remove("on")); b.classList.add("on"); onpick(v); };
    s.append(b);
  }
  return s;
}
function toImageData(src, maxLong = Infinity, fill = null) {
  const w0 = src.naturalWidth || src.width, h0 = src.naturalHeight || src.height;
  const s = Math.min(1, maxLong / Math.max(w0, h0)), w = Math.max(1, Math.round(w0 * s)), h = Math.max(1, Math.round(h0 * s));
  const c = new OffscreenCanvas(w, h), x = c.getContext("2d", { willReadFrequently: true });
  if (fill) { x.fillStyle = `rgb(${fill})`; x.fillRect(0, 0, w, h); }
  x.drawImage(src, 0, 0, w, h);
  return x.getImageData(0, 0, w, h);
}
function toCanvas(id) { const c = new OffscreenCanvas(id.width, id.height); c.getContext("2d").putImageData(id, 0, 0); return c; }
// filters work on opaque pictures; a cut-out is laid on paper first and gets its own outline back after
function treatKeepingAlpha(src, rec, paper = [241, 244, 245]) {
  const flat = new ImageData(new Uint8ClampedArray(src.data), src.width, src.height), d = flat.data;
  for (let i = 0; i < d.length; i += 4) { const a = d[i + 3] / 255; for (let k = 0; k < 3; k++) d[i + k] = d[i + k] * a + paper[k] * (1 - a); d[i + 3] = 255; }
  const out = F.applyRecipe(flat, rec);
  if (out.width === src.width && out.height === src.height) for (let i = 3; i < d.length; i += 4) out.data[i] = src.data[i];
  return out;
}

/* ---------- canvas and view ---------- */
let view = { s: 1, ox: 0, oy: 0 }, dpr = 1;
function fit(w, h, pad = 28) {
  const cw = cv.width / dpr, ch = cv.height / dpr;
  const s = Math.min((cw - 2 * pad) / w, (ch - 2 * pad) / h);
  view = { s, ox: (cw - w * s) / 2, oy: (ch - h * s) / 2 };
}
const toContent = e => { const b = cv.getBoundingClientRect(); return [(e.clientX - b.left - view.ox) / view.s, (e.clientY - b.top - view.oy) / view.s]; };
function begin() {
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.setTransform(dpr * view.s, 0, 0, dpr * view.s, dpr * view.ox, dpr * view.oy);
}
new ResizeObserver(() => {
  dpr = devicePixelRatio || 1;
  cv.width = Math.round(stage.clientWidth * dpr); cv.height = Math.round(stage.clientHeight * dpr);
  draw();
}).observe(stage);

/* ---------- shared state ---------- */
const S = {
  step: localStorage.getItem("collage.step") || "arrange",
  photos: [], lib: new Map(), buildings: [], recipes: [],
  R: null, name: "", B: null, sel: -1, armed: null, showMarks: false, hover: null, drag: null,
  hist: [], fut: [],
};

/* ====================================================================================== */
/* 1  CUT                                                                                  */
/* ====================================================================================== */
const K = { photo: null, pimg: null, pos: [], neg: [], crop: null, framing: false, frameDrag: null,
  mode: "depth", tol: 0.12, sky: false, margin: 14, mask: null, share: 0, iou: 0, pending: null, name: "", credit: "", licence: "", filter: "" };

async function loadPhotos() { S.photos = await getJSON("/api/photos"); }
function cutLeft() {
  const search = el("input", { type: "search", placeholder: "Find a photo", value: K.filter, className: "full" });
  const grid = el("div", { className: "grid" });
  const fill = () => {
    grid.replaceChildren();
    let last = null;
    for (const p of S.photos.filter(p => !K.filter || (p.name + p.folder).toLowerCase().includes(K.filter.toLowerCase()))) {
      if (p.folder !== last) { grid.append(el("div", { className: "folder", textContent: p.folder })); last = p.folder; }
      const t = el("button", { className: "tile" + (p.id === K.photo?.id ? " on" : ""), title: p.name + (p.credit ? "\n" + p.credit : "") },
        el("img", { src: `/api/photo/${p.id}?w=240`, loading: "lazy", alt: "" }), el("span", { textContent: p.name }));
      t.onclick = () => openPhoto(p);
      grid.append(t);
    }
    if (!grid.children.length) grid.append(el("p", { className: "hint", textContent: "No photos yet. Drop one on the page, or add one." }));
  };
  search.oninput = () => { K.filter = search.value; fill(); };
  fill();
  const add = el("button", { className: "full", textContent: "Add photos…" });
  add.onclick = () => $("#file").click();
  left.replaceChildren(el("h2", { textContent: "Photos" }), el("div", { className: "stack" }, add, search), el("div", { style: "height:8px" }), grid);
}
async function openPhoto(p) {
  K.photo = p; K.pos = []; K.neg = []; K.crop = null; K.mask = null; K.edge = null; K.share = 0; K.rim = 0; K.framing = false;
  K.credit = p.credit || ""; K.licence = "";
  let n = slug(p.name); K.name = n; for (let i = 2; S.lib.has(K.name); i++) K.name = `${n}-${i}`;
  cutLeft(); cutRight();
  K.pimg = await busy("Opening the photo", () => img(`/api/photo/${p.id}?w=1600`));
  draw();
}
const requestMask = debounce(async () => {
  if (!K.photo || !K.pos.length) { K.mask = null; K.share = 0; K.rim = 0; draw(); cutRight(); return; }
  K.pending?.abort(); const ac = K.pending = new AbortController();
  const slow = setTimeout(() => status("Reading the photo: a few seconds the first time", true), 400);
  try {
    const r = await fetch("/api/cut/preview", { method: "POST", signal: ac.signal, body: JSON.stringify({ photo: K.photo.id, crop: K.crop, pos: K.pos, neg: K.neg, mode: K.mode, tol: K.tol, sky: K.sky }) });
    if (!r.ok) throw new Error((await r.json()).error);
    const bmp = await createImageBitmap(await r.blob());
    K.iou = +r.headers.get("X-Iou"); K.share = +r.headers.get("X-Share");
    // the mask becomes an alpha stencil (255 where the cut is) and a gold line along its edge
    const w = bmp.width, h = bmp.height;
    const c = new OffscreenCanvas(w, h), x = c.getContext("2d", { willReadFrequently: true });
    x.drawImage(bmp, 0, 0); const id = x.getImageData(0, 0, w, h), d = id.data;
    const on = new Uint8Array(w * h); for (let i = 0; i < w * h; i++) on[i] = d[i * 4] > 127;
    const edge = new ImageData(w, h), e = edge.data, t = Math.max(1, Math.round(w / 700));
    for (let y = 0; y < h; y++) for (let x0 = 0; x0 < w; x0++) {
      const i = y * w + x0; d[i * 4 + 3] = d[i * 4]; d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = 0;
      if (on[i] && (x0 < t || y < t || x0 >= w - t || y >= h - t || !on[i - t] || !on[i + t] || !on[i - t * w] || !on[i + t * w])) { e[i * 4] = 212; e[i * 4 + 1] = 181; e[i * 4 + 2] = 112; e[i * 4 + 3] = 255; }
    }
    x.putImageData(id, 0, 0); K.mask = c; K.edge = toCanvas(edge);
    // a cut that runs along much of the photo's edge has usually taken the background with it
    let rim = 0; for (let i = 0; i < w; i++) rim += on[i] + on[(h - 1) * w + i]; for (let j = 0; j < h; j++) rim += on[j * w] + on[j * w + w - 1];
    rim /= 2 * (w + h);
    if (rim > 0.3 && rim > (K.rim || 0) + 0.1) toast(`The cut now reaches ${Math.round(rim * 100)}% of the photo's edge: the background may have come with it. Backspace undoes the click${K.mode !== "sam" ? "; One flower, or less Reach, holds it tighter" : ""}.`, true);
    K.rim = rim;
    draw(); cutRight(true);
  } catch (e) { if (e.name !== "AbortError") toast(e.message, true); }
  finally { clearTimeout(slow); if (K.pending === ac) { K.pending = null; status(""); } }
}, 120);

function cutRect() { // the crop, or the whole photo, in photo pixels
  const W = K.pimg.width, H = K.pimg.height, c = K.crop || [0, 0, 1, 1];
  return [c[0] * W, c[1] * H, (c[2] - c[0]) * W, (c[3] - c[1]) * H];
}
function drawCut() {
  if (!K.pimg) { empty("Pick a photo to cut from", "<br>Choose one on the left, or drop a photo anywhere on the page."); tip(""); return; }
  empty();
  const W = K.pimg.width, H = K.pimg.height; fit(W, H); begin();
  ctx.drawImage(K.pimg, 0, 0);
  const [rx, ry, rw, rh] = cutRect();
  // dim everything that is not the cut
  const dim = new OffscreenCanvas(W, H), dx = dim.getContext("2d");
  dx.fillStyle = K.mask ? "rgba(21,23,15,.74)" : "rgba(21,23,15,.4)"; dx.fillRect(0, 0, W, H);
  if (K.mask) { dx.globalCompositeOperation = "destination-out"; dx.drawImage(K.mask, rx, ry, rw, rh); }
  else if (!K.pos.length) { dx.clearRect(rx, ry, rw, rh); }
  ctx.drawImage(dim, 0, 0);
  if (K.mask && K.edge) ctx.drawImage(K.edge, rx, ry, rw, rh);
  if (K.crop || K.frameDrag) {
    const r = K.frameDrag ? frameRect(K.frameDrag) : [rx, ry, rw, rh];
    ctx.save(); ctx.lineWidth = 2 / view.s; ctx.setLineDash([8 / view.s, 6 / view.s]); ctx.strokeStyle = "#d4b570"; ctx.strokeRect(...r); ctx.restore();
  }
  const R = 7 / view.s;
  for (const [list, col] of [[K.pos, "#acc13a"], [K.neg, "#c2553a"]]) for (const [fx, fy] of list) {
    ctx.beginPath(); ctx.arc(fx * W, fy * H, R, 0, 7); ctx.fillStyle = col; ctx.fill(); ctx.lineWidth = 2.5 / view.s; ctx.strokeStyle = "#fff"; ctx.stroke();
    ctx.fillStyle = "#fff"; ctx.fillRect(fx * W - R * 0.5, fy * H - R * 0.12, R, R * 0.24);
    if (col === "#acc13a") ctx.fillRect(fx * W - R * 0.12, fy * H - R * 0.5, R * 0.24, R);
  }
  tip(K.framing ? "Drag a frame round the part of the photo to cut from" :
      !K.pos.length ? "Click on the plant. Alt-click or right-click what should not be cut. Shift-drag to frame a part of the photo." :
      "Click to add to the cut, Alt-click to take away. Backspace undoes the last click.");
}
const frameRect = d => [Math.min(d.x0, d.x1), Math.min(d.y0, d.y1), Math.abs(d.x1 - d.x0), Math.abs(d.y1 - d.y0)];
function cutRight(statsOnly) {
  if (statsOnly && $("#cutStats")) { $("#cutStats").textContent = statText(); $("#saveCut").disabled = !K.mask; return; }
  if (!K.photo) { right.replaceChildren(el("h2", { textContent: "Cut" }), el("p", { className: "hint", textContent: "Cutting keeps a plant's own outline, stems and gaps included, and tears a paper edge round it. Two small models run on this machine: one sees what is near, one sees outlines." })); return; }
  const tolRow = slider("Reach behind the plant", 0.02, 0.4, 0.01, K.tol, v => v.toFixed(2), v => { K.tol = v; requestMask(); });
  tolRow.style.display = K.mode === "sam" ? "none" : "";
  const sky = el("input", { type: "checkbox", checked: K.sky }); sky.onchange = () => { K.sky = sky.checked; requestMask(); };
  const name = el("input", { type: "text", value: K.name, className: "full" }); name.oninput = () => (K.name = name.value.trim());
  const credit = el("input", { type: "text", value: K.credit, placeholder: "Photo: Bower", className: "full" }); credit.oninput = () => (K.credit = credit.value);
  const frame = el("button", { textContent: K.crop ? "Frame again" : "Frame a part", className: K.framing ? "on" : "" });
  frame.onclick = () => { K.framing = !K.framing; frame.classList.toggle("on", K.framing); draw(); };
  const unframe = el("button", { textContent: "Whole photo", disabled: !K.crop });
  unframe.onclick = () => { K.crop = null; K.mask = null; cutRight(); requestMask(); draw(); };
  const clear = el("button", { textContent: "Start over" }); clear.onclick = () => { K.pos = []; K.neg = []; K.mask = null; requestMask(); draw(); };
  const save = el("button", { id: "saveCut", className: "go full", textContent: "Save to the library", disabled: !K.mask });
  save.onclick = saveCut;
  right.replaceChildren(
    el("h2", { textContent: "What to cut" }),
    seg([["depth", "Whole plant"], ["sam", "One flower"], ["both", "Both"]], K.mode, v => { K.mode = v; tolRow.style.display = v === "sam" ? "none" : ""; requestMask(); }),
    el("p", { className: "hint", textContent: K.mode === "sam" ? "Outlines the one thing under your click." : "Keeps everything as near as where you click, joined to it: a whole plant with its stems." }),
    tolRow,
    el("div", { className: "row" }, el("label", {}, el("span", {}, sky, " Remove the sky"), ""), el("p", { className: "hint", textContent: "For branches and stalks against the sky." })),
    el("h2", { textContent: "Part of the photo" }), el("div", { className: "btns" }, frame, unframe),
    el("h2", { textContent: "Paper" }),
    slider("Torn edge", 0, 40, 1, K.margin, v => v + " px", v => (K.margin = v)),
    el("h2", { textContent: "Save" }),
    el("div", { className: "row" }, el("div", { className: "lab", textContent: "Name" }), name),
    el("div", { className: "row" }, el("div", { className: "lab", textContent: "Credit" }), credit),
    el("p", { id: "cutStats", className: "hint", textContent: statText() }),
    el("div", { className: "stack" }, save, clear),
  );
}
const statText = () => K.mask ? `The cut covers ${(K.share * 100).toFixed(K.share < 0.1 ? 1 : 0)}% of ${K.crop ? "the frame" : "the photo"}${K.mode !== "depth" ? `, outline confidence ${(K.iou * 100).toFixed(0)}%` : ""}.` : K.pos.length ? "Working…" : "Click on the plant to begin.";
async function saveCut() {
  if (!/^[\w-]{1,80}$/.test(K.name)) return toast("Name it with letters, digits, - or _", true);
  if (S.lib.has(K.name)) return toast(`${K.name} is in the library already: choose another name`, true);
  try {
    const meta = await busy("Cutting at full size", () => api("/api/cut/save", { photo: K.photo.id, crop: K.crop, pos: K.pos, neg: K.neg, mode: K.mode, tol: K.tol, sky: K.sky, margin: K.margin, id: K.name, credit: K.credit }).then(r => r.json()));
    await loadLibrary();
    const id = meta.id; K.pos = []; K.neg = []; K.mask = null;
    let n = slug(K.photo.name); K.name = n; for (let i = 2; S.lib.has(K.name); i++) K.name = `${n}-${i}`;
    cutRight(); draw();
    toast(`${id} is in the library`);
    const go = el("button", { className: "go full", textContent: `Place ${id} now ›` });
    go.onclick = () => { S.armed = id; setStep("arrange"); };
    right.append(go);
  } catch (e) { toast(e.message, true); }
}
function cutDown(e) {
  if (!K.pimg) return;
  const [x, y] = toContent(e), W = K.pimg.width, H = K.pimg.height;
  if (K.framing || e.shiftKey) { K.frameDrag = { x0: x, y0: y, x1: x, y1: y }; cv.setPointerCapture(e.pointerId); return; }
  if (x < 0 || y < 0 || x > W || y > H) return;
  const [rx, ry, rw, rh] = cutRect();
  if (x < rx || y < ry || x > rx + rw || y > ry + rh) return toast("That is outside the frame. Click inside it, or use Whole photo.", true);
  (e.altKey || e.button === 2 ? K.neg : K.pos).push([+(x / W).toFixed(4), +(y / H).toFixed(4)]);
  K.last = e.altKey || e.button === 2 ? "neg" : "pos";
  draw(); requestMask();
}
function cutMove(e) { if (K.frameDrag) { [K.frameDrag.x1, K.frameDrag.y1] = toContent(e); draw(); } }
function cutUp() {
  if (!K.frameDrag) return;
  const [x, y, w, h] = frameRect(K.frameDrag), W = K.pimg.width, H = K.pimg.height; K.frameDrag = null;
  if (w > 20 && h > 20) {
    const c = [Math.max(0, x / W), Math.max(0, y / H), Math.min(1, (x + w) / W), Math.min(1, (y + h) / H)].map(v => +v.toFixed(4));
    K.crop = c; K.framing = false;
    const inside = p => p[0] >= c[0] && p[0] <= c[2] && p[1] >= c[1] && p[1] <= c[3];
    K.pos = K.pos.filter(inside); K.neg = K.neg.filter(inside); K.mask = null;
    cutRight(); requestMask();
  }
  draw();
}

/* ====================================================================================== */
/* 2  ARRANGE                                                                              */
/* ====================================================================================== */
async function loadLibrary() {
  const items = await getJSON("/api/library");
  const keep = new Map();
  await Promise.all(items.map(async m => {
    const old = S.lib.get(m.id);
    if (old && old.meta.made === m.made && old.meta.size_px?.join() === m.size_px?.join()) { keep.set(m.id, old); return; }
    const i = await img(`library/${m.id}.png?v=${Date.now()}`);
    const c = new OffscreenCanvas(i.width, i.height), x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(i, 0, 0);
    keep.set(m.id, { img: i, alpha: x.getImageData(0, 0, i.width, i.height).data, w: i.width, h: i.height, meta: m });
  }));
  S.lib = new Map([...keep].sort((a, b) => a[0].localeCompare(b[0])));
}
async function loadBuilding(name) {
  const [raw, cut, marks] = await Promise.all([img(`out/${name}.png?v=${Date.now()}`), img(`out/${name}-cut.png?v=${Date.now()}`), getJSON(`out/${name}.json`)]);
  const c = new OffscreenCanvas(raw.width, raw.height), x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(raw, 0, 0);
  const a = x.getImageData(0, 0, raw.width, raw.height).data;
  let y0 = 1e9, y1 = -1;   // the building's height on the page, measured as compose.py does
  for (let y = 0; y < raw.height; y++) for (let i = y * raw.width * 4 + 3, e = i + raw.width * 4; i < e; i += 4) if (a[i] > 8) { if (y < y0) y0 = y; y1 = y; break; }
  S.B = { name, raw, cut, meta: marks, marks: marks.marks, byname: Object.fromEntries(marks.marks.map(m => [m.name, m])), bh: y1 - y0, W: raw.width, H: raw.height };
}
const NEW_SHEET = () => ({ building: S.buildings[0]?.name, paper: PAPERS.Warm, margin: 6, seed: 4, aspect: [4, 5], pad: 0.08, out_w: 2160, items: [] });
async function openSheet(name) {
  S.R = await getJSON(`recipes/${name}.json`); S.name = name; S.sel = -1; S.hist = []; S.fut = [];
  S.R.items = (S.R.items || []).filter(it => S.lib.has(it.asset));
  localStorage.setItem("collage.sheet", name);
  if (!S.B || S.B.name !== S.R.building) await loadBuilding(S.R.building);
}
const saveSheet = debounce(async () => {
  if (!S.R || !/^[\w-]+$/.test(S.name)) return;
  try { await api(`/api/recipe/${S.name}`, S.R); if (!S.recipes.includes(S.name)) S.recipes = [...S.recipes, S.name].sort(); status(`Saved ${S.name}`); setTimeout(() => status(""), 1200); }
  catch (e) { toast("Could not save: " + e.message, true); }
}, 600);
let lastPush = 0;
function remember() { // undo history, one entry per gesture
  const now = performance.now();
  if (now - lastPush > 500) { S.hist.push(JSON.stringify(S.R)); if (S.hist.length > 80) S.hist.shift(); S.fut = []; }
  lastPush = now;
}
function changed() { draw(); saveSheet(); }
async function undo(redo) {
  const from = redo ? S.fut : S.hist, to = redo ? S.hist : S.fut;
  if (!from.length) return;
  to.push(JSON.stringify(S.R)); S.R = JSON.parse(from.pop()); lastPush = 0;
  if (S.R.building !== S.B?.name) await loadBuilding(S.R.building);
  S.sel = Math.min(S.sel, S.R.items.length - 1); arrangeRight(); changed();
}

function anchorPoint(it) {
  if (typeof it.at === "string") { const [m, end] = it.at.split(":"); const k = S.B.byname[m]; return k ? k[end].slice(0, 2) : [S.B.W / 2, S.B.H / 2]; }
  return [it.at[0] * S.B.W, it.at[1] * S.B.H];
}
function geom(it) { // the same placement maths as compose.py
  const L = S.lib.get(it.asset), s = (it.height ?? 0.4) * S.B.bh / L.h, w = L.w * s, h = L.h * s;
  const r = (it.rot || 0) * Math.PI / 180, nh = h * Math.abs(Math.cos(r)) + w * Math.abs(Math.sin(r));
  const [x, y] = anchorPoint(it), dx = (it.dx || 0) * S.B.bh, dy = (it.dy || 0) * S.B.bh, anc = it.anchor || "bottom";
  const py = anc === "bottom" ? y + dy : anc === "top" ? y + dy + nh : y + dy + nh / 2;
  return { L, s, w, h, r, px: x + dx, py, ax: x, ay: y };
}
function paintItem(c, it, shadow = true) {
  const g = geom(it);
  c.save(); c.translate(g.px, g.py); c.rotate(-g.r); if (it.flip) c.scale(-1, 1);
  if (shadow) { c.shadowColor = "rgba(60,55,50,.24)"; c.shadowBlur = 12; c.shadowOffsetX = 5; c.shadowOffsetY = 7; }
  c.drawImage(g.L.img, -g.w / 2, -g.h, g.w, g.h); c.restore();
}
function paintSheet(c) { // the arrangement in building pixels: paper, behind, building, in front
  c.fillStyle = `rgb(${S.R.paper || PAPERS.Warm})`; c.fillRect(0, 0, S.B.W, S.B.H);
  S.R.items.forEach(it => it.layer === "back" && paintItem(c, it));
  c.save(); c.shadowColor = "rgba(60,55,50,.2)"; c.shadowBlur = 10; c.shadowOffsetX = 4; c.shadowOffsetY = 6; c.drawImage(S.B.cut, 0, 0); c.restore();
  S.R.items.forEach(it => it.layer !== "back" && paintItem(c, it));
}
const order = () => { const k = [...S.R.items.keys()]; return k.filter(i => S.R.items[i].layer === "back").concat(k.filter(i => S.R.items[i].layer !== "back")); };
function hitItem(x, y) {
  const o = order();
  for (let j = o.length - 1; j >= 0; j--) {
    const k = o[j], it = S.R.items[k], g = geom(it), c = Math.cos(g.r), s = Math.sin(g.r), lx0 = x - g.px, ly0 = y - g.py;
    let lx = lx0 * c - ly0 * s; const ly = lx0 * s + ly0 * c; if (it.flip) lx = -lx;
    const u = Math.floor((lx + g.w / 2) / g.s), v = Math.floor((ly + g.h) / g.s);
    if (u >= 0 && v >= 0 && u < g.L.w && v < g.L.h && g.L.alpha[(v * g.L.w + u) * 4 + 3] > 40) return k;
  }
  return -1;
}
function nearestMark(x, y) {
  let best = null, bd = 26 / view.s;
  for (const m of S.B.marks) for (const end of ["foot", "top"]) { const d = Math.hypot(m[end][0] - x, m[end][1] - y); if (d < bd) { bd = d; best = { m, end }; } }
  return best;
}
function drawArrange() {
  if (!S.R || !S.B) { empty("No sheet yet", "<br>Make one with New sheet on the right."); return; }
  empty(); fit(S.B.W, S.B.H, 20); begin();
  ctx.fillStyle = `rgb(${S.R.paper || PAPERS.Warm})`; ctx.fillRect(-view.ox / view.s, -view.oy / view.s, cv.width / dpr / view.s, cv.height / dpr / view.s);
  paintSheet(ctx);
  const it = S.R.items[S.sel];
  if (it) {
    const g = geom(it); ctx.save(); ctx.translate(g.px, g.py); ctx.rotate(-g.r);
    ctx.strokeStyle = "#d4b570"; ctx.lineWidth = 2.5 / view.s; ctx.setLineDash([9 / view.s, 6 / view.s]); ctx.strokeRect(-g.w / 2, -g.h, g.w, g.h); ctx.restore();
    ctx.beginPath(); ctx.arc(g.ax, g.ay, 6 / view.s, 0, 7); ctx.fillStyle = "#d4b570"; ctx.fill();
  }
  if (S.showMarks || S.armed || S.dropping) {
    for (const m of S.B.marks) for (const end of ["foot", "top"]) {
      const hot = S.hover && S.hover.m === m && S.hover.end === end;
      ctx.beginPath(); ctx.arc(m[end][0], m[end][1], (hot ? 9 : 4.5) / view.s, 0, 7);
      ctx.fillStyle = end === "foot" ? "rgba(77,90,53,.9)" : "rgba(212,181,112,.95)"; ctx.fill();
      ctx.lineWidth = 1.5 / view.s; ctx.strokeStyle = "#fff"; ctx.stroke();
    }
    if (S.hover) {
      const [x, y] = S.hover.m[S.hover.end], t = `${S.hover.m.name.replace(/^R1\./, "")} ${S.hover.end}`;
      ctx.font = `600 ${13 / view.s}px ui-monospace,monospace`; ctx.lineWidth = 4 / view.s; ctx.strokeStyle = "#f2f1ee"; ctx.fillStyle = "#15170f";
      ctx.strokeText(t, x + 12 / view.s, y - 10 / view.s); ctx.fillText(t, x + 12 / view.s, y - 10 / view.s);
    }
  }
  tip(S.armed ? `Click where ${S.armed} should stand. Green dots are feet, gold are tops; it holds on to the nearest. Esc cancels.` :
      S.sel >= 0 ? "Drag to move · wheel to size · F flip · B behind or in front · Del remove · Ctrl+Z undo" :
      S.R.items.length ? "Click a piece to change it, or pick a cut-out on the left to add one." : "Pick a cut-out on the left, then click on the building to place it. Or drag it on.");
}
function libLeft() {
  const q = el("input", { type: "search", placeholder: "Find a cut-out", className: "full" });
  const grid = el("div", { className: "grid" });
  const fill = () => {
    grid.replaceChildren();
    for (const [id, L] of S.lib) {
      if (q.value && !(id + " " + (L.meta.credit || "")).toLowerCase().includes(q.value.toLowerCase())) continue;
      const t = el("button", { className: "tile cut" + (S.armed === id ? " on" : ""), draggable: true, title: `${id}\n${L.meta.credit || ""}` },
        el("img", { src: L.img.src, alt: "" }), el("span", { textContent: id }));
      t.onclick = () => { S.armed = S.armed === id ? null : id; if (S.step !== "arrange") setStep("arrange"); fill(); draw(); };
      t.ondragstart = e => { e.dataTransfer.setData("text/x-cutout", id); e.dataTransfer.effectAllowed = "copy"; };
      grid.append(t);
    }
  };
  q.oninput = fill; fill();
  const toCut = el("button", { className: "full", textContent: "Cut a new one…" }); toCut.onclick = () => setStep("cut");
  left.replaceChildren(el("h2", { textContent: `Cut-outs · ${S.lib.size}` }), el("div", { className: "stack" }, q, toCut), el("div", { style: "height:8px" }), grid);
}
function sheetControls() {
  const pick = el("select", { className: "full" }, ...S.recipes.map(n => el("option", { value: n, textContent: n, selected: n === S.name })));
  pick.onchange = async () => { await openSheet(pick.value); arrangeRight(); draw(); };
  const name = el("input", { type: "text", value: S.name, className: "full", title: "Typing a new name keeps the old sheet and saves this one under the new name" });
  name.onchange = () => { const n = name.value.trim(); if (!/^[\w-]+$/.test(n)) { toast("Letters, digits, - or _ only", true); name.value = S.name; return; } S.name = n; localStorage.setItem("collage.sheet", n); saveSheet(); setTimeout(arrangeRight, 700); };
  const fresh = el("button", { textContent: "New sheet" });
  fresh.onclick = async () => { let n = "sheet-1"; for (let i = 2; S.recipes.includes(n); i++) n = `sheet-${i}`; S.R = NEW_SHEET(); S.name = n; S.sel = -1; S.hist = []; if (S.B?.name !== S.R.building) await loadBuilding(S.R.building); saveSheet(); arrangeRight(); draw(); };
  const bsel = el("select", { className: "full" }, ...S.buildings.map(b => el("option", { value: b.name, textContent: b.name + (b.treatment ? " (treated)" : ""), selected: b.name === S.R?.building })));
  bsel.onchange = async () => { remember(); S.R.building = bsel.value; await busy("Loading the building", () => loadBuilding(bsel.value)); changed(); };
  const marks = el("button", { textContent: S.showMarks ? "Hide anchor points" : "Show anchor points", className: S.showMarks ? "on" : "" });
  marks.onclick = () => { S.showMarks = !S.showMarks; arrangeRight(); draw(); };
  const und = el("button", { textContent: "Undo", disabled: !S.hist.length }); und.onclick = () => undo(false);
  const red = el("button", { textContent: "Redo", disabled: !S.fut.length }); red.onclick = () => undo(true);
  return [el("h2", { textContent: "Sheet" }), el("div", { className: "row" }, pick), el("div", { className: "row" }, el("div", { className: "lab", textContent: "Name" }), name),
    el("div", { className: "row" }, el("div", { className: "lab", textContent: "Building" }), bsel), el("div", { className: "btns" }, fresh, marks, und, red)];
}
function arrangeRight() {
  if (!S.R) { right.replaceChildren(...sheetControls()); return; }
  const it = S.R.items[S.sel];
  const parts = sheetControls();
  if (!it) { right.replaceChildren(...parts, el("h2", { textContent: "Selected" }), el("p", { className: "hint", textContent: "Nothing selected. Click a piece on the sheet to change it." })); return; }
  const L = S.lib.get(it.asset);
  const set = (k, v) => { remember(); it[k] = v; changed(); };
  const where = typeof it.at === "string" ? it.at.replace(":", " ").replace(/^R1\./, "") : "free on the paper";
  const btn = (t, on, fn) => { const b = el("button", { textContent: t, className: on ? "on" : "" }); b.onclick = fn; return b; };
  right.replaceChildren(...parts,
    el("h2", { textContent: "Selected" }),
    el("p", {}, el("b", { textContent: it.asset }), el("br"), el("small", { className: "hint", textContent: (L?.meta.credit || "") + ` · on ${where}` })),
    slider("Size", 0.03, 1.6, 0.01, it.height ?? 0.4, v => v.toFixed(2), v => set("height", v)),
    slider("Turn", -180, 180, 1, it.rot || 0, v => v + "°", v => set("rot", v)),
    el("div", { className: "row" }, el("div", { className: "lab", textContent: "Stands on the point by its" }),
      seg([["bottom", "Foot"], ["centre", "Middle"], ["top", "Top"]], it.anchor || "bottom", v => set("anchor", v))),
    el("div", { className: "btns" },
      btn("Flip", it.flip, () => { set("flip", !it.flip); arrangeRight(); }),
      btn(it.layer === "back" ? "Behind the building" : "In front", it.layer === "back", () => { set("layer", it.layer === "back" ? "front" : "back"); arrangeRight(); }),
      btn("Forward", false, () => move(1)), btn("Backward", false, () => move(-1)),
      btn("Duplicate", false, () => { remember(); S.R.items.push({ ...it, dx: (it.dx || 0) + 0.04 }); S.sel = S.R.items.length - 1; arrangeRight(); changed(); }),
      btn("Remove", false, remove)),
    el("div", { style: "height:10px" }),
    (() => { const b = el("button", { className: "full", textContent: "Treat this piece ›" }); b.onclick = () => { T.target = "item"; setStep("treat"); }; return b; })(),
  );
}
function move(d) { const j = S.sel + d; if (j < 0 || j >= S.R.items.length) return; remember(); [S.R.items[S.sel], S.R.items[j]] = [S.R.items[j], S.R.items[S.sel]]; S.sel = j; arrangeRight(); changed(); }
function remove() { if (S.sel < 0) return; remember(); S.R.items.splice(S.sel, 1); S.sel = -1; arrangeRight(); changed(); }
function place(asset, x, y) {
  const hm = nearestMark(x, y);
  remember();
  S.R.items.push({ asset, at: hm ? `${hm.m.name}:${hm.end}` : [+(x / S.B.W).toFixed(4), +(y / S.B.H).toFixed(4)],
    height: 0.3, anchor: hm && hm.end === "top" ? "centre" : "bottom", dx: 0, dy: 0, rot: 0, flip: false, layer: "front" });
  S.sel = S.R.items.length - 1; S.armed = null; S.hover = null; libLeft(); arrangeRight(); changed();
}
function arrangeDown(e) {
  if (!S.R || !S.B) return;
  const [x, y] = toContent(e);
  if (S.armed) return place(S.armed, x, y);
  S.sel = hitItem(x, y); arrangeRight(); draw();
  if (S.sel >= 0) { const it = S.R.items[S.sel]; S.drag = { x, y, dx: it.dx || 0, dy: it.dy || 0, moved: false }; cv.setPointerCapture(e.pointerId); cv.style.cursor = "grabbing"; }
}
function arrangeMove(e) {
  if (!S.R || !S.B) return;
  const [x, y] = toContent(e);
  if (S.drag) { if (!S.drag.moved) { remember(); S.drag.moved = true; } const it = S.R.items[S.sel]; it.dx = +(S.drag.dx + (x - S.drag.x) / S.B.bh).toFixed(4); it.dy = +(S.drag.dy + (y - S.drag.y) / S.B.bh).toFixed(4); draw(); return; }
  const hm = (S.armed || S.showMarks || S.dropping) ? nearestMark(x, y) : null;
  if ((hm?.m) !== (S.hover?.m) || (hm?.end) !== (S.hover?.end)) { S.hover = hm; draw(); }
  cv.style.cursor = S.armed ? "crosshair" : hitItem(x, y) >= 0 ? "grab" : "default";
}
function arrangeUp() { if (S.drag) { if (S.drag.moved) saveSheet(); S.drag = null; cv.style.cursor = "default"; } }

/* ====================================================================================== */
/* 3  TREAT                                                                                */
/* ====================================================================================== */
const T = { target: "item", rec: { seed: 8, steps: [], finish: { newsprint: false, grain: false } }, preset: null, src: null, out: null, compare: false, key: "" };
function targetInfo() {
  if (T.target === "item") {
    const it = S.R?.items[S.sel]; if (!it) return null;
    const L = S.lib.get(it.asset), orig = L.meta.treated_from && S.lib.has(L.meta.treated_from) ? L.meta.treated_from : it.asset;
    return { kind: "cutout", label: it.asset, orig, source: () => S.lib.get(orig).img };
  }
  if (T.target === "building") {
    if (!S.B) return null;
    const orig = S.B.meta.treated_from || S.B.name;
    return { kind: "building", label: S.B.name, orig, source: () => orig === S.B.name ? S.B.raw : img(`out/${orig}.png`) };
  }
  if (!S.R || !S.B) return null;
  return { kind: "sheet", label: S.name, source: () => { const c = new OffscreenCanvas(S.B.W, S.B.H); paintSheet(c.getContext("2d")); return c; } };
}
const preview = debounce(async () => {
  const t = targetInfo(); if (!t) { T.src = T.out = null; draw(); return; }
  const key = t.kind + ":" + (t.orig || t.label) + ":" + (t.kind === "sheet" ? JSON.stringify(S.R.items) + S.R.building : "");
  if (T.key !== key) { T.src = toImageData(await t.source(), 900); T.key = key; }
  const rec = F.normalizeRecipe(T.rec);
  if (!rec.steps.length && !rec.finish.newsprint && !rec.finish.grain) { T.out = T.src; draw(); return; }
  status("Working", true); await new Promise(r => setTimeout(r, 16));
  const t0 = performance.now();
  T.out = t.kind === "sheet" ? F.applyRecipe(T.src, rec) : treatKeepingAlpha(T.src, rec);
  status(`${Math.round(performance.now() - t0)} ms at preview size`); draw();
}, 140);
function drawTreat() {
  const t = targetInfo();
  if (!t) { empty(T.target === "item" ? "Select a piece first" : "Open a sheet first", T.target === "item" ? "<br>Click a cut-out on the sheet in Arrange, then come back. Or treat the building or the whole sheet." : ""); return; }
  empty();
  const im = T.compare || !T.out ? T.src : T.out; if (!im) return;
  fit(im.width, im.height, 36); begin();
  if (t.kind !== "sheet") { ctx.fillStyle = `rgb(${S.R?.paper || PAPERS.Warm})`; ctx.fillRect(-40 / view.s, -40 / view.s, im.width + 80 / view.s, im.height + 80 / view.s); }
  ctx.drawImage(toCanvas(im), 0, 0);
  tip(T.compare ? "The original" : "Hold Space, or the Compare button, to see the original");
}
function treatLeft() {
  const none = el("button", { className: "preset" + (!T.preset ? " on" : ""), innerHTML: "Plain<small>No treatment</small>" });
  none.onclick = () => { T.preset = null; T.rec = { seed: T.rec.seed, steps: [], finish: { newsprint: false, grain: false } }; treatLeft(); treatRight(); preview(); };
  const list = F.PRESETS.map(p => {
    const b = el("button", { className: "preset" + (T.preset === p.id ? " on" : ""), innerHTML: `${p.name}<small>${p.recipe.steps.map(s => F.BY_ID[s.filter].name).join(" + ")}</small>` });
    b.onclick = () => { T.preset = p.id; T.rec = JSON.parse(JSON.stringify(p.recipe)); treatLeft(); treatRight(); preview(); };
    return b;
  });
  left.replaceChildren(el("h2", { textContent: "Starting points" }), el("p", { className: "hint", textContent: "Each from a picture on the Rebirth board. Pick one, then change it on the right." }), none, ...list);
}
function stepCard(s, i) {
  const f = F.BY_ID[s.filter];
  const pick = el("select", {}, ...F.FILTERS.map(x => el("option", { value: x.id, textContent: x.name, selected: x.id === s.filter })));
  pick.onchange = () => { T.rec.steps[i] = { filter: pick.value, params: F.defaults(pick.value) }; T.preset = null; treatRight(); treatLeft(); preview(); };
  const del = el("button", { className: "quiet", textContent: "✕", title: "Remove this step" });
  del.onclick = () => { T.rec.steps.splice(i, 1); T.preset = null; treatRight(); treatLeft(); preview(); };
  const card = el("div", { className: "stepcard" }, el("header", {}, el("b", { textContent: i + 1 + "." }), pick, del), el("p", { textContent: f.description }));
  for (const q of f.params) {
    if (q.when && !Object.entries(q.when).every(([k, v]) => s.params[k] === v)) continue;
    if (q.type === "choice") card.append(el("div", { className: "row" }, el("div", { className: "lab", textContent: q.label }),
      seg(q.options.map((o, k) => [k, o]), s.params[q.id], v => { s.params[q.id] = v; T.preset = null; treatRight(); preview(); })));
    else card.append(slider(q.label, q.min, q.max, 1, s.params[q.id], v => v, v => { s.params[q.id] = v; T.preset = null; preview(); }));
  }
  return card;
}
function treatRight() {
  const t = targetInfo();
  const add = el("button", { textContent: "Add a step", disabled: T.rec.steps.length >= 3 });
  add.onclick = () => { T.rec.steps.push({ filter: "oneInk", params: F.defaults("oneInk") }); T.preset = null; treatRight(); treatLeft(); preview(); };
  const again = el("button", { textContent: "Try another" }); again.onclick = () => { T.rec.seed = Math.floor(Math.random() * 999999); preview(); };
  const cmp = el("button", { textContent: "Compare" });
  cmp.onpointerdown = () => { T.compare = true; draw(); }; cmp.onpointerup = cmp.onpointerleave = () => { if (T.compare) { T.compare = false; draw(); } };
  const fin = (k, label) => { const c = el("input", { type: "checkbox", checked: !!T.rec.finish[k] }); c.onchange = () => { T.rec.finish[k] = c.checked; T.preset = null; preview(); }; return el("label", { style: "display:block;margin-bottom:6px" }, c, " " + label); };
  const apply = el("button", { className: "go full", disabled: !t, textContent: T.target === "item" ? "Save as a new cut-out" : T.target === "building" ? "Use on the building" : "Use on the whole sheet" });
  apply.onclick = applyTreat;
  const extra = [];
  if (t && T.target === "item" && t.orig !== t.label) { const b = el("button", { className: "full", textContent: `Go back to ${t.orig}` }); b.onclick = () => { remember(); S.R.items[S.sel].asset = t.orig; changed(); treatRight(); preview(); }; extra.push(b); }
  if (t && T.target === "building" && t.orig !== t.label) { const b = el("button", { className: "full", textContent: `Go back to ${t.orig}` }); b.onclick = async () => { remember(); S.R.building = t.orig; await loadBuilding(t.orig); changed(); treatRight(); preview(); }; extra.push(b); }
  if (T.target === "sheet" && S.R?.sheet) { const b = el("button", { className: "full", textContent: "Take the treatment off the sheet" }); b.onclick = () => { remember(); delete S.R.sheet; changed(); treatRight(); toast("The sheet exports plain"); }; extra.push(b); }
  right.replaceChildren(
    el("h2", { textContent: "Treat" }),
    seg([["item", "This piece"], ["building", "Building"], ["sheet", "Whole sheet"]], T.target, v => { T.target = v; if (v === "sheet" && S.R?.sheet) T.rec = JSON.parse(JSON.stringify(S.R.sheet)); treatRight(); preview(); }),
    el("p", { className: "hint", textContent: t ? (T.target === "sheet" ? "Applied to the finished image when you export." : `Working on ${t.orig || t.label}. Saving makes a new version and keeps the original.`) : "" }),
    el("h2", { textContent: "Steps, in order" }),
    ...T.rec.steps.map(stepCard),
    T.rec.steps.length ? null : el("p", { className: "hint", textContent: "No steps: pick a starting point on the left, or add a step." }),
    el("div", { className: "btns" }, add, again, cmp),
    el("h2", { textContent: "Finish" }), fin("newsprint", "Print on newsprint"), fin("grain", "Print grain"),
    el("div", { style: "height:8px" }), el("div", { className: "stack" }, apply, ...extra),
  );
}
async function applyTreat() {
  const t = targetInfo(); if (!t) return;
  const rec = F.normalizeRecipe(T.rec);
  if (t.kind === "sheet") { remember(); S.R.sheet = rec; changed(); toast("Saved on the sheet: Export applies it"); return treatRight(); }
  try {
    await busy("Treating at full size", async () => {
      await new Promise(r => setTimeout(r, 30));
      const src = toImageData(await t.source());
      const out = treatKeepingAlpha(src, rec);
      const c = new OffscreenCanvas(out.width, out.height); c.getContext("2d").putImageData(out, 0, 0);
      const blob = await c.convertToBlob({ type: "image/png" });
      const png = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(blob); });
      const tag = T.preset || rec.steps.map(s => slug(F.BY_ID[s.filter].name)).join("-") || "plain";
      const pool = t.kind === "cutout" ? [...S.lib.keys()] : S.buildings.map(b => b.name);
      let to = `${t.orig}-${tag}`.slice(0, 70); const base = to; for (let i = 2; pool.includes(to); i++) to = `${base}-${i}`;
      await api("/api/bake", { kind: t.kind, from: t.orig, to, png, treatment: rec });
      remember();
      if (t.kind === "cutout") { await loadLibrary(); S.R.items[S.sel].asset = to; }
      else { S.buildings = await getJSON("/api/buildings"); S.R.building = to; await loadBuilding(to); }
      changed(); T.key = ""; treatRight(); preview();
      toast(`Saved ${to}; the sheet now uses it`);
    });
  } catch (e) { toast(e.message, true); }
}

/* ====================================================================================== */
/* 4  EXPORT                                                                               */
/* ====================================================================================== */
const X = { img: null, url: "", credits: [] };
function exportLeft() {
  const list = S.recipes.map(n => { const b = el("button", { className: "preset" + (n === S.name ? " on" : ""), textContent: n }); b.onclick = async () => { await openSheet(n); X.img = null; exportLeft(); exportRight(); draw(); }; return b; });
  left.replaceChildren(el("h2", { textContent: "Sheets" }), ...list);
}
function exportRight() {
  if (!S.R) { right.replaceChildren(el("p", { className: "hint", textContent: "Open or make a sheet in Arrange first." })); return; }
  const R = S.R, set = (k, v) => { remember(); R[k] = v; saveSheet(); X.img = null; draw(); };
  const shapeKey = Object.keys(SHAPES).find(k => JSON.stringify(SHAPES[k]) === JSON.stringify(R.aspect || null)) || "4:5";
  const papers = el("div", { className: "btns" }, ...Object.entries(PAPERS).map(([n, rgb]) => {
    const b = el("button", { title: n, className: JSON.stringify(rgb) === JSON.stringify(R.paper) ? "on" : "", innerHTML: `<span style="display:inline-block;width:14px;height:14px;border-radius:50%;vertical-align:-2px;margin-right:5px;background:rgb(${rgb});border:1px solid #0003"></span>${n}` });
    b.onclick = () => { set("paper", rgb); exportRight(); }; return b;
  }));
  const make = el("button", { className: "go full", textContent: X.img ? "Make it again" : "Make the image" }); make.onclick = makeImage;
  const dl = X.url ? el("a", { href: X.url, download: `${S.name}.png` }, el("button", { className: "full", textContent: "Download PNG" })) : null;
  const copy = X.credits.length ? (() => { const b = el("button", { className: "full", textContent: "Copy the credits" }); b.onclick = async () => { await navigator.clipboard.writeText(X.credits.join("\n")); toast("Credits copied"); }; return b; })() : null;
  right.replaceChildren(
    el("h2", { textContent: "Shape" }), seg(Object.keys(SHAPES).map(k => [k, k]), shapeKey, v => set("aspect", SHAPES[v])),
    el("h2", { textContent: "Paper" }), papers,
    el("div", { style: "height:10px" }),
    slider("Room round the collage", 0, 0.35, 0.01, R.pad ?? 0.08, v => Math.round(v * 100) + "%", () => {}, v => set("pad", v)),
    slider("Torn edge on the building", 0, 24, 1, R.margin ?? 6, v => v + " px", () => {}, v => set("margin", v)),
    el("div", { className: "row" }, el("div", { className: "lab", textContent: "Width" }), seg([[1080, "1080"], [2160, "2160"], [3240, "3240"]], R.out_w || 2160, v => set("out_w", v))),
    (() => { const b = el("button", { textContent: "Tear differently" }); b.onclick = () => set("seed", Math.floor(Math.random() * 9999)); return b; })(),
    R.sheet ? el("p", { className: "hint", textContent: `Treatment on the whole sheet: ${R.sheet.steps.map(s => F.BY_ID[s.filter].name).join(" + ") || "finish only"}.` }) : null,
    el("div", { style: "height:10px" }), el("div", { className: "stack" }, make, dl, copy),
    X.credits.length ? el("div", { className: "credits", textContent: "Credits\n" + X.credits.join("\n") }) : null,
    X.url ? el("p", { className: "hint", textContent: `Saved as collage/out/${S.name}-final.png` }) : null,
  );
}
function creditLines(obj) {
  const seen = new Set(), out = [];
  (function walk(o) {
    if (!o || typeof o !== "object") return;
    if (typeof o.credit === "string") { const l = o.credit.replace(/^Photo: /, "") + (o.licence && !/own photograph/.test(o.licence) ? ` (${o.licence.split(" http")[0].split(" |")[0]})` : ""); if (!seen.has(l)) { seen.add(l); out.push(l); } }
    Object.values(o).forEach(walk);
  })(obj);
  return out;
}
async function makeImage() {
  try {
    await busy("Making the image", async () => {
      await api(`/api/recipe/${S.name}`, S.R);
      const r = await api(`/api/compose/${S.name}`, {}).then(r => r.json());
      const base = await img(r.jpg + "?t=" + Date.now());
      X.credits = creditLines(await getJSON(r.credits));
      let c = new OffscreenCanvas(base.width, base.height); c.getContext("2d").drawImage(base, 0, 0);
      if (S.R.sheet) { status("Treating the finished image", true); await new Promise(r => setTimeout(r, 30)); const out = F.applyRecipe(toImageData(base), S.R.sheet); c = toCanvas(out); }
      const blob = await c.convertToBlob({ type: "image/png" });
      await fetch(`/save/${S.name}-final.png`, { method: "POST", body: blob });
      if (X.url) URL.revokeObjectURL(X.url);
      X.url = URL.createObjectURL(blob); X.img = await createImageBitmap(blob);
      X.sig = S.name + JSON.stringify(S.R);
    });
    exportRight(); draw(); toast("Done: download it on the right");
  } catch (e) { toast(e.message, true); }
}
function drawExport() {
  if (!X.img) { empty("Ready when you are", "<br>Choose a shape and paper, then Make the image. It is put together at full size, so it takes a few seconds."); tip(""); return; }
  empty(); fit(X.img.width, X.img.height, 24); begin(); ctx.drawImage(X.img, 0, 0); tip(`${X.img.width} × ${X.img.height}`);
}

/* ====================================================================================== */
/* steps, pointer, keys, drop                                                              */
/* ====================================================================================== */
function draw() {
  if (!cv.width) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height);
  ({ cut: drawCut, arrange: drawArrange, treat: drawTreat, export: drawExport })[S.step]();
}
function setStep(step) {
  S.step = step; localStorage.setItem("collage.step", step);
  document.querySelectorAll("#steps button").forEach(b => b.classList.toggle("on", b.dataset.step === step));
  if (step !== "arrange") S.armed = null;
  tip(""); empty();
  if (step === "cut") { cutLeft(); cutRight(); }
  if (step === "arrange") { libLeft(); arrangeRight(); }
  if (step === "treat") { if (T.target === "item" && S.sel < 0) T.target = S.R ? "sheet" : "item"; treatLeft(); treatRight(); T.key = ""; preview(); }
  if (step === "export") { if (X.sig !== S.name + JSON.stringify(S.R)) { X.img = null; X.credits = []; if (X.url) URL.revokeObjectURL(X.url); X.url = ""; } exportLeft(); exportRight(); }
  draw();
}
document.querySelectorAll("#steps button").forEach(b => (b.onclick = () => setStep(b.dataset.step)));
cv.addEventListener("contextmenu", e => e.preventDefault());
cv.addEventListener("pointerdown", e => { if (S.step === "cut") cutDown(e); else if (S.step === "arrange") arrangeDown(e); });
cv.addEventListener("pointermove", e => { if (S.step === "cut") cutMove(e); else if (S.step === "arrange") arrangeMove(e); });
cv.addEventListener("pointerup", e => { if (S.step === "cut") cutUp(e); else if (S.step === "arrange") arrangeUp(e); });
cv.addEventListener("wheel", e => {
  if (S.step !== "arrange" || S.sel < 0) return; e.preventDefault();
  const it = S.R.items[S.sel]; remember(); it.height = +Math.max(0.03, Math.min(1.6, (it.height ?? 0.4) * Math.exp(-e.deltaY * 0.001))).toFixed(3); arrangeRight(); changed();
}, { passive: false });
addEventListener("keydown", e => {
  if (e.target.matches("input,select,textarea")) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); if (S.step === "arrange") undo(e.shiftKey); return; }
  if (S.step === "cut") {
    if (e.key === "Backspace") { (K.last === "neg" && K.neg.length ? K.neg : K.pos).pop(); K.last = "pos"; requestMask(); draw(); }
    else if (e.key === "Escape") { K.pos = []; K.neg = []; K.framing = false; K.mask = null; draw(); cutRight(); }
    else if (e.key === "Enter" && K.mask) saveCut();
  } else if (S.step === "arrange") {
    if (e.key === "Escape") { S.armed = null; S.sel = -1; libLeft(); arrangeRight(); draw(); return; }
    const it = S.R?.items[S.sel]; if (!it) return;
    if (e.key === "Delete" || e.key === "Backspace") remove();
    else if (e.key.toLowerCase() === "f") { remember(); it.flip = !it.flip; arrangeRight(); changed(); }
    else if (e.key.toLowerCase() === "b") { remember(); it.layer = it.layer === "back" ? "front" : "back"; arrangeRight(); changed(); }
  } else if (S.step === "treat" && e.key === " ") { e.preventDefault(); if (!T.compare) { T.compare = true; draw(); } }
});
addEventListener("keyup", e => { if (e.key === " " && T.compare) { T.compare = false; draw(); } });
// files dropped anywhere become photos to cut from; cut-outs dropped on the sheet are placed
async function upload(files) {
  let first = null;
  for (const f of files) {
    if (!/^image\//.test(f.type)) continue;
    try { const r = await busy(`Adding ${f.name}`, () => api(`/api/upload?name=${encodeURIComponent(f.name)}`, f, true).then(r => r.json())); first = first || r.id; }
    catch (e) { toast(e.message, true); }
  }
  if (!first) return;
  await loadPhotos(); setStep("cut");
  const p = S.photos.find(p => p.id === first); if (p) openPhoto(p);
}
$("#file").onchange = () => { upload([...$("#file").files]); $("#file").value = ""; };
addEventListener("dragover", e => {
  e.preventDefault();
  const cut = e.dataTransfer.types.includes("text/x-cutout");
  stage.classList.toggle("dragover", !cut && e.dataTransfer.types.includes("Files"));
  if (cut && S.step === "arrange" && S.B) { S.dropping = true; const [x, y] = toContent(e); const hm = nearestMark(x, y); if (hm?.m !== S.hover?.m || hm?.end !== S.hover?.end) { S.hover = hm; draw(); } }
});
addEventListener("dragleave", e => { if (e.target === document.documentElement || !e.relatedTarget) { stage.classList.remove("dragover"); S.dropping = false; draw(); } });
addEventListener("drop", e => {
  e.preventDefault(); stage.classList.remove("dragover");
  const id = e.dataTransfer.getData("text/x-cutout");
  if (id && S.step === "arrange" && S.R && S.B && e.target === cv) { S.dropping = false; const [x, y] = toContent(e); place(id, x, y); return; }
  S.dropping = false;
  if (e.dataTransfer.files.length) upload([...e.dataTransfer.files]);
});

/* ---------- start ---------- */
try {
  await busy("Loading", async () => {
    [S.buildings, S.recipes] = await Promise.all([getJSON("/api/buildings"), getJSON("/api/recipes"), loadLibrary(), loadPhotos()]);
    const last = localStorage.getItem("collage.sheet");
    const pick = S.recipes.includes(last) ? last : S.recipes.at(-1);
    if (pick) await openSheet(pick);
    else if (S.buildings.length) { S.R = NEW_SHEET(); S.name = "sheet-1"; await loadBuilding(S.R.building); }
  });
  setStep(S.step);
} catch (e) { toast("Could not start: " + e.message, true); console.error(e); }
