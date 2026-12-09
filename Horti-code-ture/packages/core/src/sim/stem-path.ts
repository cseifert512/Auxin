/**
 * How a stem sits on a stretch of route.
 *
 * Carried over from the prototype: a supported stem is stored as the line
 * where it TOUCHES its support, plus the unit direction away from the
 * support at each point. Its centre is always
 *
 *     centre = contact + away * radius
 *
 * so it rests on the timber or winds round the cable at every age and
 * thickens outwards, never into what carries it.
 *
 * Two ways of holding a route are built here:
 *   lie    the stem runs along the route line, as when a gardener ties it in
 *   twine  the stem winds round the member or cable in a helix of the taxon's
 *          handedness, in a whole number of turns so that it arrives on the
 *          route line again at the far end
 * Twining uses more stem than the route is long, which is one reason a
 * plant's reach is shorter than its shoot length.
 */
import type { Section, SupportEdge } from '../bower/types.ts';
import { type Vec3, UP, ZERO, add, addScaled, anyPerpendicular, cross, distance, dot, length, lerp, normalize, scale, sub } from '../math/vec3.ts';
import type { Handedness } from '../vocab.ts';

export interface StemPath {
  /** Contact points on the support. */
  points: Vec3[];
  /** Unit direction away from the support at each point. */
  away: Vec3[];
  /** Stem length from the start of the path to each point, in metres. */
  cumulative: number[];
}

export const pathLength = (p: StemPath): number => p.cumulative[p.cumulative.length - 1] ?? 0;

function finish(points: Vec3[], away: Vec3[]): StemPath {
  const cumulative = [0];
  for (let i = 1; i < points.length; i++) cumulative.push(cumulative[i - 1]! + distance(points[i - 1]!, points[i]!));
  return { points, away, cumulative };
}

/** Interpolate a path at stem distance `d` from its start. */
export function pathAt(path: StemPath, d: number): { p: Vec3; away: Vec3 } {
  const c = path.cumulative;
  const total = pathLength(path);
  const dc = Math.min(total, Math.max(0, d));
  let lo = 0;
  let hi = c.length - 2;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (c[mid]! <= dc) lo = mid;
    else hi = mid - 1;
  }
  const seg = c[lo + 1]! - c[lo]!;
  const t = seg > 0 ? (dc - c[lo]!) / seg : 0;
  const away = normalize(lerp(path.away[lo]!, path.away[lo + 1]!, t));
  return { p: lerp(path.points[lo]!, path.points[lo + 1]!, t), away };
}

interface Frame {
  /** Centre of the support. */
  c: Vec3;
  /** Direction along the support, from its `from` end to its `to` end. */
  t: Vec3;
  /**
   * The depth axis of the section, and its width axis (v = u x t): how the section is turned. A
   * rectangular section has its depth along u and its width along v; its four faces look along +u, -u, +v and -v.
   */
  u: Vec3;
  v: Vec3;
  /** Towards the route line: the side a resting stem used to be laid on, and still the side preferred where faces tie. */
  d: Vec3;
}

/** Remove from `v` its component along unit vector `t`. */
const reject = (v: Vec3, t: Vec3): Vec3 => addScaled(v, t, -dot(v, t));

/** Up, squared to a line; for an upright line, where up says nothing, the same arbitrary side every time. */
function upright(t: Vec3): Vec3 {
  const d = reject(UP, t);
  return length(d) > 1e-6 ? normalize(d) : anyPerpendicular(t);
}

/**
 * Frames along an edge from its `from` end to its `to` end, at `n + 1` evenly spaced places.
 *
 * The "towards the route" direction `d` comes from the offset between the route line and the centre line where
 * there is one all along (timber of the reference Bowers, whose routes lie on an outer face), and otherwise from the
 * ends of the route (a member read from a design file, whose joints sit on the stoutest member, or a cable reached
 * over a node) or from plain up.
 *
 * How the section is turned (`u`, its depth axis) is, where the design gives it (`SupportEdge.depthAxes`), the
 * design's own, squared to the line. Where it does not, it is the same rule the viewer draws it by
 * (packages/viewer/src/structure/frames.ts): along a route that lies clear of the centre line, towards it; on a
 * member whose routes run on its centre line, up, squared to the member's line. A round section has no turn of its
 * own, and takes `d`.
 */
