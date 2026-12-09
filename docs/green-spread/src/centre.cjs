// The neighbourhood centre at the park's west end: geometry, clearance checks and a plan drawing over the true base.
// node centre.cjs <city.glb> <D2.json> <sharp dir> <out.png> <site.json> -> also writes centre.json beside it (plan
// metres), which the website sandbox reads as public/world/street/centre.json. city.glb is the website's
// public/world/city.glb, sharp the website's node_modules/sharp, site.json what scripts/street_site.py wrote.
// VIEW="cx,cy,halfwidth" sets the plan's window (default the west end; 8,14,66 shows the whole centre).
const fs = require("fs"), path = require("path");
const [glbPath, d2Path, sharpDir, out, sitePath] = process.argv.slice(2);
const sharp = require(sharpDir);
const D = JSON.parse(fs.readFileSync(d2Path, "utf8"));

// ---------- geometry helpers (plan metres, x east, y north)
const sub = (a, b) => [a[0] - b[0], a[1] - b[1]], add = (a, b) => [a[0] + b[0], a[1] + b[1]], mul = (a, k) => [a[0] * k, a[1] * k];
const len = (a) => Math.hypot(a[0], a[1]), unit = (a) => mul(a, 1 / len(a)), dot = (a, b) => a[0] * b[0] + a[1] * b[1];
const left = (a) => [-a[1], a[0]];
function offsetLine(p, q, d) { const n = left(unit(sub(q, p))); return [add(p, mul(n, d)), add(q, mul(n, d))]; } // + d to the left of p->q
function intersect(a, b, c, d) { // lines ab, cd
  const r = sub(b, a), s = sub(d, c), den = r[0] * s[1] - r[1] * s[0];
  const t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den; return add(a, mul(r, t));
}
function segDist(p, a, b) { const ab = sub(b, a); if (dot(ab, ab) < 1e-12) return len(sub(p, a)); const t = Math.max(0, Math.min(1, dot(sub(p, a), ab) / dot(ab, ab))); return len(sub(p, add(a, mul(ab, t)))); }
function polyDist(p, poly, closed = true) { let m = Infinity; const n = poly.length; for (let i = 0; i < (closed ? n : n - 1); i++) m = Math.min(m, segDist(p, poly[i], poly[(i + 1) % n])); return m; }
function inside(p, poly) { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const a = poly[i], b = poly[j]; if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) c = !c; } return c; }
function area(poly) { let s = 0; for (let i = 0; i < poly.length; i++) { const a = poly[i], b = poly[(i + 1) % poly.length]; s += a[0] * b[1] - b[0] * a[1]; } return Math.abs(s) / 2; }

