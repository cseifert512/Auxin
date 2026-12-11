import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { readBower } from '../src/bower/description.ts';
import { loadGrowable } from '../src/node/load-taxa.ts';
import { chainBridges } from '../src/sim/chain.ts';
import { Simulation } from '../src/sim/engine.ts';
import { type PlantingPlan, parsePlantingPlan, plantingOn } from '../src/sim/planting.ts';
import { designReport, formatDesignReport } from '../src/sim/report.ts';
import type { Axis } from '../src/sim/types.ts';

// planting.ts, `train.along`: "Where two successive ones touch nowhere, the gardener ties the stem across at their
// nearest places (`chain.ts`), if they are no farther apart than the plant's own `mechanics.searcherReachM`; else
// refused." The support graph joins two elements only where their bodies touch, so a chain of cables that pass a few
// centimetres apart was cut at the first gap, and a stem led along it stopped there, with nothing said. Found by the
// design tool on a grown hedge screen (drawings-in-code, 10 December 2026); added the same day.
// And `train.leads`: a stock planted long enough to span a lead's free stretch is tied there on planting day.

const speciesDir = fileURLToPath(new URL('../../../species', import.meta.url));
const taxa = loadGrowable(speciesDir, { band: null });
const TWINER = 'lonicera-henryi'; // its own mechanics.searcherReachM, 0.4 m
const ROD = 'salix-alba'; // no mechanics.searcherReachM

/**
 * Two posts 1.2 m apart and a cable that runs from beside the first, 0.12 m off its centre line at 1 m up, to the face
 * of the second at 2 m: the cable touches the second post and not the first.
 */
const frameWith = (offM: number, fromZ = 1, toZ = 2) =>
  readBower(
    {
      schemaVersion: 1,
      id: 'two-posts-and-a-span',
      name: 'two posts and a span that stops short of the first',
      frame: 'x east, y north, z up, metres',
      members: [
        { id: 'P', tier: 'primary', role: 'post', section: { shape: 'rect', widthMm: 80, depthMm: 80 }, points: [[0, 0, 0], [0, 0, 2.4]] },
        { id: 'Q', tier: 'primary', role: 'post', section: { shape: 'rect', widthMm: 80, depthMm: 80 }, points: [[1.2, 0, 0], [1.2, 0, 2.4]] },
      ],
      cables: [{ id: 'span', diameterMm: 4, points: [[offM, 0, fromZ], [1.16, 0, toZ]] }],
      stations: [
        { id: 'foot', position: [0.1, -0.3, 0] },
        { id: 'aside', position: [0.8, -0.3, 0] },
      ],
    },
    'two posts and a span',
  ).bower;

const plan = (plant: PlantingPlan['plants'][number]): PlantingPlan => parsePlantingPlan({ schemaVersion: 1, name: 'one plant', plants: [plant] });
const leader = (sim: Simulation): Axis => [...sim.axes.values()].find((a) => a.role === 'leader' && a.parent === null && a.runs.length > 0)!;
const hostsOf = (sim: Simulation, a: Axis) => [...new Set(a.runs.map((r) => sim.scenario.bower.graph.edges.get(r.edgeId)!.host.id))];

