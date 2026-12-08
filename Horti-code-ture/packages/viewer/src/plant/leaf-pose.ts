// How each leaf is set on its stem in the drawing: its own small differences
// from the next leaf (LeafPose in look.ts), where on the stem's surface its
// stalk starts, and the turn that keeps it out of what the stem lies on.
//
// Nothing here decides whether a leaf is there, where it is, or how long it
// is: those are the render data's. What is decided here is how it is held.
//
//   variation   drawn from the place the leaf stands (its stem, the point of
//               the stem, and which of the leaves at that point it is), never
//               from a stream of the plant, so the same leaf is drawn the same
//               way in every frame of a film and nothing in the simulation
//               moves
//   seat        the stalk starts on the surface of the stem point it stands
//               on: the stem's centre is one radius out from its contact line
//               along `away` (render/contract.ts), and the stalk leaves the
//               surface one radius further on, square to the stem, on the side
//               it points to
//   clearance   where the timber and cables are given (the core's Timber,
//               measured near each leaf by `solidsNear`), no vertex of a blade
//               at any level of detail, nor the stalk's far half, comes within
//               LEAF_CLEARANCE of a member or cable, with the leaf seated on
//               its stem as thin and as thick as it is while the leaf is on
//               it. A leaf that would is swung about its foot by the smallest
//               angle that clears it (in CLEAR_STEP steps up to CLEAR_MOST),
//               and failing that its stalk is turned to the nearest of
//               CLEAR_WAYS ways round its foot that clears it, rolled about
//               itself. One that no way clears is not drawn: its foot is in
//               the timber, or wedged in an angle of it. Without the timber,
//               on a stretch the stem holds (`away` not zero), no part of the
//               leaf goes behind the face of the support at its foot. Either
//               way the leaf's direction in the render data is left as it is:
//               the turn is the drawing's
// All in three.js axes (y up).
import * as THREE from 'three';
import { type Sourced, type Timber, blockDistance, provisional } from '@horti/core';
import { hash2 } from '../util.ts';
import type { LeafPose } from './look.ts';

const V3 = THREE.Vector3;
const DEG = Math.PI / 180;

/** One leaf's own differences from the next, drawn from where it stands. Angles in radians. */
export interface LeafVariation {
  /** Turn of the stalk away from (positive) or towards the stem's line, in the plane of the two. */
  insertion: number;
  /** How far a leaf without a hold is let down at its joint. */
  droop: number;
  /** Turn of the blade about its midrib. */
  twist: number;
  /** Width of the blade as a share of the model's. */
  breadth: number;
  /** Fixed numbers in [0, 1) for the rest of what is drawn of this leaf: the tone, the variant, the blade's hold, the rank. */
  r: readonly [number, number, number, number, number, number];
}

const valueOf = <T>(s: { value: T | null }, what: string): T => {
  if (s.value === null) throw new Error(`a leaf pose needs a value for ${what}`);
  return s.value;
};

/**
 * The variation of the leaf that stands at point `pointIndex` of stem `stemIndex` (its place in the render data's
 * stems), the `ordinal`-th leaf at that point (0 for the first, 1 for the second of a pair). The same place gives the
 * same leaf every time.
 */
export function leafVariation(stemIndex: number, pointIndex: number, ordinal: number, pose: LeafPose): LeafVariation {
  const place = Math.floor(hash2(stemIndex, pointIndex) * 2147483647);
  const at = (salt: number) => hash2(place, ordinal * 64 + salt);
  const spread = (v: number, r: number) => (r * 2 - 1) * v;
  const between = ([lo, hi]: readonly [number, number], r: number) => lo + (hi - lo) * r;
  return {
    insertion: spread(valueOf(pose.insertionDeg, 'insertionDeg'), at(1)) * DEG,
    droop: between(valueOf(pose.droopDeg, 'droopDeg'), at(2)) * DEG,
    twist: spread(valueOf(pose.twistDeg, 'twistDeg'), at(3)) * DEG,
    breadth: between(valueOf(pose.breadth, 'breadth'), at(4)),
    r: [at(5), at(6), at(7), at(8), at(9), at(10)],
  };
}

