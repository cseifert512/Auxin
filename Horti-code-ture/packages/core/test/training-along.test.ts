import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { readBower } from '../src/bower/description.ts';
import { loadGrowable } from '../src/node/load-taxa.ts';
import { Simulation } from '../src/sim/engine.ts';
import { param } from '../src/sim/model.ts';
import { PLANTING_DAY, type PlantingPlan, parsePlantingPlan, plantingOn } from '../src/sim/planting.ts';
import type { Axis } from '../src/sim/types.ts';

// CLAUDE.md, "Nor is a height a stem length": how far a plant is taken is the gardener's training plan (`TrainingPlan`),
// a decision about the building and never a plant constant. docs/LIVING_STRUCTURE_JOINS.md, "What has to come first":
// a tree in living structure is led and tied along its support by the gardener. A designer who draws the line a
// trained stem follows says which members it is led along (`TrainingPlan.along`, the plan's `train.along`), and what
// goes in the ground is a buying decision (the plan's `stock.lengthM`). Added 9 December 2026, for build order step 4,
// "The design's bonds", where each stem the building side trains along a line is grown along that line.

const speciesDir = fileURLToPath(new URL('../../../species', import.meta.url));
const taxa = loadGrowable(speciesDir, { band: null });
const ROD = 'salix-alba';

/**
 * A post and a bow, from one foot to one head: the post is the shorter way up, the bow the longer. A gardener left to
 * lead a stem up takes the post; one told to lead it along the bow takes the bow.
 */
const frame = readBower(
  {
    schemaVersion: 1,
    id: 'post-and-bow',
    name: 'a post and a bow from one foot to one head',
    frame: 'x east, y north, z up, metres',
    members: [
      { id: 'post', tier: 'primary', role: 'post', section: { shape: 'rect', widthMm: 80, depthMm: 80 }, points: [[0, 0, 0], [0, 0, 2.4]] },
      { id: 'bow', tier: 'primary', role: 'rib', section: { shape: 'rect', widthMm: 80, depthMm: 80 }, points: [[0, 0, 0], [0.6, 0, 0.6], [0.9, 0, 1.2], [0.6, 0, 1.8], [0, 0, 2.4]] },
      { id: 'away', tier: 'primary', role: 'post', section: { shape: 'rect', widthMm: 80, depthMm: 80 }, points: [[3, 0, 0], [3, 0, 2.4]] },
    ],
    stations: [
      { id: 'foot', position: [0.1, -0.3, 0] },
      { id: 'far', position: [3.1, -0.3, 0] },
    ],
  },
  'post and bow',
);

const plan = (plant: PlantingPlan['plants'][number]): PlantingPlan => parsePlantingPlan({ schemaVersion: 1, name: 'one rod', plants: [plant] });
const grow = (p: PlantingPlan, until: string) => new Simulation(plantingOn(frame.bower, p, { taxa, plantingYear: 2027, years: 3 })).runUntil(until);
const leader = (sim: Simulation): Axis => [...sim.axes.values()].find((a) => a.role === 'leader' && a.parent === null)!;
/** The members a stem has been laid along, in order. */
const membersOf = (sim: Simulation, a: Axis) => [...new Set(a.runs.map((r) => frame.bower.graph.edges.get(r.edgeId)!.host.id))];
const lengthOf = (a: Axis) => (a.alive ? a.lengthAt[a.alive - 1]! : 0);

describe('a stem the plan trains along named members is led along them (TrainingPlan.along)', () => {
  it('left to the gardener, a rod is led the shortest way to the top: up the post', () => {
    const sim = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot' }), '2028-12-31');
    expect(membersOf(sim, leader(sim))).toEqual(['post']);
  });

  it('trained along the bow, it is led along the bow and nothing else, to its far end, though the post is shorter', () => {
    const sim = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'] } }), '2029-12-31');
    const a = leader(sim);
    expect(membersOf(sim, a)).toEqual(['bow']);
    // it arrived at the head, where the bow ends
    const last = a.contact[a.alive - 1]!;
    expect(last.z).toBeGreaterThan(2.2);
    expect(sim.decisions.some((d) => d.kind === 'tied' && d.text.includes('bow'))).toBe(true);
  });

  it('is refused, in words, for a member the Bower does not have', () => {
    expect(() => plantingOn(frame.bower, plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['arch'] } }), { taxa })).toThrow(/trained along arch, which .* has no member or cable called/);
  });

  it('is refused, in words, where the station does not lead on to the members: a stem is led from where it is rooted', () => {
    expect(() => plantingOn(frame.bower, plan({ plantId: 'rod', taxonId: ROD, stationId: 'far', train: { along: ['bow'] } }), { taxa })).toThrow(/leads on to .* which is on none of bow/);
  });
});

describe('a plant goes in with the stem its stock gives (the plan\'s stock.lengthM), a buying decision', () => {
  it('stands the stock\'s length on the day it goes in, where without it it stands the cane its model assumes', () => {
    const day = `2027-${PLANTING_DAY}`;
    const bought = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', stock: { lengthM: 2.0 } }), day);
    const nursery = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot' }), day);
    const cane = param(taxa.get(ROD)!.model, 'architecture.nurseryCaneM');
    expect(cane).not.toBeCloseTo(2.0, 1);
    expect(lengthOf(leader(bought))).toBeCloseTo(2.0, 1);
    expect(lengthOf(leader(nursery))).toBeCloseTo(cane, 1);
  });
});
