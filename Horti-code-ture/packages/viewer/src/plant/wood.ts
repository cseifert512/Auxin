// Stem geometry: one tube per stem of the render data. Ported from
// buildWoodGeometry in the prototype (Wisteria/src/skeleton.js). The stems of
// each taxon are built into a mesh of their own, so that each can be drawn in
// its own wood (WoodLook); the geometry itself is the same for every taxon.
//
// Vertices sit ON the contact line; the vertex shader moves each ring out to
// its centre and then to its surface, both by amounts that depend on the day
// being shown (see the wood program in shaders.ts).
//   position = contact point        normal = radial direction of the ring
//   aLife    = (day born, day removed, radius at the end of the run in m, furrow depth)
//   aSup     = (direction away from the support; zero if unsupported, how the ring is drawn: see `ring` below)
//   aAnchor  = (base of the stem xyz, phase)
//   aJoin    = 0, or where a ring is near a join between stems (joins.ts): 1 + slot * 4 + role, role 0 the stem
//              lying under, 1 the stem lying over it, 2 a stem the upper one bears
//
// Where a stem joins the one that bears it, the two are drawn as one piece of
// wood: the stem starts inside its bearer, and swells into a collar where it
// leaves the bearer's surface (BRANCH_COLLAR). A tube is shut at both ends, and
// where a cut took the rest of a stem away its end shows a flat cut face. A stem
// that lived on through a join after a cut below it (`baseCutDay`) runs on from
// its parent's end until that day, and from it shows a cut face at its base.
import * as THREE from 'three';
import { type RenderStem, type Sourced, provisional } from '@horti/core';
import { hash2 } from '../util.ts';
import { removalDay } from './adapter.ts';

const V3 = THREE.Vector3;
const TAU = Math.PI * 2;

/**
 * The collar where a stem joins the stem that bears it. Shigo (1985, "How tree branches are attached to trunks",
 * Canadian Journal of Botany 63: 1391-1401) describes it: each season the bearing stem's wood grows round the base of
 * the branch, so the branch swells where it joins, more so the smaller it is against its bearer; where the two are
 * near the same size there is no collar. He gives no ratios. The two below are the drawing's choice.
 */
export const BRANCH_COLLAR: { flare: Sourced<number>; lengthDiameters: Sourced<number> } = {
  flare: provisional(
    1.4,
    "How many times its own radius a stem is drawn where it leaves the surface of its bearer. Chosen so a join reads as one piece of wood in the films; branch-collar anatomy (Shigo 1985) gives the shape and no number. Never drawn wider than the bearer, so that a shoot as thick as its bearer has none, as Shigo's codominant stems have none.",
    { range: [1.2, 1.6] },
  ),
  lengthDiameters: provisional(
    1.5,
    "Over how many of its own diameters the collar fades back to the stem's own radius, from where it leaves its bearer. Chosen with the flare; Shigo (1985) gives the shape and no number.",
    { range: [1, 2] },
  ),
};

/**
 * How a ring is drawn, carried as the fourth number of `aSup`. Zero or more: a scale on the stem's radius (0 shuts
 * the tube to a point, 1 is the stem as it is, more is its collar). Negative: the two rings of a cut face, drawn at
 * the stem's radius. The rim is the face's edge; the face ring stands with the rim while the stem beyond the cut is
 * there, and closes on to the centre the day the cut takes it, so the cut face appears that day and not before.
 */
export const ring = { cutRim: -1, cutFace: -2 } as const;

/** The GPU side of `ring`, used by the wood program (shaders.ts). Its twins are `ringScale` and `ringCut`. */
export const RING_GLSL = /* glsl */ `
float woodRingScale( float w ) { return w >= 0.0 ? w : 1.0; }
float woodRingCut( float w, float alive ) { return w < -1.5 ? 1.0 - alive : ( w < -0.5 ? 1.0 : 0.0 ); }
`;
/** The scale on its radius a ring is drawn at, from the fourth number of its `aSup`. */
export const ringScale = (w: number): number => (w >= 0 ? w : 1);
/** 1 where a ring is part of a cut face that shows, on a day when the point it stands on is (`alive` 1) or is not (0) there. */
export const ringCut = (w: number, alive: number): number => (w < -1.5 ? 1 - alive : w < -0.5 ? 1 : 0);

/**
 * The scale of the ring a stem starts with, inside its bearer: on the bearer's centre line, a share of the radius the
 * bearer would have had if it had been born with the stem. That is never more than the bearer's radius on any day
 * (it was born first), so the ring is always inside it. Geometry, not a plant number.
 */