/** The direction a stalk leaves the stem in, turned by `angle` in the plane of the stem's line `tangent` and the stalk: away from the line where positive. Both unit. */
export function insert(direction: THREE.Vector3, tangent: THREE.Vector3, angle: number, out = new V3()): THREE.Vector3 {
  const axis = new V3().crossVectors(tangent, direction);
  if (axis.lengthSq() < 1e-8 || angle === 0) return out.copy(direction);
  return out.copy(direction).applyAxisAngle(axis.normalize(), angle).normalize();
}

/** A direction (unit) let down by `angle` in its own upright plane: its tip goes down. A direction straight up or down is left as it is. */
export function droop(direction: THREE.Vector3, angle: number, out = new V3()): THREE.Vector3 {
  const level = new V3(-direction.z, 0, direction.x);
  if (level.lengthSq() < 1e-8 || angle === 0) return out.copy(direction);
  // about the level line square to it, the way that takes the tip down
  return out.copy(direction).applyAxisAngle(level.normalize(), -angle).normalize();
}

/**
 * The least a stalk on a held stretch leaves the stem outwards: the cosine of its angle from the support's face, as
 * far out as the engine sets a side shoot out from a stem on its support (CLEAR_OF_SUPPORT in engine.ts). Geometry,
 * not a number about the plant: no stalk leaves a stem into the timber it lies on.
 */
export const STALK_CLEAR = 0.15;

/** A stalk direction (unit) turned out of the support where it points into it or along it: at least `STALK_CLEAR` out along `away` (unit; zero where the stem touches nothing). */
export function clearStalk(direction: THREE.Vector3, away: THREE.Vector3, out = new V3()): THREE.Vector3 {
  out.copy(direction);
  if (away.lengthSq() < 0.25) return out;
  const along = out.dot(away);
  if (along >= STALK_CLEAR) return out;
  out.addScaledVector(away, -along);
  if (out.lengthSq() < 1e-8) return out.copy(away);
  // keep its bearing across the face; set its angle out from the face to the least
  return out.normalize().multiplyScalar(Math.sqrt(1 - STALK_CLEAR * STALK_CLEAR)).addScaledVector(away, STALK_CLEAR);
}

/**
 * Where the stalk starts, as an offset from the stem's contact line in units of the stem's radius: out to the
 * stem's centre along `away` (as given, as the wood is drawn), then out to its surface square to the stem's line,
 * on the side the stalk points to. `stalk` and `tangent` unit; `away` as the data gives it, unit or zero.
 */
export function seatOffset(stalk: THREE.Vector3, tangent: THREE.Vector3, away: THREE.Vector3, out = new V3()): THREE.Vector3 {
  const side = new V3().copy(stalk).addScaledVector(tangent, -stalk.dot(tangent));
  if (side.lengthSq() < 1e-8) {
    // a stalk straight along the stem: out of its side towards the open, or any side
    side.copy(away).addScaledVector(tangent, -away.dot(tangent));
    if (side.lengthSq() < 1e-8) side.set(-tangent.z, 0, tangent.x);
    if (side.lengthSq() < 1e-8) side.set(1, 0, 0);
  }
  return out.copy(away).add(side.normalize());
}

/** A point of a leaf model with the part it belongs to: its pivot, and whether it is blade (turned by the hold, widened by breadth) or stalk. */
export interface ReachPoint {
  p: THREE.Vector3;
  pivot: THREE.Vector3;
  blade: boolean;
}

/**
 * A few points of a leaf model that bound where it reaches: of each of its parts (the vertices that share a pivot,
 * which the leaf program turns together about it), the vertex furthest along each of ninety-eight directions (a cube
 * of five by five by five, less its middle). Taken from whatever geometry is given (the viewer gives the finest level
 * of detail).
 */
