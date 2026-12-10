// The model seen in 3D, in a page, with nothing fetched (bower/view3d.mjs).
// The arithmetic (matrices, the camera about the model's middle, which body is under the pointer) is plain functions
// that `node --test` runs as they stand (tests/test_view3d.mjs); `start` is the page's part, run only in a browser.
// The report puts this source, unchanged, inside its page. WebGL is written by hand: no library.

export const GROUPS = { timber: "timber", notch: "cuts", hole: "cuts", end_cut: "cuts", cable: "cables", tie: "cables", shoe: "fixings", block: "blocks", place: "places", cover: "plants", stem: "plants", plant: "plants", scale: "figure" };
export const GREENS = { slow: [0.30, 0.52, 0.22], fast: [0.62, 0.80, 0.50], stem: [0.36, 0.48, 0.20], plant: [0.20, 0.58, 0.26] };  // cover: fast paler than slow, both green
export const FIGURE_M = 1.75;  // the standing figure for scale, as the flat pictures have
export const FILL = 2 / 3;     // after framing, the model spans about this share of the canvas
export const NEEDS = { no: [0.85, 0.22, 0.16], unknown: [0.95, 0.68, 0.18] };  // what needs you: no red, unknown amber, the rest as drawn
export const FOV = 35 * Math.PI / 180;

export function group(kind) { return GROUPS[kind] || kind; }

// --- matrices, column-major as WebGL takes them ---
export function perspective(fovy, aspect, near, far) {
  const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
  return [f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0];
}
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a) => { const n = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / n, a[1] / n, a[2] / n]; };
export function lookAt(eye, target, up) {
  const z = unit(sub(eye, target)), x = unit(cross(up, z)), y = cross(z, x);
  return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1];
}
export function multiply(a, b) {
  const out = new Array(16).fill(0);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) out[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k];
  return out;
}
export function invert(m) {
  const a = m.slice(), inv = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  for (let c = 0; c < 4; c++) {  // Gauss-Jordan on columns of a column-major matrix, treated as rows of its transpose
    let p = c;
    for (let r = c + 1; r < 4; r++) if (Math.abs(a[r * 4 + c]) > Math.abs(a[p * 4 + c])) p = r;
    if (Math.abs(a[p * 4 + c]) < 1e-12) return null;
    for (let k = 0; k < 4; k++) { [a[c * 4 + k], a[p * 4 + k]] = [a[p * 4 + k], a[c * 4 + k]]; [inv[c * 4 + k], inv[p * 4 + k]] = [inv[p * 4 + k], inv[c * 4 + k]]; }
    const d = a[c * 4 + c];
    for (let k = 0; k < 4; k++) { a[c * 4 + k] /= d; inv[c * 4 + k] /= d; }
    for (let r = 0; r < 4; r++) if (r !== c) {
      const f = a[r * 4 + c];
      for (let k = 0; k < 4; k++) { a[r * 4 + k] -= f * a[c * 4 + k]; inv[r * 4 + k] -= f * inv[c * 4 + k]; }
    }
  }
  return inv;  // the inverse's transpose of the transpose: the same layout as m
}
export function apply(m, p) {
  const x = m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], y = m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13];
  const z = m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14], w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15];
  return [x / w, y / w, z / w];
}