const INNER = 0.5;
/** How far along a stem to look for where it leaves its bearer, in the bearer's radii: one that runs along it further than this never shows a collar. Drawing detail only. */
const EXIT_SEARCH_RADII = 4;
/** Rings of the collar put between a stem's own points, as shares of its length: enough for the swell to read as a curve. */
const COLLAR_STEPS = [0, 1 / 3, 2 / 3, 1];

/** Sides of the tube by its thickest radius in metres: drawing detail only. */
function radialSegments(maxRadiusM: number, role: RenderStem['role']): number {
  if (maxRadiusM > 0.03) return 16;
  if (maxRadiusM > 0.012) return 10;
  if (maxRadiusM > 0.006) return 7;
  return role === 'lateral' ? 5 : 4;
}

/**
 * Where a stem stands at a join between stems (joins.ts), for drawing its wood. A stem at a join is drawn with more
 * sides and close-set rings near it, so that the bark closing over the join (the wood program, shaders.ts) is drawn
 * smooth; each ring near it carries the join's slot (`aJoin`). Drawing detail only, no plant number.
 */
export interface JoinZone {
  /** The join's row in the joins texture (joins.ts). */
  slot: number;
  /** 0 the stem lying under at the join, 1 the stem lying over it, 2 a stem the one over it bears. */
  role: 0 | 1 | 2;
  /** The join's point on this stem's contact line (three.js frame). */
  centre: THREE.Vector3;
  /** Rings within this distance of `centre` carry the join (m): as far as the upper stem rises to lie over the lower. */
  reach: number;
  /** Rings within this distance are set `step` apart (m), and within `reach`, `bendStep` apart. */
  fine: number;
  step: number;
  bendStep: number;
}

/** Sides of the tube of a stem at a join (role 0 or 1): enough for the bark closing over it to be drawn as a curve. Drawing detail only. */
export const JOIN_SIDES = 48;

/** The value of `aJoin` for a ring at `c`: the nearest join it lies within reach of, or 0. */
function joinCode(c: THREE.Vector3, zones: readonly JoinZone[]): number {
  let best = 0;
  let bestD = Infinity;
  for (const z of zones) {
    const d = c.distanceTo(z.centre);
    if (d <= z.reach && d < bestD) [bestD, best] = [d, 1 + z.slot * 4 + z.role];
  }
  return best;
}

/** Distance from `p` to the segment a-b. */
function toSegment(p: THREE.Vector3, a: THREE.Vector3, b: THREE.Vector3): number {
  const ab = new V3().subVectors(b, a);
  const len2 = ab.lengthSq();
  const f = len2 > 1e-18 ? Math.min(1, Math.max(0, new V3().subVectors(p, a).dot(ab) / len2)) : 0;
  return a.clone().addScaledVector(ab, f).distanceTo(p);
}

/** Rings put between a stem's own near a join it is under or over, so that its bend and the bark over the join are drawn smooth. */
function refineNearJoins(rings: Ring[], zones: readonly JoinZone[]): Ring[] {
  const own = zones.filter((z) => z.role !== 2);
  if (!own.length) return rings;
  const out: Ring[] = [];
  for (let k = 0; k < rings.length; k++) {
    const g = rings[k]!;
    out.push(g);
    const h = rings[k + 1];
    if (!h || g.w <= 0 || h.w <= 0) continue;
    let step = Infinity;
    for (const z of own) {
      const d = toSegment(z.centre, g.c, h.c);
      if (d < z.fine) step = Math.min(step, z.step);
      else if (d < z.reach) step = Math.min(step, z.bendStep);
    }
    const len = g.c.distanceTo(h.c);
    if (!Number.isFinite(step) || len <= step) continue;
    const n = Math.ceil(len / step);
    for (let i = 1; i < n; i++) out.push(lerpRing(g, h, i / n, g.w + ((h.w - g.w) * i) / n));
  }
  return out;
}

export interface WoodGeometry {
  geometry: THREE.BufferGeometry;
  /** Points over all stems. */
  points: number;
}

/** One ring of a tube: where its stem touches its support, the way away from it, its days, radius at the end of the run in m, and how it is drawn (`ring`). */
export interface Ring {
  c: THREE.Vector3;
  a: THREE.Vector3;
  born: number;
  removed: number;
  r: number;
  w: number;
}