export function reachPoints(g: THREE.BufferGeometry): ReachPoint[] {
  const position = g.getAttribute('position');
  const part = g.getAttribute('aPart');
  const directions: THREE.Vector3[] = [];
  const steps = [-2, -1, 0, 1, 2];
  for (const x of steps) for (const y of steps) for (const z of steps) if (x || y || z) directions.push(new V3(x, y, z).normalize());
  const parts = new Map<string, number[]>();
  for (let i = 0; i < position.count; i++) {
    const key = part ? `${part.getX(i)},${part.getY(i)},${part.getZ(i)},${part.getW(i) >= 0}` : '';
    const list = parts.get(key);
    if (list) list.push(i);
    else parts.set(key, [i]);
  }
  const chosen = new Set<number>();
  const v = new V3();
  for (const list of parts.values()) {
    for (const d of directions) {
      let best = -1;
      let most = -Infinity;
      for (const i of list) {
        const s = v.fromBufferAttribute(position, i).dot(d);
        if (s > most) {
          most = s;
          best = i;
        }
      }
      if (best >= 0) chosen.add(best);
    }
  }
  return [...chosen].map((i) => ({
    p: new V3().fromBufferAttribute(position, i),
    pivot: part ? new V3(part.getX(i), part.getY(i), part.getZ(i)) : new V3(),
    blade: part ? part.getW(i) >= 0 : false,
  }));
}

/**
 * Where a point of a fully grown leaf is drawn, before the seat and the wind: the leaf program's turn of the blade
 * (`aBlade`, quaternion `blade`) and its width (`breadth`), then the instance matrix. The twin of the leaf program in
 * shaders.ts.
 */
export function leafPoint(s: ReachPoint, instance: THREE.Matrix4, blade: THREE.Quaternion, breadth: number, out = new V3()): THREE.Vector3 {
  out.copy(s.p).sub(s.pivot);
  if (s.blade) {
    out.x *= breadth;
    out.applyQuaternion(blade);
  }
  return out.add(s.pivot).applyMatrix4(instance);
}

/** How far the least clear point of a leaf stands out from the face of the support at its foot, m (less than zero: behind it). `away` unit. */
export function clearance(points: readonly ReachPoint[], instance: THREE.Matrix4, blade: THREE.Quaternion, breadth: number, away: THREE.Vector3): number {
  const foot = new V3().setFromMatrixPosition(instance);
  const v = new V3();
  let least = Infinity;
  for (const s of points) least = Math.min(least, leafPoint(s, instance, blade, breadth, v).sub(foot).dot(away));
  return least;
}

/** Steps and limit of the turn that takes a leaf clear of its support: drawing detail. */
const CLEAR_STEP = 3 * DEG;
const CLEAR_MOST = 90 * DEG;
/**
 * Where those turns do not clear a leaf of the timber, the ways its stalk may be turned to instead: directions spread
 * evenly over the sphere (a Fibonacci lattice, about 9 degrees apart), each tried with the leaf rolled about its stalk
 * by each of `CLEAR_ROLLS`. Drawing detail.
 */
const CLEAR_WAYS = 480;
const CLEAR_ROLLS = [0, 45, -45, 90, -90, 135, -135, 180].map((d) => d * DEG);
const WAYS: THREE.Vector3[] = Array.from({ length: CLEAR_WAYS }, (_, i) => {
  const y = 1 - (2 * (i + 0.5)) / CLEAR_WAYS;
  const r = Math.sqrt(1 - y * y);
  const turn = i * Math.PI * (3 - Math.sqrt(5));
  return new V3(Math.cos(turn) * r, y, Math.sin(turn) * r);
});

/**
 * What leaves are kept out of: the timber and cables of the Bower as solids, in the core's frame (z up). The core's
 * `Timber` is one: `nearest` gives the signed distance to the nearest member or cable within `reach` (less than zero
 * inside one; `reach` where there is none), `normal` the way straight out of it.
 */
export interface LeafSolids {
  nearest(p: { x: number; y: number; z: number }, reach?: number): { d: number };
  normal(p: { x: number; y: number; z: number }): { x: number; y: number; z: number };
}