// --- the camera, turned about the model's middle ---
export function bounds(bodies) {
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const b of bodies) for (let i = 0; i < b.positions.length; i += 3) for (let k = 0; k < 3; k++) {
    lo[k] = Math.min(lo[k], b.positions[i + k]); hi[k] = Math.max(hi[k], b.positions[i + k]);
  }
  const centre = [0, 1, 2].map((k) => (lo[k] + hi[k]) / 2);
  return { lo, hi, centre, radius: Math.max(Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2, 0.1) };
}
export function corners(box) {
  const out = [];
  for (const x of [box.lo[0], box.hi[0]]) for (const y of [box.lo[1], box.hi[1]]) for (const z of [box.lo[2], box.hi[2]]) out.push([x, y, z]);
  return out;
}
export function spread(view, aspect, points) {  // how far out the points reach in the picture: 1 is its edge
  const m = viewProjection(view, aspect);
  return Math.max(...points.map((p) => { const [x, y] = apply(m, p); return Math.max(Math.abs(x), Math.abs(y)); }));
}
export const FRAMED = ["timber", "block"];  // what framing fits: the building and its neighbour; places, cover and the ground may run off the edges
export function framedPoints(bodies, most = 4000) {  // the corners of what is framed, as drawn (not its box's corners, which sit far off a curved timber)
  const chosen = bodies.filter((b) => FRAMED.includes(b.kind)), use = chosen.length ? chosen : bodies, pts = [];
  const total = use.reduce((a, b) => a + b.positions.length / 3, 0), step = Math.max(1, Math.ceil(total / most));
  let k = 0;
  for (const b of use) for (let i = 0; i < b.positions.length; i += 3, k++) if (k % step === 0) pts.push([b.positions[i], b.positions[i + 1], b.positions[i + 2]]);
  return { use, pts };
}
export function frame(bodies, aspect = 1.5, fill = FILL) {
  const { use, pts } = framedPoints(bodies), b = bounds(use);
  const view = { target: b.centre, yaw: 200 * Math.PI / 180, pitch: 22 * Math.PI / 180, distance: b.radius * 3, radius: b.radius };
  let lo = b.radius * 1.02, hi = b.radius * 60;  // the eye stays outside the model; the nearer, the larger
  for (let k = 0; k < 50; k++) {
    const mid = Math.sqrt(lo * hi);
    if (spread({ ...view, distance: mid }, aspect, pts) > fill) lo = mid; else hi = mid;
  }
  return { ...view, distance: hi };
}
export function eyeOf(view) {  // yaw is the bearing the eye stands on, from the north (y), clockwise
  const c = Math.cos(view.pitch);
  return [view.target[0] + view.distance * c * Math.sin(view.yaw), view.target[1] + view.distance * c * Math.cos(view.yaw), view.target[2] + view.distance * Math.sin(view.pitch)];
}
export function viewProjection(view, aspect) {
  const near = Math.max(view.distance - view.radius * 3, view.distance / 1000), far = view.distance + view.radius * 3;
  return multiply(perspective(FOV, aspect, near, far), lookAt(eyeOf(view), view.target, [0, 0, 1]));
}
export function turn(view, dYaw, dPitch) {
  return { ...view, yaw: view.yaw + dYaw, pitch: Math.max(-1.45, Math.min(1.45, view.pitch + dPitch)) };
}
export function dragTurn(view, dx, dy, width, height) {  // the canvas's full width is one turn; its full height half a turn up or down
  return turn(view, -2 * Math.PI * dx / Math.max(width, 1), Math.PI * dy / Math.max(height, 1));
}
export function zoom(view, factor) {
  return { ...view, distance: Math.max(view.radius * 0.05, Math.min(view.radius * 40, view.distance * factor)) };
}

// --- the years: a body there from one phase until another; cover and stems in their own year only ---
export function yearIndex(years, id) { return years.findIndex((y) => y.id === id); }
export function shownInYear(body, years, at) {
  if (!years || !years.length) return true;
  if (body.kind === "cover" || body.kind === "stem") return body.year === years[at].id;
  const from = body.from ? yearIndex(years, body.from) : -1, until = body.until ? yearIndex(years, body.until) : -1;
  return (from < 0 || at >= from) && (until < 0 || at < until);
}
export function yearWords(y) {
  if (!y) return "";
  const lead = Number.isFinite(y.year) ? `Year ${y.year}` : y.name;
  const covered = Number.isFinite(y.covered_m) ? `${+y.covered_m.toFixed(1)} m of cable covered` : (y.says || "");
  if (covered) return `${lead}: ${covered}`;
  return y.name && y.name !== lead ? `${lead}: ${y.name}` : lead;
}

