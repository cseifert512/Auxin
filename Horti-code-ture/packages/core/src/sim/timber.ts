/**
 * The timber and cables of a Bower as solids: what a stem rests on and may not pass through.
 *
 * A stem is stored where it touches its support (stem-path.ts), and drawn with its centre one radius out from there.
 * That line has to stay on the outside of the wood. Two things used to take it inside: a route read from a design
 * file runs between joints that sit on the centre line of the stoutest member, and a stem laid on it followed it
 * through the wood; and where a stem went from one member to the next it went in a straight line, through whatever
 * stood between. Here each member is the box its section sweeps along its centre line (a round bar for a round
 * section or a cable), and
 *
 *   distance  says how far a point is from the nearest of them (less than zero inside one)
 *   wrap      takes a stem's contact line round the outside of the timber wherever it would go through it, by the
 *             shortest way over the faces and round the edges of the members in the way
 *
 * The section is turned as the design says where it does (`StructuralMember.depthAxes`), and otherwise as the stem
 * paths and the viewer turn it (`sectionAxes` in stem-path.ts). Cables are in the
 * way of a probe that chooses a face, and of a shoot in the air; a stem's contact line is taken round timber only,
 * since a cable a few millimetres thick is something a stem lies on or winds round, not something it detours round.
 */
import type { Bower, Section } from '../bower/types.ts';
import { type Vec3, UP, add, addScaled, anyPerpendicular, cross, distance, dot, length, normalize, scale, sub, v3 } from '../math/vec3.ts';
import { type Solids, type StemPath, sectionAxes } from './stem-path.ts';

/** A straight piece of a member: the box its section sweeps between two points of its centre line. */
export interface Block {
  /** The member or cable it is part of. */
  hostId: string;
  /** Timber, rather than a cable. */
  timber: boolean;
  a: Vec3;
  /** Unit direction from a to its far end, and the length to it. */
  t: Vec3;
  len: number;
  /** Depth axis and width axis of the section (v = u x t). */
  u: Vec3;
  v: Vec3;
  /** Half the depth and half the width, m; for a round section, both its radius. */
  hu: number;
  hv: number;
  round: boolean;
  /** Its middle, and the radius of a ball round that holds it all: for passing over it quickly where it is far away. */
  mid: Vec3;
  ball: number;
  /** Which search last met it (`Timber.near`), so that it is counted once. */
  seen: number;
}

/** A point less than this far inside a member is on its face, m. */
const ON_FACE_M = 5e-4;
/** How far outside a member's edges the way round it is laid, m: so that it passes them, not through them. */
const CLEAR_M = 1e-3;
/** A stem's contact this near a member or cable lies on it, m: a way round laid `CLEAR_M` out from an edge, and half a millimetre for rounding. */
const LIES_ON_M = CLEAR_M + ON_FACE_M;
/** How finely the edges of the members in the way are tried as places to pass, m. */
const EDGE_STEP_M = 0.02;
/**
 * The narrowest gap between two members a way round them passes through, m. A place on the edge of one member nearer
 * another than this is not used: a stem does not thread a slot between two members that abut or nearly do (an eave
 * and a rib fixed to it), where it would lie between them, on neither face. Geometry, not a number about the plant:
 * it is the gap a young shoot of a few millimetres could be laid in at all. Where there is no other way (a crown where
 * many members meet) the way round goes through such a slot after all.
 */
const SLOT_M = 0.006;
const CELL_M = 0.25;
const cellKey = (x: number, y: number, z: number): number => (x + 512) * 1048576 + (y + 512) * 1024 + (z + 512);

function blockOf(hostId: string, timber: boolean, a: Vec3, b: Vec3, section: Section, depthAxis: Vec3): Block | null {
  const span = sub(b, a);
  const len = length(span);
  if (len < 1e-9) return null;
  const t = scale(span, 1 / len);
  let u = addScaled(depthAxis, t, -dot(depthAxis, t));
  u = length(u) > 1e-6 ? normalize(u) : anyPerpendicular(t);
  const round = section.shape === 'round';
  const hu = (round ? section.diameterMm : section.depthMm) / 2000;
  const hv = (round ? section.diameterMm : section.widthMm) / 2000;
  return { hostId, timber, a, t, len, u, v: cross(u, t), hu, hv, round, mid: addScaled(a, t, len / 2), ball: Math.hypot(len / 2, hu, hv), seen: 0 };
}

