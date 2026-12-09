import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { readBower } from '../src/bower/description.ts';
import { distance } from '../src/math/vec3.ts';
import { loadGrowable } from '../src/node/load-taxa.ts';
import { Simulation } from '../src/sim/engine.ts';
import { param } from '../src/sim/model.ts';
import { JOIN_SETTINGS, joinSensitivity } from '../src/sim/join-sensitivity.ts';
import { PLANTING_DAY, type PlantingPlan, parsePlantingPlan, plantingOn } from '../src/sim/planting.ts';
import { toRenderData } from '../src/sim/render-data.ts';
import { designReport, formatDesignReport } from '../src/sim/report.ts';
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

// docs/LIVING_STRUCTURE_JOINS.md, "What has to come first", and CLAUDE.md, "Nor is a height a stem length": where its
// stems go is the gardener's training plan. A gardener leads several stems of one stool to several lines, as three rods
// of a white willow stool up three blades whose feet stand round the bed (`TrainingPlan.leads`, the plan's
// `train.leads`): each stem grows free from the bed to the place it is tied, a stem and not a route, and is led along
// its line from there. Where it is tied, and so the free stretch, is the design's. Added 9 December 2026, for the
// design tool's grove, where `along` refused a stool whose bed leads on to one blade foot only.
const RING_M = 0.38;
const ring = (deg: number): [number, number, number] => [RING_M * Math.cos((deg * Math.PI) / 180), RING_M * Math.sin((deg * Math.PI) / 180), 0];
const blade = (id: string, foot: [number, number, number], top: [number, number, number]) => ({ id, tier: 'primary', role: 'blade', section: { shape: 'rect', widthMm: 60, depthMm: 60 }, points: [foot, top] });
/** A bed with three blades round it, their feet 0.38 m from its middle: two lean across each other, the third away. A second bed off to the west, and one far to the east. */
const grove = readBower(
  {
    schemaVersion: 1,
    id: 'grove',
    name: 'a stool and three blades',
    frame: 'x east, y north, z up, metres',
    members: [blade('E1', ring(30), [-0.15, 0.4, 2.4]), blade('E2', ring(150), [0.15, 0.2, 2.4]), blade('S', ring(270), [0, -0.9, 2.4])],
    stations: [
      { id: 'A.bed', position: [0, 0, 0] },
      { id: 'B.bed', position: [-0.8, 0.5, 0] },
      { id: 'far.bed', position: [1.6, 0.19, 0] },
    ],
  },
  'grove',
);
type GrovePlant = PlantingPlan['plants'][number];
const stool = (leads: NonNullable<NonNullable<GrovePlant['train']>['leads']>, extra: Partial<GrovePlant> = {}): GrovePlant => ({ plantId: 'A', taxonId: ROD, stationId: 'A.bed', train: { leads }, ...extra });
const growGrove = (plants: GrovePlant[], until: string, binds?: PlantingPlan['binds']) =>
  new Simulation(plantingOn(grove.bower, parsePlantingPlan({ schemaVersion: 1, name: 'grove', plants, ...(binds ? { binds } : {}) }), { taxa, plantingYear: 2027, years: 3 })).runUntil(until);
const mains = (sim: Simulation, plantId = 'A') => [...sim.axes.values()].filter((a) => a.plantId === plantId && a.role === 'leader' && a.parent === null);
const hostsOf = (a: Axis) => [...new Set(a.runs.map((r) => grove.bower.graph.edges.get(r.edgeId)!.host.id))];
const THREE = [
  { along: ['E1'], fromM: 0.3 },
  { along: ['E2'], fromM: 0.3 },
  { along: ['S'], fromM: 0 },
];
const lineDistance = (p: { x: number; y: number; z: number }, a: { x: number; y: number; z: number }, b: { x: number; y: number; z: number }) => {
  const ab = { x: b.x - a.x, y: b.y - a.y, z: b.z - a.z };
  const l2 = ab.x ** 2 + ab.y ** 2 + ab.z ** 2;
  const t = Math.max(0, Math.min(1, ((p.x - a.x) * ab.x + (p.y - a.y) * ab.y + (p.z - a.z) * ab.z) / l2));
  return Math.hypot(p.x - a.x - t * ab.x, p.y - a.y - t * ab.y, p.z - a.z - t * ab.z);
};

