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

// docs/LIVING_STRUCTURE_JOINS.md, build order step 4, "The design's bonds": a design gives the stock's girth (a buying
// decision, standing `given`), and where two led stems cross it holds one off the face to lie over the other. Added 9
// December 2026, after the first report of crossed-willows-v1 said the simulator took neither.
const GIVEN = { unit: 'mm' as const, status: 'given' as const, source: 'a buying decision, for the test' };
const STOCK_MM = 30;

describe('a plant goes in with the girth its stock is given (the plan\'s stock.diameterMm, standing given)', () => {
  it('a stock planted at 30 mm is at least 30 mm at its foot on the day it goes in and on every day after', () => {
    const p = plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'] }, stock: { lengthM: 2.0, diameterMm: { value: STOCK_MM, ...GIVEN } } });
    const sim = new Simulation(plantingOn(frame.bower, p, { taxa, plantingYear: 2027, years: 3 }));
    sim.runUntil(`2027-${PLANTING_DAY}`);
    expect(2 * leader(sim).radiusMm[0]!).toBeGreaterThanOrEqual(STOCK_MM - 1e-9);
    let last = 2 * leader(sim).radiusMm[0]!;
    for (const until of ['2027-06-30', '2027-12-31', '2028-06-30', '2028-12-31', '2029-12-31']) {
      sim.runUntil(until);
      const foot = 2 * leader(sim).radiusMm[0]!;
      expect(foot).toBeGreaterThanOrEqual(STOCK_MM - 1e-9);
      expect(foot).toBeGreaterThanOrEqual(last - 1e-9);
      last = foot;
    }
  });

  it('tapers along the stock as the pipe model has a stem of its length, and is no thinner than a growing tip anywhere', () => {
    const sim = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'] }, stock: { lengthM: 2.0, diameterMm: { value: STOCK_MM, ...GIVEN } } }), `2027-${PLANTING_DAY}`);
    const a = leader(sim);
    const tip = Math.sqrt(param(taxa.get(ROD)!.model, 'thickening.tipRadiusSquaredMm2'));
    for (let i = 1; i < a.alive; i++) {
      expect(a.radiusMm[i]!).toBeLessThanOrEqual(a.radiusMm[i - 1]! + 1e-9);
      expect(a.radiusMm[i]!).toBeGreaterThanOrEqual(tip - 1e-9);
    }
    expect(a.radiusMm[a.alive - 1]!).toBeLessThan(a.radiusMm[0]! / 2);
  });

  it('thickens from its stock by the model: the stock\'s cross-section and the model\'s own add, and beyond the stock it is as a stem planted bare', () => {
    const bare = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'] }, stock: { lengthM: 2.0 } }), '2029-12-31');
    const bought = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'] }, stock: { lengthM: 2.0, diameterMm: { value: STOCK_MM, ...GIVEN } } }), '2029-12-31');
    const [b, s] = [leader(bare), leader(bought)];
    const tip2 = param(taxa.get(ROD)!.model, 'thickening.tipRadiusSquaredMm2');
    // the stem is grown the same way, point for point: the stock's girth changes how thick it is, nothing else
    expect(s.alive).toBe(b.alive);
    expect(b.stock).toBeUndefined();
    // at the foot: what the model added since planting is the same, laid over the stock in one and over a tip in the other
    expect(s.radiusMm[0]! ** 2 - (STOCK_MM / 2) ** 2).toBeCloseTo(b.radiusMm[0]! ** 2 - tip2, 6);
    // past the stock's length nothing of it is left: the stem is exactly as thick as one planted bare
    for (let i = 0; i < s.alive; i++) if (s.lengthAt[i]! > 2.0 + 1e-6) expect(s.radiusMm[i]).toBe(b.radiusMm[i]);
  });

  it('a stem planted with no stock diameter is as it always was: no stock, every point laid as thin as a growing tip', () => {
    const sim = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', stock: { lengthM: 2.0 } }), `2027-${PLANTING_DAY}`);
    const a = leader(sim);
    const tip = Math.sqrt(param(taxa.get(ROD)!.model, 'thickening.tipRadiusSquaredMm2'));
    expect(a.stock).toBeUndefined();
    for (let i = 0; i < a.alive; i++) expect(a.radiusMm[i]).toBe(tip);
  });

  it('is refused unless the design gives it, in millimetres', () => {
    expect(() => plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', stock: { lengthM: 2.0, diameterMm: { value: 30, unit: 'mm', status: 'provisional_design_assumption', source: 'x' } as never } })).toThrow();
    expect(() => plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', stock: { lengthM: 2.0, diameterMm: { value: 30, unit: 'cm', status: 'given', source: 'x' } as never } })).toThrow();
  });
});

describe('a stem led along named members is held off their face and laid on their side where the plan says (TrainingPlan.offFaceM, faceToward)', () => {
  const onBow = (sim: Simulation) => {
    const a = leader(sim);
    const run = a.runs.find((r) => frame.bower.graph.edges.get(r.edgeId)!.host.id === 'bow')!;
    // away from the foot, where the stem is on the bow's face and not getting on to it, and on the lower half of the
    // bow: where a member turns through upright, the frame its faces are found by turns over (stem-path.ts, `frames`),
    // and a stem laid on one face crosses to the other there, held off or not, which is not what is tested here
    return Array.from({ length: run.lastPoint - run.firstPoint }, (_, k) => run.firstPoint + k)
      .filter((i) => i >= run.firstPoint + 5 && a.contact[i]!.z < 1.0)
      .map((i) => ({ p: a.contact[i]!, away: a.away[i]! }));
  };

  it('held 30 mm off, its contact line stands 30 mm further from the wood all along the bow than one laid on the face', () => {
    const on = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'] } }), '2028-12-31');
    const off = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'], offFaceM: 0.03 } }), '2028-12-31');
    const base = onBow(on).map(({ p }) => on.timber.distance(p));
    const held = onBow(off).map(({ p }) => off.timber.distance(p));
    expect(held.length).toBeGreaterThan(20);
    const mean = (xs: number[]) => xs.reduce((s, x) => s + x, 0) / xs.length;
    for (const d of held) expect(d).toBeGreaterThan(0.025);
    expect(mean(held) - mean(base)).toBeCloseTo(0.03, 2);
    // it still thickens outwards from where it is held: its way away is the face's
    for (const { away } of onBow(off)) expect(Math.abs(away.y)).toBeCloseTo(1, 3);
  });

  it('laid on the side the plan gives: towards north, though its foot is to the south', () => {
    const south = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'], faceToward: [0, -1, 0] } }), '2028-12-31');
    const north = grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'], faceToward: [0, 1, 0] } }), '2028-12-31');
    for (const { away } of onBow(south)) expect(away.y).toBeCloseTo(-1, 3);
    for (const { away } of onBow(north)) expect(away.y).toBeCloseTo(1, 3);
  });
});
