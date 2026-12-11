// The model seen in 3D, in a page, with nothing fetched (bower/view3d.mjs).
// The arithmetic (matrices, the camera about the model's middle, which body is under the pointer) is plain functions
// that `node --test` runs as they stand (tests/test_view3d.mjs); `start` is the page's part, run only in a browser.
// The report puts this source, unchanged, inside its page. WebGL is written by hand: no library.

export const GROUPS = { timber: "timber", notch: "cuts", hole: "cuts", end_cut: "cuts", cable: "cables", tie: "cables", container: "soil and water", route: "soil and water", channel: "soil and water", shoe: "fixings", block: "blocks", place: "places", cover: "plants", stem: "plants", plant: "plants", said: "plants", scale: "figure" };
export const GREENS = { slow: [0.30, 0.52, 0.22], fast: [0.42, 0.66, 0.28], stem: [0.36, 0.48, 0.20], plant: [0.20, 0.58, 0.26] };  // cover: fast paler than slow, both green
export const FAST_ALPHA = 0.5;  // the fast cover is drawn see-through, so the slow one reads inside it
export function seeThrough(body) { return body.kind === "cover" && body.pace === "fast"; }
export const FIGURE_M = 1.75;  // the standing figure for scale, as the flat pictures have
export const FILL = 2 / 3;     // after framing, the model spans about this share of the canvas
export const GONE = [0.85, 0.35, 0.3];  // a tried move's ghost: what it would take away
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
export function yearStops(years, ids) {  // the years the control stops at: every one, or only those whose id is given (a grown run's phases); every one where none given is a year of the model
  const all = (years || []).map((_, i) => i);
  if (!ids) return all;
  const want = new Set(ids), some = all.filter((i) => want.has(years[i].id));
  return some.length ? some : all;
}
export function nearestStop(stops, at) {  // the stop at a year or the first after it, else the last
  if (!stops.length) return at;
  const next = stops.find((i) => i >= at);
  return next === undefined ? stops[stops.length - 1] : next;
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
      if (t !== null && (best === null || t < best.t)) best = { index: i, id: b.id, t, tri: [at(I[k]), at(I[k + 1]), at(I[k + 2])] };
    }
  });
  if (best) {  // the face's normal, turned toward the eye: which way is out of what was hit
    const [a, b, c] = best.tri, n = unit(cross(sub(b, a), sub(c, a)));
    best.normal = dot(n, ray.dir) > 0 ? scale(n, -1) : n;
    delete best.tri;
  }
  return best;
}
export function pickNear(bodies, ray, slackRays = [], shown = () => true) {  // a click: what the ray hits first, unless a timber a few pixels off lies NEARER the eye than it (a thin timber in front of a wall, missed by a hair)
  const hit = pick(bodies, ray, shown);  // a body hit square is never lost to a timber hidden behind it, picked or not
  if (hit && bodies[hit.index] && !BEHIND.has(bodies[hit.index].kind)) return hit;
  for (const r of slackRays) {
    const near = pick(bodies, r, shown);
    if (near && bodies[near.index] && NEAR_KINDS.has(bodies[near.index].kind) && (!hit || near.t < hit.t)) return { ...near, ray: r };
  }
  return hit;
}
export const CUT_NEAR_M = 0.03;  // a timber pointed at within this of one of its own holes or notches (a 6 mm hole is a pixel across): the cut is what is meant
export function cutInside(bodies, ray, hit, shown = () => true) {  // a timber hit where one of its own cuts lies under or beside the point (a hole drilled through it): the cut, so pointing at a hole names the hole
  const b = hit && bodies[hit.index];
  if (!b || b.kind !== "timber") return hit;
  const p = ray.origin.map((o, k) => o + hit.t * ray.dir[k]);
  let best = null;
  bodies.forEach((c, i) => {
    if (!INSIDE.has(c.kind) || !(c.of === b.id || String(c.id).startsWith(`${b.id}:`)) || !shown(c)) return;
    c.box = c.box || bounds([c]);
    const d = Math.hypot(...p.map((x, k) => Math.max(c.box.lo[k] - x, 0, x - c.box.hi[k])));  // from the point to the cut's box
    if (d <= CUT_NEAR_M && (!best || d < best.d)) best = { d, i };
  });
  return best ? { ...hit, index: best.i, id: bodies[best.i].id } : hit;
}
function segDist(p, a, b) {  // on the screen: how far p is from the piece a-b
  const dx = b[0] - a[0], dy = b[1] - a[1], L = dx * dx + dy * dy, t = L ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L)) : 0;
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
}
export function nearOnScreen(bodies, m, inv, x, y, w, h, px, shown = () => true) {  // the thin thing (timber, cable) nearest the pointer on the screen within px pixels, however thin it is drawn: a pick with its ray, or null
  let best = null;
  bodies.forEach((b, i) => {
    if (!NEAR_KINDS.has(b.kind) || !shown(b)) return;
    const P = b.positions, I = b.indices, s = [];
    for (let k = 0; k < P.length; k += 3) { const q = apply(m, [P[k], P[k + 1], P[k + 2]]); s.push(q[2] > -1 && q[2] < 1 ? [(q[0] + 1) / 2 * w, (1 - q[1]) / 2 * h] : null); }
    for (let k = 0; k < I.length; k += 3) {
      const [a, c, d] = [s[I[k]], s[I[k + 1]], s[I[k + 2]]];
      if (!a || !c || !d) continue;
      const far = Math.min(segDist([x, y], a, c), segDist([x, y], c, d), segDist([x, y], d, a));
      if (far <= px && (!best || far < best.far)) best = { i, far, mid: [(a[0] + c[0] + d[0]) / 3, (a[1] + c[1] + d[1]) / 3] };
    }
  });
  if (!best) return null;
  const ray = rayFromPixel(best.mid[0], best.mid[1], w, h, inv), hit = pick([bodies[best.i]], ray);
  return hit ? { ...hit, index: best.i, ray } : null;
}
export function isTyping(target) {  // the keyboard is in a box being typed in: Escape there is the box's
  if (!target) return false;
  if (target.isContentEditable) return true;
  const tag = String(target.tagName || "").toUpperCase();
  return tag === "TEXTAREA" || tag === "SELECT" || (tag === "INPUT" && !["checkbox", "radio", "button", "submit", "range", "reset", "color", "file"].includes(String(target.type || "text").toLowerCase()));
}
export const ON_TIMBER = new Set(["hole", "notch", "end_cut", "shoe"]);  // a cut or a shoe is on its timber: a click on it is a place on that timber ("P1:hole:S1" is on P1)
export const CLICK_PX = 5;  // a press that moves less than this before it is let go is a click, as a hand's click wobbles; more is a turn
export function isClick(dx, dy) { return Math.hypot(dx, dy) < CLICK_PX; }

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
export const PAINTED = new Set(["timber", "container", "route", "channel"]);  // what "what needs you" paints: the timbers, and the soil and water hung on them
export function colourOf(body, worst, needs) {
  if (needs && PAINTED.has(body.kind) && NEEDS[worst]) return NEEDS[worst];
  if (body.kind === "cover") return GREENS[body.pace === "fast" ? "fast" : "slow"];
  if (body.kind === "stem" || body.kind === "plant") return body.color || GREENS[body.kind];
  return body.color || [0.7, 0.7, 0.7];
}

