// What a grown planting hides: for each neighbour (structure.json `blocks`) seen from each place (the eye at sitting
// height over its middle) and from each view's `from`, the share of the neighbour's face hidden, year by year, at
// midsummer of each phase.
//
// It reads a grown run in the plant library's render contract (sim/render-data.ts toRenderData): every stem as points
// with the day each was laid down and cut, and every leaf with its place, length and days on the plant. Thickness is
// given there only at the end of the run, so a stem is taken as thin as a growing tip (the run's own tipRadiusMm) in
// every year: what stems hide is a floor. A leaf is taken as the library's light model takes it: a disc of the
// silhouette its length gives (sim/view.ts leafSilhouetteAreaM2), of which a share stands in the way from any one
// direction (light/model.ts leafProjection, a provisional assumption): what leaves hide is a guess. Timber and cables
// hide what the drawing gives them, the lines there that year (lines.<id>.phases). The neighbour's face is sampled on
// a grid (SAMPLE_M), and a sample counts as hidden when the line from the eye to it passes through anything.

import { SITTING_M, blocksOf, lineThere, phasesOf } from '../table/sun.mjs';
import { canopyOf } from './cover.mjs';

/** How finely a neighbour's face is sampled, m: a sampling figure, not one about plants. */
export const SAMPLE_M = 0.25;

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

/** The least distance between segment p0-p1 and segment q0-q1, and the parameter along p0-p1 where it falls. */
function segDist(p0, p1, q0, q1) {
  const u = sub(p1, p0);
  const v = sub(q1, q0);
  const w = sub(p0, q0);
  const a = dot(u, u);
  const b = dot(u, v);
  const c = dot(v, v);
  const d = dot(u, w);
  const e = dot(v, w);
  const D = a * c - b * b;
  let sN;
  let sD = D;
  let tN;
  let tD = D;
  if (D < 1e-12) {
    sN = 0;
    sD = 1;
    tN = e;
    tD = c;
  } else {
    sN = b * e - c * d;
    tN = a * e - b * d;
    if (sN < 0) {
      sN = 0;
      tN = e;
      tD = c;
    } else if (sN > sD) {
      sN = sD;
      tN = e + b;
      tD = c;
    }
  }
  if (tN < 0) {
    tN = 0;
    if (-d < 0) sN = 0;
    else if (-d > a) sN = sD;
    else {
      sN = -d;
      sD = a;
    }
  } else if (tN > tD) {
    tN = tD;
    if (-d + b < 0) sN = 0;
    else if (-d + b > a) sN = sD;
    else {
      sN = -d + b;
      sD = a;
    }
  }
  const sc = Math.abs(sN) < 1e-12 ? 0 : sN / sD;
  const tc = Math.abs(tN) < 1e-12 ? 0 : tN / tD;
  const dP = [w[0] + sc * u[0] - tc * v[0], w[1] + sc * u[1] - tc * v[1], w[2] + sc * u[2] - tc * v[2]];
  return { d: Math.hypot(...dP), s: sc };
}

/** The least distance from a point to segment p0-p1, and the parameter along it. */
function pointDist(c, p0, p1) {
  const u = sub(p1, p0);
  const L = dot(u, u);
  const s = L > 0 ? Math.max(0, Math.min(1, dot(sub(c, p0), u) / L)) : 0;
  return { d: Math.hypot(...sub(c, [p0[0] + s * u[0], p0[1] + s * u[1], p0[2] + s * u[2]])), s };
}