/** Where a point is in a block's own frame: along it from a, along its depth axis and along its width axis. */
const local = (b: Block, p: Vec3): [number, number, number] => {
  const r = sub(p, b.a);
  return [dot(r, b.t), dot(r, b.u), dot(r, b.v)];
};

/** Signed distance from a point to a block: less than zero inside it. */
export function blockDistance(b: Block, p: Vec3): number {
  const [s, x, y] = local(b, p);
  const qt = Math.max(-s, s - b.len);
  if (b.round) {
    const qr = Math.hypot(x, y) - b.hu;
    return Math.hypot(Math.max(qt, 0), Math.max(qr, 0)) + Math.min(Math.max(qt, qr), 0);
  }
  const qu = Math.abs(x) - b.hu;
  const qv = Math.abs(y) - b.hv;
  return Math.hypot(Math.max(qt, 0), Math.max(qu, 0), Math.max(qv, 0)) + Math.min(Math.max(qt, qu, qv), 0);
}

/** The way straight out of a block at a point: towards the point from the nearest place on the block, or, on or inside it, out through its nearest faces. */
function blockNormal(b: Block, p: Vec3): Vec3 {
  const [s, x, y] = local(b, p);
  const qt = Math.max(-s, s - b.len);
  const st = s < b.len / 2 ? -1 : 1;
  if (b.round) {
    const rr = Math.hypot(x, y);
    const radial = rr > 1e-9 ? normalize(add(scale(b.u, x), scale(b.v, y))) : b.u;
    const qr = rr - b.hu;
    if (Math.max(qt, qr) > 1e-9) return normalize(add(scale(b.t, Math.max(qt, 0) * st), scale(radial, Math.max(qr, 0))));
    return qt > qr - 1e-6 ? scale(b.t, st) : radial;
  }
  const q = [qt, Math.abs(x) - b.hu, Math.abs(y) - b.hv];
  const axes = [scale(b.t, st), scale(b.u, x < 0 ? -1 : 1), scale(b.v, y < 0 ? -1 : 1)];
  const top = Math.max(...q);
  let n = v3(0, 0, 0);
  if (top > 1e-9) for (let k = 0; k < 3; k++) n = addScaled(n, axes[k]!, Math.max(q[k]!, 0));
  else for (let k = 0; k < 3; k++) if (q[k]! >= top - 1e-3) n = add(n, axes[k]!);
  return length(n) > 1e-12 ? normalize(n) : UP;
}

/** Whether the segment p-q passes through the inside of a box shrunk by `shrink` on every side (a round bar is taken as its inscribed box, and as its full box where it is tried by sampling). */
function segmentHitsBlock(b: Block, p: Vec3, q: Vec3, shrink: number): boolean {
  if (b.round) {
    const n = Math.max(2, Math.ceil(distance(p, q) / 0.002));
    for (let i = 0; i <= n; i++) if (blockDistance(b, add(p, scale(sub(q, p), i / n))) < -shrink) return true;
    return false;
  }
  const o = local(b, p);
  const e = local(b, q);
  const lo = [shrink, -b.hu + shrink, -b.hv + shrink];
  const hi = [b.len - shrink, b.hu - shrink, b.hv - shrink];
  let t0 = 0;
  let t1 = 1;
  for (let k = 0; k < 3; k++) {
    if (lo[k]! >= hi[k]!) return false;
    const d = e[k]! - o[k]!;
    if (Math.abs(d) < 1e-15) {
      if (o[k]! <= lo[k]! || o[k]! >= hi[k]!) return false;
      continue;
    }
    let a = (lo[k]! - o[k]!) / d;
    let c = (hi[k]! - o[k]!) / d;
    if (a > c) [a, c] = [c, a];
    t0 = Math.max(t0, a);
    t1 = Math.min(t1, c);
    if (t0 >= t1) return false;
  }
  return true;
}

