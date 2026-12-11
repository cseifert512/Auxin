/**
 * A chain of members and cables a stem is trained along (`TrainingPlan.along`, or one lead's `along`), and the gaps in
 * it. The support graph joins two elements only where their bodies touch (`bower/description.ts`, `joinToleranceM`),
 * so two successive cables of a chain that pass a few centimetres apart are not joined, and a stem led along the chain
 * by the graph alone stops at the first such gap. A gardener ties the stem across: that is a bridge. Where two
 * successive elements of a chain touch nowhere, the bridge is between the places on their centre lines nearest each
 * other, and its length is that distance (centre line to centre line, so a little more than the air between them).
 *
 * Whether a bridge may be made is the planting's to say (`planting.ts`, a bridge no longer than the plant's own
 * `mechanics.searcherReachM`); the engine leads a stem across one (`engine.ts`, `tieAcross`).
 */

import type { Bower, SupportEdge } from '../bower/types.ts';
import { distance, type Vec3 } from '../math/vec3.ts';

/** One end of a bridge: a place on a stretch of route, `t` of the way along it from its `from` node (by its axis). */
export interface BridgeEnd {
  host: string;
  edgeId: string;
  t: number;
  p: Vec3;
}

/** A gardener's tie across the gap between two successive elements of a chain (`i` and `i + 1`) that touch nowhere. */
export interface Bridge {
  i: number;
  a: BridgeEnd;
  b: BridgeEnd;
  gapM: number;
}

/** The name of a bridge end's place in the reach of a chain (`chainReach`): not a node of the support graph. */
export const bridgeNode = (k: number, end: 'a' | 'b') => `bridge:${k}:${end}`;

/** The closest points of segments p0-p1 and q0-q1: the fraction along each and their distance. */
function closest(p0: Vec3, p1: Vec3, q0: Vec3, q1: Vec3): { s: number; u: number; d: number } {
  const d1 = { x: p1.x - p0.x, y: p1.y - p0.y, z: p1.z - p0.z };
  const d2 = { x: q1.x - q0.x, y: q1.y - q0.y, z: q1.z - q0.z };
  const r = { x: p0.x - q0.x, y: p0.y - q0.y, z: p0.z - q0.z };
  const dot = (a: Vec3, b: Vec3) => a.x * b.x + a.y * b.y + a.z * b.z;
  const a = dot(d1, d1);
  const e = dot(d2, d2);
  const f = dot(d2, r);
  const clamp = (v: number) => Math.min(1, Math.max(0, v));
  let s = 0;
  let u = 0;
  if (a <= 1e-12 && e <= 1e-12) return { s: 0, u: 0, d: distance(p0, q0) };
  if (a <= 1e-12) u = clamp(f / e);
  else {
    const c = dot(d1, r);
    if (e <= 1e-12) s = clamp(-c / a);
    else {
      const b = dot(d1, d2);
      const den = a * e - b * b;
      s = den > 1e-12 ? clamp((b * f - c * e) / den) : 0;
      u = (b * s + f) / e;
      if (u < 0) {
        u = 0;
        s = clamp(-c / a);
      } else if (u > 1) {
        u = 1;
        s = clamp((b - c) / a);
      }
    }
  }
  const at = (o: Vec3, dd: Vec3, k: number) => ({ x: o.x + dd.x * k, y: o.y + dd.y * k, z: o.z + dd.z * k });
  return { s, u, d: distance(at(p0, d1, s), at(q0, d2, u)) };
}

/** The places on the axes of two stretches of route nearest each other. */
function nearestOf(ea: SupportEdge, eb: SupportEdge): { ta: number; tb: number; pa: Vec3; pb: Vec3; d: number } {
  const A = ea.axis;
  const B = eb.axis;
  let best = { ta: 0, tb: 0, pa: A.points[0]!, pb: B.points[0]!, d: Infinity };
  for (let i = 0; i < A.points.length - 1; i++) {
    for (let j = 0; j < B.points.length - 1; j++) {
      const c = closest(A.points[i]!, A.points[i + 1]!, B.points[j]!, B.points[j + 1]!);
      if (c.d < best.d - 1e-12) {
        const sa = A.cumulative[i]! + c.s * (A.cumulative[i + 1]! - A.cumulative[i]!);
        const sb = B.cumulative[j]! + c.u * (B.cumulative[j + 1]! - B.cumulative[j]!);
        best = { ta: A.length > 0 ? sa / A.length : 0, tb: B.length > 0 ? sb / B.length : 0, pa: A.pointAt(sa), pb: B.pointAt(sb), d: c.d };
      }
    }
  }
  return best;
}