// --- the figure for scale: a plain standing person, drawn by the view, not in the model file ---
export function boxBody(lo, hi) {
  const [x0, y0, z0] = lo, [x1, y1, z1] = hi;
  return { positions: [x0, y0, z0, x1, y0, z0, x1, y1, z0, x0, y1, z0, x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1],
           indices: [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7] };
}
export function figure(at, facing = 0, tall = FIGURE_M) {  // legs, body, arms, head, in proportion to its height; facing is a bearing
  const s = tall / 1.75, parts = [  // [x from, x to, z from, z to] across and up, all half a body's depth thick
    [-0.17, -0.03, 0, 0.84], [0.03, 0.17, 0, 0.84], [-0.21, 0.21, 0.84, 1.45], [-0.29, -0.21, 0.82, 1.42], [0.21, 0.29, 0.82, 1.42], [-0.06, 0.06, 1.45, 1.52], [-0.10, 0.10, 1.52, 1.75]];
  const positions = [], indices = [], c = Math.cos(facing), sn = Math.sin(facing);
  for (const [x0, x1, z0, z1] of parts) {
    const b = boxBody([x0 * s, -0.11 * s, z0 * s], [x1 * s, 0.11 * s, z1 * s]), base = positions.length / 3;
    for (let i = 0; i < b.positions.length; i += 3) {
      const x = b.positions[i], y = b.positions[i + 1];
      positions.push(at[0] + x * c + y * sn, at[1] - x * sn + y * c, at[2] + b.positions[i + 2]);
    }
    for (const n of b.indices) indices.push(base + n);
  }
  return { id: "figure", kind: "scale", of: null, color: [0.45, 0.45, 0.47], positions, indices };
}
export function figureFor(bodies, view) {  // near the front of the ground disc, on the side the eye first stands, a little to one side
  const b = bounds(bodies), r = b.radius * 0.9, side = view.yaw + 0.6;
  return figure([b.centre[0] + r * Math.sin(side), b.centre[1] + r * Math.cos(side), b.lo[2]], view.yaw);
}

export function needsCount(bodies, info, isShown) {  // "10 of 10 timbers have something open"
  const timber = bodies.filter((b) => b.kind === "timber" && isShown(b));
  return { open: timber.filter((b) => ["no", "unknown"].includes((info[b.id] || {}).worst)).length, of: timber.length };
}

// --- which body is under the pointer ---
export function rayFromPixel(px, py, width, height, inverse) {
  const x = 2 * px / width - 1, y = 1 - 2 * py / height;
  const a = apply(inverse, [x, y, -1]), b = apply(inverse, [x, y, 1]);
  return { origin: a, dir: unit(sub(b, a)) };
}
export function rayTriangle(o, d, a, b, c) {  // Moller and Trumbore: how far along the ray it meets the triangle, or null
  const e1 = sub(b, a), e2 = sub(c, a), p = cross(d, e2), det = dot(e1, p);
  if (Math.abs(det) < 1e-12) return null;
  const s = sub(o, a), u = dot(s, p) / det;
  if (u < 0 || u > 1) return null;
  const q = cross(s, e1), v = dot(d, q) / det;
  if (v < 0 || u + v > 1) return null;
  const t = dot(e2, q) / det;
  return t > 1e-9 ? t : null;
}
function rayBox(o, d, lo, hi) {
  let near = -Infinity, far = Infinity;
  for (let k = 0; k < 3; k++) {
    if (Math.abs(d[k]) < 1e-15) { if (o[k] < lo[k] || o[k] > hi[k]) return false; continue; }
    const t0 = (lo[k] - o[k]) / d[k], t1 = (hi[k] - o[k]) / d[k];
    near = Math.max(near, Math.min(t0, t1)); far = Math.min(far, Math.max(t0, t1));
  }
  return near <= far && far > 0;
}
export function pick(bodies, ray, shown = () => true) {
  let best = null;
  bodies.forEach((b, i) => {
    if (!shown(b)) return;
    b.box = b.box || bounds([b]);
    if (!rayBox(ray.origin, ray.dir, b.box.lo, b.box.hi)) return;
    const P = b.positions, I = b.indices;
    for (let k = 0; k < I.length; k += 3) {
      const at = (n) => [P[3 * n], P[3 * n + 1], P[3 * n + 2]];
      const t = rayTriangle(ray.origin, ray.dir, at(I[k]), at(I[k + 1]), at(I[k + 2]));
      if (t !== null && (best === null || t < best.t)) best = { index: i, id: b.id, t };
    }
  });
  return best;
}