/**
 * The pieces of the timber and cables near one leaf, as solids: those within `reach` of its foot (core frame, m), and
 * as far again as a check looks past the clearance. A leaf posed many ways is measured against these alone, not
 * looked up in the whole building each time; for every point within `reach` of the foot the answer is the same.
 */
export function solidsNear(timber: Timber, at: { x: number; y: number; z: number }, reach: number): LeafSolids {
  // nearest the foot first, each with the least distance from the foot to anything of it: a piece further from the
  // foot than the point asked about is, and as far again as the nearest found so far, is not nearer that point
  const pieces = timber
    .within(at, reach + LOOK_M)
    .map(({ block }) => ({ b: block, from: Math.max(0, Math.hypot(at.x - block.mid.x, at.y - block.mid.y, at.z - block.mid.z) - block.ball) }))
    .sort((a, b) => a.from - b.from);
  const nearest = (p: { x: number; y: number; z: number }, most = 0.25) => {
    let d = most;
    const out = Math.hypot(p.x - at.x, p.y - at.y, p.z - at.z);
    for (const { b, from } of pieces) {
      if (from > out + d) break;
      const dx = p.x - b.mid.x;
      const dy = p.y - b.mid.y;
      const dz = p.z - b.mid.z;
      const lim = d + b.ball;
      if (lim > 0 && dx * dx + dy * dy + dz * dz >= lim * lim) continue;
      d = Math.min(d, blockDistance(b, p));
    }
    return { d };
  };
  return {
    nearest,
    // the way the distance grows fastest: out of what is nearest
    normal(p) {
      const h = 1e-4;
      const at = (dx: number, dy: number, dz: number) => nearest({ x: p.x + dx, y: p.y + dy, z: p.z + dz }, 1).d;
      const n = { x: at(h, 0, 0) - at(-h, 0, 0), y: at(0, h, 0) - at(0, -h, 0), z: at(0, 0, h) - at(0, 0, -h) };
      const l = Math.hypot(n.x, n.y, n.z);
      return l > 0 ? { x: n.x / l, y: n.y / l, z: n.z / l } : { x: 0, y: 0, z: 1 };
    },
  };
}

/**
 * How near a member or cable a drawn leaf may come, m. A drawing assumption, not a number about the plant: real leaves
 * do touch timber, but a blade drawn nearer than this to a face cannot be told from one drawn into it once the face's
 * own thickness and the leaf's are drawn, and the wind moves a leaf by about this much (the pendulum in shaders.ts).
 */
export const LEAF_CLEARANCE: Sourced<number> = provisional(0.003, 'A drawing assumption, not a number about the plant: how near a member or cable a drawn leaf may come. Leaves do touch timber; nearer than this a blade drawn against a face cannot be told from one drawn into it, and the wind moves a leaf by about this much. Judged, not measured.', { unit: 'm' });

/**
 * The points of a leaf model that are checked against the timber. Of each blade (the vertices that share a pivot and
 * come and go together): the two edges furthest across it (x), its tip and its foot (z), its highest and lowest point
 * (y), and the vertex nearest its middle, on the midrib. Of each stalk or rachis: its far end, and the vertex nearest
 * half way to it. Then every vertex of every blade of `g` and of each of `lods` (its other levels of detail), each
 * place once: whichever level is drawn, a face of a member that a blade would cross is met at a vertex of it, and the
 * coarser levels are not the finest's vertices (their blades are chords of its curl). Nothing at the foot of the leaf
 * itself (within `FOOT_SHARE` of its reach), which stands on the stem, against what the stem lies on.
 * With the radius of the furthest vertex from the leaf's foot, in model units: how far the leaf can reach.
 */