// --- taking hold of a timber: a handle for each anchor of its centre line (bower/handles.py), moved as the table's nudge moves it ---
export const SNAP_M = 0.01, LEAST_MOVE_M = 0.01;  // a move snaps to 10 mm, always; under 10 mm nothing is tried
export const FINE = 0.2;  // with alt or ctrl held, a drag moves the point at a fifth of the pointer's speed
export const PICKED_FILL = 0.5;  // a timber picked is framed to fill about half the picture, so a pixel of drag is a few millimetres
export const HANDLE_PX = 8;
export const PICK_SLACK_PX = 6;
export const NEAR_PX = 10;  // a post seen from far is 2 or 3 pixels wide and a cable less than one: a hand's click lands this far off it, and still picks it (nearOnScreen)
export const NEAR_KINDS = new Set(["timber", "cable"]);  // the thin things a click a few pixels off still picks
export const BEHIND = new Set(["block", "place", "cover", "plant"]);  // what a timber a few pixels off is picked before: the neighbour's wall, a place, the leaves  // a timber this many pixels from the pointer is picked before what lies behind it
export function alongAt(along, p) {  // how far along a timber's centre line the point nearest p lies, in metres to 10 mm
  const pts = (along && along.points) || [], n = pts.length - 1;
  if (n < 1) return 0;
  let best = 0, bestD = Infinity;
  for (let k = 0; k < n; k++) {  // nearest on each piece between two points, not only at the points
    const a = pts[k], ab = sub(pts[k + 1], a), len2 = dot(ab, ab) || 1e-12;
    const u = Math.max(0, Math.min(1, dot(sub(p, a), ab) / len2)), q = a.map((v, i) => v + u * ab[i]), d = dot(sub(p, q), sub(p, q));
    if (d < bestD) { bestD = d; best = (k + u) / n; }
  }
  return Math.round(best * along.length * 100) / 100;
}
export function faceAt(along, p) {  // which face of the timber a point on it is on: width+, width-, depth+ or depth-, by the section's ways at the nearest point down it
  const pts = (along && along.points) || [];
  if (!pts.length || !along.width || !along.depth) return null;
  let k = 0, best = Infinity;
  pts.forEach((q, i) => { const d = dot(sub(p, q), sub(p, q)); if (d < best) { best = d; k = i; } });
  const off = sub(p, pts[k]), w = dot(off, along.width[k]), d = dot(off, along.depth[k]);
  return Math.abs(w) >= Math.abs(d) ? (w >= 0 ? "width+" : "width-") : (d >= 0 ? "depth+" : "depth-");
}
export function nearPixels(r) {  // offsets within r pixels, nearest first, the pointer itself left out
  const out = [];
  for (let dy = -r; dy <= r; dy += 2) for (let dx = -r; dx <= r; dx += 2) if ((dx || dy) && dx * dx + dy * dy <= r * r) out.push([dx, dy]);
  return out.sort((a, b) => a[0] * a[0] + a[1] * a[1] - (b[0] * b[0] + b[1] * b[1]));
}  // a handle's radius on the screen, in pixels
export const HANDLE = [0.95, 0.55, 0.10], HANDLE_HELD = [0.85, 0.18, 0.10], SKETCH = [0.10, 0.20, 0.55];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const scale = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
export function viewAxes(view) {  // the picture's right (x) and up (y), and the way back to the eye (z), in the model's frame
  const eye = eyeOf(view), z = unit(sub(eye, view.target)), x = unit(cross([0, 0, 1], z)), y = cross(z, x);
  return { x, y, z, eye };
}
export function zoomAt(view, factor, point) {  // nearer or further toward a point (the one under the pointer): it stays where it is in the picture
  const z = zoom(view, factor), f = z.distance / view.distance;
  return point ? { ...z, target: add(point, scale(sub(view.target, point), f)) } : z;
}
export function pan(view, dx, dy, height) {  // the picture slid with the pointer: dx, dy in pixels, the target moved across the picture at its own depth
  const { x, y } = viewAxes(view), m = 2 * view.distance * Math.tan(FOV / 2) / Math.max(height, 1);
  return { ...view, target: add(view.target, add(scale(x, -dx * m), scale(y, dy * m))) };
}
export function rayPlane(ray, point, normal) {  // where a ray meets the plane through `point` square to `normal`, or null
  const den = dot(ray.dir, normal);
  if (Math.abs(den) < 1e-9) return null;
  const t = dot(sub(point, ray.origin), normal) / den;
  return t > 0 ? add(ray.origin, scale(ray.dir, t)) : null;
}
export function dragDelta(start, ray, view, vertical = false) {  // how far a handle has moved: in the plane facing the eye through its start, or up and down only
  const { z } = viewAxes(view);
  if (!vertical) { const p = rayPlane(ray, start, z); return p ? sub(p, start) : null; }
  if (Math.hypot(z[0], z[1]) < 1e-6) return null;  // looking straight down: up and down cannot be shown
  const p = rayPlane(ray, start, unit([z[0], z[1], 0]));
  return p ? [0, 0, p[2] - start[2]] : null;
}
export function snap(d, step = SNAP_M) { return d.map((v) => Math.round(v / step) * step + 0); }
export function geared(acc, step, fine = false) {  // a drag's run so far, unsnapped, with this pointer step added at full or a fifth of its length; and the move it makes, snapped
  const k = fine ? FINE : 1, run = [acc[0] + step[0] * k, acc[1] + step[1] * k, acc[2] + step[2] * k];
  return { run, d: snap(run) };
}
export function framedOn(view, bodies, aspect, fill = PICKED_FILL) {  // the view brought round to one timber, from where the eye already stands: the whole model's depth kept for drawing
  const f = frame(bodies, aspect, fill);
  return { ...view, target: f.target, distance: Math.min(f.distance, view.distance) };
}
export function nearAbout(view, bodies, aspect, at, fill = PICKED_FILL) {  // a handle's first press: as near as framing on its timber would bring the eye, but come nearer about the handle, so it stays under the pointer; never further
  const want = framedOn(view, bodies, aspect, fill).distance;
  return want < view.distance * 0.95 ? zoomAt(view, want / view.distance, at) : view;
}
export function mmOf(d) { return Math.round(Math.hypot(d[0], d[1], d[2]) * 1000); }
export function nudgeMove(line, anchor, d) {  // the table's move: the same words as bower/handles.py's nudge_words
  const f = (v) => { const r = Math.round(v * 1e4) / 1e4; return String(r === 0 ? 0 : r); };
  return `nudge ${line} ${anchor} ${d.map(f).join(" ")}`;
}
export function keyStep(view, key, step = SNAP_M) {  // a key's move of a focused handle: arrows in the plane facing the eye, page up and down straight up and down
  const { x, y } = viewAxes(view);
  const way = { ArrowRight: x, ArrowLeft: scale(x, -1), ArrowUp: y, ArrowDown: scale(y, -1), PageUp: [0, 0, 1], PageDown: [0, 0, -1] }[key];
  return way ? scale(way, step) : null;
}
export function handlesOf(handles, line) { return (handles || []).filter((h) => h.line === line).sort((a, b) => a.anchor - b.anchor); }
export function pickHandle(list, ray, radius) {  // the handle nearest the eye whose ball the ray passes through, or null
  let best = null;
  for (const h of list) {
    const t = dot(sub(h.at, ray.origin), ray.dir);
    if (t <= 0) continue;
    const miss = Math.hypot(...sub(add(ray.origin, scale(ray.dir, t)), h.at));
    if (miss <= radius && (!best || t < best.t)) best = { handle: h, t };
  }
  return best && best.handle;
}
export function sketchRun(list, anchor, d) {  // the centre line through its anchors, the moved one moved: straight runs, a sketch of the change
  return list.map((h) => (h.anchor === anchor ? add(h.at, d) : h.at));
}
export function ball(rings = 6, around = 10) {  // a unit ball, drawn at each handle
  const positions = [], indices = [];
  for (let i = 0; i <= rings; i++) for (let j = 0; j < around; j++) {
    const a = Math.PI * i / rings, b = 2 * Math.PI * j / around;
    positions.push(Math.sin(a) * Math.cos(b), Math.sin(a) * Math.sin(b), Math.cos(a));
  }
  for (let i = 0; i < rings; i++) for (let j = 0; j < around; j++) {
    const p = i * around + j, q = i * around + (j + 1) % around;
    indices.push(p, p + around, q, q, p + around, q + around);
  }
  return { positions, indices };
}
export function placed(matrix, at, r) {  // the view's matrix times moving the unit ball to `at` at radius r
  return multiply(matrix, [r, 0, 0, 0, 0, r, 0, 0, 0, 0, r, 0, at[0], at[1], at[2], 1]);
}

