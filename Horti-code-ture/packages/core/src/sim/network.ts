/**
 * The wood as a network: step 3 of docs/LIVING_STRUCTURE_JOINS.md, "The network".
 *
 * Two relations, never mixed. What a stem grew from is its `parent`, which never changes; what it is joined to is the
 * join book (`joins.ts`). The wood is the first plus those joins of the second that conduct (from `merged_wood`, a
 * provisional assumption: `JOIN_CONDUCTS_FROM` in join-model.ts), less the places a cut went through a stem whose
 * upper part lived on (`Axis.cutFrom`).
 *
 * Two questions are answered here, and nothing is changed:
 *   - **a way down**: does what is above a cut still reach roots, and through which joins? The note's rule: "a cut
 *     removes whatever is left with no way down to roots; a way down may pass through a join once it conducts". Every
 *     axis is one unbroken run of wood (a cut that leaves its upper part alive splits it in two), so this is asked of
 *     axes, not of points.
 *   - **the pipes**: how much each point of a stem carries, by the pipe model the engine already thickens with
 *     (`Simulation.thicken`), on a network instead of a branching tree. Each piece of wood is given a direction, towards
 *     the nearest roots measured along the wood, and pipes run only that way, so they cannot go round a loop. Where the
 *     wood goes down more than one way (below a conducting join, typically) the pipes are shared between the ways in
 *     proportion to the cross-section of each just below (`PIPE_SPLIT_POWER`, provisional).
 *
 * With no conducting join and no stem cut free, the pipes come out as the engine's own pipe model gives them; the engine
 * then uses its own, so that a run with no conducting join is exactly what it was.
 */
import type { Axis } from './types.ts';

/** A point on a stem. */
export interface WoodPoint {
  axisId: string;
  pointIndex: number;
}

/** A join that conducts today, as a way through between a point on each of two stems. */
export interface Conduit {
  id: string;
  ends: readonly [WoodPoint, WoodPoint];
}

/** Marks the part of an axis above a cut being weighed, as a node of its own. */
const ABOVE = '\u0000above';

type Edge = { to: string; via: string | null };

/**
 * The axes as nodes, joined by what they grew from (unless a cut went between them) and by conducting joins. With
 * `cut`, the part of that axis from point `keep` on is a node of its own, joined to nothing below it.
 */
function graphOf(axes: readonly Axis[], conduits: readonly Conduit[], cut?: { axisId: string; keep: number }): { adj: Map<string, Edge[]>; roots: string[] } {
  const living = new Map(axes.map((a) => [a.id, a]));
  const adj = new Map<string, Edge[]>();
  const nodeOf = (axisId: string, i: number) => (cut && axisId === cut.axisId && i >= cut.keep ? axisId + ABOVE : axisId);
  const link = (a: string, b: string, via: string | null) => {
    if (a === b) return;
    (adj.get(a) ?? adj.set(a, []).get(a)!).push({ to: b, via });
    (adj.get(b) ?? adj.set(b, []).get(b)!).push({ to: a, via });
  };
  const roots: string[] = [];
  for (const a of axes) {
    if (a.parent === null) roots.push(a.id);
    else if (!a.cutFrom && living.has(a.parent.axisId)) link(a.id, nodeOf(a.parent.axisId, a.parent.pointIndex), null);
  }
  for (const c of conduits) {
    const [p, q] = c.ends;
    const ap = living.get(p.axisId);
    const aq = living.get(q.axisId);
    if (!ap || !aq || p.pointIndex >= ap.alive || q.pointIndex >= aq.alive) continue;
    link(nodeOf(p.axisId, p.pointIndex), nodeOf(q.axisId, q.pointIndex), c.id);
  }
  return { adj, roots };
}

/**
 * Whether the part of an axis from point `keep` on would still reach roots after a cut there, over living wood and
 * conducting joins: the joins crossed on the way found, in order from the cut (empty where it reaches roots without
 * one, as a loop back to its own stub would), or null where it has no way down. `axes` are the living axes.
 */
export function wayDown(axes: readonly Axis[], conduits: readonly Conduit[], cut: { axisId: string; keep: number }): string[] | null {
  if (!conduits.length) return null;
  const { adj, roots } = graphOf(axes, conduits, cut);
  const isRoot = new Set(roots);
  const start = cut.axisId + ABOVE;
  const came = new Map<string, { from: string; via: string | null }>([[start, { from: '', via: null }]]);
  const queue = [start];
  for (let k = 0; k < queue.length; k++) {
    const n = queue[k]!;
    if (isRoot.has(n)) {
      const via: string[] = [];
      for (let m = n; m !== start; m = came.get(m)!.from) if (came.get(m)!.via) via.unshift(came.get(m)!.via!);
      return via;
    }
    for (const e of adj.get(n) ?? []) {
      if (came.has(e.to)) continue;
      came.set(e.to, { from: n, via: e.via });
      queue.push(e.to);
    }
  }
  return null;
}