export function checkPoints(g: THREE.BufferGeometry, lods: readonly THREE.BufferGeometry[] = []): { points: ReachPoint[]; reach: number } {
  const position = g.getAttribute('position');
  const part = g.getAttribute('aPart');
  const parts = new Map<string, number[]>();
  for (let i = 0; i < position.count; i++) {
    const key = part ? `${part.getX(i)},${part.getY(i)},${part.getZ(i)},${part.getW(i) >= 0}` : '';
    const list = parts.get(key);
    if (list) list.push(i);
    else parts.set(key, [i]);
  }
  const chosen = new Set<number>();
  // the middle of each part first: a middle found well clear of the timber vouches for the rest of its part
  const middles = new Set<number>();
  const v = new V3();
  const mid = new V3();
  let reach = 0;
  for (const list of parts.values()) {
    const blade = part ? part.getW(list[0]!) >= 0 : true;
    mid.set(0, 0, 0);
    for (const i of list) mid.add(v.fromBufferAttribute(position, i));
    mid.divideScalar(list.length);
    const pick = (score: (p: THREE.Vector3) => number, into = chosen) => {
      let best = -1;
      let most = -Infinity;
      for (const i of list) {
        const sc = score(v.fromBufferAttribute(position, i));
        if (sc > most) {
          most = sc;
          best = i;
        }
      }
      if (best >= 0) into.add(best);
    };
    if (blade) {
      pick((p) => p.x);
      pick((p) => -p.x);
      pick((p) => p.z);
      pick((p) => -p.z);
      pick((p) => p.y);
      pick((p) => -p.y);
      pick((p) => -p.distanceToSquared(mid), middles);
    } else {
      let far = 0;
      const end = new V3();
      for (const i of list) {
        const d = v.fromBufferAttribute(position, i).length();
        if (d > far) {
          far = d;
          end.copy(v);
        }
      }
      pick((p) => -p.distanceToSquared(end));
      const half = end.clone().multiplyScalar(0.5);
      pick((p) => -p.distanceToSquared(half), middles);
    }
  }
  for (let i = 0; i < position.count; i++) reach = Math.max(reach, v.fromBufferAttribute(position, i).length());
  // the foot stands on the stem, against what the stem lies on: nothing within a tenth of the leaf's reach of it is checked
  const near = (FOOT_SHARE * reach) ** 2;
  const points = [...middles, ...[...chosen].filter((i) => !middles.has(i))].filter((i) => v.fromBufferAttribute(position, i).lengthSq() > near).map((i) => ({
    p: new V3().fromBufferAttribute(position, i),
    pivot: part ? new V3(part.getX(i), part.getY(i), part.getZ(i)) : new V3(),
    blade: part ? part.getW(i) >= 0 : false,
  }));
  // and every vertex of the blades of every level: spread over each blade, so that a lath or a cable passing under the
  // middle of a blade, between its edges and its midrib, is met too
  const seen = new Set(points.map((s) => `${s.p.x},${s.p.y},${s.p.z}`));
  for (const each of [g, ...lods]) {
    const ap = each.getAttribute('position');
    const aq = each.getAttribute('aPart');
    for (let i = 0; i < ap.count; i++) {
      if (aq && aq.getW(i) < 0) continue;
      const p = new V3().fromBufferAttribute(ap, i);
      const key = `${p.x},${p.y},${p.z}`;
      if (seen.has(key)) continue;
      seen.add(key);
      points.push({ p, pivot: aq ? new V3(aq.getX(i), aq.getY(i), aq.getZ(i)) : new V3(), blade: true });
    }
  }
  return { points, reach };
}

/** The share of a leaf's reach about its foot that is not checked against the timber: drawing detail, the foot of the stalk. */
const FOOT_SHARE = 0.1;

