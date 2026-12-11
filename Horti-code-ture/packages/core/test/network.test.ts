import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { readBower } from '../src/bower/description.ts';
import { loadGrowable } from '../src/node/load-taxa.ts';
import { Simulation } from '../src/sim/engine.ts';
import { JOIN_CONDUCTS_FROM, PIPE_SPLIT_POWER } from '../src/sim/join-model.ts';
import { stateOn } from '../src/sim/joins.ts';
import { type Conduit, type PipeStep, pipeLoads, wayDown, withNoWayDown } from '../src/sim/network.ts';
import { type PlantingPlan, parsePlantingPlan, plantingOn } from '../src/sim/planting.ts';
import { toRenderData } from '../src/sim/render-data.ts';
import { designReport, formatDesignReport } from '../src/sim/report.ts';
import type { Axis, GardenerEvent } from '../src/sim/types.ts';

// docs/LIVING_STRUCTURE_JOINS.md, build order step 3, "The network". The clause, from "Cutting across a join": a cut
// removes whatever is left with no way down to roots; a way down may pass through a join once it conducts. And from
// "Thickening across a join": the pipes above a conducting join go down two ways, split by the cross-section of each
// just below it; after a cut below the join all go down the way that is left; every piece of wood has a direction
// towards roots, so the pipes cannot go round a loop. A run with no join conducting is exactly what it was. Added
// 8 December 2026.

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url));
const json = (p: string): unknown => JSON.parse(readFileSync(here(p), 'utf8'));
const library = loadGrowable(here('../../../species'));
const rods = readBower(json('../../../examples/crossed-rods.bower.json'), 'crossed-rods.bower.json');
const example = parsePlantingPlan(json('../../../examples/crossed-rods.planting.json'), 'crossed-rods.planting.json');
const { cuts: _cuts, ...uncut } = example;
const END = '2034-12-31';
const CUT = '2031-01-20';

const run = (plan: PlantingPlan, until = END, extra: GardenerEvent[] = [], more: { joinConductsFrom?: 'grown_over' | 'merged_wood' | 'shared_ring' } = {}): Simulation => {
  const s = plantingOn(rods.bower, plan, { taxa: library, years: 8, seed: 7 });
  return new Simulation({ ...s, ...more, events: [...s.events, ...extra] }).runUntil(until);
};
const diameter = (sim: Simulation, axisId: string, i: number) => 2 * sim.axes.get(axisId)!.radiusMm[i]!;
const A = 'rod.a/leader0';
const B = 'rod.b/leader1';
const UPPER = 'rod.b/leader1~upper';