/** The sample points of the faces of a box seen from an eye: the sides it is outside of, and the top if it is above. */
export function facesSeen(block, eye, step = SAMPLE_M) {
  const f = block.footprint;
  const top = block.heightM;
  const out = [];
  for (let i = 0; i < f.length; i++) {
    const a = f[i];
    const b = f[(i + 1) % f.length];
    // outward normal of an anticlockwise footprint
    const n = [b[1] - a[1], -(b[0] - a[0])];
    if ((eye[0] - a[0]) * n[0] + (eye[1] - a[1]) * n[1] <= 0) continue;
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const nu = Math.max(1, Math.round(len / step));
    const nv = Math.max(1, Math.round(top / step));
    const off = [(n[0] / len) * 1e-3, (n[1] / len) * 1e-3]; // a hair off the face, so the face does not hide itself
    for (let u = 0; u < nu; u++) for (let v = 0; v < nv; v++) {
      const s = (u + 0.5) / nu;
      out.push([a[0] + s * (b[0] - a[0]) + off[0], a[1] + s * (b[1] - a[1]) + off[1], ((v + 0.5) / nv) * top]);
    }
  }
  if (eye[2] > top) {
    const xs = f.map((p) => p[0]);
    const ys = f.map((p) => p[1]);
    const inside = (x, y) => {
      let k = false;
      for (let i = 0, j = f.length - 1; i < f.length; j = i++) if ((f[i][1] > y) !== (f[j][1] > y) && x < ((f[j][0] - f[i][0]) * (y - f[i][1])) / (f[j][1] - f[i][1]) + f[i][0]) k = !k;
      return k;
    };
    for (let x = Math.min(...xs) + step / 2; x < Math.max(...xs); x += step) for (let y = Math.min(...ys) + step / 2; y < Math.max(...ys); y += step) if (inside(x, y)) out.push([x, y, top + 1e-3]);
  }
  return out;
}

/** The eyes the neighbours are seen from: each place's middle at sitting height (its own sit_m where given), each view's from. */
export function eyesOf(structure) {
  const level = typeof structure.site?.ground?.level_m === 'number' ? structure.site.ground.level_m : 0;
  const eyes = [];
  for (const pl of Array.isArray(structure.places) ? structure.places : []) {
    if (!pl || typeof pl.id !== 'string' || !Array.isArray(pl.at)) continue;
    const sit = typeof pl.sit_m === 'number' ? pl.sit_m : SITTING_M.value;
    eyes.push({ id: pl.id, kind: 'place', at: [pl.at[0], pl.at[1], level + sit], sitAssumed: typeof pl.sit_m !== 'number' });
  }
  for (const v of Array.isArray(structure.views) ? structure.views : []) {
    const from = v?.from ?? v?.from_m;
    if (v && typeof v.id === 'string' && Array.isArray(from) && from.length === 3) eyes.push({ id: v.id, kind: 'view', at: from });
  }
  return eyes;
}

/** Segments that stand in the way: [p0, p1, radius m]. */
function timberSegments(structure, centrelines, year) {
  const out = [];
  for (const l of centrelines.members ?? []) {
    if (!lineThere(structure, l.id, year) || !Array.isArray(l.points_m) || !(l.width_m > 0 && l.depth_m > 0)) continue;
    // a member seen from any side as the round bar of equal girth, as the light model takes it
    const r = (l.width_m + l.depth_m) / Math.PI;
    for (let i = 1; i < l.points_m.length; i++) out.push([l.points_m[i - 1], l.points_m[i], r]);
  }
  for (const c of structure.cables ?? []) {
    if (!Array.isArray(c.points_m) || !(c.diameter_mm > 0)) continue;
    for (let i = 1; i < c.points_m.length; i++) out.push([c.points_m[i - 1], c.points_m[i], c.diameter_mm / 2000]);
  }
  return out;
}

/** The grown stems standing on a day, each segment at the run's tip radius (a floor): [p0, p1, radius m]. */
function stemSegments(growth, day) {
  const r = (growth.thickening?.tipRadiusMm ?? 0) / 1000;
  const out = [];
  for (const s of growth.stems) {
    const pt = (i) => [s.contact[3 * i] + s.away[3 * i] * r, s.contact[3 * i + 1] + s.away[3 * i + 1] * r, s.contact[3 * i + 2] + s.away[3 * i + 2] * r];
    const on = (i) => s.bornDay[i] <= day && (s.removedDay[i] < 0 || s.removedDay[i] > day);
    for (let i = 1; i < s.bornDay.length; i++) if (on(i - 1) && on(i)) out.push([pt(i - 1), pt(i), r]);
  }
  return out;
}