function frames(edge: SupportEdge, n: number): Frame[] {
  const { curve, axis } = edge;
  const offsetAt = (f: number) => {
    const t = axis.tangentAt(f * axis.length);
    return reject(sub(curve.pointAt(f * curve.length), axis.pointAt(f * axis.length)), t);
  };
  let direct = true;
  for (let i = 0; i <= 8 && direct; i++) if (length(offsetAt(i / 8)) < 1e-3) direct = false;
  const end0 = offsetAt(0);
  const end1 = offsetAt(1);
  const byEnds = !direct && length(end0) > 1e-3 && length(end1) > 1e-3;

  const out: Frame[] = [];
  for (let i = 0; i <= n; i++) {
    const f = i / n;
    const c = axis.pointAt(f * axis.length);
    const t = axis.tangentAt(f * axis.length);
    let d: Vec3;
    if (direct) d = offsetAt(f);
    else if (byEnds) d = reject(lerp(normalize(end0), normalize(end1), f), t);
    else d = reject(UP, t);
    d = length(d) > 1e-6 ? normalize(d) : anyPerpendicular(t);
    const given = edge.depthAxes && edge.section.shape !== 'round' ? reject(axis.valueAt(edge.depthAxes, f * axis.length), t) : null;
    const u = given && length(given) > 1e-3 ? normalize(given) : direct || edge.section.shape === 'round' ? d : upright(t);
    out.push({ c, t, u, v: cross(u, t), d });
  }
  return out;
}

/**
 * One of the four faces of a member a stem can lie on: 0 looks along the depth axis of the section, 1 against it,
 * 2 along its width axis and 3 against it (see `Frame`). On a round section they are four sides of the bar.
 */
export type Face = 0 | 1 | 2 | 3;
const FACES: readonly Face[] = [0, 1, 2, 3];

/** The outward normal of a face at a frame. */
const faceNormal = (f: Frame, k: Face): Vec3 => (k === 0 ? f.u : k === 1 ? scale(f.u, -1) : k === 2 ? f.v : scale(f.v, -1));

/** How far a face stands from the centre line: half the depth of the section, half its width, or its radius. */
function faceDepth(section: Section, k: Face): number {
  if (section.shape === 'round') return section.diameterMm / 2000;
  return (k < 2 ? section.depthMm : section.widthMm) / 2000;
}

/** The face nearest the side the route lies on: where nothing else decides, the face a stem was always laid on. */
function routeFace(fr: readonly Frame[]): Face {
  const mid = fr[fr.length >> 1]!;
  let best: Face = 0;
  for (const k of FACES) if (dot(faceNormal(mid, k), mid.d) > dot(faceNormal(mid, best), mid.d) + 1e-9) best = k;
  return best;
}

/**
 * The face of a member that looks most nearly along `dir`, where the stem meets the member: at its start, or at its
 * end where the stem travels the other way. A twining stem coils round every face, so which one it starts on decides
 * no room it has; it starts on the one it arrives at (`dir`, its direction away from its support where it comes
 * from), so that the coil begins where the stem is, whichever way it winds.
 */
export function faceToward(edge: SupportEdge, dir: Vec3, reverse = false): Face {
  const fr = frames(edge, 2);
  const at = fr[reverse ? fr.length - 1 : 0]!;
  let best: Face = 0;
  for (const k of FACES) if (dot(faceNormal(at, k), dir) > dot(faceNormal(at, best), dir) + 1e-9) best = k;
  return best;
}

/** What a face is chosen against: the signed distance from a point to the nearest solid, in metres, leaving out the member or support `except` where it is given. */
export interface Solids {
  distance(p: Vec3, except?: string): number;
}

/** Stems of these radii, m, are tried on each face: room for a young shoot, a stem of a few years and a stout one. */
const FACE_PROBES_M = [0.01, 0.025, 0.05] as const;
/**
 * Faces whose probes go into other timber by less than this more than the roomiest face's, summed over the probes
 * (m), have the same room: the corner of a neighbouring member a fraction of a millimetre proud of a face (a ring of
 * the reference hemisphere where it meets a rib) is not a member across it, as a rail across every upright is (about
 * a tenth of a metre a crossing).
 */
const FACE_TIE_M = 0.005;

/**
 * The face of a member a stem lies along: the one with the most room, so that a stem tied along a rail of a two-layer
 * lattice lies on the rail's open face and not between the rail and every upright it crosses. Each face is tried by
 * laying stems of a few radii along it (`FACE_PROBES_M`) and adding up how far they would go into what `solids`
 * holds: the other timber, not the cables (`Timber.wood`). Where faces have the same room, the stem stays on the face it arrives on (`prefer`, its direction away from
 * its support where it comes from), then takes the side the route lies on, then the face that looks most upwards.
 * The whole stretch is laid on the one face: a stem does not wander from face to face along a member.
 */