describe('a cut removes whatever is left with no way down to roots; a way down may pass through a join once it conducts', () => {
  const sim = run(example, CUT);
  const day = sim.calendar.dayOf(CUT);
  const join = sim.joins.joins[0]!;

  it('a cut below a conducting join leaves the part above alive: the stretch from the cut to the join, the join, and what grew from it', () => {
    expect(stateOn(join, day)).toBe('merged_wood');
    const stub = sim.axes.get(B)!;
    const upper = sim.axes.get(UPPER)!;
    // the stub stands on its own roots; the first point above the cut went with the cut
    expect(stub.removedDay).toBeNull();
    expect(stub.alive).toBe(stub.contact.length - 1);
    expect(stub.removedDayAt[stub.alive]).toBe(day);
    // what was above is an axis of its own: what it grew from is unchanged, and no wood joins it to the stub
    expect(upper.parent).toEqual({ axisId: B, pointIndex: stub.alive - 1 });
    expect(upper.cutFrom).toEqual({ day, by: 'cut:free-b' });
    expect(upper.removedDay).toBeNull();
    for (let i = 0; i < upper.alive; i++) expect(upper.removedDayAt[i], `point ${i}`).toBeNull();
    // its point at the join, with the stretch below it down to the cut, which is fed from the join
    expect(join.ends[1]).toEqual({ plantId: 'rod.b', axisId: UPPER, pointIndex: expect.any(Number) });
    expect(join.ends[1].pointIndex).toBeGreaterThan(0);
    expect(join.partedDay).toBeNull();
    // the shoots it bore go with it, and last season's stand on it still
    const kids = upper.children.map((id) => sim.axes.get(id)!);
    for (const k of kids) expect(k.parent!.axisId).toBe(UPPER);
    expect(kids.filter((k) => k.removedDay === null && k.bornYear === 2030).length).toBeGreaterThan(0);
    // and nothing the stub bears stands above its cut end; what grew on from it is among what it bears
    expect(stub.children.filter((id) => sim.axes.get(id)!.parent!.pointIndex >= stub.alive)).toEqual([]);
    expect(stub.children).toContain(UPPER);
    // and the log says what lives on, and through which join
    const cut = sim.events.find((e) => e.type === 'cut_at')!;
    expect(cut.outcome).toContain(`lives on as ${UPPER}, through join "crossing", which conducts`);
  });

  it('keeps it alive and drawn: a stem of its own with a cut face at its base from the day of the cut, and the stub\'s cut face below it', () => {
    const later = run(example);
    const d = toRenderData(later);
    const upper = d.stems.find((s) => s.id === UPPER)!;
    expect(upper.baseCutDay).toBe(day);
    expect(upper.parentId).toBe(B);
    expect(upper.removedDay.every((r) => r === -1)).toBe(true);
    const stub = d.stems.find((s) => s.id === B)!;
    expect(stub.removedDay.at(-1)).toBe(day);
    expect(stub.removedDay.slice(0, -1).every((r) => r === -1)).toBe(true);
    // the stub's record runs to the very point the part above starts from: the stretch between went with the cut
    const gap = Math.hypot(...[0, 1, 2].map((k) => upper.contact[k]! - stub.contact[stub.contact.length - 3 + k]!));
    expect(gap).toBeLessThan(1e-9);
    expect(d.joins![0]!.ends[1].stemId).toBe(UPPER);
    expect('partedBy' in d.joins![0]!).toBe(false);
  });

  it('a cut below a join that does not yet conduct removes what is above it, as a cut always has, and the report says when it could safely come', () => {
    const early: PlantingPlan = { ...example, cuts: [{ ...example.cuts![0]!, year: 2030, date: '01-20', stub: 'left' }] };
    const sim2 = run(early, '2034-12-31');
    const j = sim2.joins.joins[0]!;
    const cutDay = sim2.calendar.dayOf('2030-01-20');
    expect(stateOn(j, cutDay - 1)).toBe('grown_over');
    expect(sim2.axes.has(UPPER)).toBe(false);
    const b = sim2.axes.get(B)!;
    expect(b.removedDayAt[j.ends[1].pointIndex]).toBe(cutDay);
    expect(j.partedDay).toBe(cutDay);
    // exactly what a hard prune to the same length always did
    const keepM = b.lengthAt[b.alive - 1]!;
    const pruned = run(uncut, '2034-12-31', [{ id: 'early', date: '2030-01-20', type: 'hard_prune', plantId: 'rod.b', target: { axisId: B }, keepM }]);
    const stems = (s: Simulation) => toRenderData(s).stems;
    expect(stems(sim2)).toEqual(stems(pruned));
    expect(sim2.summaries).toEqual(pruned.summaries);
    const r = designReport(sim2);
    const alert = r.alerts.find((a) => a.kind === 'cut_before_join_conducts')!;
    expect(alert.text).toContain('the cut "cut:free-b" on 2030-01-20 took join "crossing"');
    expect(alert.text).toContain('conducts only from 2030-09-15');
    expect(alert.text).toContain('in the dormant season of 2030 to 2031');
  });

  it('with no join, cuts the stem as a cut always has, and takes the stub out with its roots where the plan says', () => {
    const { binds: _b, ...bare } = uncut;
    const lift: PlantingPlan = { ...bare, cuts: [{ id: 'lift', plant: 'rod.b', heightM: 0, year: 2031, date: '01-20', stub: 'taken_out' }] };
    const sim3 = run(lift, '2031-01-20');
    expect(sim3.axes.get(B)!.removedDay).toBe(sim3.calendar.dayOf('2031-01-20'));
    expect(sim3.plants.get('rod.b')!.status).toBe('dead');
    expect(sim3.plants.get('rod.a')!.status).toBe('alive');
  });

  it('moves with the state a join conducts from: at a shared ring, the same cut comes too early and takes what is above', () => {
    expect(JOIN_CONDUCTS_FROM.status).toBe('provisional_design_assumption');
    expect(JOIN_CONDUCTS_FROM.value).toBe('merged_wood');
    expect(JOIN_CONDUCTS_FROM.range).toEqual(['grown_over', 'shared_ring']);
    const late = run(example, CUT, [], { joinConductsFrom: 'shared_ring' });
    expect(late.axes.has(UPPER)).toBe(false);
    expect(late.joins.joins[0]!.partedDay).toBe(late.calendar.dayOf(CUT));
  });
});