/** What a leaf is kept clear of, and how it is measured. */
export interface Keep {
  /** The bearing stem's way out from its support (unit; zero where it touches nothing). */
  away: THREE.Vector3;
  /**
   * The points that bound where the leaf reaches (`reachPoints`), for the face of the support at its foot, and how far
   * behind that face it may go (m): what the stem lifts it off it. Used only where there are no `solids`.
   */
  reach: readonly ReachPoint[];
  slack: number;
  /** The timber and cables, the points checked against them (`checkPoints`), and how near it may come (m). */
  solids?: LeafSolids;
  check?: readonly ReachPoint[];
  clearance?: number;
  /**
   * Where the foot of the stalk stands off the contact line once seated, per metre of the stem's radius, for a stalk
   * leaving in a given direction (three.js frame); and the radii of the stem the leaf is checked at. The seat follows
   * the stem as it thickens (seatOn in view.ts), so a leaf is checked where it stands at each of them, from the stem's
   * thinnest to its thickest while the leaf is on it, close enough together that it is clear between them too.
   */
  lift?: (stalk: THREE.Vector3) => THREE.Vector3;
  radii?: readonly number[];
}

/** Core frame from three.js: (x, -z, y). */
const core = (v: THREE.Vector3) => ({ x: v.x, y: -v.z, z: v.y });
/** How far a check against the timber looks beyond the clearance, m: past it, nothing is near enough to matter. */
const LOOK_M = 0.1;

/**
 * How clear a posed leaf is, m: zero or more where it is clear. With solids, the least distance of its check points
 * from any member or cable, less the clearance; without, how far its furthest point behind the face of the support at
 * its foot is within the slack (only where the stem holds a support). Also leaves `worst` at the least clear point
 * (relative to the foot) and `outward` at the way out of what it is nearest. `quick`: stop at the first point against
 * the timber that is not clear, when only whether it is clear is asked.
 */
function clearOf(instance: THREE.Matrix4, blade: THREE.Quaternion, breadth: number, keep: Keep, worst: THREE.Vector3, outward: THREE.Vector3, quick = false): number {
  const foot = new V3().setFromMatrixPosition(instance);
  const v = new V3();
  let least = Infinity;
  if (keep.solids && keep.check) {
    const clear = keep.clearance ?? 0;
    const by = keep.lift ? keep.lift(new V3(0, 0, 1).transformDirection(instance)) : new V3();
    const lift = new V3();
    // The distance to the timber changes no faster than the point moves: a point within the margin of one already
    // found clear of it is clear too, and is not looked up.
    const anchors: { at: THREE.Vector3; margin: number }[] = [];
    for (const r of keep.radii ?? [0]) for (const s of keep.check) {
      lift.copy(by).multiplyScalar(r);
      leafPoint(s, instance, blade, breadth, v).add(lift);
      if (anchors.some(({ at, margin }) => v.distanceToSquared(at) <= margin * margin)) continue;
      const d = keep.solids.nearest(core(v), clear + LOOK_M).d - clear;
      if (d > 0) anchors.push({ at: v.clone(), margin: d });
      if (d < least) {
        least = d;
        worst.copy(v).sub(foot);
      }
      // asked only whether it is clear: the first point that is not says so
      if (quick && d < 0) return d;
    }
    if (least < 0) {
      const n = keep.solids.normal(core(worst.clone().add(foot)));
      outward.set(n.x, n.z, -n.y);
    }
    return least;
  }
  if (keep.away.lengthSq() < 0.25) return Infinity;
  for (const s of keep.reach) {
    const d = leafPoint(s, instance, blade, breadth, v).sub(foot).dot(keep.away) + keep.slack;
    if (d < least) {
      least = d;
      worst.copy(v);
    }
  }
  outward.copy(keep.away);
  return least;
}

/** Whether a posed leaf is clear of what `keep` says it must keep clear of. */
export function isClear(instance: THREE.Matrix4, blade: THREE.Quaternion, breadth: number, keep: Keep): boolean {
  return clearOf(instance, blade, breadth, keep, new V3(), new V3()) >= 0;
}

