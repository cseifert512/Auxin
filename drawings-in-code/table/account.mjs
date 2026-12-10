// What a design gives back, the parts that are geometry: the timber's volume, the faces of the blocks, and the share
// of a face the cover stands before. No figure about plants is made here: breadth and how far the cover has got
// come from the plants' voice (plants.cover), the timber's density from the building's book.

const isNum = (x) => typeof x === 'number' && Number.isFinite(x);
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

// a cover counts as standing before a face where its support is within this of the face, in front of it: a choice of
// this voice, not a figure about plants
/**
 * Figures the plant library does not hold yet, under the names its own session expects them to land with (9 December
 * 2026; vocabulary goes into its vocab.ts first). The voices look for each under exactly this name, so the day one
 * lands it is read, with its status, and nothing here changes. None is made up in the meantime.
 *   leafAreaIndex   model.json params: m2 of leaf for each m2 of cover
 *   transpiration   model.json params: litres of water one plant uses in a growing season
 *   density         model.json params: basic density of its wood, kg of dry wood for each m3 green (not a specific gravity)
 *   soilVolume      observations.json, quantity of a series by age: litres of soil a plant needs at that age
 *   wildlife        taxon.json, beside palette.role (at the top or within palette): its value to wildlife
 */
export const EXPECTS = { leafAreaIndex: 'organs.leafAreaIndex', transpiration: 'water.seasonTranspirationL', density: 'wood.basicDensityKgM3', soilVolume: 'roots.soilVolumeL', wildlife: 'wildlife' };
/** The words said with a name the library does not hold yet. */
export const NOT_YET = "the name the plant library's session expects it under; not there yet";

/** A figure of a kind's model.json params, where it is there with a value: { value, status, source, ... }, else null. */
export function heldParam(t, id) {
  const f = t?.model?.params?.[id];
  return f && typeof f === 'object' && f.value !== null && f.value !== undefined ? f : null;
}

/**
 * How much of dry wood's mass is carbon: about half. A figure about wood in general, not one kind, and ours, held for
 * the table: published, but recalled, not read.
 */
export const CARBON_SHARE_OF_DRY_WOOD = { id: 'wood.carbon_share_of_dry_mass', value: 0.5, unit: 'share of dry mass', status: 'published', read: false, source: "about half: the general figure for dry wood, as the IPCC's guidelines for national greenhouse gas inventories take it by default; ours, held for the table; recalled, not read" };
export const BEFORE_FACE_M = 2;
// the cell the face is read in, and the step along a support: sampling choices, not figures about plants
export const FACE_CELL_M = 0.1;
const STEP_M = 0.05;

/** The timber's volume: each member's length along its centre times its section, m3; members with no section named. */
export function timberVolume(centrelines) {
  let volume = 0;
  const unsized = [];
  for (const m of centrelines?.members ?? []) {
    const len = isNum(m.length_m) ? m.length_m : Array.isArray(m.points_m) ? m.points_m.slice(1).reduce((a, p, i) => a + dist(m.points_m[i], p), 0) : null;
    if (isNum(len) && isNum(m.width_m) && isNum(m.depth_m)) volume += len * m.width_m * m.depth_m;
    else unsized.push(m.id);
  }
  return { volume_m3: Math.round(volume * 1000) / 1000, members: (centrelines?.members ?? []).length, unsized };
}

/**
 * The four upright faces of each block: { block, face (north, east, south or west as drawn before turning), origin
 * (a lower corner), along (unit vector along the face), out (unit outward normal), width_m, height_m, base_m }.
 */
export function facesOf(structure) {
  const level = isNum(structure.site?.ground?.level_m) ? structure.site.ground.level_m : 0;
  const out = [];
  for (const b of Array.isArray(structure.blocks) ? structure.blocks : []) {
    if (!Array.isArray(b.at) || !Array.isArray(b.size) || !isNum(b.height_m)) continue;
    const [cx, cy] = b.at;
    const [w, d] = b.size;
    const a = ((isNum(b.turned) ? b.turned : 0) * Math.PI) / 180;
    const rot = ([x, y]) => [cx + x * Math.cos(a) - y * Math.sin(a), cy + x * Math.sin(a) + y * Math.cos(a)];
    const turn = ([x, y]) => [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)];
    const faces = [
      { face: 'south', from: [-w / 2, -d / 2], along: [1, 0], out: [0, -1], width: w },
      { face: 'east', from: [w / 2, -d / 2], along: [0, 1], out: [1, 0], width: d },
      { face: 'north', from: [w / 2, d / 2], along: [-1, 0], out: [0, 1], width: w },
      { face: 'west', from: [-w / 2, d / 2], along: [0, -1], out: [-1, 0], width: d },
    ];
    for (const f of faces) out.push({ block: b.id, face: f.face, origin: rot(f.from), along: turn(f.along), out: turn(f.out), width_m: f.width, height_m: b.height_m, base_m: level });
  }
  return out;
}