describe('the pipes above a conducting join go down two ways, and after a cut below it all go down the way that is left', () => {
  it('the stem left thickens faster after the cut than a twin run without the cut', () => {
    const cut = run(example, '2030-12-31');
    const twin = run(uncut, '2030-12-31');
    const at = cut.joins.joins[0]!.ends[0].pointIndex;
    // the same until the cut
    expect(diameter(cut, A, 0)).toBe(diameter(twin, A, 0));
    expect(diameter(cut, A, at - 1)).toBe(diameter(twin, A, at - 1));
    const before = { foot: diameter(cut, A, 0), below: diameter(cut, A, at - 1) };
    cut.runUntil('2032-12-31');
    twin.runUntil('2032-12-31');
    // rod.a below the join carries rod.b's top as well: faster at the join and at its foot
    expect(diameter(cut, A, at - 1) - before.below).toBeGreaterThan(1.5 * (diameter(twin, A, at - 1) - before.below));
    expect(diameter(cut, A, 0) - before.foot).toBeGreaterThan(1.2 * (diameter(twin, A, 0) - before.foot));
    // and rod.b's stub, kept bare, carries next to nothing and is left behind
    expect(diameter(cut, B, 0)).toBeLessThan(diameter(cut, A, 0) - 10);
  });

  it('the pipes split by cross-section: in proportion to each way\'s cross-section just below the join', () => {
    expect(PIPE_SPLIT_POWER.status).toBe('provisional_design_assumption');
    expect(PIPE_SPLIT_POWER.value).toBe(1);
    // two stems on their own roots, each 1 m in ten stretches, joined at their sixth points; one three times the
    // cross-section of the other just below the join
    const a = rod('a', 11);
    const b = rod('b', 11);
    const conduits: Conduit[] = [{ id: 'j', ends: [{ axisId: 'a', pointIndex: 5 }, { axisId: 'b', pointIndex: 5 }] }];
    const rule = () => ({ tipMm2: 2, perMetreMm2: 10, branchShare: 0.9 });
    const weight = (x: Axis, i: number) => (x.id === 'a' && i === 4 ? 1 : x.id === 'b' && i === 4 ? 3 : 1);
    const loads = pipeLoads([a, b], conduits, rule, weight);
    // what comes down to the join: each tip and each half metre above it
    const down = 2 * (2 + 10 * 0.5);
    expect(loads.get('a')![4]).toBeCloseTo(down * 0.25 + 10 * 0.1, 9);
    expect(loads.get('b')![4]).toBeCloseTo(down * 0.75 + 10 * 0.1, 9);
    // and two stems alike share evenly: each carries what it would on its own
    const even = pipeLoads([a, b], conduits, rule, () => 1);
    expect(even.get('a')![0]).toBeCloseTo(2 + 10 * 1, 9);
    // in the example's two rods, alike, the stems at the join stay alike once it conducts
    const sim = run(uncut, '2033-12-31');
    const g = sim.joins.joins[0]!.girth.at(-1)!;
    expect(g.mm[0]).toBeCloseTo(g.mm[1], 6);
  });

  it('there are no loops: pipes run only towards roots, so on stems joined at two places every load reaches a root once', () => {
    const a = rod('a', 11);
    const b = rod('b', 11);
    const conduits: Conduit[] = [
      { id: 'low', ends: [{ axisId: 'a', pointIndex: 3 }, { axisId: 'b', pointIndex: 3 }] },
      { id: 'high', ends: [{ axisId: 'a', pointIndex: 8 }, { axisId: 'b', pointIndex: 8 }] },
    ];
    // with no branch losing pipes, what reaches the roots is every tip and every metre, once
    const steps: PipeStep[] = [];
    const loads = pipeLoads([a, b], conduits, () => ({ tipMm2: 2, perMetreMm2: 10, branchShare: 1 }), (x, i) => (x.id === 'a' ? 1 : 2) + i, steps);
    expect(loads.get('a')![0]! + loads.get('b')![0]!).toBeCloseTo(2 * (2 + 10 * 1), 9);
    // the stretches the pipes ran along, between places (joined points are one place), have no cycle
    const place = (p: { axisId: string; pointIndex: number }) => (conduits.some((c) => c.ends.some((e) => e.axisId === p.axisId && e.pointIndex === p.pointIndex)) ? `j${p.pointIndex}` : `${p.axisId}${p.pointIndex}`);
    const out = new Map<string, string[]>();
    const into = new Map<string, number>();
    for (const s of steps) {
      const [f, t] = [place(s.from), place(s.to)];
      out.set(f, [...(out.get(f) ?? []), t]);
      into.set(t, (into.get(t) ?? 0) + 1);
      if (!into.has(f)) into.set(f, into.get(f) ?? 0);
    }
    const ready = [...into].filter(([, n]) => n === 0).map(([k]) => k);
    let seen = 0;
    while (ready.length) {
      const k = ready.pop()!;
      seen++;
      for (const t of out.get(k) ?? []) {
        into.set(t, into.get(t)! - 1);
        if (into.get(t) === 0) ready.push(t);
      }
    }
    expect(seen).toBe(into.size);
  });

  it('asks the way down over conducting joins only, and finds the stems left with none', () => {
    const a = rod('a', 11);
    const b = rod('b', 11);
    const j: Conduit[] = [{ id: 'j', ends: [{ axisId: 'a', pointIndex: 5 }, { axisId: 'b', pointIndex: 5 }] }];
    expect(wayDown([a, b], j, { axisId: 'b', keep: 2 })).toEqual(['j']);
    expect(wayDown([a, b], [], { axisId: 'b', keep: 2 })).toBeNull();
    // above the join, a cut of b leaves nothing joined above it
    expect(wayDown([a, b], j, { axisId: 'b', keep: 7 })).toBeNull();
    const freed = { ...rod('f', 4), parent: { axisId: 'b', pointIndex: 1 }, cutFrom: { day: 1, by: 'x' } };
    expect(withNoWayDown([a, b, freed], j)).toEqual(['f']);
  });
});