/**
 * Swings a leaf posed by `instance` about its foot, the blade with it, by the smallest angle that keeps it clear
 * (`Keep`): of the timber and cables where they are given, and otherwise of the face of the support its stem lies on.
 * The ways tried, at each angle in turn from the least: the part least clear swung out of what it is nearest; the
 * stalk rising out of its support (where the stem holds one); the leaf rolled about its stalk either way. Where the
 * stem holds a support, the stalk is never turned to less than `STALK_CLEAR` out from it. All of this is fixed by
 * where the leaf stands: nothing is drawn at random.
 *
 * With solids, where none of those turns clears it, the stalk is turned to each of `CLEAR_WAYS` ways round its foot,
 * the nearest way first, and the leaf rolled about it by each of `CLEAR_ROLLS`.
 *
 * Returns the angle turned (radians; zero where it was clear as posed), or null where nothing clears it. With solids,
 * such a leaf is not drawn; without, it is left at the turn that brought it nearest.
 */
export function swingClear(instance: THREE.Matrix4, blade: THREE.Quaternion, breadth: number, keep: Keep): number | null {
  const worst = new V3();
  const outward = new V3();
  const first = clearOf(instance, blade, breadth, keep, worst, outward);
  if (first >= 0) return 0;
  const foot = new V3().setFromMatrixPosition(instance);
  const stalk = new V3(0, 0, 1).transformDirection(instance);
  const held = keep.away.lengthSq() > 0.25;
  const axes: THREE.Vector3[] = [new V3().crossVectors(worst, outward)];
  if (held && stalk.dot(keep.away) <= 0.9) axes.push(new V3().crossVectors(stalk, keep.away));
  axes.push(stalk.clone(), stalk.clone().negate());
  for (const axis of axes) if (axis.lengthSq() > 1e-12) axis.normalize();
  const start = instance.clone();
  const turn = new THREE.Matrix4();
  const turned = new V3();
  const w = new V3();
  const o = new V3();
  let best = { axis: axes[0]!, angle: 0, clear: first };
  for (let angle = CLEAR_STEP; angle <= CLEAR_MOST + 1e-9; angle += CLEAR_STEP) {
    for (const axis of axes) {
      if (axis.lengthSq() < 0.5) continue;
      turn.makeRotationAxis(axis, angle);
      instance.copy(start).setPosition(0, 0, 0).premultiply(turn).setPosition(foot);
      if (held && turned.set(0, 0, 1).transformDirection(instance).dot(keep.away) < STALK_CLEAR - 1e-9) continue;
      // against the timber a leaf that nothing clears is not drawn, so how near it came is not needed
      const clear = clearOf(instance, blade, breadth, keep, w, o, keep.solids !== undefined);
      if (clear >= 0) return angle;
      if (clear > best.clear) best = { axis, angle, clear };
    }
  }
  // Against the timber, where those do not clear it: the stalk turned to any way round its foot (`WAYS`), the nearest
  // way to where it was first, by the shortest turn there, and rolled about itself. A leaf on a stem in the angle
  // between two members, or between a member and a cable, is turned out through the opening there.
  if (keep.solids) {
    const ways = WAYS.map((way) => ({ way, angle: Math.acos(Math.max(-1, Math.min(1, way.dot(stalk)))) }))
      .filter(({ way, angle }) => angle > CLEAR_MOST && (!held || way.dot(keep.away) >= STALK_CLEAR))
      .sort((a, b) => a.angle - b.angle);
    const roll = new THREE.Matrix4();
    const axis = new V3();
    for (const { way, angle } of ways) {
      axis.crossVectors(stalk, way);
      // straight back on itself: about any line square to it
      if (axis.lengthSq() < 1e-12) axis.set(Math.abs(stalk.x) < 0.9 ? 1 : 0, Math.abs(stalk.x) < 0.9 ? 0 : 1, 0).cross(stalk);
      axis.normalize();
      turn.makeRotationAxis(axis, angle);
      for (const by of CLEAR_ROLLS) {
        roll.makeRotationAxis(way, by);
        instance.copy(start).setPosition(0, 0, 0).premultiply(turn).premultiply(roll).setPosition(foot);
        if (clearOf(instance, blade, breadth, keep, w, o, true) >= 0) return angle;
      }
    }
  }
  turn.makeRotationAxis(best.axis, best.angle);
  instance.copy(start).setPosition(0, 0, 0).premultiply(turn).setPosition(foot);
  return null;
}