/** A stem's points in the three.js frame. */
function ringsOf(stem: RenderStem): Ring[] {
  const out: Ring[] = [];
  for (let i = 0; i < stem.bornDay.length; i++) {
    out.push({
      c: new V3(stem.contact[3 * i]!, stem.contact[3 * i + 2]!, -stem.contact[3 * i + 1]!),
      a: new V3(stem.away[3 * i]!, stem.away[3 * i + 2]!, -stem.away[3 * i + 1]!),
      born: stem.bornDay[i]!,
      removed: removalDay(stem.removedDay[i]!),
      r: stem.radiusMm[i]! / 1000,
      w: 1,
    });
  }
  return out;
}

const centreOf = (g: Ring): THREE.Vector3 => g.c.clone().addScaledVector(g.a, g.r);
const copy = (g: Ring, w: number, removed = g.removed): Ring => ({ c: g.c, a: g.a, born: g.born, removed, r: g.r, w });
const lerpRing = (g: Ring, h: Ring, f: number, w: number): Ring => ({
  c: g.c.clone().lerp(h.c, f),
  a: g.a.clone().lerp(h.a, f),
  born: g.born + (h.born - g.born) * f,
  // it goes with whichever of the two goes first: a ring past a cut goes with the cut
  removed: Math.min(g.removed, h.removed),
  r: g.r + (h.r - g.r) * f,
  w,
});
const smooth01 = (x: number): number => {
  const t = Math.min(1, Math.max(0, x));
  return t * t * (3 - 2 * t);
};

/** Distance from `p` to a polyline of centres near point `j`, and the radius the polyline has there (radii by point). */
function nearLine(p: THREE.Vector3, centres: readonly THREE.Vector3[], radii: readonly number[], j: number): { d: number; r: number } {
  let best = { d: Infinity, r: radii[j]! };
  const seg = new V3();
  const rel = new V3();
  for (let k = Math.max(0, j - 6); k < Math.min(centres.length - 1, j + 6); k++) {
    seg.subVectors(centres[k + 1]!, centres[k]!);
    const len2 = seg.lengthSq();
    const f = len2 > 1e-18 ? Math.min(1, Math.max(0, rel.subVectors(p, centres[k]!).dot(seg) / len2)) : 0;
    const d = rel.copy(centres[k]!).addScaledVector(seg, f).distanceTo(p);
    if (d < best.d) best = { d, r: radii[k]! + (radii[k + 1]! - radii[k]!) * f };
  }
  if (centres.length === 1) best = { d: p.distanceTo(centres[0]!), r: radii[0]! };
  return best;
}

/**
 * The rings of a stem that a bearer carries: one shut and one at `INNER` inside the bearer, then its own points, the
 * ones inside the bearer as wide as they can be without showing through it, and a collar from where it leaves the
 * bearer's surface. Measured on the radii at the end of the run; on an earlier day both stems are thinner, the stem
 * leaves its bearer a little sooner and its collar is a little longer, which is how a young join looks.
 */
