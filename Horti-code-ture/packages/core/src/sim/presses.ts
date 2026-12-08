/**
 * Where a thickening stem presses into the structure: worked out after a run, from the record of it.
 *
 * A stem goes on thickening for years where it was laid. The model lets its surface pass into a member or cable it
 * lies against; a plant cannot. It grows round it, is pinched by it, or takes it in, as a tree takes in a wire fixed
 * to it. Where and when that happens is design information: a place to train a stem round, to graft or inosculate it
 * on purpose, or to keep steel out of it (CLAUDE.md, "The timber is the growing surface": visible steel is a cost to be
 * reported, and steel inside a living stem is a cost to the building and to the plant).
 *
 * A stem is taken where it is drawn: a held point's centre is contact + away x radius, with the way out that the
 * drawing uses (`Timber.thickeningAway`), and a free point's centre is its contact. Its radius on a day is the drawn
 * one (render-data.ts, `DRAWN_THICKENING_EXPONENT`), between the tip radius on the day the point was laid and the
 * radius the run holds for it now. So call this at a year's end or after `toRenderData`, which brings the radii up to
 * the last day. Nothing in the simulation is changed.
 */
import { type Vec3, addScaled } from '../math/vec3.ts';
import type { PressOutcome, RouteMaterial } from '../vocab.ts';
import type { Simulation } from './engine.ts';
import { param } from './model.ts';
import { DRAWN_THICKENING_EXPONENT } from './render-data.ts';
import { type Block, type Timber, blockDistance } from './timber.ts';
import type { Axis } from './types.ts';

/** One place where a stem's surface goes into a member or a cable by the end of the run. */
export interface Press {
  plantId: string;
  axisId: string;
  /** The run of points of the axis that go into it, first and last (indices into the axis's lists, base to tip). */
  fromPoint: number;
  toPoint: number;
  /** The member or cable. */
  hostId: string;
  kind: Exclude<RouteMaterial, 'tie_point'>;
  /** Held on the structure there, rather than a free shoot standing in the air. */
  held: boolean;
  /** The first day the stem's surface reaches it, at any of those points. */
  firstDay: number;
  /** How far the stem's surface would go into it on the last day of the run, mm, and the point where it goes deepest. */
  depthMm: number;
  deepestPoint: number;
  /** A cable's diameter, mm; null for timber. */
  hostDiameterMm: number | null;
  /** `engulfed`: deeper into a cable than the cable is thick. */
  outcome: PressOutcome;
  /** For an engulfed cable, the first day the stem goes deeper into it than it is thick; otherwise null. */
  engulfedDay: number | null;
}

/**
 * A press shallower than this is not counted, mm. Geometry, not a number about the plant: a contact line is laid a
 * millimetre clear of an edge it passes (timber.ts), and a coil round a cable rides on a polygon of its centre line.
 */
const PRESS_FROM_MM = 1;

/** A stem to be looked at: one axis, and the tip radius of its taxon (the radius a point is laid with). */
export interface PressStem {
  plantId: string;
  axis: Pick<Axis, 'id' | 'alive' | 'contact' | 'away' | 'bornDayAt' | 'removedDayAt' | 'radiusMm'>;
  tipRadiusMm: number;
}

/** The radius of a point on a day as the drawing has it, mm (render-data.ts, `DRAWN_THICKENING_EXPONENT`). */
export function drawnRadiusMm(finalMm: number, tipMm: number, born: number, lastDay: number, day: number): number {
  const age = Math.min(1, Math.max(0, (day - born) / Math.max(1, lastDay - born)));
  return tipMm + Math.max(0, finalMm - tipMm) * Math.pow(age, DRAWN_THICKENING_EXPONENT);
}

/** Every place where a stem of the run presses into timber or a cable on its last day. */
export function findPresses(sim: Simulation): Press[] {
  const stems: PressStem[] = [];
  for (const plant of sim.plants.values()) {
    const tipRadiusMm = Math.sqrt(param(sim.scenario.taxa.get(plant.taxonId)!.model, 'thickening.tipRadiusSquaredMm2'));
    for (const id of plant.axisIds) {
      const axis = sim.axes.get(id)!;
      if (axis.removedDay === null && axis.alive > 0) stems.push({ plantId: plant.id, axis, tipRadiusMm });
    }
  }
  return pressesOf(sim.timber, stems, Math.max(0, sim.day));
}