// --- what is too thin to see: a cable of 4 mm is under a pixel at most distances, so where it is tried or picked it is drawn grown by a few pixels ---
export const THIN = new Set(["cable", "tie", "route", "channel", "stem"]);
export const INSIDE = new Set(["hole", "notch", "end_cut"]);  // a cut lies inside its timber: tried, it is drawn through the timber
export const FAT_PX = 2.5;  // a thin thing tried or picked is drawn this many pixels further out all round, however near or far
export function pxToM(view, height) { return view.distance * Math.tan(FOV / 2) * 2 / Math.max(height, 1); }  // how many metres a pixel is, at the depth of the middle of the picture
export function inflate(positions, indices, d) {  // each point moved out by d along its own normal (the faces round it, weighed by their size): a tube of radius r becomes one of r + d
  const n = new Float64Array(positions.length);
  let volume = 0;  // its faces' winding: where they are wound inward (the volume they close comes out negative), out is the other way
  const o = [positions[0], positions[1], positions[2]];
  for (let k = 0; k < indices.length; k += 3) {
    const [i, j, l] = [indices[k], indices[k + 1], indices[k + 2]];
    const a = [positions[3 * i], positions[3 * i + 1], positions[3 * i + 2]], b = [positions[3 * j], positions[3 * j + 1], positions[3 * j + 2]], c = [positions[3 * l], positions[3 * l + 1], positions[3 * l + 2]];
    const f = cross(sub(b, a), sub(c, a));
    volume += dot(sub(a, o), cross(sub(b, o), sub(c, o)));
    for (const v of [i, j, l]) for (let x = 0; x < 3; x++) n[3 * v + x] += f[x];
  }
  if (volume < 0) d = -d;
  const out = new Array(positions.length);
  for (let v = 0; v < positions.length / 3; v++) {
    const u = unit([n[3 * v], n[3 * v + 1], n[3 * v + 2]]);
    for (let x = 0; x < 3; x++) out[3 * v + x] = positions[3 * v + x] + d * u[x];
  }
  return out;
}

// --- the page: run only in a browser ---
export const GHOST = [0.62, 0.22, 0.86];  // a tried move, drawn see-through violet over the model: its own tint, not the blue of a timber picked
export const PICKED = [0.15, 0.45, 0.75];  // a timber picked
export function legendWords(needs, open, of, covers, grown) {  // the key under the picture: what the colours mean, only for what is shown; the grown layer and the estimate are never shown together
  const out = [];
  if (needs) out.push(`Red: no. Amber: not known. Plain: nothing open. ${open} of ${of} timbers have something open.`);
  if (grown) {
    out.push("Grown, the simulator's run of this design: each cable a plant climbs banded from pale to deep green by how much of its length the run as modelled covers that year (how much, not where along it).");
    if (grown.stems) out.push(`The grown stems: those from the bed dark and thick, side shoots thin and a lighter green; each plant a slightly different green or brown${grown.stale ? ", faded: grown from the design as it stood before" : ""}.`);
  } else if (covers) out.push("Estimate, the library's pace: solid green, as far as each plant gets at its slow pace; pale see-through green round it, as far at its fast pace.");
  return out.join(" ");
}