function withCollar(own: Ring[], bearer: Ring[]): Ring[] {
  const n = own.length;
  const first = own[0]!;
  // the bearer's point nearest the stem's foot, of those there before the stem was
  let j = -1;
  let best = Infinity;
  bearer.forEach((p, k) => {
    const d = p.c.distanceToSquared(first.c);
    if (p.born <= first.born && d < best) [best, j] = [d, k];
  });
  if (j < 0) return [copy(first, 0), ...own];
  const bc = bearer.map(centreOf);
  const br = bearer.map((p) => p.r);
  const oc = own.map(centreOf);
  const s = [0];
  for (let i = 1; i < n; i++) s.push(s[i - 1]! + oc[i]!.distanceTo(oc[i - 1]!));
  const R = br[j]!;
  const flare = Math.min(BRANCH_COLLAR.flare.value!, Math.max(1, R / Math.max(first.r, 1e-6)));
  const L = BRANCH_COLLAR.lengthDiameters.value! * 2 * first.r;
  // where its centre line leaves the bearer's surface
  const reach = EXIT_SEARCH_RADII * R;
  const gap = oc.map((p) => nearLine(p, bc, br, j));
  let exit = Math.min(reach, s[n - 1]!);
  for (let i = 0; i < n && (i === 0 || s[i - 1]! <= reach); i++) {
    const out = gap[i]!.d - gap[i]!.r;
    if (out < 0) continue;
    if (i === 0) exit = 0;
    else {
      const before = gap[i - 1]!.d - gap[i - 1]!.r;
      exit = s[i - 1]! + ((s[i]! - s[i - 1]!) * -before) / (out - before);
    }
    break;
  }
  const scaleAt = (at: number): number => 1 + (flare - 1) * (1 - smooth01(L > 0 ? (at - exit) / L : 1));
  const out: Ring[] = [];
  const foot: Ring = { c: bearer[j]!.c, a: bearer[j]!.a, born: first.born, removed: first.removed, r: R, w: INNER };
  out.push(copy(foot, 0), foot);
  const steps = COLLAR_STEPS.map((f) => exit + f * L).filter((t) => t > 1e-4 && t < s[n - 1]! - 1e-4);
  for (let i = 0; i < n; i++) {
    const g = own[i]!;
    // inside the bearer: as wide as the collar, but not so wide that it shows through the bearer's surface
    const inside = s[i]! < exit ? Math.min(flare, Math.max(1, (gap[i]!.r - gap[i]!.d) / Math.max(g.r, 1e-6))) : scaleAt(s[i]!);
    out.push(copy(g, inside));
    if (i === n - 1) break;
    for (const t of steps) {
      if (t <= s[i]! + 1e-4 || t >= s[i + 1]! - 1e-4) continue;
      out.push(lerpRing(g, own[i + 1]!, (t - s[i]!) / (s[i + 1]! - s[i]!), scaleAt(t)));
    }
  }
  return out;
}

/**
 * Before the first point of a stem whose base a cut went through (`RenderStem.baseCutDay`), the face and rim of its cut
 * face: the face stands open, with the rim, while the stem below runs on into it, and closes on to the centre on the
 * day of the cut, as the face of the stub below does (`withCutFaces`).
 */
export function withBaseCutFace(own: readonly Ring[], day: number): Ring[] {
  const first = own[0]!;
  return [copy(first, ring.cutFace, day), copy(first, ring.cutRim), ...own];
}

/** After each point that outlives the next (a cut was made there), the rim and face of its cut face. */
function withCutFaces(rings: Ring[]): Ring[] {
  const out: Ring[] = [];
  for (let k = 0; k < rings.length; k++) {
    const g = rings[k]!;
    out.push(g);
    const next = rings[k + 1];
    if (g.w > 0 && next && next.w > 0 && next.removed < g.removed) out.push(copy(g, ring.cutRim), copy(g, ring.cutFace, next.removed));
  }
  return out;
}

/**
 * `indexOf` gives each stem's place in the whole render data, where the stems
 * given are only some of it (those of one taxon): a stem's phase in the wind
 * is drawn from that place, and its leaves are given the same one. A stem's
 * collar is drawn where its bearer is among the stems given; a plant's stems
 * are always given together.
 */