// ---------- road triangles from city.glb (the drawn road, as plan triangles)
function roadTriangles() {
  const b = fs.readFileSync(glbPath), jl = b.readUInt32LE(12), j = JSON.parse(b.slice(20, 20 + jl).toString()), bin = b.slice(20 + jl + 8);
  const n = j.nodes.find((n) => n.name === "road_ground"), prim = j.meshes[n.mesh].primitives[0];
  const acc = (i) => { const a = j.accessors[i], v = j.bufferViews[a.bufferView]; const C = { SCALAR: 1, VEC3: 3 }[a.type]; const S = { 5122: 2, 5123: 2, 5125: 4, 5126: 4 }[a.componentType]; const st = v.byteStride || C * S; const o = (v.byteOffset || 0) + (a.byteOffset || 0); const r = []; for (let k = 0; k < a.count; k++) { const e = []; for (let c = 0; c < C; c++) { const p = o + k * st + c * S; let x = a.componentType === 5126 ? bin.readFloatLE(p) : a.componentType === 5122 ? bin.readInt16LE(p) : a.componentType === 5123 ? bin.readUInt16LE(p) : bin.readUInt32LE(p); if (a.normalized && a.componentType === 5122) x = Math.max(x / 32767, -1); e.push(x); } r.push(e); } return r; };
  const P = acc(prim.attributes.POSITION).map((p) => [n.translation[0] + n.scale[0] * p[0], -(n.translation[2] + n.scale[2] * p[2])]);
  const I = acc(prim.indices).map((e) => e[0]); const T = []; for (let k = 0; k < I.length; k += 3) T.push([P[I[k]], P[I[k + 1]], P[I[k + 2]]]); return T;
}
const ROADS = roadTriangles();
const distToRoad = (p) => { let m = Infinity; for (const t of ROADS) { if (inside(p, t)) return 0; for (let i = 0; i < 3; i++) m = Math.min(m, segDist(p, t[i], t[(i + 1) % 3])); } return m; };
// the road's park-side edge, sampled: for each height y, the furthest-east road point west of the park
function roadEdgeAt(y) {
  let best = -Infinity;
  for (const t of ROADS) for (let i = 0; i < 3; i++) { const a = t[i], b = t[(i + 1) % 3]; if ((a[1] - y) * (b[1] - y) > 0 || a[1] === b[1]) continue; const x = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]); if (x < -28 && x > best) best = x; }
  return best;
}
// ---------- the fixed site (measured from city.glb and D2.json)
// the road's park-side edge, south to north: the long south-west run, the bend, the run north to the west road
const ROAD = [[-3.62, -35.52], [-50.24, 18.10], [-61.44, 38.20]];
const PARK = D.plot.edge; // the hollow, unchanged
const B = D.blds.find((b) => b.id === "B"), J = D.blds.find((b) => b.id === "J");
const box = (bl) => { // the oriented box street_site.py uses (projection of the hull on its angle)
  const a = bl.ang * Math.PI / 180, e = [Math.cos(a), Math.sin(a)], n = [-e[1], e[0]];
  const us = bl.hull.map((p) => dot(p, e)), vs = bl.hull.map((p) => dot(p, n));
  const [u0, u1, v0, v1] = [Math.min(...us), Math.max(...us), Math.min(...vs), Math.max(...vs)];
  return [[u0, v0], [u1, v0], [u1, v1], [u0, v1]].map(([u, v]) => add(mul(e, u), mul(n, v)));
};
const Bbox = box(B), Jbox = box(J);

