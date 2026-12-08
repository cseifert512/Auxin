// Elevation and section sketches for the new building types. Metres, y up, drawn as -y. Returns SVG strings.
// Runs in the page and in node (look2.cjs). Needs D (the measured buildings).
function makeSketches(D) {
const f = (v) => +v.toFixed(2);
const pd = (pts) => "M" + pts.map((p) => f(p[0]) + " " + f(-p[1])).join(" L");
const line = (x1, y1, x2, y2, c = "") => `<line${c ? ` class="${c}"` : ""} x1="${f(x1)}" y1="${f(-y1)}" x2="${f(x2)}" y2="${f(-y2)}"/>`;
let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
// profile: radius at height, through [[y, r]] points, Hermite with averaged tangents
function prof(pts, y) {
  if (y <= pts[0][0]) return pts[0][1];
  if (y >= pts[pts.length - 1][0]) return pts[pts.length - 1][1];
  let i = 0; while (pts[i + 1][0] < y) i++;
  const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
  const h = p2[0] - p1[0], t = (y - p1[0]) / h;
  const m1 = (p2[1] - p0[1]) / (p2[0] - p0[0]) * h, m2 = (p3[1] - p1[1]) / (p3[0] - p1[0]) * h;
  const t2 = t * t, t3 = t2 * t;
  return (2 * t3 - 3 * t2 + 1) * p1[1] + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * p2[1] + (t3 - t2) * m2;
}
function arch(x0, x1, spring, apex, y = 0) {
  const m = (x0 + x1) / 2, w = x1 - x0, rise = apex - spring;
  return `<path d="M${f(x0)} ${f(-(y + spring))} C${f(x0)} ${f(-(y + spring + rise * 0.55))} ${f(m - w * 0.2)} ${f(-(y + apex - rise * 0.14))} ${f(m)} ${f(-(y + apex))} C${f(m + w * 0.2)} ${f(-(y + apex - rise * 0.14))} ${f(x1)} ${f(-(y + spring + rise * 0.55))} ${f(x1)} ${f(-(y + spring))}"/>`;
}
function bundle(x, y0, y1, n = 3, gap = 0.14) { let s = ""; for (let k = 0; k < n; k++) { const o = (k - (n - 1) / 2) * gap; s += line(x + o, y0, x + o, y1); } return s; }
// arcade: pointed vaults on bundled piers along a street front, shop glass set back behind
function arcade(x0, x1, bays, spring, apex, y = 0) {
  let s = "", g = "";
  const w = (x1 - x0) / bays;
  for (let i = 0; i <= bays; i++) s += bundle(x0 + i * w, y, y + spring, 3);
  for (let i = 0; i < bays; i++) {
    s += arch(x0 + i * w, x0 + (i + 1) * w, spring, apex, y);
    for (const d of [-1, 1]) s += `<path d="M${f(x0 + i * w + (d > 0 ? 0 : w))} ${f(-(y + spring))} Q${f(x0 + i * w + (d > 0 ? 0.25 : w - 0.25))} ${f(-(y + apex - 0.2))} ${f(x0 + i * w + (d > 0 ? w * 0.3 : w * 0.7))} ${f(-(y + apex + 0.05))}"/>`;
    for (let k = 1; k < 4; k++) g += line(x0 + i * w + k * w / 4, y, x0 + i * w + k * w / 4, y + spring - 0.2, "glz");
  }
  return `<g class="glzg">${g}</g><g class="tim">${s}</g>`;
}
function person(x, y = 0, s = 1) { return `<g class="ink"><circle cx="${f(x)}" cy="${f(-(y + 1.58 * s))}" r="${f(0.13 * s)}"/><path d="M${f(x)} ${f(-(y + 1.45 * s))} L${f(x)} ${f(-(y + 0.85 * s))} M${f(x - 0.18 * s)} ${f(-y)} L${f(x)} ${f(-(y + 0.85 * s))} L${f(x + 0.16 * s)} ${f(-y)} M${f(x - 0.25 * s)} ${f(-(y + 1.05 * s))} L${f(x)} ${f(-(y + 1.35 * s))} L${f(x + 0.22 * s)} ${f(-(y + 1.0 * s))}"/></g>`; }
function sitter(x, y = 0) { return `<g class="ink"><circle cx="${f(x)}" cy="${f(-(y + 1.2))}" r="0.13"/><path d="M${f(x)} ${f(-(y + 1.07))} L${f(x)} ${f(-(y + 0.48))} L${f(x + 0.45)} ${f(-(y + 0.48))} L${f(x + 0.45)} ${f(-y)} M${f(x - 0.3)} ${f(-(y + 0.45))} L${f(x + 0.2)} ${f(-(y + 0.45))}"/></g>`; }
function table(x, y = 0) { return `<g class="ink"><path d="M${f(x - 0.4)} ${f(-(y + 0.75))} L${f(x + 0.4)} ${f(-(y + 0.75))} M${f(x)} ${f(-(y + 0.75))} L${f(x)} ${f(-y)}"/></g>`; }
function tuft(x, y, w = 1.2) { let s = ""; for (let a = x - w / 2; a < x + w / 2; a += 0.35) s += `<path d="M${f(a)} ${f(-y)} q${f(0.1 + rnd() * 0.2)} ${f(-(0.5 + rnd() * 0.6))} ${f(0.35)} ${f(-(0.7 + rnd() * 0.5))}"/>`; return `<g class="vine">${s}</g>`; }
function hang(x, y, len) { let d = `M${f(x)} ${f(-y)}`; for (let t = 0.4; t < len; t += 0.4) d += ` L${f(x + Math.sin(t * 2.3 + x) * 0.12)} ${f(-(y - t))}`; return `<path class="vine" d="${d}"/><ellipse class="lf" cx="${f(x)}" cy="${f(-(y - len))}" rx="0.18" ry="0.1"/>`; }
function tree(x, y, h) {
  let s = `<path class="trunk" d="M${f(x)} ${f(-y)} Q${f(x + 0.2)} ${f(-(y + h * 0.35))} ${f(x)} ${f(-(y + h * 0.55))}"/>`;
  for (let k = 0; k < 7; k++) { const a = k / 7 * Math.PI * 2; s += `<circle class="crown" cx="${f(x + Math.cos(a) * h * 0.2)}" cy="${f(-(y + h * 0.72 + Math.sin(a) * h * 0.12))}" r="${f(h * (0.17 + rnd() * 0.06))}"/>`; }
  return s;
}
function vineUp(pts) { // a climber along a list of points, leaves on alternate sides
  let d = pd(pts), lv = "";
  for (let i = 2; i < pts.length; i += 3) lv += `<ellipse class="lf" cx="${f(pts[i][0] + (i % 2 ? 0.3 : -0.3))}" cy="${f(-pts[i][1])}" rx="0.3" ry="0.15"/>`;
  return `<path class="vine" d="${d}"/>${lv}`;
}
// woven skin on a surface of revolution: strands of both hands, tighter low, opening as they climb.
// Returns back strands, front strands and climbers separately so floors can sit between them.
function weave(cx, y0, y1, P, { n = 14, turns = 0.95, k = 2, climb = [] } = {}) {
  let back = "", front = "", vines = "";
  for (const hand of [1, -1]) for (let i = 0; i < n; i++) {
    const th0 = 2 * Math.PI * i / n + (hand > 0 ? 0 : Math.PI / n);
    let seg = [], vis = null, cseg = [];
    const reach = (climb.find((c) => c[0] === i && c[1] === hand) || [])[2] || 0;
    const flush = () => { if (seg.length > 1) { if (vis) front += `<path d="${pd(seg)}"/>`; else back += `<path d="${pd(seg)}"/>`; } seg = []; };
    for (let y = y0; y <= y1 + 1e-6; y += 0.2) {
      const t = (y - y0) / (y1 - y0), ph = turns * 2 * Math.PI * (0.3 * t + 0.7 * (1 - Math.pow(1 - t, k)));
      const a = th0 + hand * ph, r = prof(P, y), x = cx + r * Math.sin(a), v = Math.cos(a) > 0;
      if (vis !== null && v !== vis) { seg.push([x, y]); flush(); }
      vis = v; seg.push([x, y]);
      if (v && y < y0 + reach) cseg.push([x, y]); else if (cseg.length) { if (cseg.length > 3) vines += vineUp(cseg); cseg = []; }
    }
    flush();
    if (cseg.length > 3) vines += vineUp(cseg);
  }
  return { back: `<g class="bk">${back}</g>`, front: `<g class="tim wv">${front}</g>`, vines };
}
function heights(x, list) { return list.map(([h, t]) => `${line(x - 0.6, h, x + 0.6, h, "dim")}<text x="${f(x + 0.9)}" y="${f(-h + 0.45)}">${t}</text>`).join(""); }
function sheet(w, boxH, body, dimX, dims, x0 = 0) {
  const W = dimX + 3 + Math.max(...dims.map((d) => d[1].length)) * 0.76 + 1.5, H = Math.max(boxH, ...dims.map((d) => d[0])) + 2.5;
  return `<svg viewBox="-1.5 ${f(-H + 0.6)} ${f(W)} ${f(H)}" role="img" style="aspect-ratio:${f(W)}/${f(H)};width:min(100%,${Math.round(W * 13)}px)"><rect class="old" x="${x0}" y="${-boxH}" width="${w}" height="${boxH}"/>${line(-1.5, 0, W - 1.5, 0, "gl")}${body}${heights(dimX, dims)}</svg>`;
}

// ---- C, the Basket: the park's east wall, seen from the park. 24 m face, 24.9 m box.
const C = (() => {
  const cx = 12, so = 1.3;
  const P = [[4.5, 11.3], [8.5, 10.0], [14, 11.3], [18.5, 11.9], [22, 11.1], [23.7, 10.4], [26.6, 11.4]];
  const wv = weave(cx, 4.5, 26.6, P, { n: 14, turns: 0.9, k: 2.1, climb: [[0, 1, 12], [4, 1, 8], [9, 1, 14], [2, -1, 10], [7, -1, 6], [11, -1, 11]] });
  const floors = [4.5, 7.7, 10.9, 14.1, 17.3, 20.5, 23.7];
  let inside = "";
  floors.forEach((y, i) => {
    const r = prof(P, y) - so;
    inside += line(cx - r, y, cx + r, y, "slab");
    if (i < floors.length - 1) {
      const r2 = Math.min(r, prof(P, floors[i + 1]) - so) - 0.3;
      for (let x = cx - r2 + 0.7; x < cx + r2; x += 1.6) inside += line(x, y + 0.1, x, floors[i + 1] - 0.15, "glz");
      inside += tuft(cx - r - 0.5, y, 0.9) + tuft(cx + r + 0.5, y, 0.9);
    }
  });
  const people = person(cx - (prof(P, 10.9) - so) - 0.55, 10.9) + person(cx + (prof(P, 17.3) - so) + 0.6, 17.3) + person(cx + (prof(P, 14.1) - so) + 0.5, 14.1) + sitter(cx - (prof(P, 20.5) - so) - 0.9, 20.5) + person(9.5, 23.7) + person(16.8, 23.7);
  const crown = line(cx - prof(P, 26.6), 26.6, cx + prof(P, 26.6), 26.6, "rim") + tree(7.4, 23.7, 4.2) + tree(15.2, 23.7, 3.4) + tuft(12, 23.7, 3);
  const street = arcade(0.4, 23.6, 6, 2.7, 4.4) + person(2.2) + table(6.4) + sitter(5.6) + person(14.6) + person(18.9) + table(20.6);
  const hangs = [7.7, 10.9, 14.1, 17.3, 20.5].map((y) => hang(cx - prof(P, y) + so - 0.6, y, 1.4 + rnd()) + hang(cx + prof(P, y) - so + 0.6, y, 1.2 + rnd())).join("");
  return sheet(24, 24.9, wv.back + inside + street + wv.front + wv.vines + hangs + people + crown, 25.6,
    [[26.6, "26.6 crown"], [24.9, "24.9 old box"], [23.7, "roof garden"], [4.5, "shops"]]);
})();

// ---- E, the Cascade: seen from the park, a hill of vaulted terraces with gardens pouring over every edge. 33.5 m long, 28.2 m box.
const E = (() => {
  const W = 33.5;
  let glass = "", wood = "", green = "", life = "";
  const band = (x0, x1, y0, y1, mid) => { let g = line(x0, y0, x1, y0, "slab"); if (mid) g += line(x0, mid, x1, mid, "slab"); for (let x = x0 + 0.8; x < x1; x += 1.5) g += line(x, y0 + 0.1, x, y1 - 0.1, "glz"); return g; };
  const curtain = (x0, x1, y) => { let c = ""; for (let x = x0 + 0.2; x < x1; x += 0.36) { const clump = Math.sin(x * 0.9) * 0.5 + Math.sin(x * 2.3) * 0.3; if (clump > -0.15) c += hang(x, y, 0.8 + (clump + 0.2) * 3.2 + rnd() * 0.8); } return c + tuft((x0 + x1) / 2, y, x1 - x0 - 0.4); };
  const loggias = (x0, x1, bays, y, spring, apex) => { const w = (x1 - x0) / bays; let r = ""; for (let i = 0; i <= bays; i++) r += bundle(x0 + i * w, y, y + spring, 3); for (let i = 0; i < bays; i++) r += arch(x0 + i * w, x0 + (i + 1) * w, spring, apex, y); return r; };
  // street level: shops under a run of vaults the full length
  wood += arcade(0.3, W - 0.3, 9, 2.8, 4.4);
  glass += band(0.8, W - 0.8, 4.5, 10.9, 7.7);
  // three terraces, each set back and shorter, each with its own run of vaults
  const rows = [[10.9, 0.8, W - 0.8, 2.6, W - 2.6, 8, 14.1, 17.3], [17.3, 2.6, W - 2.6, 5.0, W - 5.0, 7, 20.5, 23.7]];
  for (const [y, e0, e1, x0, x1, bays, mid, top] of rows) {
    green += curtain(e0, e1, y);
    wood += loggias(x0, x1, bays, y, 1.9, 3.1);
    glass += band(x0 + 0.4, x1 - 0.4, y + 3.1, top, mid > y + 3.1 ? mid : 0);
    glass += line(e0, y, e1, y, "slab");
  }
  green += curtain(5.0, W - 5.0, 23.7);
  glass += line(5.0, 23.7, W - 5.0, 23.7, "slab");
  // the crown: a long room along the top terrace
  const x0 = 8.6, x1 = W - 8.6, y = 23.7, m = W / 2;
  wood += loggias(x0, x1, 5, y, 2.0, 3.2);
  const roof = `M${f(x0)} ${f(-(y + 2))} C${f(x0 + 0.3)} ${f(-(y + 3.9))} ${f(m - 5)} ${f(-(y + 4.2))} ${f(m)} ${f(-(y + 4.2))} C${f(m + 5)} ${f(-(y + 4.2))} ${f(x1 - 0.3)} ${f(-(y + 3.9))} ${f(x1)} ${f(-(y + 2))}`;
  let lat = ""; for (let x = x0 - 8; x < x1 + 8; x += 1.1) lat += `<path d="M${f(x)} ${f(-(y + 2.6))} Q${f(x + 2.5)} ${f(-(y + 4.4))} ${f(x + 5.5)} ${f(-(y + 4.6))}"/><path d="M${f(x + 5.5)} ${f(-(y + 2.6))} Q${f(x + 3)} ${f(-(y + 4.4))} ${f(x)} ${f(-(y + 4.6))}"/>`;
  wood += `<path d="${roof}"/><clipPath id="ecl"><path d="${roof} L${f(x1)} ${f(-(y + 3.1))} L${f(x0)} ${f(-(y + 3.1))} Z"/></clipPath><g clip-path="url(#ecl)" class="wv">${lat}</g>`;
  // trees and people on the terraces, climbers up the street piers
  life += tree(27.6, 10.9, 3.8) + tree(6.2, 17.3, 3.2) + tree(21.5, 23.7, 2.8) + tree(1.6, 10.9, 2.6);
  life += person(9.4, 10.9) + sitter(15.2, 10.9) + table(16.1, 10.9) + person(23.8, 17.3) + person(12.3, 17.3) + person(16, 23.7) + sitter(18.4, 23.7);
  life += person(1.6) + table(5.4) + sitter(4.6) + person(13.2) + person(14.0) + person(24.4) + table(29.8) + sitter(29.0);
  for (const px of [0.3, 11.43, 22.57]) life += vineUp(Array.from({ length: 13 }, (_, i) => [px + Math.sin(i * 1.1) * 0.25, i * 0.33]));
  return sheet(W, 28.2, `<g class="glzg">${glass}</g><g class="tim">${wood}</g>${green}${life}`, W + 1.6,
    [[28.2, "28.2 old box, 27.9 new"], [23.7, "top terrace"], [17.3, "terrace"], [10.9, "terrace"], [4.5, "shops"]]);
})();

// ---- L, the Tree House: the tallest box becomes the tallest tree. 16 m face, 31.5 m box.
const L = (() => {
  const cx = 8;
  let trunk = "", wood = "", homes = "", life = "";
  // roots: four bundles that flare at the foot and gather into one trunk at 9 m
  for (const fx of [1.4, 4.7, 11.3, 14.6]) for (let k = 0; k < 4; k++) {
    const o = (k - 1.5), foot = fx + o * 0.45, mid = fx * 0.75 + cx * 0.25 + o * 0.12, tr = cx + (fx - cx) * 0.18 + o * 0.1;
    trunk += `<path d="M${f(foot)} 0 C${f(foot + (cx - fx) * 0.02)} -2.2 ${f(mid)} -3.4 ${f(mid)} -5 S${f(tr)} -8 ${f(tr)} -9.2"/>`;
  }
  // the trunk: sixteen members swaying gently from 9 m to the crown
  for (let k = 0; k < 8; k++) { const o = (k - 3.5) * 0.26, pts = []; for (let y = 9.2; y <= 28.6; y += 0.4) pts.push([cx + o + Math.sin(y * 0.33 + k * 0.4) * 0.22, y]); trunk += `<path d="${pd(pts)}"/>`; }
  // pods: floors on Y forks, turning round the trunk, cantilevered to alternate sides
  const pods = [[9.6, -1], [13.2, 1], [16.8, -1], [20.4, 1], [24.0, -1]];
  for (const [y, side] of pods) {
    const near = cx - side * 1.6, far = side > 0 ? 15.6 : 0.4, a = Math.min(near, far), b = Math.max(near, far);
    for (const d of [0, 0.35, 0.7]) wood += `<path d="M${f(cx + side * (0.5 + d * 0.4))} ${f(-(y - 3.0))} C${f(cx + side * (1.2 + d))} ${f(-(y - 1.6))} ${f(cx + side * (3.4 + d * 2))} ${f(-(y - 0.6))} ${f(far - side * (1.6 - d * 1.4))} ${f(-(y - 0.05))}"/>`;
    homes += line(a, y, b, y, "slab") + `<rect class="pod" x="${f(a + 0.5)}" y="${f(-(y + 2.7))}" width="${f(b - a - 1)}" height="2.7" rx="0.9"/>`;
    for (let x = a + 1.4; x < b - 1; x += 1.3) homes += line(x, y + 0.2, x, y + 2.5, "glz");
    const rail = side > 0 ? b : a; for (let k = 0; k < 6; k++) wood += line(rail - side * k * 0.22, y, rail - side * k * 0.22, y + 0.95);
    wood += line(rail, y + 0.95, rail - side * 1.2, y + 0.95);
    life += [0, 0.4, 0.8].map((d) => hang(rail - side * d, y, 1.6 + rnd() * 1.8)).join("") + person(rail - side * 0.9, y);
  }
  // crown: branches flare into a net over a roof garden
  const cy = 27.8, net = [];
  for (let k = -6; k <= 6; k++) wood += `<path d="M${f(cx + k * 0.22)} ${f(-cy)} C${f(cx + k * 0.5)} ${f(-(cy + 1.6))} ${f(cx + k * 1.0)} ${f(-(cy + 2.8))} ${f(cx + k * 1.25)} ${f(-(cy + 3.5))}"/>`;
  wood += `<path d="M${f(cx - 7.5)} ${f(-(cy + 3.5))} Q${f(cx)} ${f(-(cy + 3.9))} ${f(cx + 7.5)} ${f(-(cy + 3.5))}"/>`;
  homes += line(cx - 4.5, cy + 1.2, cx + 4.5, cy + 1.2, "slab");
  life += tree(cx - 2.2, cy + 1.2, 2.6) + person(cx + 2.2, cy + 1.2) + tuft(cx + 0.5, cy + 1.2, 2);
  // climbers up two root bundles, and the shop between the roots
  life += vineUp(Array.from({ length: 34 }, (_, i) => [4.7 + Math.sin(i * 0.9) * 0.3 + (i > 14 ? (i - 14) * 0.08 : 0), i * 0.35]));
  life += vineUp(Array.from({ length: 28 }, (_, i) => [11.3 - Math.sin(i * 0.8) * 0.3 - (i > 12 ? (i - 12) * 0.08 : 0), i * 0.35]));
  let shop = ""; for (let x = 2.6; x < 13.5; x += 1.1) shop += line(x, 0, x, 3.4, "glz");
  shop += line(2.4, 3.4, 13.6, 3.4, "slab");
  life += person(3.4) + table(9.4) + sitter(8.6) + person(12.6) + person(-0.8);
  return sheet(16, 31.5, `<g class="glzg">${shop}</g><g class="tim tree">${trunk}</g>${homes}<g class="tim tree">${wood}</g>${life}`, 17.4,
    [[31.7, "31.7 crown, box 31.5"], [9.6, "first homes"], [3.4, "shop"]]);
})();
return { C, E, L };
}
