// The base for centre.cjs: a true top-down plan of the website's city model (city.glb) as SVG on stdout.
// node centre_base.cjs <city.glb> <cx> <cy> <halfwidth>; NOBLD=1 leaves out the buildings.
const fs = require("fs");
const [glbPath, cxs, cys, hws] = process.argv.slice(2);
const b = fs.readFileSync(glbPath);
const jlen = b.readUInt32LE(12);
const j = JSON.parse(b.slice(20, 20 + jlen).toString());
const binStart = 20 + jlen + 8;
const bin = b.slice(binStart);
const SIZE = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const COMP = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };
function read(ai) {
  const a = j.accessors[ai], v = j.bufferViews[a.bufferView];
  const n = COMP[a.type], sz = SIZE[a.componentType], stride = v.byteStride || n * sz;
  const off = (v.byteOffset || 0) + (a.byteOffset || 0);
  const outA = new Float64Array(a.count * n);
  for (let i = 0; i < a.count; i++) for (let k = 0; k < n; k++) {
    const p = off + i * stride + k * sz;
    let x;
    switch (a.componentType) {
      case 5126: x = bin.readFloatLE(p); break;
      case 5122: x = bin.readInt16LE(p); if (a.normalized) x = Math.max(x / 32767, -1); break;
      case 5123: x = bin.readUInt16LE(p); if (a.normalized) x /= 65535; break;
      case 5120: x = bin.readInt8(p); if (a.normalized) x = Math.max(x / 127, -1); break;
      case 5121: x = bin.readUInt8(p); if (a.normalized) x /= 255; break;
      case 5125: x = bin.readUInt32LE(p); break;
    }
    outA[i * n + k] = x;
  }
  return outA;
}
const mats = (j.materials || []).map((m) => m.name);
const tris = []; // {mat, pts:[[x,y]...], h}
function walk(ni, T) {
  const n = j.nodes[ni];
  const t = n.translation || [0, 0, 0], s = n.scale || [1, 1, 1];
  const M = { t: [T.t[0] + T.s[0] * t[0], T.t[1] + T.s[1] * t[1], T.t[2] + T.s[2] * t[2]], s: [T.s[0] * s[0], T.s[1] * s[1], T.s[2] * s[2]] };
  if (n.mesh !== undefined) for (const p of j.meshes[n.mesh].primitives) {
    const P = read(p.attributes.POSITION), I = p.indices !== undefined ? read(p.indices) : null;
    const cnt = I ? I.length : P.length / 3;
    const v = (k) => { const q = I ? I[k] : k; return [M.t[0] + M.s[0] * P[q * 3], M.t[1] + M.s[1] * P[q * 3 + 1], M.t[2] + M.s[2] * P[q * 3 + 2]]; };
    for (let k = 0; k + 2 < cnt; k += 3) {
      const a = v(k), bb = v(k + 1), c = v(k + 2);
      tris.push({ mat: mats[p.material] || "?", node: n.name, pts: [a, bb, c].map((q) => [q[0], -q[2]]), h: Math.max(a[1], bb[1], c[1]) });
    }
  }
  for (const c of n.children || []) walk(c, M);
}
for (const r of j.scenes[0].nodes) walk(r, { t: [0, 0, 0], s: [1, 1, 1] });

const cx = +(cxs ?? -10), cy = +(cys ?? 10), hw = +(hws ?? 75);
const W = 1400, sc = W / (2 * hw);
const X = (x) => (x - cx) * sc + W / 2, Y = (y) => W / 2 - (y - cy) * sc;
const fill = { M_road: "#8d8f94", M_mark: "#ffffff", M_drawn: "#d9d6cf", M_figure: "#c33" };
let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${W}"><rect width="${W}" height="${W}" fill="#eceae4"/>`;
// grounds first (low), then buildings by height
const order = tris.slice().sort((a, b) => (a.mat === "M_drawn" && a.h > 0.5 ? 1 : 0) - (b.mat === "M_drawn" && b.h > 0.5 ? 1 : 0) || a.h - b.h);
for (const t of order) {
  if (t.mat === "M_figure") continue;
  if (process.env.NOBLD && t.mat === "M_drawn" && t.h > 0.5) continue;
  let f = fill[t.mat] || "#f0f";
  if (t.mat === "M_drawn") f = t.h > 0.5 ? `rgb(${Math.max(120, 200 - t.h * 2)},${Math.max(120, 196 - t.h * 2)},${Math.max(120, 190 - t.h * 2)})` : "#f6f4ef";
  if (t.mat === "M_mark") f = "#ffffff";
  svg += `<polygon points="${t.pts.map(([x, y]) => `${X(x).toFixed(1)},${Y(y).toFixed(1)}`).join(" ")}" fill="${f}" stroke="${f}" stroke-width="0.4"/>`;
}
// grid every 10 m
for (let g = Math.ceil((cx - hw) / 10) * 10; g <= cx + hw; g += 10) svg += `<text x="${X(g)}" y="14" font-family="Arial" font-size="11" fill="#555" text-anchor="middle">${g}</text><line x1="${X(g)}" y1="16" x2="${X(g)}" y2="26" stroke="#555"/>`;
for (let g = Math.ceil((cy - hw) / 10) * 10; g <= cy + hw; g += 10) svg += `<text x="4" y="${Y(g) + 4}" font-family="Arial" font-size="11" fill="#555">${g}</text>`;
svg += `<line x1="${W - 30 - 10 * sc}" y1="${W - 20}" x2="${W - 30}" y2="${W - 20}" stroke="#000" stroke-width="3"/><text x="${W - 30 - 5 * sc}" y="${W - 28}" font-family="Arial" font-size="13" text-anchor="middle">10 m</text>`;
svg += `<text x="${W - 40}" y="60" font-family="Arial" font-size="18" text-anchor="middle">N ↑</text></svg>`;
process.stdout.write(svg);