/** Where a point is against a face: u along it, v up it, n out from it (m). */
function onFace(f, p) {
  const dx = p[0] - f.origin[0];
  const dy = p[1] - f.origin[1];
  return { u: dx * f.along[0] + dy * f.along[1], v: p[2] - f.base_m, n: dx * f.out[0] + dy * f.out[1] };
}

/** The point `at` metres along a polyline. */
function pointAt(points, at) {
  let run = 0;
  for (let i = 1; i < points.length; i++) {
    const d = dist(points[i - 1], points[i]);
    if (run + d >= at - 1e-9) {
      const t = d > 0 ? Math.max(0, Math.min(1, (at - run) / d)) : 0;
      return points[i - 1].map((v, k) => v + (points[i][k] - v) * t);
    }
    run += d;
  }
  return points.at(-1);
}

/**
 * The share of each face behind the cover's outline, seen straight on: every grown stretch of every support within
 * BEFORE_FACE_M in front of the face, drawn as a band as broad as plants.cover says to each side (its base breadth on
 * wood that bears side shoots, its tip breadth beyond), cells of FACE_CELL_M counted once. An outline, not leaves:
 * the leaves inside it are not solid, and nothing here says how much light they let through.
 * `covers`: [{ route: plants.cover figures.route, by_phase }]; `supports`: Map id -> points. Returns
 * [{ block, face, area_m2, by_phase: { <phase>: { slow, fast } }, plants }] for faces with cover before them.
 */
export function wallShares(faces, covers, supports, phases) {
  const out = [];
  for (const f of faces) {
    const nu = Math.max(1, Math.round(f.width_m / FACE_CELL_M));
    const nv = Math.max(1, Math.round(f.height_m / FACE_CELL_M));
    const before = covers.filter((c) => c.route.some((x) => x.on && (supports.get(x.on) ?? []).some((p) => {
      const q = onFace(f, p);
      return q.n > 0 && q.n <= BEFORE_FACE_M && q.u >= 0 && q.u <= f.width_m && q.v >= 0 && q.v <= f.height_m;
    })));
    if (!before.length) continue;
    const byPhase = {};
    for (const ph of phases) {
      const row = {};
      for (const end of ['slow', 'fast']) {
        const cells = new Set();
        for (const c of before) {
          const b = c.by_phase?.[ph.id];
          if (!b?.breadth_m) continue;
          const grown = b[`${end}_m`];
          const bearing = b.bearing_m[end];
          let at = 0;
          for (const x of c.route) {
            const len = Math.abs(x.to_m - x.from_m);
            if (x.on && supports.get(x.on)) {
              const pts = supports.get(x.on);
              const dir = x.to_m >= x.from_m ? 1 : -1;
              for (let s = 0; s <= len && at + s <= grown; s += STEP_M) {
                const p = pointAt(pts, x.from_m + dir * s);
                const q = onFace(f, p);
                if (!(q.n > 0 && q.n <= BEFORE_FACE_M)) continue;
                const r = at + s <= bearing ? b.breadth_m[end].base : b.breadth_m[end].tip;
                const k = Math.ceil(r / FACE_CELL_M);
                const iu = Math.floor(q.u / FACE_CELL_M);
                const iv = Math.floor(q.v / FACE_CELL_M);
                for (let du = -k; du <= k; du++) {
                  for (let dv = -k; dv <= k; dv++) {
                    const u = iu + du;
                    const v = iv + dv;
                    if (u < 0 || v < 0 || u >= nu || v >= nv) continue;
                    if (Math.hypot((u + 0.5) * FACE_CELL_M - q.u, (v + 0.5) * FACE_CELL_M - q.v) <= r + FACE_CELL_M / 2) cells.add(u * nv + v);
                  }
                }
              }
            }
            at += len;
          }
        }
        row[end] = Math.round((cells.size / (nu * nv)) * 1000) / 1000;
      }
      byPhase[ph.id] = row;
    }
    out.push({ block: f.block, face: f.face, area_m2: Math.round(f.width_m * f.height_m * 10) / 10, by_phase: byPhase, plants: [...new Set(before.map((c) => c.plant))] });
  }
  return out;
}
