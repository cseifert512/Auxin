// Read-only: lists the separate buildings in city.glb near the park (connected pieces of the drawn meshes).
import fs from "node:fs";
import { pathToFileURL } from "node:url";
const [glb, threeDir] = process.argv.slice(2);
const THREE = await import(pathToFileURL(threeDir + "/build/three.module.js"));
const { GLTFLoader } = await import(pathToFileURL(threeDir + "/examples/jsm/loaders/GLTFLoader.js"));
const buf = fs.readFileSync(glb);
const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
const gltf = await new Promise((res, rej) => new GLTFLoader().parse(ab, "", res, rej));
gltf.scene.updateMatrixWorld(true);
const out = [];
gltf.scene.traverse((m) => {
  if (!m.isMesh || !/^drawn_q/.test(m.name)) return;
  const g = m.geometry, pos = g.attributes.position, idx = g.index;
  const n = pos.count, parent = new Int32Array(n).map((_, i) => i);
  const find = (a) => { while (parent[a] !== a) a = parent[a] = parent[parent[a]]; return a; };
  // join by triangles, and by coincident positions
  const key = new Map(), v = new THREE.Vector3();
  const P = [];
  for (let i = 0; i < n; i++) { v.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld); P.push(v.clone());
    const k = v.toArray().map((x) => x.toFixed(2)).join(","); if (key.has(k)) parent[find(i)] = find(key.get(k)); else key.set(k, i); }
  const T = idx ? idx.count : n;
  for (let t = 0; t < T; t += 3) { const a = idx ? idx.getX(t) : t, b = idx ? idx.getX(t + 1) : t + 1, c = idx ? idx.getX(t + 2) : t + 2; parent[find(a)] = find(b); parent[find(a)] = find(c); }
  const groups = new Map();
  for (let i = 0; i < n; i++) { const r = find(i); if (!groups.has(r)) groups.set(r, []); groups.get(r).push(P[i]); }
  for (const pts of groups.values()) {
    const bb = new THREE.Box3().setFromPoints(pts); const c = bb.getCenter(new THREE.Vector3());
    if (Math.hypot(c.x, c.z) > 110) continue;
    const h = bb.max.y - bb.min.y; if (h < 2.5) continue;
    // footprint: convex hull of points at the base, in plan (x east, y north = -z)
    const base = pts.filter((p) => p.y < bb.min.y + 0.5).map((p) => [p.x, -p.z]);
    const hull = convex(base);
    out.push({ mesh: m.name, cx: +c.x.toFixed(1), cz: +c.z.toFixed(1), w: +(bb.max.x - bb.min.x).toFixed(1), d: +(bb.max.z - bb.min.z).toFixed(1), base: +bb.min.y.toFixed(1), h: +h.toFixed(1), dist: +Math.hypot(c.x, c.z).toFixed(1), hull: hull.map((p) => p.map((x) => +x.toFixed(1))) });
  }
});
function convex(p) { p = [...new Map(p.map((q) => [q.join(), q])).values()].sort((a, b) => a[0] - b[0] || a[1] - b[1]); if (p.length < 3) return p;
  const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]); const lo = [], up = [];
  for (const q of p) { while (lo.length >= 2 && cr(lo.at(-2), lo.at(-1), q) <= 0) lo.pop(); lo.push(q); }
  for (const q of p.reverse()) { while (up.length >= 2 && cr(up.at(-2), up.at(-1), q) <= 0) up.pop(); up.push(q); }
  return lo.slice(0, -1).concat(up.slice(0, -1)); }
out.sort((a, b) => a.dist - b.dist);
fs.writeFileSync(process.argv[4], JSON.stringify(out, null, 1));
for (const o of out) console.log(o.mesh, "centre", o.cx, o.cz, "size", o.w, "x", o.d, "h", o.h, "base", o.base, "dist", o.dist, "hull pts", o.hull.length);