interface Box3 {
  lo: [number, number, number];
  hi: [number, number, number];
}
const boxAround = (pts: readonly Vec3[], pad: number): Box3 => ({
  lo: [Math.min(...pts.map((p) => p.x)) - pad, Math.min(...pts.map((p) => p.y)) - pad, Math.min(...pts.map((p) => p.z)) - pad],
  hi: [Math.max(...pts.map((p) => p.x)) + pad, Math.max(...pts.map((p) => p.y)) + pad, Math.max(...pts.map((p) => p.z)) + pad],
});

/** The corners of a block, a little outside it. */
function corners(b: Block, out: number): Vec3[] {
  const res: Vec3[] = [];
  for (const s of [-out, b.len + out]) for (const x of [-(b.hu + out), b.hu + out]) for (const y of [-(b.hv + out), b.hv + out]) res.push(add(add(addScaled(b.a, b.t, s), scale(b.u, x)), scale(b.v, y)));
  return res;
}
// the twelve edges of a box, as pairs of corner indices (corner index = 4 s + 2 x + y)
const EDGES: readonly [number, number][] = [
  [0, 4],
  [1, 5],
  [2, 6],
  [3, 7],
  [0, 2],
  [1, 3],
  [4, 6],
  [5, 7],
  [0, 1],
  [2, 3],
  [4, 5],
  [6, 7],
];

/** The part of segment p-q inside an axis-aligned box, as fractions along it; null if none. */
function clipToBox(p: Vec3, q: Vec3, box: Box3): [number, number] | null {
  const o = [p.x, p.y, p.z];
  const d = [q.x - p.x, q.y - p.y, q.z - p.z];
  let t0 = 0;
  let t1 = 1;
  for (let k = 0; k < 3; k++) {
    if (Math.abs(d[k]!) < 1e-15) {
      if (o[k]! < box.lo[k]! || o[k]! > box.hi[k]!) return null;
      continue;
    }
    let a = (box.lo[k]! - o[k]!) / d[k]!;
    let c = (box.hi[k]! - o[k]!) / d[k]!;
    if (a > c) [a, c] = [c, a];
    t0 = Math.max(t0, a);
    t1 = Math.min(t1, c);
    if (t0 > t1) return null;
  }
  return [t0, t1];
}

const overlaps = (b: Block, box: Box3): boolean => {
  const c = corners(b, 0);
  const own = boxAround(c, 0);
  for (let k = 0; k < 3; k++) if (own.lo[k]! > box.hi[k]! || own.hi[k]! < box.lo[k]!) return false;
  return true;
};

/** Where a stem's contact line was taken round timber, and how often it could not be: for the report and the tests. */
export interface WrapCount {
  /** Stretches of contact line taken round the outside of a member. */
  wrapped: number;
  /** Stretches for which no way round was found: they were left as they were. */
  failed: number;
}

export class Timber implements Solids {
  readonly blocks: readonly Block[];
  private readonly cells = new Map<number, Block[]>();
  readonly count: WrapCount = { wrapped: 0, failed: 0 };
  private searches = 0;