/** The same, for any stems against any timber: what `findPresses` does once it has them. */
export function pressesOf(timber: Timber, stems: readonly PressStem[], lastDay: number): Press[] {
  const byHost = new Map<string, Block[]>();
  for (const b of timber.blocks) {
    const list = byHost.get(b.hostId);
    if (list) list.push(b);
    else byHost.set(b.hostId, [b]);
  }
  const out: Press[] = [];
  for (const { plantId, axis: a, tipRadiusMm } of stems) {
    const rMm = (i: number, day: number) => drawnRadiusMm(a.radiusMm[i]!, tipRadiusMm, a.bornDayAt[i]!, lastDay, day);
    const held = (i: number) => {
      const w = a.away[i]!;
      return w.x * w.x + w.y * w.y + w.z * w.z > 0.25;
    };
    // the way each point thickens out, as drawn
    const away = (i: number): Vec3 => (held(i) ? timber.thickeningAway(a.contact[i]!, a.away[i]!, a.radiusMm[i]! / 1000) : a.away[i]!);
    /** How far the surface of point i goes into a host on a day, m (less than zero clear of it). */
    const into = (i: number, w: Vec3, blocks: readonly Block[], day: number) => {
      const r = rMm(i, day) / 1000;
      const centre = addScaled(a.contact[i]!, w, r);
      let d = Infinity;
      for (const b of blocks) d = Math.min(d, blockDistance(b, centre));
      return r - d;
    };
    /** The first day from a point's birth on which its surface goes deeper into a host than `beyond`, m (it does on the last). */
    const firstDay = (i: number, w: Vec3, blocks: readonly Block[], beyond: number) => {
      let lo = a.bornDayAt[i]!;
      if (into(i, w, blocks, lo) > beyond) return lo;
      let hi = lastDay;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (into(i, w, blocks, mid) > beyond) hi = mid;
        else lo = mid;
      }
      return hi;
    };

    // what each point goes into on the last day, host by host
    const open = new Map<string, { from: number; to: number; deepest: number; depth: number; ways: Map<number, Vec3> }>();
    const close = (hostId: string) => {
      const run = open.get(hostId)!;
      open.delete(hostId);
      const blocks = byHost.get(hostId)!;
      const first = blocks[0]!;
      const diameterMm = first.timber ? null : 2000 * first.hu;
      let day = Infinity;
      let engulfed = Infinity;
      for (const [i, w] of run.ways) {
        day = Math.min(day, firstDay(i, w, blocks, 0));
        if (diameterMm !== null && into(i, w, blocks, lastDay) > diameterMm / 1000) engulfed = Math.min(engulfed, firstDay(i, w, blocks, diameterMm / 1000));
      }
      out.push({
        plantId,
        axisId: a.id,
        fromPoint: run.from,
        toPoint: run.to,
        hostId,
        kind: first.timber ? 'timber' : 'cable',
        held: held(run.deepest),
        firstDay: day,
        depthMm: 1000 * run.depth,
        deepestPoint: run.deepest,
        hostDiameterMm: diameterMm,
        outcome: engulfed < Infinity ? 'engulfed' : 'pressed',
        engulfedDay: engulfed < Infinity ? engulfed : null,
      });
    };
    for (let i = 0; i < a.alive; i++) {
      const here = new Map<string, number>();
      let w: Vec3 | null = null;
      if (a.removedDayAt[i] === null) {
        w = away(i);
        const r = rMm(i, lastDay) / 1000;
        for (const { block, d } of timber.within(addScaled(a.contact[i]!, w, r), r)) {
          const depth = r - d;
          if (depth * 1000 > PRESS_FROM_MM && depth > (here.get(block.hostId) ?? 0)) here.set(block.hostId, depth);
        }
      }
      for (const hostId of [...open.keys()]) if (!here.has(hostId)) close(hostId);
      for (const [hostId, depth] of here) {
        const run = open.get(hostId);
        if (!run) open.set(hostId, { from: i, to: i, deepest: i, depth, ways: new Map([[i, w!]]) });
        else {
          run.to = i;
          run.ways.set(i, w!);
          if (depth > run.depth) {
            run.depth = depth;
            run.deepest = i;
          }
        }
      }
    }
    for (const hostId of [...open.keys()]) close(hostId);
  }
  return out;
}