// --- the grown layer: what the simulator's run of this design says, drawn beside the model, never in place of a body ---
export const GROWN_PALE = [0.86, 0.90, 0.80], GROWN_DEEP = [0.12, 0.42, 0.14];
export const BAND_RADIUS_M = 0.03;  // a band round a cable, thick enough to be seen round a 5 mm cable
// a stem is a plant: dark greens and browns that read against the pale ground and a grey wall alike; plants told apart by a small shift of hue within them
export const STEM_HUES = [[0.20, 0.31, 0.09], [0.33, 0.23, 0.11], [0.11, 0.29, 0.15], [0.27, 0.29, 0.08], [0.29, 0.18, 0.09], [0.14, 0.32, 0.21], [0.34, 0.28, 0.12], [0.18, 0.24, 0.08]];
export const SHOOT_GREEN = [0.30, 0.47, 0.15];
export function shootColour(c) { return c.map((v, k) => +(v * 0.5 + SHOOT_GREEN[k] * 0.5).toFixed(3)); }  // a side shoot: its plant's colour towards a leaf green, lighter than the stem it grows from, never pale
export function luminance(c) { const lin = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]); }
export function contrast(a, b) { const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); }
export const STALE_ALPHA = 0.3;
export function shareColour(share) {  // pale (nothing covered) to deep green (all its length), by the share of a cable the run covers
  const t = Number.isFinite(share) ? Math.max(0, Math.min(1, share)) : 0;
  return GROWN_PALE.map((p, k) => p + (GROWN_DEEP[k] - p) * t);
}
export const SAID_COLOUR = [0.86, 0.56, 0.12];  // a mark on a cable the simulator said something of: amber, apart from the greens
export const SAID_RADIUS_M = 0.05;
export function saidBodies(marks) {  // the grown layer's marks ({id, at}) as small balls to pick: kind "said", in the plants group, drawn only while grown is shown
  const unit = ball();
  return (marks || []).filter((m) => m && m.id && Array.isArray(m.at) && m.at.length === 3).map((m) => ({ id: m.id, kind: "said", color: SAID_COLOUR,
    positions: unit.positions.map((v, i) => m.at[i % 3] + v * SAID_RADIUS_M), indices: unit.indices }));
}
export function bandsOf(supports) {  // each support's band for each of the run's own phases: {support, phase, share, colour, points}; a support with no points is not drawn
  const out = [];
  for (const s of supports || []) {
    if (!Array.isArray(s.points) || s.points.length < 2 || !(s.length_m > 0)) continue;
    for (const p of s.phases || []) {
      if (!Number.isFinite(p.as_modelled_m)) continue;
      const share = p.as_modelled_m / s.length_m;
      out.push({ support: s.support, phase: p.phase, share, colour: shareColour(share), points: s.points });
    }
  }
  return out;
}
export function tubeAlong(points, r, sides = 6) {  // a thin tube down a polyline: {positions, indices}, as a model body gives them
  const pts = points.filter((p, k) => k === 0 || Math.hypot(p[0] - points[k - 1][0], p[1] - points[k - 1][1], p[2] - points[k - 1][2]) > 1e-6);
  const positions = [], indices = [];
  if (pts.length < 2) return { positions, indices };
  pts.forEach((p, k) => {
    const a = pts[Math.max(k - 1, 0)], b = pts[Math.min(k + 1, pts.length - 1)], t = unit(sub(b, a));
    const u = unit(Math.abs(t[2]) < 0.9 ? cross(t, [0, 0, 1]) : cross(t, [1, 0, 0])), v = cross(t, u);
    for (let j = 0; j < sides; j++) { const w = 2 * Math.PI * j / sides; positions.push(...p.map((x, i) => x + r * (Math.cos(w) * u[i] + Math.sin(w) * v[i]))); }
    if (k) for (let j = 0; j < sides; j++) { const a0 = (k - 1) * sides + j, a1 = (k - 1) * sides + (j + 1) % sides, b0 = a0 + sides, b1 = a1 + sides; indices.push(a0, a1, b1, a0, b1, b0); }
  });
  return { positions, indices };
}
export const STEM_TUBE_M = 0.012;  // a stem from the bed is drawn as a solid tube this thick, so it reads through the side shoots, which are thin lines
export const SHOOT_ALPHA = 0.9;  // side shoots: nearly solid (see-through, they went pale against the pale ground), lighter green than the stems they grow from
export function stemTubes(stems, plants, r = STEM_TUBE_M) {  // the stems from the bed (order 0) of one phase as tubes, one body a plant: [{plant, colour, positions, indices}]
  const by = new Map();
  for (const s of stems || []) {
    if (s.order !== 0) continue;
    const pts = (s.points || []).filter((p) => Array.isArray(p) && p.length === 3);
    if (pts.length < 2) continue;
    if (!by.has(s.plant)) { const k = Math.max(0, (plants || []).indexOf(s.plant)); by.set(s.plant, { plant: s.plant, colour: STEM_HUES[k % STEM_HUES.length], positions: [], indices: [] }); }
    const one = by.get(s.plant), t = tubeAlong(pts, r), base = one.positions.length / 3;
    for (const v of t.positions) one.positions.push(v);
    for (const i of t.indices) one.indices.push(base + i);
  }
  return [...by.values()].filter((x) => x.indices.length);
}
export function stemSegments(stems, plants) {  // the stems of one phase as line segments, one set a plant and kind of stem: [{plant, order0, colour, pos: [x, y, z, ...] in pairs}]; plants: the plant ids in order, for their colours
  const sets = new Map();
  for (const s of stems || []) {
    const pts = (s.points || []).filter((p) => Array.isArray(p) && p.length === 3);
    if (pts.length < 2) continue;
    const key = `${s.plant}|${s.order === 0 ? 0 : 1}`;
    if (!sets.has(key)) { const k = Math.max(0, (plants || []).indexOf(s.plant)); sets.set(key, { plant: s.plant, order0: s.order === 0, colour: STEM_HUES[(k < 0 ? 0 : k) % STEM_HUES.length], pos: [] }); }
    const set = sets.get(key);
    for (let k = 1; k < pts.length; k++) set.pos.push(...pts[k - 1], ...pts[k]);
  }
  return [...sets.values()];
}