// ---------- the design
const PAVE = 4.0; // pavement kept along the road
// the pavement's inner line: 4 m from the drawn road everywhere, found by marching east from the road's edge
const PAVE_LINE = [];
for (let y = -6; y <= 42.01; y += 1) {
  const x0 = roadEdgeAt(y); if (!isFinite(x0)) continue;
  let x = x0; while (distToRoad([x, y]) < PAVE && x < x0 + 12) x += 0.05;
  PAVE_LINE.push([+x.toFixed(2), y]);
}
const paveX = (y) => { for (let i = 0; i + 1 < PAVE_LINE.length; i++) { const a = PAVE_LINE[i], b = PAVE_LINE[i + 1]; if (y >= a[1] && y <= b[1]) return a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]); } return NaN; };
const q1 = [[paveX(-6), -6], [paveX(10), 10]], q2 = [[paveX(24), 24], [paveX(40), 40]];
const bend = PAVE_LINE.reduce((m, p) => (p[0] < m[0] ? p : m)); // not used for the outline
const STREET = { south: 18.5, north: 30.0, lane: [22.6, 27.6], from: -22.0, to: 75 }; // the shared street on the park's north side
const atY = (y, a, b) => add(a, mul(sub(b, a), (y - a[1]) / (b[1] - a[1])));
const TERRACE = 4.0; // kept in front of B's shops, south and west
const siteB = JSON.parse(fs.readFileSync(sitePath, "utf8")).find((s) => s.id === "B");
const Bs = siteB.centre_plan_m[1] - siteB.footprint_m[1] / 2, Bw = siteB.centre_plan_m[0] - siteB.footprint_m[0] / 2; // the CLT block B as built (angle 178, near enough square) // B's south and west faces (near enough square to the axes)
const NORTH = 36.0; // the extension's north edge, short of J and the west road
const parkWest = PARK.filter((p) => p[0] < -22 && p[1] > -4 && p[1] < 18.5).sort((a, b) => b[1] - a[1]);
const southEnd = parkWest.at(-1);
const EXT = [ // the park's new west end: plot A, the promenade's dead west end and the empty ground west of B
  [STREET.from, STREET.south], [STREET.from, Bs - TERRACE], [Bw - TERRACE, Bs - TERRACE], [Bw - TERRACE, NORTH], [paveX(NORTH), NORTH],
  ...PAVE_LINE.filter((p) => p[1] <= NORTH && p[1] >= southEnd[1]).slice().reverse(), ...parkWest.slice().reverse(), [-23.5, STREET.south],
];
const TERRACE_POLY = [[STREET.from, Bs - TERRACE], [STREET.from, Bs], [Bw, Bs], [Bw, NORTH], [Bw - TERRACE, NORTH], [Bw - TERRACE, Bs - TERRACE]];
// the second Bower: search for the spot in the new ground that keeps it furthest from the pavement, B's terrace and the old park edge
const hex = (c, r, turn) => Array.from({ length: 6 }, (_, i) => { const a = (turn + 30 + 60 * i) * Math.PI / 180; return add(c, mul([Math.cos(a), Math.sin(a)], r)); });
let best = null;
for (let x = -46; x <= -26; x += 0.5) for (let y = 4; y <= 36; y += 0.5) for (const turn of [0, 15, 30, 45, 64]) {
  const P = hex([x, y], 6.35, turn);
  if (!P.every((p) => inside(p, EXT) || inside(p, PARK))) continue;
  if (P.some((p) => inside(p, PARK) && polyDist(p, PARK) > 1.5)) continue; // may reach a little into the old edge, which is remade with it
  const m = Math.min(...P.map((p) => Math.min(polyDist(p, PAVE_LINE, false), polyDist(p, TERRACE_POLY))));
  if (!best || m > best.m) best = { c: [x, y], turn, m };
}
const BOWER = { centre: best.c, radius: 6.35, turn: best.turn };
const bowerPoly = hex(BOWER.centre, BOWER.radius, BOWER.turn);
const ROW = []; for (let x = -18; x <= 22; x += 8) ROW.push([x, 20.4]);
// a path: from the street's end, past the Bower, to a crossing on the road's run north, and a branch down to the old pavement
// paths, drawn by hand against the Bower's spot: one from the street's end along the terraces to the crossing on the
// road's run north, and one dropping past the Bower's west side to the pavement where plot A stood
const BX = BOWER.centre;
const PATH = [[STREET.from + 1, 24.6], [-30, 25.2], [-38, 25.6], [-45, 28.2], [paveX(31.5) + 0.5, 31.5]];
const PATH2 = [[-38, 25.6], [BX[0] - 10.2, BX[1] + 4], [BX[0] - 9.6, BX[1] - 3], [paveX(3), 3]];
// trees: a loose grove where the ground is widest away from the Bower, a row on the street's park side
const GROVE = [];
for (let x = -56; x <= -24; x += 3.6) for (let y = -2; y <= 40; y += 3.4) {
  const p = [x + 1.3 * Math.sin(y * 1.7), y + 1.1 * Math.cos(x * 1.3)];
  if (inside(p, EXT) && polyDist(p, EXT) > 2.4 && !inside(p, bowerPoly) && polyDist(p, bowerPoly) > 3.5 && !inside(p, PARK) && polyDist(p, PATH, false) > 2.0 && polyDist(p, PATH2, false) > 2.0) GROVE.push(p);
}
const CROSSINGS = [{ at: [roadEdgeAt(31.5), 31.5], dir: unit(sub([paveX(36), 36], [paveX(27), 27])), w: 3.0, span: 9 }];
const SQUARE = EXT; // kept for the checks below
// ---------- checks
const checks = [];
const c = (name, v, min) => checks.push({ name, v: +v.toFixed(2), min, ok: v >= min });
c("Bower clear of the pavement (m)", Math.min(...bowerPoly.map((p) => polyDist(p, PAVE_LINE, false))), 3.0);
c("Bower clear of B's shop terrace (m)", Math.min(...bowerPoly.map((p) => polyDist(p, TERRACE_POLY))), 3.0);