/** The living axes with no way down to roots over living wood and conducting joins, in the order given. */
export function withNoWayDown(axes: readonly Axis[], conduits: readonly Conduit[]): string[] {
  const { adj, roots } = graphOf(axes, conduits);
  const seen = new Set(roots);
  const queue = [...roots];
  for (let k = 0; k < queue.length; k++) for (const e of adj.get(queue[k]!) ?? []) if (!seen.has(e.to)) seen.add(e.to), queue.push(e.to);
  return axes.filter((a) => !seen.has(a.id)).map((a) => a.id);
}

/** The engine's pipe-model numbers for the stems of one axis's taxon (`thickening.*` in its growth model). */
export interface PipeRule {
  /** r2 a tip carries, mm2. */
  tipMm2: number;
  /** r2 each metre of stem adds, mm2. */
  perMetreMm2: number;
  /** Share of what a branch carries that goes on into the stem bearing it. */
  branchShare: number;
}

/** One stretch of wood the pipes ran along, from a point to its neighbour, and how much they carried (r2, mm2). */
export interface PipeStep {
  from: WoodPoint;
  to: WoodPoint;
  load: number;
}

/** Min-heap of (distance, node). */
class Heap {
  private readonly d: number[] = [];
  private readonly n: number[] = [];
  get size(): number {
    return this.d.length;
  }
  push(d: number, n: number): void {
    this.d.push(d);
    this.n.push(n);
    let i = this.d.length - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (this.d[p]! <= this.d[i]!) break;
      this.swap(i, p);
      i = p;
    }
  }
  pop(): [number, number] {
    const top: [number, number] = [this.d[0]!, this.n[0]!];
    const ld = this.d.pop()!;
    const ln = this.n.pop()!;
    if (this.d.length) {
      this.d[0] = ld;
      this.n[0] = ln;
      let i = 0;
      for (;;) {
        const l = 2 * i + 1;
        const r = l + 1;
        let m = i;
        if (l < this.d.length && this.d[l]! < this.d[m]!) m = l;
        if (r < this.d.length && this.d[r]! < this.d[m]!) m = r;
        if (m === i) break;
        this.swap(i, m);
        i = m;
      }
    }
    return top;
  }
  private swap(a: number, b: number): void {
    [this.d[a], this.d[b]] = [this.d[b]!, this.d[a]!];
    [this.n[a], this.n[b]] = [this.n[b]!, this.n[a]!];
  }
}

/**
 * What each standing point of each axis carries, r2 in mm2, by the pipe model on the network: a tip carries
 * `tipMm2`, each metre of stem `perMetreMm2`, and a branch passes `branchShare` of what it carries into the stem
 * bearing it (a shoot that is not framework passes none, as in the engine). Pipes run towards the nearest roots along
 * the wood; a point where joined points or a branch's foot meet is one place, and where the wood goes down from a
 * place more than one way, what comes down to it is shared between the ways in proportion to `weight` of the point
 * just below on each (the engine gives the cross-section there, raised to `PIPE_SPLIT_POWER`).
 *
 * A point's own figure is what passes through it on its own stem: what comes to it along its stem, or what leaves it
 * along its stem, whichever is more. A join is not given a swelling of its own (the note, "Thickening across a join").
 *
 * `axes` are the living axes of the plants on the network, each with its taxon's `rule`; roots are the feet of those
 * with no parent. `steps`, where given, collects every stretch the pipes ran along, for a test that there are no loops.
 */