/** The leaves on the plant and in leaf on a day, each as a disc facing the eye: [centre, radius m]. */
function leafDiscs(growth, day, year, silhouette, projection) {
  const season = new Map(growth.seasons.filter((x) => x.year === year).map((x) => [x.plantId, x]));
  const out = [];
  for (const l of growth.leaves) {
    if (l.bornDay > day || (l.removedDay >= 0 && l.removedDay <= day)) continue;
    if (l.firstYear > year || (l.lastYear !== null && l.lastYear < year)) continue;
    if (!l.evergreen) {
      const s = season.get(l.plantId);
      if (s && (day < s.leafFlush[0] || day > s.leafFall[1])) continue;
    }
    out.push([l.position, Math.sqrt((silhouette(l.lengthM) * projection) / Math.PI)]);
  }
  return out;
}

/** The share of samples whose line from the eye passes through any of the things given. */
function shareHidden(eye, samples, segs, discs = []) {
  if (!samples.length) return null;
  let hidden = 0;
  for (const p of samples) {
    let hit = false;
    for (const [a, b, r] of segs) {
      const { d, s } = segDist(eye, p, a, b);
      if (d < r && s > 1e-6 && s < 1 - 1e-6) {
        hit = true;
        break;
      }
    }
    if (!hit) {
      for (const [c, r] of discs) {
        const { d, s } = pointDist(c, eye, p);
        if (d < r && s > 1e-6 && s < 1 - 1e-6) {
          hit = true;
          break;
        }
      }
    }
    if (hit) hidden += 1;
  }
  return hidden / samples.length;
}

/** Whether the segment p0-p1 passes through a block (its footprint a rectangle, solid from the ground to its top). */
function throughBlock(b, p0, p1) {
  const [a, c, , d] = b.footprint; // corners anticlockwise: a, then along u to c, along v to d
  const u = [c[0] - a[0], c[1] - a[1]];
  const v = [d[0] - a[0], d[1] - a[1]];
  const lu = Math.hypot(...u);
  const lv = Math.hypot(...v);
  const local = (p) => [((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]) / lu, ((p[0] - a[0]) * v[0] + (p[1] - a[1]) * v[1]) / lv, p[2]];
  const q0 = local(p0);
  const q1 = local(p1);
  let t0 = 0;
  let t1 = 1;
  for (const [k, lo, hi] of [[0, 0, lu], [1, 0, lv], [2, -Infinity, b.heightM]]) {
    const dk = q1[k] - q0[k];
    if (Math.abs(dk) < 1e-12) {
      if (q0[k] < lo || q0[k] > hi) return false;
      continue;
    }
    let ta = (lo - q0[k]) / dk;
    let tb = (hi - q0[k]) / dk;
    if (ta > tb) [ta, tb] = [tb, ta];
    t0 = Math.max(t0, ta);
    t1 = Math.min(t1, tb);
    if (t0 > t1) return false;
  }
  return t1 > 1e-6;
}

/** The share of the time of sun samples ({ direction, hours }) that the line from the eye towards the sun is blocked. */
function shareShaded(eye, sun, segs, discs, blocks, far = 200) {
  let all = 0;
  let shaded = 0;
  for (const s of sun) {
    const dir = [s.direction.x, s.direction.y, s.direction.z];
    const end = [eye[0] + dir[0] * far, eye[1] + dir[1] * far, eye[2] + dir[2] * far];
    all += s.hours;
    if (blocks.some((b) => throughBlock(b, eye, end)) || segs.some(([a, b, r]) => { const h = segDist(eye, end, a, b); return h.d < r && h.s > 1e-9; }) || discs.some(([c, r]) => { const h = pointDist(c, eye, end); return h.d < r && h.s > 1e-9; })) shaded += s.hours;
  }
  return all > 0 ? shaded / all : null;
}

/**
 * What each neighbour has hidden of it from each eye at each phase, and how much of a midsummer afternoon each place
 * is shaded, from a grown run (the render contract). `dayOf(iso)` gives the run's day number of a date;
 * `yearOfPhase(n)` the calendar year of the n-th growing season; `afternoonSun` the library's sun path samples of a
 * midsummer afternoon ({ direction in the drawing's frame, hours }). `silhouette` and `projection` are the library's
 * (sim/view.ts, light/model.ts).
 */