c("Bower on park ground", bowerPoly.every((p) => inside(p, SQUARE) || inside(p, PARK)) ? 1 : 0, 1);
c("new park clear of J (m)", Math.min(...SQUARE.map((p) => polyDist(p, Jbox))), 1.0);
c("new ground never nearer the road than the pavement (m)", Math.min(...SQUARE.filter((p) => !PARK.some((q) => q[0] === p[0] && q[1] === p[1])).map((p) => distToRoad(p))), PAVE - 0.06);
const report = { new_park_m2: Math.round(area(EXT)), bower: BOWER, grove: GROVE.length, row: ROW.length, checks };
console.log(JSON.stringify(report, null, 1));

fs.writeFileSync(path.join(path.dirname(out), "centre.json"), JSON.stringify({ ROAD, PAVE_LINE, EXT, TERRACE_POLY, STREET, GROVE, ROW, BOWER, bowerPoly, PATH, PATH2, CROSSINGS, report }, null, 1));

// ---------- drawing over the base plan (reuse cityplan.cjs's base by running it to an svg string)
const base = require("child_process").execFileSync(process.execPath, [path.join(__dirname, "centre_base.cjs"), glbPath, ...(process.env.VIEW || "-26,12,42").split(",")], { maxBuffer: 1 << 28, env: { ...process.env, NOBLD: "1" } }).toString();
const [cx, cy, hw] = (process.env.VIEW || "-26,12,42").split(",").map(Number), W = 1400, sc = W / (2 * hw);
const X = (x) => (x - cx) * sc + W / 2, Y = (y) => W / 2 - (y - cy) * sc;
const pts = (P) => P.map(([x, y]) => `${X(x).toFixed(1)},${Y(y).toFixed(1)}`).join(" ");
let g = "";
// the scene's buildings as built: the CLT blocks from site.json and building C, the city's other boxes as they are
const site = JSON.parse(fs.readFileSync(sitePath, "utf8"));
const Cspec = JSON.parse(fs.readFileSync(path.join(__dirname, "../../../bower-blender/design/clt_C_site.json"), "utf8"));
const blocks = [...site.map((s) => ({ id: s.id, c: s.centre_plan_m, a: s.angle_deg, size: s.footprint_m, note: s.storeys + " st" })), { id: "C", c: Cspec.centre_m, a: 0, size: Cspec.footprint_m, note: Cspec.storeys + 1 + " st" }];
const built = new Set(blocks.map((b) => b.id));
for (const bl of D.blds) if (!built.has(bl.id) && bl.id !== "A") g += `<polygon points="${pts(bl.hull)}" fill="#c9c6bf" stroke="#888"/>` + `<text x="${X(bl.x)}" y="${Y(bl.y)}" font-family="Arial" font-size="14" text-anchor="middle" fill="#666">${bl.id} (city box)</text>`;
for (const bl of blocks) {
  const r = bl.a * Math.PI / 180, e = [Math.cos(r), Math.sin(r)], n = [-e[1], e[0]], [L, Wd] = bl.size;
  const P = [[-L / 2, -Wd / 2], [L / 2, -Wd / 2], [L / 2, Wd / 2], [-L / 2, Wd / 2]].map(([u, v]) => add(bl.c, add(mul(e, u), mul(n, v))));
  g += `<polygon points="${pts(P)}" fill="#d8c3a0" stroke="#6b4a1f" stroke-width="2"/>` + `<text x="${X(bl.c[0])}" y="${Y(bl.c[1]) + 8}" font-family="Arial" font-size="22" font-weight="bold" text-anchor="middle" fill="#3a2a12">${bl.id}</text>`;
}