/**
 * The bridges a chain needs: one for each two successive elements that touch nowhere (share no node of the support
 * graph through stretches `allow` lets a stem onto), between the places on their centre lines nearest each other.
 * Elements the bower does not have are left to the planting's own check to refuse.
 */
export function chainBridges(bower: Bower, along: readonly string[], allow: (edge: SupportEdge) => boolean = () => true): Bridge[] {
  const { graph } = bower;
  const edgesOf = (host: string) => [...graph.edges.values()].filter((e) => e.host.id === host && allow(e));
  const out: Bridge[] = [];
  for (let i = 0; i + 1 < along.length; i++) {
    const A = edgesOf(along[i]!);
    const B = edgesOf(along[i + 1]!);
    if (!A.length || !B.length) continue;
    const nodesA = new Set(A.flatMap((e) => [e.from, e.to]));
    if (B.some((e) => nodesA.has(e.from) || nodesA.has(e.to))) continue;
    let best: { ea: SupportEdge; eb: SupportEdge; n: ReturnType<typeof nearestOf> } | null = null;
    for (const ea of A) for (const eb of B) {
      const n = nearestOf(ea, eb);
      if (!best || n.d < best.n.d - 1e-12) best = { ea, eb, n };
    }
    const { ea, eb, n } = best!;
    out.push({ i, a: { host: along[i]!, edgeId: ea.id, t: n.ta, p: n.pa }, b: { host: along[i + 1]!, edgeId: eb.id, t: n.tb, p: n.pb }, gapM: n.d });
  }
  return out;
}

/**
 * How much route lies between each place and the nearest of `sources` (each with the route already behind it), along
 * the stretches `allow` lets a stem onto and across `bridges`. A bridge's ends are places of their own
 * (`bridgeNode`), on their stretches `t` of the way along; a bridge counts its length as route. Unreached places are
 * absent. Dijkstra, as `SupportGraph.reach`.
 */
export function chainReach(bower: Bower, allow: (edge: SupportEdge) => boolean, bridges: readonly Bridge[], sources: ReadonlyMap<string, number>): Map<string, number> {
  const { graph } = bower;
  const links = new Map<string, { to: string; m: number }[]>();
  const link = (a: string, b: string, m: number) => {
    if (!links.has(a)) links.set(a, []);
    if (!links.has(b)) links.set(b, []);
    links.get(a)!.push({ to: b, m });
    links.get(b)!.push({ to: a, m });
  };
  for (const e of graph.edges.values()) if (allow(e)) link(e.from, e.to, e.curve.length);
  bridges.forEach((br, k) => {
    for (const [end, at] of [['a', br.a], ['b', br.b]] as const) {
      const e = graph.edges.get(at.edgeId)!;
      link(bridgeNode(k, end), e.from, at.t * e.curve.length);
      link(bridgeNode(k, end), e.to, (1 - at.t) * e.curve.length);
    }
    link(bridgeNode(k, 'a'), bridgeNode(k, 'b'), br.gapM);
  });
  const out = new Map<string, number>();
  const open = new Map(sources);
  while (open.size) {
    let id = '';
    let d = Infinity;
    for (const [k, v] of open) if (v < d) [id, d] = [k, v];
    open.delete(id);
    if (out.has(id)) continue;
    out.set(id, d);
    for (const { to, m } of links.get(id) ?? []) {
      if (out.has(to)) continue;
      const nd = d + m;
      if (nd < (open.get(to) ?? Infinity)) open.set(to, nd);
    }
  }
  return out;
}