export function hidesOf({ structure, centrelines, growth, dayOf, yearOfPhase, afternoonSun = [], silhouette, projection }) {
  const blocks = blocksOf(structure).obstructions;
  const eyes = eyesOf(structure);
  const phases = phasesOf(structure).filter((p) => p.year > 0);
  const rows = [];
  const shade = [];
  const r3 = (x) => (x === null ? null : Math.round(x * 1000) / 1000);
  const out = { rows, shade, eyes, blocks: blocks.map((b) => b.id), sample_m: SAMPLE_M, tip_radius_mm: growth.thickening?.tipRadiusMm ?? null, leaves_in_run: growth.leaves.length > 0 };
  if (!eyes.length || !phases.length) return out;
  const lastDay = growth.lastDay;
  const by = phases.map((p) => {
    const year = yearOfPhase(p.year);
    const summer = Math.min(lastDay, dayOf(`${year}-06-15`));
    const winter = Math.min(lastDay, dayOf(`${year + 1}-01-15`));
    return {
      p,
      timber: timberSegments(structure, centrelines, p.year),
      summer: { stems: stemSegments(growth, summer), leaves: leafDiscs(growth, summer, year, silhouette, projection) },
      winter: { stems: stemSegments(growth, winter), leaves: leafDiscs(growth, winter, winter === lastDay ? year : year + 1, silhouette, projection) },
    };
  });
  for (const eye of eyes) {
    for (const b of blocks) {
      const samples = facesSeen(b, eye.at);
      const row = { from: eye.id, from_kind: eye.kind, block: b.id, samples: samples.length, hidden_share_by_year: {}, hidden_with_leaves_by_year: {}, hidden_by_timber_by_year: {} };
      for (const { p, timber, summer, winter } of by) {
        row.hidden_by_timber_by_year[p.id] = r3(shareHidden(eye.at, samples, timber));
        row.hidden_share_by_year[p.id] = r3(shareHidden(eye.at, samples, [...timber, ...summer.stems]));
        row.hidden_with_leaves_by_year[p.id] = { midsummer: r3(shareHidden(eye.at, samples, [...timber, ...summer.stems], summer.leaves)), midwinter: r3(shareHidden(eye.at, samples, [...timber, ...winter.stems], winter.leaves)) };
      }
      rows.push(row);
    }
    // the canopy over the place: the share of its rectangle with timber, or grown stems and leaves, straight over it,
    // from its sitting height (cover.mjs canopyOf); each leaf the same disc as above, laid flat; wires not counted
    const pl = eye.kind === 'place' ? (structure.places ?? []).find((x) => x?.id === eye.id) : null;
    if (pl && Array.isArray(pl.size) && pl.size.length >= 2 && pl.size.every((v) => typeof v === 'number' && v > 0)) {
      const began = performance.now();
      const row = { place: eye.id, by_year: {} };
      for (const { p, summer } of by) {
        const timberOnly = timberSegments({ ...structure, cables: [] }, centrelines, p.year);
        const c = canopyOf(pl, eye.at[2], { timber: timberOnly, leaf: [...summer.stems, ...summer.leaves.map(([q, r]) => [q, q, r])] });
        row.points = c.points;
        row.grid_m = c.grid_m;
        row.by_year[p.id] = { timber_share: c.share.timber, leaf_share: c.share.leaf, any_share: c.any(['timber', 'leaf']) };
      }
      row.took_s = Math.round(performance.now() - began) / 1000;
      (out.canopy ??= []).push(row);
    }
    if (eye.kind === 'place' && afternoonSun.length) {
      const row = { place: eye.id, afternoon_shaded_share_with_leaves_by_year: {}, afternoon_shaded_share_without_leaves_by_year: {} };
      for (const { p, timber, summer } of by) {
        row.afternoon_shaded_share_without_leaves_by_year[p.id] = r3(shareShaded(eye.at, afternoonSun, timber, [], blocks));
        row.afternoon_shaded_share_with_leaves_by_year[p.id] = r3(shareShaded(eye.at, afternoonSun, [...timber, ...summer.stems], summer.leaves, blocks));
      }
      shade.push(row);
    }
  }
  return out;
}