  constructor(bower: Bower) {
    const blocks: Block[] = [];
    // How each stretch of a member is turned: as the design says, where it does (`StructuralMember.depthAxes`);
    // otherwise from the routes it carries. The whole member is a solid, also where no route runs (beyond its last
    // joint, or a member that carries none), and there its section is turned as at its nearest route, or up, squared
    // to its line, where it carries none.
    const turned = new Map<string, { a: Vec3; b: Vec3; u: Vec3 }[]>();
    for (const edge of bower.graph.edges.values()) {
      const axes = sectionAxes(edge);
      const pts = edge.axis.points;
      let list = turned.get(edge.host.id);
      if (!list) turned.set(edge.host.id, (list = []));
      for (let i = 0; i + 1 < pts.length; i++) list.push({ a: pts[i]!, b: pts[i + 1]!, u: axes[i]! });
    }
    const turnAt = (id: string, p: Vec3): Vec3 => {
      let best = UP;
      let least = Infinity;
      for (const piece of turned.get(id) ?? []) {
        const d = toSegment(p, piece.a, piece.b);
        if (d < least) {
          least = d;
          best = piece.u;
        }
      }
      return best;
    };
    for (const m of bower.members) {
      const pts = m.curve.points;
      const given = m.depthAxes;
      for (let i = 0; i + 1 < pts.length; i++) {
        // where the design says how the section is turned, as it says, at the middle of the piece
        const turn = given ? add(given[i]!, given[i + 1]!) : null;
        const b = blockOf(m.id, true, pts[i]!, pts[i + 1]!, m.section, turn && length(turn) > 1e-6 ? turn : turnAt(m.id, scale(add(pts[i]!, pts[i + 1]!), 0.5)));
        if (b) blocks.push(b);
      }
    }
    for (const s of bower.supports) {
      const pts = s.curve.points;
      for (let i = 0; i + 1 < pts.length; i++) {
        const b = blockOf(s.id, false, pts[i]!, pts[i + 1]!, { shape: 'round', diameterMm: s.diameterMm }, UP);
        if (b) blocks.push(b);
      }
    }
    this.blocks = blocks;
    for (const b of blocks) {
      const box = boxAround(corners(b, 0), 1e-6);
      for (let x = Math.floor(box.lo[0] / CELL_M); x <= Math.floor(box.hi[0] / CELL_M); x++) {
        for (let y = Math.floor(box.lo[1] / CELL_M); y <= Math.floor(box.hi[1] / CELL_M); y++) {
          for (let z = Math.floor(box.lo[2] / CELL_M); z <= Math.floor(box.hi[2] / CELL_M); z++) {
            const key = cellKey(x, y, z);
            const cell = this.cells.get(key);
            if (cell) cell.push(b);
            else this.cells.set(key, [b]);
          }
        }
      }
    }
  }

  /** Every block that may come within `reach` of p, each once. */
  private near(p: Vec3, reach: number): Block[] {
    const stamp = ++this.searches;
    const out: Block[] = [];
    for (let x = Math.floor((p.x - reach) / CELL_M); x <= Math.floor((p.x + reach) / CELL_M); x++) {
      for (let y = Math.floor((p.y - reach) / CELL_M); y <= Math.floor((p.y + reach) / CELL_M); y++) {
        for (let z = Math.floor((p.z - reach) / CELL_M); z <= Math.floor((p.z + reach) / CELL_M); z++) {
          const cell = this.cells.get(cellKey(x, y, z));
          if (!cell) continue;
          for (const b of cell) {
            if (b.seen === stamp) continue;
            b.seen = stamp;
            const dx = p.x - b.mid.x;
            const dy = p.y - b.mid.y;
            const dz = p.z - b.mid.z;
            const lim = reach + b.ball;
            if (dx * dx + dy * dy + dz * dz <= lim * lim) out.push(b);
          }
        }
      }
    }
    return out;
  }

  /** The nearest block to p within `reach`, and the signed distance to it; null and `reach` if there is none. */
  nearest(p: Vec3, reach = 0.25, timberOnly = false, except?: string): { block: Block | null; d: number } {
    let best: Block | null = null;
    let d = reach;
    for (const b of this.near(p, reach)) {
      if ((timberOnly && !b.timber) || b.hostId === except) continue;
      // no nearer than the ball round it: where that is no nearer than the best so far, it cannot be the nearest
      const lim = d + b.ball;
      const dx = p.x - b.mid.x;
      const dy = p.y - b.mid.y;
      const dz = p.z - b.mid.z;
      if (lim > 0 && dx * dx + dy * dy + dz * dz >= lim * lim) continue;
      const bd = blockDistance(b, p);
      if (bd < d) {
        d = bd;
        best = b;
      }
    }
    return { block: best, d };
  }

  /** Signed distance from p to the nearest timber or cable, m: less than zero inside it; 0.25 where nothing is nearer. */
  distance(p: Vec3): number {
    return this.nearest(p).d;
  }

  /**
   * The timber alone, as what a face of a member is chosen against (`chooseFace`): a member that crosses a face takes
   * the room on it, and a cable does not. A cable is a few millimetres of steel that a stem goes over where it meets
   * it, as the ring cables of the reference hemisphere cross the outer face of every rib at each ring; that face is
   * where the routes of those Bowers are drawn.
   */
  readonly wood: Solids = { distance: (p: Vec3, except?: string) => this.nearest(p, 0.25, true, except).d };