describe('a run with no join conducting is byte for byte what it was', () => {
  // the render data (less its contract number), the yearly account and the decisions of four runs, hashed at commit
  // 5c95bf9, before joins could conduct: rods with no bind; rods bound and run up to the day before the join conducts;
  // rods bound and rod.b hard pruned below the join before it conducts; the arbour's four climbers for four years
  const hash = (sim: Simulation) => {
    const { contract: _c, ...d } = toRenderData(sim);
    return createHash('sha256').update(JSON.stringify({ d, s: sim.summaries, x: sim.decisions })).digest('hex').slice(0, 16);
  };
  const { binds: _b, ...bare } = uncut;
  it('runs without conducting joins are byte-identical', () => {
    expect(hash(run(bare))).toBe('06239c3c891b8bd1');
    expect(hash(run(uncut, '2030-09-14'))).toBe('17146429a3f6c6ec');
    const early: GardenerEvent = { id: 'early', date: '2029-02-15', type: 'hard_prune', plantId: 'rod.b', target: { axisId: B }, keepM: 0.6 };
    expect(hash(run(uncut, '2032-12-31', [early]))).toBe('7f6a62e0913ff11b');
    const arbour = readBower(json('../../../examples/arbour.bower.json'), 'arbour.bower.json');
    const plan = parsePlantingPlan(json('../../../examples/arbour.planting.json'), 'arbour.planting.json');
    // hashed again at 5662234, when Lonicera henryi was given its own mechanics.searcherReachM: the arbour's honeysuckle
    // stands out on its own figure, not the generic climber's. With that figure taken out it is 5f7b3e08a3948949 as before
    expect(hash(new Simulation(plantingOn(arbour.bower, plan, { taxa: library, years: 4, seed: 7 })).runUntil('2030-12-31'))).toBe('ab126a2578708eaa');
  });
});