export function chooseFace(edge: SupportEdge, solids: Solids, prefer?: Vec3): Face {
  const n = Math.max(2, Math.ceil(edge.axis.length / 0.02));
  const fr = frames(edge, n);
  const room = FACES.map((k) => {
    let into = 0;
    const depth = faceDepth(edge.section, k);
    for (const f of fr) {
      const nrm = faceNormal(f, k);
      // not the member itself: on a curved one the corners of the straight pieces it is made of stand proud of its faces
      for (const r of FACE_PROBES_M) into += Math.max(0, r - solids.distance(addScaled(f.c, nrm, depth + r), edge.host.id));
    }
    return into;
  });
  const least = Math.min(...room);
  const mid = fr[n >> 1]!;
  const towards = routeFace(fr);
  const rank = (k: Face): number[] => {
    const nrm = faceNormal(mid, k);
    return [prefer && length(prefer) > 0.5 && dot(nrm, prefer) > 0.7 ? 1 : 0, k === towards ? 1 : 0, nrm.z];
  };
  let best: Face | null = null;
  for (const k of FACES) {
    if (room[k]! > least + FACE_TIE_M) continue;
    if (best === null) {
      best = k;
      continue;
    }
    const a = rank(k);
    const b = rank(best);
    for (let j = 0; j < a.length; j++) {
      if (a[j]! > b[j]! + 1e-9) {
        best = k;
        break;
      }
      if (a[j]! < b[j]! - 1e-9) break;
    }
  }
  return best ?? towards;
}

/**
 * How each straight piece of an edge's member is turned, for drawing its solid (`Timber`): the depth axis at the
 * middle of each segment of `edge.axis`, by the same rule a stem lying on it uses.
 */
export function sectionAxes(edge: SupportEdge): Vec3[] {
  const pts = edge.axis.points;
  const cum = edge.axis.cumulative;
  const total = edge.axis.length;
  const n = Math.max(2, Math.ceil(total / 0.05));
  const fr = frames(edge, n);
  const out: Vec3[] = [];
  for (let i = 0; i + 1 < pts.length; i++) {
    const s = total > 0 ? (cum[i]! + cum[i + 1]!) / 2 / total : 0;
    out.push(fr[Math.min(n, Math.max(0, Math.round(s * n)))]!.u);
  }
  return out;
}

/** Half-extents of the outline a stem bears on: a rounded shape through the corners of the section. */
function outline(section: Section): { a: number; d: number; p: number } {
  if (section.shape === 'round') return { a: section.diameterMm / 2000, d: section.diameterMm / 2000, p: 2 };
  const p = 5;
  const k = Math.pow(2, 1 / p);
  return { a: (section.widthMm / 2000) * k, d: (section.depthMm / 2000) * k, p };
}

/** Point on the outline at angle `phi` (0 = across, pi/2 = towards the route line), and the outward normal there. */
function onOutline(o: { a: number; d: number; p: number }, phi: number): { x: number; y: number; nx: number; ny: number } {
  const cp = Math.cos(phi);
  const sp = Math.sin(phi);
  const rho = Math.pow(Math.pow(Math.abs(cp / o.a), o.p) + Math.pow(Math.abs(sp / o.d), o.p), -1 / o.p);
  const x = rho * cp;
  const y = rho * sp;
  const gx = (Math.sign(x) * Math.pow(Math.abs(x / o.a), o.p - 1)) / o.a;
  const gy = (Math.sign(y) * Math.pow(Math.abs(y / o.d), o.p - 1)) / o.d;
  const gl = Math.hypot(gx, gy) || 1;
  return { x, y, nx: gx / gl, ny: gy / gl };
}

export interface LieOptions {
  reverse?: boolean;
  /** Sideways shift across the member, for stems sharing it. */
  sideOffsetM?: number;
  /**
   * How far out from the face the stem's contact line is laid, square to it, m: a stem held off the wood, as one led
   * over another where the two cross (`TrainingPlan.offFaceM`). Its way away is still the face's.
   */
  offFaceM?: number;
  /** The face it lies on (`chooseFace`); left out, the face on the side the route lies on. */
  face?: Face;
}

/**
 * A stem lying along a member, on one of its faces, the whole way from joint to joint. It does not follow the route
 * line where that leaves the member: a route read from a design file runs from joints that sit on the centre line of
 * the stoutest member, and a stem laid on it went through the wood there. How a stem gets from one member's face to
 * the next is the business of `Timber.wrap`, which takes it round the outside.
 */
export function liePath(edge: SupportEdge, options: LieOptions = {}): StemPath {
  const { reverse = false, sideOffsetM = 0, offFaceM = 0 } = options;
  const n = Math.max(2, Math.ceil(edge.axis.length / 0.02));
  const fr = frames(edge, n);
  const k = options.face ?? routeFace(fr);
  const depth = faceDepth(edge.section, k) + offFaceM;
  const points: Vec3[] = [];
  const away: Vec3[] = [];
  for (let i = 0; i <= n; i++) {
    const f = fr[i]!;
    const nrm = faceNormal(f, k);
    // across the face, the same way whichever way along the member the stem travels
    const across = cross(nrm, f.t);
    points.push(addScaled(addScaled(f.c, nrm, depth), across, reverse ? -sideOffsetM : sideOffsetM));
    away.push(nrm);
  }
  if (reverse) {
    points.reverse();
    away.reverse();
  }
  return finish(points, away);
}