  /** How far p is inside timber, m: 0 outside it. */
  depth(p: Vec3): number {
    return Math.max(0, -this.nearest(p, 0.25, true).d);
  }

  /** The way straight out of the nearest timber or cable at p (up where there is none near). */
  normal(p: Vec3, timberOnly = false): Vec3 {
    const { block } = this.nearest(p, 0.25, timberOnly);
    return block ? blockNormal(block, p) : UP;
  }

  /** Every member piece and cable piece nearer p than `reach`, with the signed distance to it (less than zero inside it). */
  within(p: Vec3, reach: number): { block: Block; d: number }[] {
    const out: { block: Block; d: number }[] = [];
    for (const b of this.near(p, reach)) {
      const d = blockDistance(b, p);
      if (d < reach) out.push({ block: b, d });
    }
    return out;
  }

  /**
   * The way a held stem thickens out from the point where it touches its support: the way its centre moves as its
   * radius grows (the render contract: centre = contact + away x radius). That is the `away` it was laid with, the
   * outward normal of the face it was laid on, wherever that keeps a stem of radius `rM` out of whatever the point
   * lies on. At a few points it does not. The first point of a stretch is the last of the one before it, and keeps the
   * way out of that one: where a stem goes from a cable on to the post it starts at, or from the end of a rail on to
   * the post the rail abuts, that is along the face of the post and not out of it, and the stem would thicken into the
   * post it lies on. A place where the contact line was taken round an edge faces out of the nearest member, which may
   * not be the one it touches. There the way out is the one, of the outward normals of what the point lies on and
   * their mean, that keeps the stem out of it best. The way out of anything else nearby is not looked for: a stem
   * pressed against a member it crosses presses it, and that is reported (presses.ts), not drawn away.
   */
  thickeningAway(contact: Vec3, away: Vec3, rM: number): Vec3 {
    const on = this.within(contact, LIES_ON_M).map((x) => x.block);
    if (!on.length || rM <= 0) return away;
    const into = (dir: Vec3) => {
      const centre = addScaled(contact, dir, rM);
      let worst = -Infinity;
      for (const b of on) worst = Math.max(worst, rM - blockDistance(b, centre));
      return worst;
    };
    let best = away;
    let least = into(away);
    if (least <= ON_FACE_M) return away;
    let sum = v3(0, 0, 0);
    const tries: Vec3[] = [];
    for (const b of on) {
      const n = blockNormal(b, contact);
      tries.push(n);
      sum = add(sum, n);
    }
    if (length(sum) > 1e-9) tries.push(normalize(sum));
    for (const dir of tries) {
      const x = into(dir);
      if (x < least - 1e-9) {
        least = x;
        best = dir;
      }
    }
    return best;
  }

  /** The member or cable nearest p, if any is within `reach`. */
  hostNear(p: Vec3, reach = 0.25): string | null {
    return this.nearest(p, reach).block?.hostId ?? null;
  }

  /**
   * Whether the segment p-q goes into timber deeper than `shrink`. A segment on the ground (z = 0) is tried a little
   * above it as well: one along the underside of a member that stands on the ground lies on its face and in no wood,
   * and is still under it, where no stem goes.
   */
  private crosses(p: Vec3, q: Vec3, blocks: readonly Block[], shrink = ON_FACE_M): boolean {
    const lift = (x: Vec3) => (x.z < CLEAR_M ? { x: x.x, y: x.y, z: CLEAR_M } : x);
    const low = p.z < CLEAR_M || q.z < CLEAR_M;
    for (const b of blocks) if (b.timber && (segmentHitsBlock(b, p, q, shrink) || (low && segmentHitsBlock(b, lift(p), lift(q), shrink)))) return true;
    return false;
  }

  private blocksAlong(p: Vec3, q: Vec3): Block[] {
    const box = boxAround([p, q], CLEAR_M);
    const out: Block[] = [];
    const reach = distance(p, q) / 2 + 1e-3;
    const mid = scale(add(p, q), 0.5);
    for (const b of this.near(mid, reach)) if (b.timber && overlaps(b, box)) out.push(b);
    return out;
  }