export function start(canvas, model, info, ui) {
  const gl = canvas.getContext("webgl", { antialias: true }) || canvas.getContext("experimental-webgl");
  if (!gl) {
    ui.line.textContent = "This browser gives no WebGL, so the model cannot be turned here" + (ui.flat ? ": the flat picture is under it." : ".");
    if (ui.flat) ui.flat.open = true;
    canvas.style.display = "none";
    return { load() {}, ghost() {}, release() {}, arm() {}, disarm() {}, pickBody() { return false; }, light() {}, grown() {}, yearsShown() {} };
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
  let ghostBodies = [], ghostDrawn = [], lit = new Set();
  let onlyYears = null, sayYear = null;  // the years the control stops at (null: all) and who says each (null: the model's own words)
  let grownOn = null, bandBufs = [], stemBufs = [], tubeBufs = [];  // the grown layer, while it is shown: the estimate's cover is not drawn then
  const fatBufs = new Map();  // thin things drawn grown, made once for each size step
  let armed = null, armTo = null, armBuf = null, groundZ = 0;  // a move that takes two places, waiting for its second click: {from, onHover, onClick, onCancel}
  // taking hold: the picked timber's handles, the one held (by pointer or keys) and how far it has moved
  let alongs = {};  // points down each timber's centre line (bower/handles.py along), to say how far along a click fell
  let handles = [], chosen = null, grip = null, focus = -1, sketchBuf = null, fineOn = false;  // fineOn: F turns every drag fine, for a hand that cannot hold a key while it drags
  const ballBuf = (() => { const b = ball(); const f = flat(b.positions, b.indices); return upload(f.pos, f.nrm); })();
  const canHold = () => typeof ui.onNudge === "function";
  const mine = () => (chosen ? handlesOf(handles, chosen) : []);
  const ballR = () => (view ? view.distance : 10) * Math.tan(FOV / 2) * 2 * HANDLE_PX / Math.max(canvas.clientHeight, 1);  // about as big on screen however near
  const HOLD = "a sketch; the table draws the true curve when you let go. Steps of 10 mm. Shift: up and down only. Hold alt or ctrl, or press F first, for a fine drag at a fifth of the speed. Escape drops it.";

  const ticked = (g) => { const box = ui.boxes[g]; return !box || box.checked; };
  const ghostTimber = () => !ticked("timber") && ticked("cuts");
  const inYear = (b) => shownInYear(b, years, year) && !(grownOn && b.kind === "cover");  // the estimate's cover is never drawn with the grown layer
  const shown = (b) => inYear(b) && (ticked(group(b.kind)) || (b.kind === "timber" && ghostTimber()));
  const legend = () => {
    if (!ui.legend) return;
    const on = ui.boxes.needs && ui.boxes.needs.checked, c = needsCount(bodies, info, inYear);
    const covers = bodies.some((b) => seeThrough(b) && shown(b));
    const here = years[year] ? years[year].id : null;
    ui.legend.textContent = legendWords(on, c.open, c.of, covers, grownOn ? { stems: stemBufs.some((x) => x.phase === here) || tubeBufs.some((x) => x.phase === here), stale: grownOn.stale } : null);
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
    const tint = (b) => ((pinned && pinned.id === b.id || lit.has(b.id)) && !ghostBodies.length ? PICKED : colourOf(b, (info[b.id] || {}).worst, needs));  // while a try is drawn, the pick goes plain so the ghost on it reads
    bodies.forEach((b, i) => { if (inYear(b) && ticked(group(b.kind)) && !seeThrough(b)) one(drawn[i], tint(b), 1.0); });
    gl.depthMask(false);
    bodies.forEach((b, i) => { if (inYear(b) && ticked(group(b.kind)) && seeThrough(b)) one(drawn[i], tint(b), FAST_ALPHA); });  // the fast cover see-through round the slow
    if (ghostTimber()) bodies.forEach((b, i) => { if (b.kind === "timber" && inYear(b)) one(drawn[i], colourOf(b, null, false), 0.18); });  // the cuts alone: the timber faint round them
    if (grownOn && ticked("plants")) {  // the grown layer: each cable's band, then the stems as thin lines, of the year shown only
      const here = years[year] ? years[year].id : null;
      gl.depthMask(true);
      bandBufs.forEach((x) => { if (x.phase === here) one(x.buf, x.colour, 1.0); });
      tubeBufs.forEach((x) => { if (x.phase === here) one(x.buf, x.colour, grownOn.stale ? STALE_ALPHA : 1.0); });  // the stems from the bed, solid, so they read through the side shoots
      gl.depthMask(false);  // the side shoots, faint lines, never hide a stem behind them
      gl.disableVertexAttribArray(loc.n); gl.vertexAttrib3f(loc.n, 0.35, -0.5, 0.8);
      stemBufs.forEach((x) => {
        if (x.phase !== here) return;
        gl.bindBuffer(gl.ARRAY_BUFFER, x.buf.bp); gl.enableVertexAttribArray(loc.p); gl.vertexAttribPointer(loc.p, 3, gl.FLOAT, false, 0, 0);
        gl.uniform3fv(loc.c, shootColour(x.colour)); gl.uniform1f(loc.a, (grownOn.stale ? STALE_ALPHA : 1.0) * SHOOT_ALPHA); gl.drawArrays(gl.LINES, 0, x.buf.count);
      });
      gl.enableVertexAttribArray(loc.n);
      gl.depthMask(false);
    }
    const grown = 1.25 ** Math.round(Math.log(pxToM(view, h) * FAT_PX) / Math.log(1.25));  // how far out a thin thing is drawn, in steps, so it is not made again at every turn of the wheel
    const fat = (b, side) => {
      const key = `${side}|${b.id}|${grown}`;
      if (!fatBufs.has(key)) { if (fatBufs.size > 60) { free([...fatBufs.values()]); fatBufs.clear(); } const f = flat(inflate(b.positions, b.indices, grown), b.indices); fatBufs.set(key, upload(f.pos, f.nrm)); }
      return fatBufs.get(key);
    };
    if (pinned && pinned.body && THIN.has(pinned.body.kind) && !ghostBodies.length && inYear(pinned.body)) one(fat(pinned.body, "m"), PICKED, 0.6);  // a thin thing picked, grown so it can be seen
    gl.depthFunc(gl.LEQUAL);  // a ghost on the very faces of what is drawn (a plant's bed and what it climbs) shows over them, not under
    ghostBodies.forEach((b, i) => { if (inYear(b) && !INSIDE.has(b.kind)) one((THIN.has(b.kind) || b.context) && !b.gone ? fat(b, "g") : ghostDrawn[i], b.gone ? GONE : GHOST, b.gone ? 0.22 : 0.55); });  // what it would make or change in violet, a thin thing (and what a plant goes in and climbs) grown to be seen; what it would take away faint red
    gl.depthFunc(gl.LESS);
    if (ghostBodies.some((b) => INSIDE.has(b.kind) && inYear(b))) {  // a hole or a notch lies inside its timber: drawn through it, grown a few pixels, or a hole drilled would not be seen at all
      gl.disable(gl.DEPTH_TEST);
      ghostBodies.forEach((b, i) => { if (inYear(b) && INSIDE.has(b.kind)) one(b.gone ? ghostDrawn[i] : fat(b, "g"), b.gone ? GONE : GHOST, b.gone ? 0.3 : 0.75); });
      gl.enable(gl.DEPTH_TEST);
    }
    gl.depthMask(true);
    if (canHold() && chosen) {  // the handles, seen through the timber; the held one where it has been moved to, and the sketch of the change
      gl.disable(gl.DEPTH_TEST);
      const list = mine(), r = ballR();
      if (grip && mmOf(grip.d) > 0) {
        const run = sketchRun(list, grip.handle.anchor, grip.d), pos = new Float32Array(run.flat()), nrm = new Float32Array(run.length * 3).fill(1);
        if (sketchBuf) free([sketchBuf]);
        sketchBuf = upload(pos, nrm);
        gl.bindBuffer(gl.ARRAY_BUFFER, sketchBuf.bp); gl.enableVertexAttribArray(loc.p); gl.vertexAttribPointer(loc.p, 3, gl.FLOAT, false, 0, 0);
        gl.bindBuffer(gl.ARRAY_BUFFER, sketchBuf.bn); gl.enableVertexAttribArray(loc.n); gl.vertexAttribPointer(loc.n, 3, gl.FLOAT, false, 0, 0);
        gl.uniform3fv(loc.c, SKETCH); gl.uniform1f(loc.a, 0.9); gl.drawArrays(gl.LINE_STRIP, 0, run.length);
      }
      list.forEach((h, k) => {
        const held = grip && grip.handle.anchor === h.anchor, at = held ? [h.at[0] + grip.d[0], h.at[1] + grip.d[1], h.at[2] + grip.d[2]] : h.at;
        gl.uniformMatrix4fv(loc.m, false, new Float32Array(placed(matrix, at, held || k === focus ? r * 1.3 : r)));
        one(ballBuf, held || k === focus ? HANDLE_HELD : HANDLE, 1.0);
      });
      gl.uniformMatrix4fv(loc.m, false, new Float32Array(matrix));
      gl.enable(gl.DEPTH_TEST);
    }
    if (armed && armTo) {  // a thin line from the first place to where the pointer is: the cable or branch before the click
      gl.disable(gl.DEPTH_TEST);
      if (armBuf) free([armBuf]);
      armBuf = upload(new Float32Array([...armed.from, ...armTo]), new Float32Array(6).fill(1));
      gl.bindBuffer(gl.ARRAY_BUFFER, armBuf.bp); gl.enableVertexAttribArray(loc.p); gl.vertexAttribPointer(loc.p, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, armBuf.bn); gl.enableVertexAttribArray(loc.n); gl.vertexAttribPointer(loc.n, 3, gl.FLOAT, false, 0, 0);
      gl.uniform3fv(loc.c, SKETCH); gl.uniform1f(loc.a, 0.95); gl.drawArrays(gl.LINES, 0, 2);
      gl.enable(gl.DEPTH_TEST);
    }
    tag();
  };
  const tag = () => {  // the distance moved, in millimetres, beside the held handle
    if (!ui.tag) return;
    if (!grip || !matrix) { ui.tag.hidden = true; return; }
    const h = grip.handle, p = apply(matrix, [h.at[0] + grip.d[0], h.at[1] + grip.d[1], h.at[2] + grip.d[2]]);
    ui.tag.hidden = false;
    ui.tag.textContent = `${mmOf(grip.d)} mm${grip.vertical ? " up or down" : ""}`;
    ui.tag.style.left = `${canvas.offsetLeft + (p[0] + 1) / 2 * canvas.clientWidth + 12}px`;
    ui.tag.style.top = `${canvas.offsetTop + (1 - p[1]) / 2 * canvas.clientHeight - 10}px`;
  };
  const redraw = () => { if (!queued) { queued = true; requestAnimationFrame(draw); } };
  const at = (e) => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top, r.width, r.height]; };
  const under = (e, slack = false, far = true) => {  // far: a thin thing a few pixels off on the screen is taken too (a pick), not for a move's second place, where a click on a wall must stay on the wall  // what the pointer is over; a timber a few pixels off wins over a wall or the ground behind, so a thin timber can be picked without hunting for its pixel
    if (!matrix) return null;
    const [x, y, w, h] = at(e), inv = invert(matrix);
    if (!inv) return null;
    const ray = rayFromPixel(x, y, w, h, inv);  // the slack only on a click: a pointer passing over is told what is under it, at once
    let hit = slack ? pickNear(bodies, ray, nearPixels(PICK_SLACK_PX).map(([dx, dy]) => rayFromPixel(x + dx, y + dy, w, h, inv)), shown) : pick(bodies, ray, shown);
    if (slack && far && (!hit || !bodies[hit.index] || BEHIND.has(bodies[hit.index].kind))) {  // nothing, or a wall or leaves: a timber or cable passing within a few pixels on the screen, in front of it, is what was meant
      const near = nearOnScreen(bodies, matrix, inv, x, y, w, h, NEAR_PX, shown);
      if (near && (!hit || near.t < hit.t)) hit = near;
    }
    if (hit && !hit.ray && far) hit = cutInside(bodies, ray, hit, shown);  // a hole inside the timber under the pointer is what is pointed at (not for a move's second place, which wants the timber)
    if (hit) { const r = hit.ray || ray; hit.point = r.origin.map((o, k) => o + hit.t * r.dir[k]); }  // where on it the pointer fell
    return hit;
  };
  const HELP = "Drag to turn, right-drag (or middle, or shift) to slide, wheel or pinch to come nearer where the pointer is; click to pick, double click to bring it near (on nothing, to frame the whole); a click on nothing or Escape drops the pick; arrow keys and + and - turn and come nearer.";
  const say = (hit, list) => {
    const i = hit ? info[hit.id] || {} : null;
    ui.line.textContent = hit ? (i.label || hit.id) : (pinned ? ui.line.textContent : HELP);
    if (list && ui.notes) ui.notes.replaceChildren();
    if (list && hit && ui.notes) for (const n of i.notes || []) { const li = document.createElement("li"); li.textContent = n; ui.notes.appendChild(li); }
  };
  const stops = () => yearStops(years, onlyYears);
  const setYear = (k) => {
    year = nearestStop(stops(), Math.max(0, Math.min(k, Math.max(years.length - 1, 0))));
    if (ui.years) { ui.years.max = String(Math.max(stops().length - 1, 0)); ui.years.value = String(Math.max(stops().indexOf(year), 0)); }  // the slider steps through the stops, not every year
    if (ui.yearLine) ui.yearLine.textContent = (sayYear && years[year] && sayYear(years[year])) || yearWords(years[year]);
    if (pinned && pinned.body && !shown(pinned.body)) { pinned = null; chosen = null; grip = null; say(null, true); if (ui.onPickAt) ui.onPickAt(null, null); }
    if (ui.onYear) ui.onYear(years[year] || null);
    redraw();
  };
  const grown = (layer) => {  // the grown layer ({supports: /model's grown supports, stems: {phase, stems, plants, stale} or null, marks: [{id, at, label, notes}]}), or null for the estimate; drawn of the year shown only
    free(bandBufs.map((x) => x.buf)); free(stemBufs.map((x) => x.buf)); free(tubeBufs.map((x) => x.buf)); bandBufs = []; stemBufs = []; tubeBufs = [];
    const marksKey = (x) => JSON.stringify(((x && x.marks) || []).map((m) => [m.id, m.at, m.label, m.notes]));
    const remark = marksKey(grownOn) !== marksKey(layer);
    grownOn = layer || null;
    if (remark && own.length) {  // the marks came or went: what is drawn and picked made again
      const had = pinned;
      free(drawn); compose();
      if (had && !pinned) { chosen = null; say(null, true); }  // a mark picked that is no longer drawn: the pick dropped, as an empty click drops it
    }
    if (layer) {
      bandBufs = bandsOf(layer.supports).map((b) => { const t = tubeAlong(b.points, BAND_RADIUS_M); const f = flat(t.positions, t.indices); return { phase: b.phase, colour: b.colour, buf: upload(f.pos, f.nrm) }; }).filter((x) => x.buf.count);
      const st = layer.stems;
      if (st && st.phase) tubeBufs = stemTubes(st.stems, st.plants).map((x) => { const f = flat(x.positions, x.indices); return { phase: st.phase, colour: x.colour, buf: upload(f.pos, f.nrm) }; });
      if (st && st.phase) stemBufs = stemSegments(st.stems, st.plants).filter((x) => !x.order0).map((x) => ({ phase: st.phase, colour: x.colour, order0: x.order0, buf: upload(new Float32Array(x.pos), new Float32Array(x.pos.length).fill(1)) }));
    }
    redraw();
  };
  const yearsShown = (ids, say) => {  // the control stops only at these years' ids (a grown run's phases) and says each by say(year); null for every year, said as the model says it
    onlyYears = ids && ids.length ? ids.slice() : null; sayYear = typeof say === "function" ? say : null;
    setYear(year);
  };
  const stop = () => { clearInterval(playing); playing = null; if (ui.play) ui.play.textContent = "Play"; };
  if (ui.years) {  // a slider over the years (or only the stops), and a play button that steps a stop a second and stops at the last
    ui.years.addEventListener("input", () => { stop(); const s = stops(); setYear(s[+ui.years.value] ?? year); });
    ui.play.addEventListener("click", () => {
      if (playing) return stop();
      const s = stops(), last = () => year >= s[s.length - 1];
      if (last()) setYear(s[0]);
      ui.play.textContent = "Stop";
      playing = setInterval(() => { setYear(year + 1); if (last()) stop(); }, 1000);
    });
  }

  const compose = () => {  // what is drawn and picked: the model's own bodies, the figure, and the grown layer's marks while it is shown (each mark said by its label and notes)
    const marks = (grownOn && grownOn.marks) || [];
    for (const m of marks) info[m.id] = { label: m.label || m.id, notes: m.notes || [] };
    bodies = own.length ? own.concat([figureFor(own, frame(own, aspect()))], saidBodies(marks)) : [];
    drawn = solids(bodies);
    if (pinned) { const again = bodies.findIndex((b) => b.id === pinned.id); pinned = again >= 0 ? { ...pinned, index: again, body: bodies[again] } : null; }
  };
  // the model, loaded and loaded again: a page that asks the table every two seconds gives a new one after each move
  const load = (m, inf, keepView = true) => {
    info = inf || {};
    free(drawn); if (ground) free([ground]);
    free([...fatBufs.values()]); fatBufs.clear();
    own = ((m && m.bodies) || []).filter((b) => b.positions && b.indices && b.indices.length);
    years = m && Array.isArray(m.years) ? m.years : [];
    handles = m && Array.isArray(m.handles) ? m.handles : [];
    alongs = (m && m.along) || {};
    if (chosen && !handlesOf(handles, chosen).length) chosen = null;
    if (!own.length) { bodies = []; drawn = []; ground = null; view = null; ui.line.textContent = (m && m.error) || "No model to draw."; redraw(); return; }
    if (!view || !keepView) view = frame(own, aspect());
    info.figure = info.figure || { label: `a person ${FIGURE_M} m tall, for scale`, notes: [] };
    compose();
    const box = bounds(own), disc = [], dn = [];
    groundZ = box.lo[2];
    for (let k = 0; k < 64; k++) {
      const r = box.radius * 1.6, a0 = 2 * Math.PI * k / 64, a1 = 2 * Math.PI * (k + 1) / 64, z = box.lo[2] - 0.002;
      disc.push(box.centre[0], box.centre[1], z, box.centre[0] + r * Math.sin(a0), box.centre[1] + r * Math.cos(a0), z, box.centre[0] + r * Math.sin(a1), box.centre[1] + r * Math.cos(a1), z);
      dn.push(0, 0, 1, 0, 0, 1, 0, 0, 1);
    }
    ground = upload(new Float32Array(disc), new Float32Array(dn));
    if (ui.yearsBar) ui.yearsBar.style.visibility = years.length ? "visible" : "hidden";  // its room kept either way, so nothing under the picture jumps when the model comes
    if (ui.years) ui.years.max = String(Math.max(years.length - 1, 0));
    if (pinned) { const again = bodies.findIndex((b) => b.id === pinned.id); pinned = again >= 0 ? { ...pinned, index: again, body: bodies[again] } : null; }
    if (!pinned) chosen = null;
    say(pinned, true); hint();
    setYear(year);
  };
  const hint = () => {  // what a picked timber can be done with, after what is said of it
    if (chosen && canHold() && handlesOf(handles, chosen).length) ui.line.textContent += `. Drag a ball to move that point of ${chosen}; or [ and ] pick one, then arrows and page up and down move it, enter tries, escape drops; F for a fine drag. Double click to bring it near.`;
  };
  const drop = () => { grip = null; ui.line.textContent = chosen ? (info[chosen] || {}).label || chosen : HELP; hint(); redraw(); };
  const unpick = () => {  // nothing picked: the line back to its help, the handles gone, the camera left where it is
    grip = null; pinned = null; chosen = null; focus = -1;
    say(null, true); redraw();
    if (ui.onPickAt) ui.onPickAt(null, null);
  };
  const letGo = () => {  // a move of 10 mm or more is tried at the table, as an offer is; less is nothing
    const g = grip;
    grip = null;
    if (g && Math.hypot(...g.d) >= LEAST_MOVE_M - 1e-9) {
      ui.line.textContent = `Trying ${nudgeMove(g.handle.line, g.handle.anchor, g.d)}: the table draws the true curve in violet when it has answered.`;
      ui.onNudge(nudgeMove(g.handle.line, g.handle.anchor, g.d));
    } else if (g) ui.line.textContent = "Moved under 10 mm: nothing tried.";
    redraw();
  };
  const choose = (hit) => {  // a timber picked: its handles shown, where the page can move them; the camera stays where it is (a double click, or the first press of a ball, brings it near)
    chosen = hit && hit.body && hit.body.kind === "timber" ? hit.id : null;
    focus = -1;
    hint();
  };
  const ghost = (m) => {  // what a tried move would change, see-through violet; null takes it away
    free(ghostDrawn);
    free([...fatBufs.values()]); fatBufs.clear();
    ghostBodies = ((m && m.bodies) || []).filter((b) => b.positions && b.indices && b.indices.length);
    ghostDrawn = solids(ghostBodies);
    redraw();
  };

  let drag = null, pinch = null;
  const rayAt = (e) => { if (!matrix) return null; const [x, y, w, h] = at(e); const inv = invert(matrix); return inv ? rayFromPixel(x, y, w, h, inv) : null; };
  const pointAt = (e) => {  // what the pointer is over (where on it), else where its ray crosses the plane through the middle of the picture
    const hit = under(e);
    if (hit && hit.point) return hit.point;
    const ray = rayAt(e);
    return ray ? rayPlane(ray, view.target, viewAxes(view).z) : null;
  };
  canvas.addEventListener("pointerdown", (e) => {
    canvas.setPointerCapture(e.pointerId);
    const ray = canHold() && chosen && !armed ? rayAt(e) : null, h = ray ? pickHandle(mine(), ray, ballR() * 1.6) : null;
    if (h) {
      const body = bodies.find((b) => b.id === chosen), before = view;
      if (body) view = nearAbout(view, [body], aspect(), h.at);  // the first press brings the eye near enough for a fine drag, about the ball, so it stays under the pointer
      grip = { handle: h, d: [0, 0, 0], run: [0, 0, 0], last: view === before ? dragDelta(h.at, ray, view, e.shiftKey) : null, vertical: e.shiftKey, fine: fineOn || e.altKey || e.ctrlKey };
      focus = mine().findIndex((x) => x.anchor === h.anchor); ui.line.textContent = HOLD; redraw(); return;
    }
    drag = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, moved: false, pan: e.button === 1 || e.button === 2 || (e.button === 0 && e.shiftKey && !h) };  // middle or right button (or shift and the left) slides the picture
  });
  canvas.addEventListener("contextmenu", (e) => e.preventDefault());
  canvas.addEventListener("pointermove", (e) => {
    if (grip && grip.handle && view && !grip.keys) {
      const ray = rayAt(e), raw = ray ? dragDelta(grip.handle.at, ray, view, e.shiftKey) : null;  // where the pointer is, in the plane through the handle
      if (raw) {
        if (grip.last && grip.vertical === e.shiftKey) {  // each step of the pointer added, geared: so a press off the ball's centre makes no jump, and alt can be held or let go mid-drag
          const g = geared(grip.run, sub(raw, grip.last), grip.fine || e.altKey || e.ctrlKey);  // fine from the press on, or while held
          grip.run = e.shiftKey ? [0, 0, g.run[2]] : g.run; grip.d = snap(grip.run);
        }
        grip.last = raw; grip.vertical = e.shiftKey; redraw();
      }
    } else if (drag && view) {
      if (!drag.moved && isClick(e.clientX - drag.x0, e.clientY - drag.y0)) return;  // a hand's click wobbles a pixel or two: not a turn yet
      drag.moved = true;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y, r = canvas.getBoundingClientRect();
      view = drag.pan ? pan(view, dx, dy, r.height) : dragTurn(view, dx, dy, r.width, r.height); drag.x = e.clientX; drag.y = e.clientY; redraw();
    } else if (armed) { const info = hitInfo(e); armTo = info.point; armed.onHover(info); redraw(); }
    else if (!pinned) say(under(e), false);
  });
  canvas.addEventListener("pointerup", (e) => {
    if (grip && !grip.keys) { letGo(); return; }
    if (armed && drag && !drag.moved && !drag.pan) { drag = null; armed.onClick(hitInfo(e)); return; }  // the second place of a move
    const was = drag; drag = null;
    if (was && !was.moved && !was.pan) { const hit = under(e, true); if (!hit) { unpick(); return; }  // empty ground or sky: nothing picked, nothing framed
      hit.body = bodies[hit.index]; pinned = hit; say(hit, true); choose(hit); redraw();
      if (ui.onPickAt) ui.onPickAt(hit && hit.body && hit.body.kind === "timber" && hit.point && alongs[hit.id] ? { line: hit.id, m: alongAt(alongs[hit.id], hit.point), face: faceAt(alongs[hit.id], hit.point), point: hit.point } : null, hit && hit.body, hit && hit.point); }
  });
  canvas.addEventListener("pointercancel", () => { if (grip) drop(); drag = null; });
  window.addEventListener("keydown", (e) => {  // Escape, wherever the keyboard is but a box being typed in: a held ball first, then the pick
    if (e.key !== "Escape" || isTyping(e.target)) return;
    if (armed) { e.preventDefault(); const was = armed; disarm(); if (was.onCancel) was.onCancel(); return; }
    if (grip) { e.preventDefault(); drop(); } else if (pinned || chosen) { e.preventDefault(); unpick(); }
  });
  canvas.addEventListener("wheel", (e) => {  // the wheel (and a pad's pinch, which comes as a wheel with ctrl) nearer to what is under the pointer; shift and a wheel, or a pad's two-finger slide sideways, slides the picture
    if (!view) return;
    e.preventDefault();
    const r = canvas.getBoundingClientRect();
    if (!e.ctrlKey && (e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY))) { view = pan(view, -(e.shiftKey ? e.deltaY || e.deltaX : e.deltaX), 0, r.height); redraw(); return; }
    view = zoomAt(view, Math.exp(e.deltaY * (e.ctrlKey ? 0.01 : 0.0012)), pointAt(e)); redraw();
  }, { passive: false });
  canvas.addEventListener("touchmove", (e) => {
    if (e.touches.length !== 2 || !view) return;
    e.preventDefault(); drag = null;
    const d = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
    const mx = (e.touches[0].clientX + e.touches[1].clientX) / 2, my = (e.touches[0].clientY + e.touches[1].clientY) / 2;
    if (pinch) { view = pan(zoom(view, pinch.d / d), mx - pinch.x, my - pinch.y, canvas.getBoundingClientRect().height); redraw(); }  // two fingers: apart or together comes nearer, moved together slides the picture
    pinch = { d, x: mx, y: my };
  }, { passive: false });
  canvas.addEventListener("touchend", () => { pinch = null; });
  canvas.addEventListener("dblclick", () => {  // on what was picked: brought near it, from where the eye stands; on nothing: the whole framed again
    if (!own.length) return;
    view = pinned && pinned.body ? framedOn(view, [pinned.body], aspect()) : { ...frame(own, aspect()), yaw: view.yaw };
    redraw();
  });
  canvas.addEventListener("keydown", (e) => {
    if (!view) return;
    const list = canHold() ? mine() : [];
    if (list.length && (e.key === "[" || e.key === "]")) {  // pick a handle for the keys
      focus = (focus + (e.key === "]" ? 1 : -1) + list.length) % list.length;
      grip = { handle: list[focus], d: [0, 0, 0], vertical: false, keys: true };
      ui.line.textContent = `Point ${list[focus].anchor} of ${chosen} (${list[focus].kind === "end" ? "an end" : "along it"}): arrows move it 10 mm across the picture, page up and down 10 mm up and down, enter tries, escape drops.`;
      e.preventDefault(); redraw(); return;
    }
    if ((e.key === "f" || e.key === "F") && list.length) {
      fineOn = !fineOn;
      ui.line.textContent = fineOn ? "Fine drag: a ball moves at a fifth of the pointer's speed, in 10 mm steps. F again for the full speed." : "Full-speed drag again (F for fine).";
      e.preventDefault(); return;
    }
    if (grip && grip.keys) {
      const step = keyStep(view, e.key, SNAP_M);
      if (step) { grip.d = snap([grip.d[0] + step[0], grip.d[1] + step[1], grip.d[2] + step[2]], SNAP_M); e.preventDefault(); redraw(); return; }
      if (e.key === "Enter") { e.preventDefault(); letGo(); return; }
    }
    const k = { ArrowLeft: [0.12, 0], ArrowRight: [-0.12, 0], ArrowUp: [0, 0.08], ArrowDown: [0, -0.08] }[e.key];
    if (k) { view = turn(view, k[0], k[1]); e.preventDefault(); redraw(); }
    else if (e.key === "+" || e.key === "=") { view = zoom(view, 0.85); redraw(); }
    else if (e.key === "-" || e.key === "_") { view = zoom(view, 1 / 0.85); redraw(); }
  });
  for (const box of Object.values(ui.boxes)) box.addEventListener("change", redraw);
  window.addEventListener("resize", redraw);
  load(model, info, false);
  const release = () => { grip = null; focus = -1; redraw(); };  // nothing held: after a try is left, no ball stays red
  const hitInfo = (e) => {  // what a click would land on, for a move's second place: a body (a timber's line and how far along), else the ground, else nothing
    const hit = under(e, true, false);
    if (hit) {
      const b = bodies[hit.index], line = b.kind === "timber" ? b.id : ON_TIMBER.has(b.kind) ? String(b.id).split(":")[0] : null;
      return { kind: b.kind, id: String(b.id), of: b.of || null, point: hit.point, normal: hit.normal || null, ...(line && alongs[line] ? { line, m: alongAt(alongs[line], hit.point), face: faceAt(alongs[line], hit.point) } : {}) };
    }
    const ray = rayAt(e), g = ray ? rayPlane(ray, [0, 0, groundZ], [0, 0, 1]) : null;
    return g ? { kind: "ground", id: "ground", point: g } : { kind: "sky", id: "", point: ray ? rayPlane(ray, view.target, viewAxes(view).z) : null };
  };
  const arm = (opts) => { armed = opts; armTo = null; grip = null; redraw(); };  // the next click is the move's second place, not a pick
  const disarm = () => { armed = null; armTo = null; redraw(); };
  const pickBody = (test, point) => {  // a pick made from the page (a timber reached through the cable on it): the first body shown that passes `test`, at `point` where given
    const index = bodies.findIndex((b) => shown(b) && test(b));
    if (index < 0) return false;
    const body = bodies[index], p = point || bounds([body]).centre;
    pinned = { index, id: body.id, body, t: 0, point: p }; grip = null; say(pinned, true); choose(pinned); redraw();
    if (ui.onPickAt) ui.onPickAt(body.kind === "timber" && alongs[body.id] ? { line: body.id, m: alongAt(alongs[body.id], p), face: faceAt(alongs[body.id], p), point: p } : null, body, p);
    return true;
  };
  const light = (ids) => { lit = new Set(ids || []); redraw(); };  // timbers named from the page (a lift of the order of putting up) drawn in the pick's blue; none to clear
  return { load, ghost, release, arm, disarm, pickBody, light, grown, yearsShown };
}