export interface TwineOptions {
  reverse?: boolean;
  handedness: Handedness;
  /** Shortest pitch the stem coils at, on slender supports. */
  minPitchM: number;
  /** Pitch as a multiple of the support's circumference, on stout ones. */
  pitchPerCircumference: number;
  /**
   * For a stem rising from the ground beside others: how far round the
   * support it starts, in radians in its winding direction. It still finishes
   * on the route line, by winding that much less.
   */
  startAdvance?: number;
  /**
   * For a second stem arriving over a node on to a support already coiled:
   * how far its coil runs ahead of the first in mid-span, in radians. Both
   * start and finish on the route line, so neither cuts through the support
   * to reach its place.
   */
  bulge?: number;
  /** The face it starts and finishes on (`chooseFace`); left out, the face on the side the route lies on. */
  face?: Face;
}

/** A stem twining round the support. */
export function twinePath(edge: SupportEdge, options: TwineOptions): StemPath {
  const { reverse = false, handedness, minPitchM, pitchPerCircumference, startAdvance = 0, bulge = 0 } = options;
  const axisLength = edge.axis.length;
  const pitch = Math.max(minPitchM, pitchPerCircumference * Math.PI * (edge.gripDiameterMm / 1000));
  const turns = Math.max(1, Math.round(axisLength / pitch));
  const n = Math.max(8, Math.ceil(axisLength / 0.01), turns * 24);
  // frames are worked out along the member and then turned to the way the stem travels; the coil starts and
  // finishes on the face it is given, and its outline is the section turned the same way
  const along = frames(edge, n);
  const k = options.face ?? routeFace(along);
  const fr = along.map((f) => {
    const t = reverse ? scale(f.t, -1) : f.t;
    const d = faceNormal(f, k);
    return { c: f.c, t, w: cross(d, t), d };
  });
  if (reverse) fr.reverse();
  const flat = outline(edge.section);
  const o = k < 2 ? flat : { a: flat.d, d: flat.a, p: flat.p };
  // w x d = t, so increasing phi turns right-handed about the direction of travel
  const sign = handedness === 'right_handed' ? 1 : -1;
  const points: Vec3[] = [];
  const away: Vec3[] = [];

  // The coil always turns the one way. It starts `advance` round from the
  // route line and ends on it; a bulge runs it ahead in mid-span without ever
  // reversing it (its slope is kept below the coil's own).
  const sweep = 2 * Math.PI * turns;
  const advance = Math.min(Math.max(0, startAdvance), sweep - Math.PI);
  const ahead = Math.min(Math.max(0, bulge), 1.5 * turns);
  const angle = (t: number) => Math.PI / 2 + sign * (advance + (sweep - advance) * t + ahead * Math.sin(Math.PI * t) ** 2);

  // where the route reaches the support over the top of a node, step down on to it first
  const curve = reverse ? edge.curve.reversed() : edge.curve;
  if (distance(curve.start, fr[0]!.c) > o.d + 0.01) {
    points.push(curve.start);
    away.push(fr[0]!.d);
  }
  for (let i = 0; i <= n; i++) {
    const f = fr[i]!;
    const phi = angle(i / n);
    const q = onOutline(o, phi);
    points.push(add(f.c, add(scale(f.w, q.x), scale(f.d, q.y))));
    away.push(normalize(add(scale(f.w, q.nx), scale(f.d, q.ny))));
  }
  if (distance(curve.end, fr[n]!.c) > o.d + 0.01) {
    points.push(curve.end);
    away.push(fr[n]!.d);
  }
  return finish(points, away);
}

/** Number of whole turns a twining path makes: positive right-handed, negative left-handed. */
export function turnsOf(path: StemPath): number {
  let turns = 0;
  for (let i = 0; i + 1 < path.points.length; i++) {
    const travel = sub(path.points[i + 1]!, path.points[i]!);
    const a = path.away[i]!;
    const b = path.away[i + 1]!;
    // how far the away-direction turned, signed by which way it turned about the direction of travel
    const angle = Math.acos(Math.max(-1, Math.min(1, dot(a, b))));
    turns += (Math.sign(dot(cross(a, b), travel)) * angle) / (2 * Math.PI);
  }
  return turns;
}

/** An unsupported path: the stem's own centre line, with nothing to stand away from. */
export function freePath(points: Vec3[]): StemPath {
  return finish(points, points.map(() => ZERO));
}