// --- flat shading: each triangle its own normal ---
export function flat(positions, indices) {
  const pos = new Float32Array(indices.length * 3), nrm = new Float32Array(indices.length * 3);
  for (let k = 0; k < indices.length; k += 3) {
    const at = (n) => [positions[3 * n], positions[3 * n + 1], positions[3 * n + 2]];
    const a = at(indices[k]), b = at(indices[k + 1]), c = at(indices[k + 2]), n = unit(cross(sub(b, a), sub(c, a)));
    [a, b, c].forEach((p, j) => { pos.set(p, (k + j) * 3); nrm.set(n, (k + j) * 3); });
  }
  return { pos, nrm };
}
export function colourOf(body, worst, needs) {
  if (needs && body.kind === "timber" && NEEDS[worst]) return NEEDS[worst];
  if (body.kind === "cover") return GREENS[body.pace === "fast" ? "fast" : "slow"];
  if (body.kind === "stem" || body.kind === "plant") return body.color || GREENS[body.kind];
  return body.color || [0.7, 0.7, 0.7];
}

// --- the page: run only in a browser ---
export const GHOST = [0.20, 0.45, 0.90];  // a tried move, drawn see-through blue over the model

export function start(canvas, model, info, ui) {
  const gl = canvas.getContext("webgl", { antialias: true }) || canvas.getContext("experimental-webgl");
  if (!gl) {
    ui.line.textContent = "This browser gives no WebGL, so the model cannot be turned here" + (ui.flat ? ": the flat picture is under it." : ".");
    if (ui.flat) ui.flat.open = true;
    canvas.style.display = "none";
    return { load() {}, ghost() {} };
  }
  const vs = "attribute vec3 p; attribute vec3 n; uniform mat4 m; varying vec3 v; void main(){ v = n; gl_Position = m * vec4(p, 1.0); }";
  const fs = "precision mediump float; varying vec3 v; uniform vec3 c; uniform float a; void main(){ vec3 l = normalize(vec3(0.35, -0.5, 0.8)); float s = 0.58 + 0.42 * abs(dot(normalize(v), l)); gl_FragColor = vec4(c * s, a); }";
  const shader = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  const prog = gl.createProgram();
  gl.attachShader(prog, shader(gl.VERTEX_SHADER, vs)); gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(prog); gl.useProgram(prog);
  const loc = { p: gl.getAttribLocation(prog, "p"), n: gl.getAttribLocation(prog, "n"), m: gl.getUniformLocation(prog, "m"), c: gl.getUniformLocation(prog, "c"), a: gl.getUniformLocation(prog, "a") };
  const upload = (pos, nrm) => { const bp = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bp); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW); const bn = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bn); gl.bufferData(gl.ARRAY_BUFFER, nrm, gl.STATIC_DRAW); return { bp, bn, count: pos.length / 3 }; };
  const free = (list) => { for (const d of list) { gl.deleteBuffer(d.bp); gl.deleteBuffer(d.bn); } };
  const solids = (list) => list.map((b) => { const f = flat(b.positions, b.indices); return upload(f.pos, f.nrm); });
  const aspect = () => canvas.clientWidth / Math.max(canvas.clientHeight, 1);
  let own = [], years = [], bodies = [], drawn = [], ground = null, view = null, pinned = null, matrix = null, queued = false, year = 0, playing = null;
  let ghostBodies = [], ghostDrawn = [];

  const ticked = (g) => { const box = ui.boxes[g]; return !box || box.checked; };
  const ghostTimber = () => !ticked("timber") && ticked("cuts");
  const inYear = (b) => shownInYear(b, years, year);
  const shown = (b) => inYear(b) && (ticked(group(b.kind)) || (b.kind === "timber" && ghostTimber()));
  const legend = () => {
    if (!ui.legend) return;
    const on = ui.boxes.needs && ui.boxes.needs.checked, c = needsCount(bodies, info, inYear);
    ui.legend.textContent = on ? `Red: no. Amber: not known. Plain: nothing open. ${c.open} of ${c.of} timbers have something open.` : "";
  };
  const draw = () => {
    queued = false;
    if (!view) return;
    const w = canvas.clientWidth, h = canvas.clientHeight, dpr = window.devicePixelRatio || 1;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0.98, 0.98, 0.97, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    matrix = viewProjection(view, w / Math.max(h, 1));
    gl.uniformMatrix4fv(loc.m, false, new Float32Array(matrix));
    const one = (d, colour, alpha) => {
      gl.bindBuffer(gl.ARRAY_BUFFER, d.bp); gl.enableVertexAttribArray(loc.p); gl.vertexAttribPointer(loc.p, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, d.bn); gl.enableVertexAttribArray(loc.n); gl.vertexAttribPointer(loc.n, 3, gl.FLOAT, false, 0, 0);
      gl.uniform3fv(loc.c, colour); gl.uniform1f(loc.a, alpha); gl.drawArrays(gl.TRIANGLES, 0, d.count);
    };
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    if (ground) { gl.disable(gl.DEPTH_TEST); one(ground, [0.55, 0.58, 0.50], 0.22); }
    gl.enable(gl.DEPTH_TEST); gl.depthMask(true);
    const needs = ui.boxes.needs && ui.boxes.needs.checked;
    legend();
    bodies.forEach((b, i) => {
      if (!inYear(b) || !ticked(group(b.kind))) return;
      const pinnedHere = pinned && pinned.id === b.id;
      one(drawn[i], pinnedHere ? [0.15, 0.45, 0.75] : colourOf(b, (info[b.id] || {}).worst, needs), 1.0);
    });
    gl.depthMask(false);
    if (ghostTimber()) bodies.forEach((b, i) => { if (b.kind === "timber" && inYear(b)) one(drawn[i], colourOf(b, null, false), 0.18); });  // the cuts alone: the timber faint round them
    ghostBodies.forEach((b, i) => { if (inYear(b)) one(ghostDrawn[i], GHOST, 0.38); });
    gl.depthMask(true);
  };
  const redraw = () => { if (!queued) { queued = true; requestAnimationFrame(draw); } };
  const at = (e) => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top, r.width, r.height]; };
  const under = (e) => { if (!matrix) return null; const [x, y, w, h] = at(e); const inv = invert(matrix); return inv ? pick(bodies, rayFromPixel(x, y, w, h, inv), shown) : null; };
  const HELP = "Drag to turn, wheel or pinch to come nearer, double click to frame it again; arrow keys and + and - do the same.";
  const say = (hit, list) => {
    const i = hit ? info[hit.id] || {} : null;
    ui.line.textContent = hit ? (i.label || hit.id) : (pinned ? ui.line.textContent : HELP);
    if (list && ui.notes) ui.notes.replaceChildren();
    if (list && hit && ui.notes) for (const n of i.notes || []) { const li = document.createElement("li"); li.textContent = n; ui.notes.appendChild(li); }
  };
  const setYear = (k) => {
    year = Math.max(0, Math.min(k, Math.max(years.length - 1, 0)));
    if (ui.years) ui.years.value = String(year);
    if (ui.yearLine) ui.yearLine.textContent = yearWords(years[year]);
    if (pinned && pinned.body && !shown(pinned.body)) { pinned = null; say(null, true); }
    redraw();
  };
  const stop = () => { clearInterval(playing); playing = null; if (ui.play) ui.play.textContent = "Play"; };
  if (ui.years) {  // a slider over the years, and a play button that steps a year a second and stops at the last
    ui.years.addEventListener("input", () => { stop(); setYear(+ui.years.value); });
    ui.play.addEventListener("click", () => {
      if (playing) return stop();
      if (year >= years.length - 1) setYear(0);
      ui.play.textContent = "Stop";
      playing = setInterval(() => { setYear(year + 1); if (year >= years.length - 1) stop(); }, 1000);
    });
  }

  // the model, loaded and loaded again: a page that asks the table every two seconds gives a new one after each move
  const load = (m, inf, keepView = true) => {
    info = inf || {};
    free(drawn); if (ground) free([ground]);
    own = ((m && m.bodies) || []).filter((b) => b.positions && b.indices && b.indices.length);
    years = m && Array.isArray(m.years) ? m.years : [];
    if (!own.length) { bodies = []; drawn = []; ground = null; view = null; ui.line.textContent = (m && m.error) || "No model to draw."; redraw(); return; }
    if (!view || !keepView) view = frame(own, aspect());
    bodies = own.concat([figureFor(own, frame(own, aspect()))]);
    info.figure = info.figure || { label: `a person ${FIGURE_M} m tall, for scale`, notes: [] };
    drawn = solids(bodies);
    const box = bounds(own), disc = [], dn = [];
    for (let k = 0; k < 64; k++) {
      const r = box.radius * 1.6, a0 = 2 * Math.PI * k / 64, a1 = 2 * Math.PI * (k + 1) / 64, z = box.lo[2] - 0.002;
      disc.push(box.centre[0], box.centre[1], z, box.centre[0] + r * Math.sin(a0), box.centre[1] + r * Math.cos(a0), z, box.centre[0] + r * Math.sin(a1), box.centre[1] + r * Math.cos(a1), z);
      dn.push(0, 0, 1, 0, 0, 1, 0, 0, 1);
    }
    ground = upload(new Float32Array(disc), new Float32Array(dn));
    if (ui.yearsBar) ui.yearsBar.style.display = years.length ? "" : "none";
    if (ui.years) ui.years.max = String(Math.max(years.length - 1, 0));
    if (pinned) { const again = bodies.findIndex((b) => b.id === pinned.id); pinned = again >= 0 ? { ...pinned, index: again, body: bodies[again] } : null; }
    say(pinned, true);
    setYear(year);
  };
  const ghost = (m) => {  // what a tried move would change, see-through blue; null takes it away
    free(ghostDrawn);
    ghostBodies = ((m && m.bodies) || []).filter((b) => b.positions && b.indices && b.indices.length);
    ghostDrawn = solids(ghostBodies);
    redraw();
  };

  let drag = null, pinch = null;
  canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, moved: false }; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", (e) => {
    if (drag && view) {
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 2) drag.moved = true;
      const r = canvas.getBoundingClientRect();
      view = dragTurn(view, dx, dy, r.width, r.height); drag.x = e.clientX; drag.y = e.clientY; redraw();
    } else if (!pinned) say(under(e), false);
  });
  canvas.addEventListener("pointerup", (e) => {
    const was = drag; drag = null;
    if (was && !was.moved) { const hit = under(e); if (hit) hit.body = bodies[hit.index]; pinned = hit; say(hit, true); redraw(); }
  });
  canvas.addEventListener("wheel", (e) => { if (!view) return; e.preventDefault(); view = zoom(view, Math.exp(e.deltaY * 0.0012)); redraw(); }, { passive: false });
  canvas.addEventListener("touchmove", (e) => {
    if (e.touches.length !== 2 || !view) return;
    e.preventDefault(); drag = null;
    const d = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
    if (pinch) { view = zoom(view, pinch / d); redraw(); }
    pinch = d;
  }, { passive: false });
  canvas.addEventListener("touchend", () => { pinch = null; });
  canvas.addEventListener("dblclick", () => { if (own.length) { view = { ...frame(own, aspect()), yaw: view.yaw }; redraw(); } });
  canvas.addEventListener("keydown", (e) => {
    if (!view) return;
    const k = { ArrowLeft: [0.12, 0], ArrowRight: [-0.12, 0], ArrowUp: [0, 0.08], ArrowDown: [0, -0.08] }[e.key];
    if (k) { view = turn(view, k[0], k[1]); e.preventDefault(); redraw(); }
    else if (e.key === "+" || e.key === "=") { view = zoom(view, 0.85); redraw(); }
    else if (e.key === "-" || e.key === "_") { view = zoom(view, 1 / 0.85); redraw(); }
  });
  for (const box of Object.values(ui.boxes)) box.addEventListener("change", redraw);
  window.addEventListener("resize", redraw);
  load(model, info, false);
  return { load, ghost };
}