  /**
   * A place just outside the timber, from a point that may be inside it: the nearest way out, through the face of
   * the member it is deepest in, taken again while that lands it in another member. With `towards`, the way out is
   * looked for along that direction first (a stem rising from its root station leaves the wood on the side it came
   * from).
   */
  outside(p: Vec3, towards?: Vec3): { p: Vec3; away: Vec3 } {
    if (this.depth(p) <= ON_FACE_M) return { p, away: this.normal(p, true) };
    if (towards && length(towards) > 1e-9) {
      const dir = normalize(towards);
      for (let s = 0.002; s <= 1; s += 0.002) {
        const q = addScaled(p, dir, s);
        if (this.depth(q) <= 0) return { p: addScaled(q, dir, CLEAR_M), away: this.normal(q, true) };
      }
    }
    let at = p;
    for (let k = 0; k < 4; k++) {
      const { block, d } = this.nearest(at, 0.25, true);
      if (!block || d > -ON_FACE_M) break;
      const [s, x, y] = local(block, at);
      const exits = [
        { by: s + CLEAR_M, dir: scale(block.t, -1) },
        { by: block.len - s + CLEAR_M, dir: block.t },
        { by: block.hu - x + CLEAR_M, dir: block.u },
        { by: block.hu + x + CLEAR_M, dir: scale(block.u, -1) },
        { by: block.hv - y + CLEAR_M, dir: block.v },
        { by: block.hv + y + CLEAR_M, dir: scale(block.v, -1) },
      ].sort((m, n) => m.by - n.by);
      // the shortest way out that lands outside every member, else the shortest
      const landed = exits.map((e) => addScaled(at, e.dir, e.by));
      const clear = landed.find((q) => this.depth(q) <= 0);
      at = clear ?? landed[0]!;
      if (clear) break;
    }
    return { p: at, away: this.normal(at, true) };
  }

  /**
   * The shortest way from a to b that keeps out of the timber: straight where that is clear, otherwise over the
   * faces and round the edges of the members in the way. Returns the places between a and b, without either.
   * Places on the edges of those members are tried every `EDGE_STEP_M`, so the way is that close to the shortest.
   */
  private wayRound(a: Vec3, b: Vec3): Vec3[] | null {
    if (!this.crosses(a, b, this.blocksAlong(a, b))) return [];
    // out of the slots between members first, and through them only where there is no other way (a crown where many meet)
    const tries = [SLOT_M, -ON_FACE_M].flatMap((slot) => [Math.max(0.08, 0.5 * distance(a, b)), Math.max(0.3, 1.5 * distance(a, b))].map((margin) => ({ slot, margin })));
    for (const { slot, margin } of tries) {
      const region = boxAround([a, b], margin);
      const centre = scale(add(a, b), 0.5);
      const reach = distance(a, b) / 2 + margin * Math.sqrt(3);
      const inWay = this.near(centre, reach).filter((k) => k.timber && overlaps(k, region));
      const places: Vec3[] = [a, b];
      for (const k of inWay) {
        const c = corners(k, CLEAR_M);
        for (const [i, j] of EDGES) {
          const p = c[i]!;
          const q = c[j]!;
          const span = clipToBox(p, q, region);
          if (!span) continue;
          const len = distance(p, q);
          const ts = new Set<number>([span[0], span[1]]);
          const steps = Math.ceil(((span[1] - span[0]) * len) / EDGE_STEP_M);
          for (let s = 1; s < steps; s++) ts.add(span[0] + ((span[1] - span[0]) * s) / steps);
          // where a and b are abreast of the edge
          for (const e of [a, b]) {
            const f = len > 0 ? dot(sub(e, p), sub(q, p)) / (len * len) : 0;
            if (f > span[0] && f < span[1]) ts.add(f);
          }
          for (const t of ts) {
            const x = add(p, scale(sub(q, p), t));
            // not below the ground (z = 0), which no stem goes under: the foot of a member standing on it is gone round by its sides
            if (x.z >= 0 && inWay.every((m) => !m.timber || blockDistance(m, x) > (m.hostId === k.hostId ? -ON_FACE_M : slot))) places.push(x);
          }
        }
      }
      // Dijkstra over the places, each pair joined where the straight line between them keeps out of the wood
      const n = places.length;
      const dist = new Array<number>(n).fill(Infinity);
      const from = new Array<number>(n).fill(-1);
      const done = new Array<boolean>(n).fill(false);
      dist[0] = 0;
      for (;;) {
        let i = -1;
        for (let k = 0; k < n; k++) if (!done[k] && dist[k]! < Infinity && (i < 0 || dist[k]! < dist[i]!)) i = k;
        if (i < 0 || i === 1) break;
        done[i] = true;
        for (let k = 0; k < n; k++) {
          if (done[k]) continue;
          const nd = dist[i]! + distance(places[i]!, places[k]!);
          if (nd >= dist[k]!) continue;
          if (this.crosses(places[i]!, places[k]!, inWay)) continue;
          dist[k] = nd;
          from[k] = i;
        }
      }
      if (from[1]! < 0) continue;
      const way: Vec3[] = [];
      for (let k = from[1]!; k > 0; k = from[k]!) way.push(places[k]!);
      return way.reverse();
    }
    return null;
  }