const A = D.blds.find((b) => b.id === "A");
g += `<polygon points="${pts(A.hull)}" fill="#f6f4ef" stroke="#999" stroke-width="1.5" stroke-dasharray="5 4"/>`; // plot A, taken out
g += `<polygon points="${pts(PARK)}" fill="#7f9a62" stroke="#2f4a22" stroke-width="2"/>`;
g += `<polygon points="${pts(EXT)}" fill="#93ad72" stroke="#2f4a22" stroke-width="2.5"/>`;
g += `<polygon points="${pts(TERRACE_POLY)}" fill="#ece2cf" stroke="#8a6a3a" stroke-width="1"/>`;
g += `<polygon points="${pts([[STREET.from, STREET.south], [STREET.to, STREET.south], [STREET.to, STREET.north], [STREET.from, STREET.north]])}" fill="#ece2cf" stroke="none"/>`;
g += `<polygon points="${pts([[STREET.from + 3, STREET.lane[0]], [STREET.to, STREET.lane[0]], [STREET.to, STREET.lane[1]], [STREET.from + 3, STREET.lane[1]]])}" fill="#b9a68a" stroke="#7a6a52" stroke-width="1" stroke-dasharray="6 4"/>`;
g += `<rect x="${X(STREET.from + 0.6)}" y="${Y(STREET.lane[1])}" width="${2.4 * sc}" height="${5 * sc}" fill="none" stroke="#333" stroke-width="2" stroke-dasharray="2 3"/>`; // bollards where the street meets the park
for (const P of [PATH, PATH2]) g += `<polyline points="${pts(P)}" fill="none" stroke="#e8dcc0" stroke-width="${2.4 * sc}" stroke-linejoin="round" stroke-linecap="round"/>`;
g += `<polyline points="${pts(PAVE_LINE.filter((p) => p[1] >= -1))}" fill="none" stroke="#555" stroke-width="2" stroke-dasharray="3 3"/>`;
g += `<polygon points="${pts(bowerPoly)}" fill="#c9a26b" fill-opacity="0.85" stroke="#6b4a1f" stroke-width="3"/>`;
for (const t of [...GROVE, ...ROW]) g += `<circle cx="${X(t[0])}" cy="${Y(t[1])}" r="${2.6 * sc}" fill="#4f7a3a" fill-opacity="0.75" stroke="#2f4a22"/>`;
for (const k of CROSSINGS) { // zebra: stripes run with the traffic, laid one after another across the road
  const n = left(k.dir); for (let i = 0; i * 0.9 < k.span; i++) { const a = add(add(k.at, mul(n, i * 0.9 + 0.3)), mul(k.dir, -k.w / 2)); const b = add(a, mul(k.dir, k.w)); g += `<line x1="${X(a[0])}" y1="${Y(a[1])}" x2="${X(b[0])}" y2="${Y(b[1])}" stroke="#fff" stroke-width="${0.5 * sc}"/>`; }
}
const label = (p, t, s = 16, col = "#1d1d1d") => `<text x="${X(p[0])}" y="${Y(p[1])}" font-family="Arial" font-size="${s}" font-weight="bold" text-anchor="middle" fill="${col}">${t}</text>`;
g += label([BOWER.centre[0], BOWER.centre[1] + 0.5], "SECOND BOWER", 15) + label([BOWER.centre[0], BOWER.centre[1] - 1.5], "garden room", 12);
g += label([-38, 2], "THE PARK'S NEW WEST END", 15, "#203018") + label([-38, 0.2], "(plot A, the promenade's dead end, the empty ground)", 11, "#203018");
g += label([0, 0], "THE PARK (the hollow, unchanged)", 16, "#203018");
g += label([10, 25.6], "SHARED STREET: setts, one level, deliveries and bikes, no parking", 13) + label([10, 19.0], "trees and benches on the park side", 12) + label([10, 29.0], "shop terraces", 12);
g += label([-37.4, 36], "terrace", 11);
g += label([-48.8, 5], "pavement 4 m", 12) + label([-55, 30.5], "crossing", 12, "#fff");
g += label([-20.5, 21.2], "street ends at the park", 11);
const svg = base.replace("</svg>", g + `<text x="20" y="${W - 20}" font-family="Arial" font-size="15">West end: new park ${report.new_park_m2} m², ${GROVE.length} grove trees, ${ROW.length} street trees. Checks: ${checks.map((k) => `${k.name.replace(/ \(m\)/, "")} ${k.v}${k.ok ? " ok" : " FAIL"}`).join("; ")}</text></svg>`);
sharp(Buffer.from(svg)).png().toFile(out).then(() => console.log("wrote", out));