export function buildWoodGeometry(stems: readonly RenderStem[], indexOf: (at: number) => number = (at) => at, joins?: ReadonlyMap<string, readonly JoinZone[]>): WoodGeometry {
  const pos: number[] = [];
  const nor: number[] = [];
  const uv: number[] = [];
  const life: number[] = [];
  const sup: number[] = [];
  const anc: number[] = [];
  const join: number[] = [];
  const idx: number[] = [];
  let vcount = 0;
  let points = 0;
  const T = new V3();
  const prevT = new V3();
  const N = new V3();
  const B = new V3();
  const q = new THREE.Quaternion();
  const box = new THREE.Box3();
  const byId = new Map(stems.map((s) => [s.id, s]));
  const bearers = new Map<string, Ring[]>();
  const ringsOfBearer = (b: RenderStem): Ring[] => {
    let rings = bearers.get(b.id);
    if (!rings) bearers.set(b.id, (rings = ringsOf(b)));
    return rings;
  };

  stems.forEach((stem, at) => {
    const stemIndex = indexOf(at);
    const n = stem.bornDay.length;
    if (n < 2) return;
    points += n;
    const own = ringsOf(stem);
    let rMax = 0;
    for (const g of own) {
      rMax = Math.max(rMax, g.r);
      box.expandByPoint(g.c);
    }
    // A piece a cut took off is drawn as it was, from the cut end, until the day it went. Any other stem starts shut:
    // inside its bearer, with a collar where it leaves it, or shut at its foot where nothing bears it.
    // A stem that lived on through a join after a cut went through the stem below it starts with that cut's face.
    const piece = stem.id.includes('~cut');
    const freed = stem.baseCutDay !== undefined;
    const bearer = !piece && !freed && stem.parentId !== null ? byId.get(stem.parentId) : undefined;
    let rings = piece ? own : freed ? withBaseCutFace(own, stem.baseCutDay!) : bearer && bearer.bornDay.length > 0 ? withCollar(own, ringsOfBearer(bearer)) : [copy(own[0]!, 0), ...own];
    if (!piece) rings = withCutFaces(rings);
    // near a join between stems, close-set rings and more sides
    const zones = joins?.get(stem.id) ?? [];
    if (zones.length) rings = refineNearJoins(rings, zones);
    // and a last ring drawn shut, so the tube has no open end
    rings.push(copy(own[n - 1]!, 0));
    const m = rings.length;
    const centre = rings.map(centreOf);
    const radial = zones.some((z) => z.role !== 2) ? Math.max(JOIN_SIDES, radialSegments(rMax, stem.role)) : radialSegments(rMax, stem.role);
    const ringSize = radial + 1;
    const base = vcount;
    const anchor = centreOf(own[0]!);
    const phase = hash2(stemIndex, 17);
    // how strongly the bark furrows: most on the trunk stems
    const flute = stem.role === 'leader' ? 1 : stem.order === 1 ? 0.5 : 0.2;
    // the way the tube sets out, for its first ring where that ring stands where the next does
    prevT.set(0, 1, 0);
    for (let k = 0; k < m - 1; k++) {
      T.subVectors(centre[k + 1]!, centre[k]!);
      if (T.lengthSq() > 1e-12) {
        prevT.copy(T.normalize());
        break;
      }
    }
    let s = 0;
    let v = 0;
    for (let k = 0; k < m; k++) {
      const g = rings[k]!;
      T.subVectors(centre[Math.min(m - 1, k + 1)]!, centre[Math.max(0, k - 1)]!);
      if (T.lengthSq() < 1e-12) T.copy(prevT);
      else T.normalize();
      if (k === 0) {
        N.set(0, 1, 0);
        if (Math.abs(T.y) > 0.9) N.set(1, 0, 0);
      } else {
        N.applyQuaternion(q.setFromUnitVectors(prevT, T));
      }
      N.addScaledVector(T, -N.dot(T)).normalize();
      B.crossVectors(T, N);
      prevT.copy(T);
      if (k > 0) {
        const ds = centre[k]!.distanceTo(centre[k - 1]!);
        s += ds;
        v += ds / (TAU * Math.max(g.r, 0.004));
      }
      const code = zones.length ? joinCode(g.c, zones) : 0;
      for (let j = 0; j < ringSize; j++) {
        const th = ((j % radial) / radial) * TAU;
        const cx = Math.cos(th);
        const sx = Math.sin(th);
        pos.push(g.c.x, g.c.y, g.c.z);
        nor.push(N.x * cx + B.x * sx, N.y * cx + B.y * sx, N.z * cx + B.z * sx);
        uv.push(j / radial, v);
        // furrows only ever cut inwards from the envelope
        const ridge = 0.5 + 0.5 * (0.5 * Math.sin(3 * th + 7 * s + phase * 9) + 0.31 * Math.sin(2 * th - 13 * s + phase * 5) + 0.19 * Math.sin(5 * th + 23 * s));
        life.push(g.born, g.removed, g.r, flute * 0.22 * ridge);
        sup.push(g.a.x, g.a.y, g.a.z, g.w);
        anc.push(anchor.x, anchor.y, anchor.z, phase);
        join.push(code);
      }
    }
    for (let k = 0; k < m - 1; k++) {
      for (let j = 0; j < radial; j++) {
        const p0 = base + k * ringSize + j;
        idx.push(p0, p0 + 1, p0 + ringSize, p0 + 1, p0 + ringSize + 1, p0 + ringSize);
      }
    }
    vcount += m * ringSize;
  });

  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('aLife', new THREE.Float32BufferAttribute(life, 4));
  g.setAttribute('aSup', new THREE.Float32BufferAttribute(sup, 4));
  g.setAttribute('aAnchor', new THREE.Float32BufferAttribute(anc, 4));
  g.setAttribute('aJoin', new THREE.Float32BufferAttribute(join, 1));
  g.setIndex(idx);
  if (!box.isEmpty()) {
    g.boundingBox = box.clone().expandByScalar(0.3);
    g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere());
  }
  return { geometry: g, points };
}