export function pipeLoads(axes: readonly Axis[], conduits: readonly Conduit[], rule: (a: Axis) => PipeRule, weight: (a: Axis, i: number) => number, steps?: PipeStep[]): Map<string, number[]> {
  const offset = new Map<string, number>();
  const owner: Axis[] = [];
  const pointOf: number[] = [];
  for (const a of axes) {
    offset.set(a.id, owner.length);
    for (let i = 0; i < a.alive; i++) {
      owner.push(a);
      pointOf.push(i);
    }
  }
  const n = owner.length;
  // places: a branch's foot is one place with the point of the stem it leaves, and joined points are one place.
  // The place is named by its lowest point, which stands first in the order of the plants' axes: a stem before the
  // stems it bears.
  const up = new Int32Array(n);
  for (let i = 0; i < n; i++) up[i] = i;
  const find = (i: number): number => {
    while (up[i] !== i) i = up[i] = up[up[i]!]!;
    return i;
  };
  const union = (a: number, b: number) => {
    const ra = find(a);
    const rb = find(b);
    if (ra !== rb) up[Math.max(ra, rb)] = Math.min(ra, rb);
  };
  const at = (p: WoodPoint): number | null => {
    const o = offset.get(p.axisId);
    const a = o === undefined ? undefined : owner[o];
    return a && p.pointIndex < a.alive ? o! + p.pointIndex : null;
  };
  // a branch's foot passes on its share only where it is joined to its bearer: not where a cut went between them
  const footJoined = new Uint8Array(n);
  for (const a of axes) {
    if (!a.parent || a.cutFrom) continue;
    const b = at(a.parent);
    if (b === null) continue;
    union(offset.get(a.id)!, b);
    footJoined[offset.get(a.id)!] = 1;
  }
  for (const c of conduits) {
    const p = at(c.ends[0]);
    const q = at(c.ends[1]);
    if (p !== null && q !== null) union(p, q);
  }
  // stretches of wood between neighbouring points, and the places each touches
  const segA: number[] = [];
  const segLen: number[] = [];
  for (const a of axes) {
    const o = offset.get(a.id)!;
    for (let i = 0; i + 1 < a.alive; i++) {
      if (find(o + i) === find(o + i + 1)) continue;
      segA.push(o + i);
      segLen.push(Math.max(0, a.lengthAt[i + 1]! - a.lengthAt[i]!));
    }
  }
  const touching: number[][] = Array.from({ length: n }, () => []);
  segA.forEach((p, s) => {
    touching[find(p)]!.push(s);
    touching[find(p + 1)]!.push(s);
  });
  // how far each place is from the nearest roots, along the wood
  const dist = new Float64Array(n).fill(Infinity);
  const heap = new Heap();
  for (const a of axes) {
    if (a.parent !== null) continue;
    const r = find(offset.get(a.id)!);
    dist[r] = 0;
    heap.push(0, r);
  }
  while (heap.size) {
    const [d, g] = heap.pop();
    if (d > dist[g]!) continue;
    for (const s of touching[g]!) {
      const other = find(segA[s]!) === g ? find(segA[s]! + 1) : find(segA[s]!);
      const nd = d + segLen[s]!;
      if (nd < dist[other]!) {
        dist[other] = nd;
        heap.push(nd, other);
      }
    }
  }
  // the order the pipes run in: farthest first, a strict order (ties by the place's name), so no stretch is run both ways
  const below = (g: number, h: number) => dist[h]! < dist[g]! || (dist[h] === dist[g] && h < g);
  const places: number[] = [];
  for (let i = 0; i < n; i++) if (find(i) === i) places.push(i);
  places.sort((g, h) => (below(g, h) ? -1 : below(h, g) ? 1 : 0));

  const total = new Float64Array(n);
  const arrived = new Float64Array(n);
  const left = new Float64Array(n);
  for (const a of axes) {
    if (a.alive < 1) continue;
    const tip = offset.get(a.id)! + a.alive - 1;
    const t = rule(a).tipMm2;
    arrived[tip]! += t;
    total[find(tip)]! += t;
  }
  for (const g of places) {
    if (!Number.isFinite(dist[g]!)) continue;
    const ways: { s: number; mine: number; theirs: number; w: number }[] = [];
    for (const s of touching[g]!) {
      const p = segA[s]!;
      const [mine, theirs] = find(p) === g ? [p, p + 1] : [p + 1, p];
      if (!below(g, find(theirs))) continue;
      ways.push({ s, mine, theirs, w: Math.max(0, weight(owner[theirs]!, pointOf[theirs]!)) });
    }
    if (!ways.length) continue;
    const sum = ways.reduce((x, y) => x + y.w, 0);
    for (const way of ways) {
      const share = sum > 0 ? way.w / sum : 1 / ways.length;
      const load = total[g]! * share;
      const a = owner[way.mine]!;
      const carried = load + rule(a).perMetreMm2 * segLen[way.s]!;
      left[way.mine]! += load;
      arrived[way.theirs]! += carried;
      // into the stem it grew from, from a branch's foot: the branch's share, or none from a shoot that is not framework
      const intoBearer = pointOf[way.theirs] === 0 && footJoined[way.theirs] === 1;
      const pass = intoBearer ? (a.role === 'leader' || a.role === 'lateral' ? rule(a).branchShare : 0) : 1;
      total[find(way.theirs)]! += pass * carried;
      steps?.push({ from: { axisId: a.id, pointIndex: pointOf[way.mine]! }, to: { axisId: a.id, pointIndex: pointOf[way.theirs]! }, load: carried });
    }
  }
  const out = new Map<string, number[]>();
  for (const a of axes) {
    const o = offset.get(a.id)!;
    const loads: number[] = [];
    for (let i = 0; i < a.alive; i++) loads.push(Math.max(arrived[o + i]!, left[o + i]!));
    out.set(a.id, loads);
  }
  return out;
}