describe('stems of one stool led to several lines grow free from the bed and are tied along their own (TrainingPlan.leads)', () => {
  it('a stool with three leads to three blades whose feet stand 0.38 m from the bed grows three stems, each tied along its own blade', () => {
    const sim = growGrove([stool(THREE)], '2028-12-31');
    const stems = mains(sim);
    expect(stems).toHaveLength(3);
    const station = grove.bower.rootStations.find((s) => s.id === 'A.bed')!;
    for (const a of stems) {
      const lead = THREE[a.led!.lead]!;
      // rooted in the bed, the one plant's three stems
      expect(a.contact[0]).toEqual(station.position);
      // tied along its own blade and nothing else, and led up it to its top
      expect(hostsOf(a)).toEqual(lead.along);
      expect(a.runs[0]!.status).toBe('trained_by_human');
      expect(a.contact[a.alive - 1]!.z).toBeGreaterThan(2.2);
      // tied where the lead says: fromM along the blade from its foot, on its face
      const member = grove.bower.members.find((m) => m.id === lead.along[0])!;
      expect(a.led!.tieAt.z).toBeCloseTo(member.curve.pointAt(lead.fromM).z, 1);
      expect(sim.timber.distance(a.led!.tieAt)).toBeLessThan(0.01);
      expect(a.led!.freeM).toBeGreaterThan(RING_M - 0.05);
    }
    expect(new Set(stems.map((a) => a.led!.lead))).toEqual(new Set([0, 1, 2]));
    // the model's further trunk stems are not started: the plan has said what the stool's stems are
    sim.runUntil('2029-12-31');
    expect(mains(sim)).toHaveLength(3);
  });

  it('the free stretch is a stem, not a route: straight from the bed to where it is tied, on nothing, and nothing is added to the building', () => {
    const before = { members: grove.bower.members.length, supports: grove.bower.supports.length, edges: grove.bower.graph.edges.size, nodes: grove.bower.graph.nodes.size };
    const sim = growGrove([stool(THREE)], '2027-12-31');
    for (const a of mains(sim)) {
      const tiedAt = a.runs[0]!.firstPoint;
      expect(tiedAt).toBeGreaterThan(3);
      for (let i = 0; i < tiedAt; i++) {
        // unsupported, and on the straight line from the bed to the place it is tied
        expect(a.away[i]).toEqual({ x: 0, y: 0, z: 0 });
        expect(lineDistance(a.contact[i]!, a.contact[0]!, a.led!.tieAt)).toBeLessThan(1e-9);
      }
      expect(a.runs.every((r) => r.firstPoint >= tiedAt)).toBe(true);
    }
    expect({ members: grove.bower.members.length, supports: grove.bower.supports.length, edges: grove.bower.graph.edges.size, nodes: grove.bower.graph.nodes.size }).toEqual(before);
    expect(grove.bower.supports.filter((s) => s.kind === 'cable')).toHaveLength(0);
  });

  it('several stems on one lead go in each as its own piece of stock, and lie side by side along the line', () => {
    const GIVEN_MM = { value: STOCK_MM, ...GIVEN };
    const sim = growGrove([stool([{ along: ['S'], fromM: 0.2, stems: 2 }], { stock: { lengthM: 1.5, diameterMm: GIVEN_MM } })], `2027-${PLANTING_DAY}`);
    const [a, b] = mains(sim);
    expect(mains(sim)).toHaveLength(2);
    for (const s of [a!, b!]) {
      expect(s.stock).toMatchObject({ radiusMm: STOCK_MM / 2, lengthM: 1.5 });
      expect(lengthOf(s)).toBeCloseTo(1.5, 1);
      expect(hostsOf(s)).toEqual(['S']);
    }
    expect(distance(a!.led!.tieAt, b!.led!.tieAt)).toBeGreaterThan(0.015);
  });

  it('a bind between stems of two different leads of the one stool is made where they cross, as between stems of two plants', () => {
    // where the stems on the two crossing blades come nearest, above the bed
    const nearest = (sim: Simulation, x: Axis, y: Axis) => {
      let best = { m: Infinity, at: [0, 0, 0] as [number, number, number] };
      for (let i = 0; i < x.alive; i++) {
        if (x.contact[i]!.z < 1) continue;
        for (let j = 0; j < y.alive; j++) {
          const m = distance(x.contact[i]!, y.contact[j]!);
          if (m < best.m) best = { m, at: [(x.contact[i]!.x + y.contact[j]!.x) / 2, (x.contact[i]!.y + y.contact[j]!.y) / 2, (x.contact[i]!.z + y.contact[j]!.z) / 2] };
        }
      }
      return best;
    };
    const bindAt = (plants: GrovePlant[], ids: [string, string], pick: (sim: Simulation) => [Axis, Axis]) => {
      const first = growGrove(plants, '2028-12-31');
      const place = nearest(first, ...pick(first));
      expect(place.m / 2).toBeLessThan(0.12);
      const sim = growGrove(plants, '2029-12-31', [{ id: 'cross', plants: ids, at: place.at, year: 2029, reachM: 0.12 }]);
      return { sim, join: sim.joins.joins.find((j) => j.id === 'cross') };
    };
    const onBlade = (sim: Simulation, plantId: string, host: string) => mains(sim, plantId).find((a) => hostsOf(a).includes(host))!;
    // one plant named twice, for two of its own stems: those of its leads up E1 and E2
    const own = bindAt([stool(THREE)], ['A', 'A'], (sim) => [onBlade(sim, 'A', 'E1'), onBlade(sim, 'A', 'E2')]);
    expect(own.join).toBeDefined();
    expect(new Set(own.join!.ends.map((e) => THREE[own.sim.axes.get(e.axisId)!.led!.lead]!.along[0]))).toEqual(new Set(['E1', 'E2']));
    // and two plants, each led from its own stool
    const two = bindAt([stool([THREE[0]!, THREE[2]!]), { plantId: 'B', taxonId: ROD, stationId: 'B.bed', train: { leads: [{ along: ['E2'], fromM: 0.3 }] } }], ['A', 'B'], (sim) => [onBlade(sim, 'A', 'E1'), onBlade(sim, 'B', 'E2')]);
    expect(two.join).toBeDefined();
    expect(new Set(two.join!.ends.map((e) => e.plantId))).toEqual(new Set(['A', 'B']));
  });

  it('the design report gives each lead its free length and where it is tied from, and says there is no figure to judge the length by', () => {
    const r = designReport(growGrove([stool(THREE)], '2027-12-31'));
    expect(r.leads).toHaveLength(3);
    for (const l of r.leads!) {
      expect(l.freeM).toBeGreaterThan(RING_M - 0.05);
      expect(l.tied).toBe(`2027-${PLANTING_DAY}`);
      expect(l.standsOutM).toBeNull();
    }
    const text = formatDesignReport(r);
    expect(text).toContain('STEMS LED FROM THE STOOL');
    expect(text).toMatch(/A, lead 1, stem 1 of 1: 0\.\d\d m free from the bed \(no figure in the library .*\); tied from 0\.30 m along E1 at \(/);
    // no leads, no section
    expect(designReport(grow(plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'] } }), '2027-12-31')).leads).toBeUndefined();
  });

  it('is refused, in words: with along; along a member the Bower does not have; tied off the end of its member; a free stretch longer than the plant\'s own library says a shoot stands out unsupported', () => {
    const refuse = (p: GrovePlant) => () => plantingOn(grove.bower, parsePlantingPlan({ schemaVersion: 1, name: 'grove', plants: [p] }), { taxa });
    expect(refuse({ ...stool(THREE), train: { leads: THREE, along: ['E1'] } })).toThrow(/gives both along and leads/);
    expect(refuse(stool([{ along: ['E9'], fromM: 0.3 }]))).toThrow(/lead 1 is led along E9, which .* has no member or cable called/);
    expect(refuse(stool([THREE[0]!, { along: ['S'], fromM: 9 }]))).toThrow(/lead 2 is tied 9 m along S, which is 2\.\d+ m long: the place is off the member/);
    // wisteria's library gives how far its shoots stand out unsupported; a willow's gives nothing, so nothing is refused on length
    const far = { along: ['E1'], fromM: 2.0 };
    const wisteria = taxa.get('wisteria-sinensis')!.model.params['mechanics.searcherReachM'].value as number;
    expect(refuse({ plantId: 'W', taxonId: 'wisteria-sinensis', stationId: 'far.bed', train: { leads: [far] } })).toThrow(new RegExp(`lead 1 has \\d\\.\\d\\d m of free stem .* the library gives ${wisteria} m as the farthest a shoot of .* stands out unsupported`));
    expect(refuse({ plantId: 'W', taxonId: ROD, stationId: 'far.bed', train: { leads: [far] } })).not.toThrow();
    expect(() => parsePlantingPlan({ schemaVersion: 1, name: 'x', plants: [stool([{ along: ['E1'], fromM: -0.1 }])] })).toThrow();
    expect(() => parsePlantingPlan({ schemaVersion: 1, name: 'x', plants: [stool([{ along: ['E1'], fromM: 0.1, stems: 0 }])] })).toThrow();
  });
});

const ROD_HASH = 'cab7bb92de9c1051';
const BOW_HASH = 'bfcc6eb2043d9e03';

describe('a plan with along and no leads grows byte for byte as it did before leads (TrainingPlan.leads, added 9 December 2026)', () => {
  // the render data (less its contract number), the yearly account and the decisions, hashed at commit 0b9b842, before
  // leads: the crossed rods for three years, and a rod trained along the bow with its face, a gap off it and its stock
  const hash = (sim: Simulation) => {
    const { contract: _c, ...d } = toRenderData(sim);
    return createHash('sha256').update(JSON.stringify({ d, s: sim.summaries, x: sim.decisions })).digest('hex').slice(0, 16);
  };
  it('is byte-identical', () => {
    const json = (rel: string) => JSON.parse(readFileSync(fileURLToPath(new URL(rel, import.meta.url)), 'utf8'));
    const rods = readBower(json('../../../examples/crossed-rods.bower.json'), 'crossed-rods.bower.json');
    const rodsPlan = parsePlantingPlan(json('../../../examples/crossed-rods.planting.json'), 'crossed-rods.planting.json');
    expect(hash(new Simulation(plantingOn(rods.bower, rodsPlan, { taxa, years: 3, seed: 7 })).runUntil('2029-12-31'))).toBe(ROD_HASH);
    const trained = plan({ plantId: 'rod', taxonId: ROD, stationId: 'foot', train: { along: ['bow'], faceToward: [0, -1, 0], offFaceM: 0.02 }, stock: { lengthM: 2.0, diameterMm: { value: STOCK_MM, ...GIVEN } } });
    expect(hash(grow(trained, '2029-12-31'))).toBe(BOW_HASH);
  });
});

describe("a join sensitivity run gives each stem led from a stool its own foot, beside the plant's thickest (TrainingPlan.leads; asked for by the design tool, 9 December 2026)", () => {
  it("a bound stool of three leads reads three feet keyed by lead and stem, the thickest of them the plant's own figure", () => {
    const plants = [stool(THREE)];
    // bound where the stems up the two crossing blades come nearest, above the bed
    const first = growGrove(plants, '2028-12-31');
    const [x, y] = [mains(first).find((a) => hostsOf(a).includes('E1'))!, mains(first).find((a) => hostsOf(a).includes('E2'))!];
    let at: [number, number, number] = [0, 0, 0];
    let best = Infinity;
    for (let i = 0; i < x.alive; i++) {
      if (x.contact[i]!.z < 1) continue;
      for (let j = 0; j < y.alive; j++) {
        const m = distance(x.contact[i]!, y.contact[j]!);
        if (m < best) [best, at] = [m, [(x.contact[i]!.x + y.contact[j]!.x) / 2, (x.contact[i]!.y + y.contact[j]!.y) / 2, (x.contact[i]!.z + y.contact[j]!.z) / 2]];
      }
    }
    const plan = parsePlantingPlan({ schemaVersion: 1, name: 'grove', plants, binds: [{ id: 'cross', plants: ['A', 'A'], at, year: 2029, reachM: 0.12 }] });
    const s = joinSensitivity((t) => plantingOn(grove.bower, plan, { taxa: t, plantingYear: 2027, years: 3 }), taxa, '2029-12-31', JOIN_SETTINGS.filter((x) => x.id === 'as_modelled'));
    const j = s.runs[0]!.joins[0]!;
    for (const feet of [j.foot, ...j.footByYear.map((y) => y.foot)]) {
      const f = feet.find((x) => x.plantId === 'A')!;
      expect(f.stems!.map((st) => [st.lead, st.stem])).toEqual([[0, 0], [1, 0], [2, 0]]);
      expect(f.mm).toBe(Math.max(...f.stems!.map((st) => st.mm!)));
    }
    expect(j.footByYear.at(-1)!.foot).toEqual(j.foot);
  });
});