  /**
   * A stem's contact line, kept on the outside of the timber. `start`, where given, is where the stem already is:
   * the path is joined on to it. Every stretch of the path that goes into a member, or crosses one between two
   * points, is replaced by the shortest way round the outside (`wayRound`); each place on that way faces out of the
   * timber it passes. Where no way round is found the stretch is kept as it was and counted (`count.failed`).
   */
  wrap(path: StemPath, start?: { p: Vec3; away: Vec3 }): StemPath {
    const pts: Vec3[] = [];
    const aw: Vec3[] = [];
    if (start) {
      pts.push(start.p);
      aw.push(start.away);
    }
    pts.push(...path.points);
    aw.push(...path.away);
    const n = pts.length;
    if (n === 0) return path;
    const inside = pts.map((p) => this.depth(p) > ON_FACE_M);
    const outP: Vec3[] = [];
    const outA: Vec3[] = [];
    let cur: Vec3;
    if (inside[0]) {
      const o = this.outside(pts[0]!);
      cur = o.p;
      outP.push(o.p);
      outA.push(o.away);
    } else {
      cur = pts[0]!;
      outP.push(pts[0]!);
      outA.push(aw[0]!);
    }
    const join = (to: Vec3, away: Vec3) => {
      const straight = !this.crosses(cur, to, this.blocksAlong(cur, to));
      if (!straight) {
        const way = this.wayRound(cur, to);
        if (way) {
          this.count.wrapped++;
          for (const x of way) {
            outP.push(x);
            outA.push(this.normal(x, true));
          }
        } else this.count.failed++;
      }
      outP.push(to);
      outA.push(away);
      cur = to;
    };
    let last = 0;
    for (let j = 1; j < n; j++) {
      if (inside[j]) continue;
      join(pts[j]!, aw[j]!);
      last = j;
    }
    if (last < n - 1) {
      const o = this.outside(pts[n - 1]!);
      join(o.p, o.away);
    }
    // a way round that comes back on itself to a place already laid (two points the same) is laid once
    const keepP: Vec3[] = [];
    const keepA: Vec3[] = [];
    for (let i = 0; i < outP.length; i++) {
      if (i > 0 && distance(outP[i]!, keepP[keepP.length - 1]!) < 1e-9) continue;
      keepP.push(outP[i]!);
      keepA.push(outA[i]!);
    }
    if (keepP.length === 1) {
      keepP.push(keepP[0]!);
      keepA.push(keepA[0]!);
    }
    const cumulative = [0];
    for (let i = 1; i < keepP.length; i++) cumulative.push(cumulative[i - 1]! + distance(keepP[i - 1]!, keepP[i]!));
    return { points: keepP, away: keepA, cumulative };
  }
}

/** The distance from p to segment a-b. */
function toSegment(p: Vec3, a: Vec3, b: Vec3): number {
  const ab = sub(b, a);
  const l2 = dot(ab, ab);
  const t = l2 > 0 ? Math.min(1, Math.max(0, dot(sub(p, a), ab) / l2)) : 0;
  return distance(p, addScaled(a, ab, t));
}