describe('the report says what lives on, through which join, and how the stems at the join thicken before and after the cut', () => {
  it('in the crossed rods', () => {
    const r = designReport(run(example));
    const a = r.joins!.made[0]!;
    expect(a.conducts).toBe('2030-09-15');
    const c = a.cutsAcross![0]!;
    expect(c).toMatchObject({ eventId: 'cut:free-b', date: CUT, stub: B, livesOn: UPPER });
    expect(c.byYear[0]).toMatchObject({ year: 2030, after: false });
    expect(c.byYear.at(-1)!.atMm[0]).toBeGreaterThan(c.byYear[0]!.atMm[0] + 15);
    // below the join, the part of rod.b that lives on carries only the stretch down to the cut
    expect(c.byYear.at(-1)!.belowMm[1]!).toBeLessThan(c.byYear.at(-1)!.belowMm[0]! - 10);
    const text = formatDesignReport(r);
    expect(text).toContain(`lives on as ${UPPER}, fed through this join`);
    expect(text).toContain('(before the cut)');
    expect(r.alerts.some((x) => x.kind === 'cut_before_join_conducts')).toBe(false);
  });
});

describe('plant addition: rods joined on a frame, then taken off their roots (docs/LIVING_STRUCTURE_JOINS.md, "The techniques")', () => {
  const frame = readBower(json('../../../examples/plant-addition.bower.json'), 'plant-addition.bower.json');
  const plan = parsePlantingPlan(json('../../../examples/plant-addition.planting.json'), 'plant-addition.planting.json');
  const sim = new Simulation(plantingOn(frame.bower, plan, { taxa: library, years: 8, seed: 7 })).runUntil(END);

  it('the rod whose join took lives on through it with no roots of its own; the one whose join did not take on its draw dies, and the report says so', () => {
    const [low, high] = sim.joins.joins;
    expect(high!.takes).toBe(true);
    expect(low!.takes).toBe(false);
    expect(sim.axes.get('rod.c/leader2~upper')!.removedDay).toBeNull();
    expect(sim.axes.get('rod.c/leader2')!.removedDay).not.toBeNull();
    expect(sim.plants.get('rod.c')!.status).toBe('alive');
    expect(sim.plants.get('rod.a')!.status).toBe('dead');
    const alert = designReport(sim).alerts.find((a) => a.kind === 'cut_before_join_conducts')!;
    expect(alert.text).toContain('join "low"');
    expect(alert.text).toContain('did not take');
    // rod.b, below the join, carries rod.c's top as well
    const b = sim.axes.get('rod.b/leader1')!;
    expect(2 * b.radiusMm[0]!).toBeGreaterThan(2 * sim.axes.get('rod.c/leader2~upper')!.radiusMm[0]! + 10);
  });
});

/** A rod on its own roots straight up from the ground at (x, 0, 0): `n` points 0.1 m apart, all standing. */
function rod(id: string, n: number): Axis {
  const pts = Array.from({ length: n }, (_, i) => i);
  return {
    id,
    plantId: id,
    role: 'leader',
    order: 0,
    parent: null,
    children: [],
    bornDay: 0,
    bornYear: 2027,
    contact: pts.map((i) => ({ x: 0, y: 0, z: i * 0.1 })),
    away: pts.map(() => ({ x: 0, y: 0, z: 0 })),
    bornDayAt: pts.map(() => 0),
    removedDayAt: pts.map(() => null),
    lengthAt: pts.map((i) => i * 0.1),
    radiusMm: pts.map(() => 5),
    alive: n,
    removedDay: null,
    targetLengthM: Infinity,
    ratePerSeasonM: 1,
    intent: 'riser',
    tip: { state: 'stopped', reason: 'test' },
    runs: [],
    used: new Set(),
    avoid: new Set(),
    nodesPassed: [],
    sinceLeafM: 0,
    nextLeafM: 0.1,
    leafSide: 1,
    summerPrunedYear: null,
    leafNodeCount: 0,
    prickles: { sinceM: 0, nextM: null, count: 0 },
    rootlets: { sinceM: 0, nextM: null, count: 0 },
    lastYear: null,
    owedM: 0,
  };
}