describe('a gap in a chain a stem is trained along is tied across (planting.ts, train.along; chain.ts)', () => {
  it('finds the gap between the places nearest each other, centre line to centre line', () => {
    const bridges = chainBridges(frameWith(0.12), ['P', 'cable.span']);
    expect(bridges).toHaveLength(1);
    expect(bridges[0]!.gapM).toBeCloseTo(0.12, 6);
    expect(bridges[0]!.a.p.z).toBeCloseTo(1, 6);
    expect(bridges[0]!.b.t).toBeCloseTo(0, 6);
    // members that touch need no tie: the span touches Q
    expect(chainBridges(frameWith(0.12), ['cable.span', 'Q'])).toHaveLength(0);
  });

  it('a stem led along a post and on to a span that stops short of it is tied across and led on along the span', () => {
    const frame = frameWith(0.12);
    const sim = new Simulation(plantingOn(frame, plan({ plantId: 'h', taxonId: TWINER, stationId: 'foot', train: { along: ['P', 'cable.span'] } }), { taxa, plantingYear: 2027, years: 3 })).runUntil('2029-12-31');
    const a = leader(sim);
    // (past the chain's far end it is no longer led, and finds its own way, as a stem at the end of any chain does)
    expect(hostsOf(sim, a).slice(0, 2)).toEqual(['P', 'cable.span']);
    // it left the post where the span comes nearest it, not at the post's head
    const onP = a.runs.filter((r) => sim.scenario.bower.graph.edges.get(r.edgeId)!.host.id === 'P');
    const leftAt = a.contact[onP.at(-1)!.lastPoint]!;
    expect(leftAt.z).toBeGreaterThan(0.9);
    expect(leftAt.z).toBeLessThan(1.1);
    expect(sim.decisions.some((d) => d.text.includes('led across the 0.12 m from P to cable.span'))).toBe(true);
  });

  it('the chain ends on its last member: a span that leaves the post low down is taken, not the post above it', () => {
    // up the post to its head is 2.4 m of route; across to the span and along it, about 1.6 m
    const frame = frameWith(0.12, 0.2, 1);
    const sim = new Simulation(plantingOn(frame, plan({ plantId: 'h', taxonId: TWINER, stationId: 'foot', train: { along: ['P', 'cable.span'] } }), { taxa, plantingYear: 2027, years: 3 })).runUntil('2029-12-31');
    const a = leader(sim);
    expect(hostsOf(sim, a).slice(0, 2)).toEqual(['P', 'cable.span']);
    const onP = a.runs.filter((r) => sim.scenario.bower.graph.edges.get(r.edgeId)!.host.id === 'P');
    expect(a.contact[onP.at(-1)!.lastPoint]!.z).toBeLessThan(0.3);
  });

  it('a gap wider than the plant stands out unsupported is refused, in the words the design tool reads', () => {
    expect(() => plantingOn(frameWith(0.6), plan({ plantId: 'h', taxonId: TWINER, stationId: 'foot', train: { along: ['P', 'cable.span'] } }), { taxa })).toThrow(
      'plant "h" (lonicera-henryi): P and cable.span of its train.along are 0.60 m apart at their nearest, beyond its mechanics.searcherReachM of 0.4 m',
    );
  });

  it('and any gap for a plant whose library gives no such figure', () => {
    expect(() => plantingOn(frameWith(0.12), plan({ plantId: 'r', taxonId: ROD, stationId: 'foot', train: { along: ['P', 'cable.span'] } }), { taxa })).toThrow(
      'plant "r" (salix-alba): P and cable.span of its train.along are 0.12 m apart at their nearest, and salix-alba has no mechanics.searcherReachM',
    );
  });
});

describe('a stock as long as a lead\'s free stretch is tied there on planting day (planting.ts, train.leads)', () => {
  // from the bed aside to 1 m up the first post: about 1.3 m of free stem, beyond the honeysuckle's 0.4 m
  const lead = { along: ['P'], fromM: 1 };
  it('refused without stock long enough', () => {
    expect(() => plantingOn(frameWith(0.12), plan({ plantId: 'h', taxonId: TWINER, stationId: 'aside', train: { leads: [lead] } }), { taxa })).toThrow('m of free stem from the bed');
  });
  it('grown, and said so, with it', () => {
    const p = plan({ plantId: 'h', taxonId: TWINER, stationId: 'aside', train: { leads: [lead] }, stock: { lengthM: 1.5 } });
    const sim = new Simulation(plantingOn(frameWith(0.12), p, { taxa, plantingYear: 2027, years: 1 })).runUntil('2027-12-31');
    const text = formatDesignReport(designReport(sim));
    expect(text).toContain('the 1.5 m of stock planted spans it: tied on planting day');
  });
});
