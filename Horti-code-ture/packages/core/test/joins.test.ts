import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { readBower } from '../src/bower/description.ts';
import { distance } from '../src/math/vec3.ts';
import { loadGrowable } from '../src/node/load-taxa.ts';
import { Simulation } from '../src/sim/engine.ts';
import { JOIN_STATES_AHEAD, joinTiming } from '../src/sim/join-model.ts';
import { type Join, stateOn, statesOf } from '../src/sim/joins.ts';
import { param } from '../src/sim/model.ts';
import { type PlantingPlan, parsePlantingPlan, plantingOn } from '../src/sim/planting.ts';
import { toRenderData } from '../src/sim/render-data.ts';
import { designReport, formatDesignReport } from '../src/sim/report.ts';
import type { GardenerEvent, Scenario } from '../src/sim/types.ts';

// docs/LIVING_STRUCTURE_JOINS.md, build order step 2, "The join as a thing": the bind act, the join object, its states
// by day from provisional timings, the tie. Added 8 December 2026. From step 3 a join conducts from merged wood
// (network.test.ts): what is tested here is the join before then, and the example's binds without its cut.

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url));
const json = (p: string): unknown => JSON.parse(readFileSync(here(p), 'utf8'));
const library = loadGrowable(here('../../../species'));
const taxa = new Map([['salix-alba', library.get('salix-alba')!]]);
const frame = readBower(json('../../../examples/crossed-rods.bower.json'), 'crossed-rods.bower.json');
// the example's binds, without the cut it plans below the join once it conducts (network.test.ts)
const { cuts: _cuts, ...examplePlan } = parsePlantingPlan(json('../../../examples/crossed-rods.planting.json'), 'crossed-rods.planting.json');
const YEARS = 8;
const END = `${2027 + YEARS - 1}-12-31`;

const scenarioOf = (plan: PlantingPlan, bower = frame.bower): Scenario => plantingOn(bower, plan, { taxa: library, years: YEARS, seed: 7 });
const run = (plan: PlantingPlan, until = END, extra: GardenerEvent[] = []): Simulation => {
  const s = scenarioOf(plan);
  return new Simulation({ ...s, events: [...s.events, ...extra] }).runUntil(until);
};
const withBinds = (binds: PlantingPlan['binds']): PlantingPlan => {
  const { binds: _, ...rest } = examplePlan;
  return binds ? { ...rest, binds } : rest;
};
const crossing = examplePlan.binds![0]!;

/** Everything a run produces, but its joins and the gardener's acts that made and loosened them. */
function figures(sim: Simulation): unknown {
  const d = toRenderData(sim);
  const { joins: _j, assumptions: _a, events, ...rest } = d;
  return {
    ...rest,
    events: events.filter((e) => e.type !== 'bind' && e.type !== 'loosen_tie'),
    summaries: sim.summaries,
    decisions: sim.decisions.filter((x) => x.kind !== 'not_yet_bound'),
  };
}

// two rods led up two uprights side by side, so that the place they are bound at is reached only in their second season
const pair = readBower(
  {
    schemaVersion: 1,
    id: 'two-uprights',
    name: 'two uprights side by side',
    frame: 'x east, y north, z up, metres',
    members: [
      { id: 'upright.w', tier: 'sub_lattice', role: 'lath', section: { shape: 'rect', widthMm: 40, depthMm: 40 }, points: [[0, 0, 0.05], [0, 0, 2.6]] },
      { id: 'upright.e', tier: 'sub_lattice', role: 'lath', section: { shape: 'rect', widthMm: 40, depthMm: 40 }, points: [[0.12, 0, 0.05], [0.12, 0, 2.6]] },
    ],
    stations: [
      { id: 'foot.w', position: [-0.05, -0.2, 0] },
      { id: 'foot.e', position: [0.17, -0.2, 0] },
    ],
  },
  'two-uprights',
);
const pairPlan: PlantingPlan = {
  schemaVersion: 1,
  name: 'two rods side by side',
  plants: [
    { plantId: 'rod.w', taxonId: 'salix-alba', stationId: 'foot.w' },
    { plantId: 'rod.e', taxonId: 'salix-alba', stationId: 'foot.e' },
  ],
  binds: [{ id: 'high', plants: ['rod.w', 'rod.e'], at: [0.06, 0, 2.3], how: 'side_by_side', year: 2027, date: '12-15', reachM: 0.1 }],
};

describe('a bind is made where both stems reach the place, and not before', () => {
  const sim = new Simulation(plantingOn(pair.bower, pairPlan, { taxa, years: YEARS, seed: 7 }));

  it('waits while the stems are short of the place, and says how near each came', () => {
    sim.runUntil('2028-12-14');
    expect(sim.joins.joins).toHaveLength(0);
    const w = sim.joins.waiting.get('high')!;
    expect(w.visits).toBe(1);
    expect(sim.calendar.dateOf(w.firstDay).iso).toBe('2027-12-15');
    expect(Math.min(w.nearestM[0]!, w.nearestM[1]!)).toBeGreaterThan(0.1);
    expect(sim.decisions.filter((d) => d.kind === 'not_yet_bound')).toHaveLength(1);
  });

  it('binds on the first visit on which both stems are within reach, the stems of the two plants', () => {
    sim.runUntil('2028-12-15');
    expect(sim.joins.waiting.size).toBe(0);
    const j = sim.joins.joins[0]!;
    expect(sim.calendar.dateOf(j.day).iso).toBe('2028-12-15');
    expect(j.ends.map((e) => e.plantId)).toEqual(['rod.w', 'rod.e']);
    expect(j.way).toEqual({ how: 'side_by_side', heldBy: 'tied', bark: 'left' });
    for (const end of j.ends) {
      const a = sim.axes.get(end.axisId)!;
      expect(distance(a.contact[end.pointIndex]!, { x: 0.06, y: 0, z: 2.3 })).toBeLessThanOrEqual(0.1 + 0.03);
    }
    expect(sim.events.find((e) => e.type === 'bind')!.date).toBe('2028-12-15');
  });

  it('says in the report when a planned bind is never made', () => {
    const far = new Simulation(plantingOn(pair.bower, { ...pairPlan, binds: [{ ...pairPlan.binds![0]!, at: [3, 3, 3] }] }, { taxa, years: 3, seed: 7 })).runUntil('2029-12-31');
    const r = designReport(far);
    expect(r.joins!.made).toHaveLength(0);
    expect(r.joins!.unmade[0]!.visits).toBe(3);
    expect(r.alerts.some((a) => a.kind === 'bind_not_made' && a.text.includes('was never made'))).toBe(true);
  });
});

describe('a join passes through its states in order, on the timings drawn for it', () => {
  const sim = run(examplePlan);
  const j = sim.joins.joins[0]!;
  const model = taxa.get('salix-alba')!.model;

  it('in the example, binds the two rods at the crossing in the first winter after both reach it, and grows over within the run', () => {
    expect(sim.calendar.dateOf(j.day).iso).toBe('2028-02-01');
    expect(j.takes).toBe(true);
    expect(statesOf(j, sim.day).map((s) => s.state)).toEqual(['held', 'grown_over', 'merged_wood', 'shared_ring']);
  });

  it('draws each state\'s seasons from the method\'s provisional range, each after the one before', () => {
    const timing = joinTiming(j.way, j.taxonId);
    let before = 0;
    for (const s of JOIN_STATES_AHEAD) {
      const [lo, hi] = timing.seasonsTo[s].value!;
      expect(timing.seasonsTo[s].status).toBe('provisional_design_assumption');
      expect(j.seasons[s]).toBeGreaterThan(before);
      expect(j.seasons[s]).toBeLessThanOrEqual(Math.max(hi, before + 1));
      expect(j.seasons[s]).toBeGreaterThanOrEqual(lo);
      before = j.seasons[s];
      // bound before budburst, so its first season is that year's: the state begins at the end of season n's growth
      expect(j.stateDays[s]).toBe(sim.calendar.dayOfYearDay(2028 + j.seasons[s] - 1, param(model, 'phenology.growthEndDoy')));
    }
    expect(timing.shareTaken.status).toBe('provisional_design_assumption');
  });

  it('is in each state from its day to the next one\'s', () => {
    const states = statesOf(j);
    for (let k = 0; k < states.length; k++) {
      expect(stateOn(j, states[k]!.day)).toBe(states[k]!.state);
      if (k > 0) expect(stateOn(j, states[k]!.day - 1)).toBe(states[k - 1]!.state);
    }
    expect(stateOn(j, j.day - 1)).toBeNull();
  });

  it('gives the same join from the same scenario', () => {
    const again = run(examplePlan).joins.joins[0]!;
    expect(again).toEqual(j);
  });

  it('carries everything a viewer needs to draw it: both stems and points, each state\'s first day, the tie on and off', () => {
    const d = toRenderData(sim);
    const rj = d.joins![0]!;
    expect(rj.ends.map((e) => e.stemId)).toEqual(j.ends.map((e) => e.axisId));
    expect(rj.ends.map((e) => e.stemPoint)).toEqual(j.ends.map((e) => e.pointIndex));
    expect(rj.states).toEqual(statesOf(j, d.lastDay));
    expect(rj.tie).toEqual({ onDay: j.day, offDay: j.tie!.offDay, holds: [{ day: j.day, holdsMm: 22 }] });
    // taken off after two seasons, on the bind's day of the year
    expect(sim.calendar.dateOf(rj.tie!.offDay).iso).toBe('2030-02-01');
    expect(rj.timings).toBe('provisional');
    const stem = d.stems.find((s) => s.id === rj.ends[0].stemId)!;
    expect(stem.removedDay[rj.ends[0].stemPoint]).toBe(-1);
  });

  it('is reported plainly: the method, the day made and the state at the end of each year, on provisional timings', () => {
    const r = designReport(sim);
    const a = r.joins!.made[0]!;
    expect(a.byYear.map((y) => y.year)).toEqual([2028, 2029, 2030, 2031, 2032, 2033, 2034]);
    expect(a.byYear[0]!.state).toBe('held');
    const text = formatDesignReport(r);
    expect(text).toContain('every state below rests on figures chosen for the method, not on observation');
    expect(text).toContain('crossed, tied, bark left; bound on 2028-02-01');
    // the tie's size is what it holds, not how wide it is; and on a lath it holds the crossing to the frame too
    expect(text).toContain('tie holding stems up to 22 mm, round the stems and the member they lie on (it also holds the crossing to the frame)');
    const bound = sim.events.find((e) => e.type === 'bind')!.outcome;
    expect(bound).toContain('tied with a tie that holds stems up to 22 mm, round the stems and the member they lie on, so that it also holds the crossing to the frame');
    expect(bound).not.toContain('mm wide');
    expect(r.assumptions['joins between stems']!.provisional_design_assumption).toBeGreaterThan(0);
  });
});

describe('a run with no binds is exactly today\'s run, and adding a join moves no other figure until it conducts', () => {
  it('a run with no binds has no joins, and no joins in its render data or its report', () => {
    const sim = run(withBinds(undefined));
    expect(sim.joins.size).toBe(0);
    expect('joins' in toRenderData(sim)).toBe(false);
    const r = designReport(sim);
    expect('joins' in r).toBe(false);
    expect(formatDesignReport(r)).not.toContain('JOINS');
  });

  it('adding a join moves no other figure until it conducts: stems, leaves, flowers, thickness, the yearly account and the log are the same', () => {
    // it conducts from merged wood, 2030-09-15: from then the pipes above it go down two ways (network.test.ts)
    const none = run(withBinds(undefined), '2030-09-14');
    const bound = run(examplePlan, '2030-09-14');
    expect(bound.joins.joins).toHaveLength(1);
    expect(figures(bound)).toEqual(figures(none));
  });

  it('a bind that waits every year, and is never made, moves nothing either', () => {
    const none = run(withBinds(undefined));
    const waiting = run(withBinds([{ ...crossing, at: [5, 5, 5] }]));
    expect(waiting.joins.waiting.get('crossing')!.visits).toBe(YEARS - 1);
    expect(figures(waiting)).toEqual(figures(none));
  });
});

describe('before a join conducts, a cut below it removes what is above it (docs/LIVING_STRUCTURE_JOINS.md, "Cutting across a join")', () => {
  // cut rod.a's leader low down in the winter after the join has grown over, before it reaches merged wood, from which
  // it conducts (step 3)
  const first = run(examplePlan);
  const join0 = first.joins.joins[0]!;
  const leaderA = join0.ends[0].axisId;
  const cut: GardenerEvent = { id: 'cut-below', date: '2030-02-15', type: 'hard_prune', plantId: 'rod.a', target: { axisId: leaderA }, keepM: 0.5 };

  it('takes every point of the stem above the cut, the join\'s with them, and parts the join that day', () => {
    const sim = run(examplePlan, '2030-02-15', [cut]);
    const j: Join = sim.joins.joins[0]!;
    expect(stateOn(j, sim.calendar.dayOf('2030-02-14'))).toBe('grown_over');
    const a = sim.axes.get(leaderA)!;
    const day = sim.calendar.dayOf('2030-02-15');
    expect(a.lengthAt[a.alive - 1]!).toBeLessThanOrEqual(0.5 + 1e-9);
    for (let i = a.alive; i < a.contact.length; i++) expect(a.removedDayAt[i], `point ${i}`).toBe(day);
    expect(a.removedDayAt[j.ends[0].pointIndex]).toBe(day);
    expect(j.partedDay).toBe(day);
    expect(statesOf(j).at(-1)).toEqual({ state: 'parted', day });
    // the other rod is untouched
    const b = sim.axes.get(j.ends[1].axisId)!;
    expect(b.removedDayAt[j.ends[1].pointIndex]).toBeNull();
  });

  it('stays parted when the stub shoots again: the new shoots are not joined, and the join is drawn as parted', () => {
    const sim = run(examplePlan, END, [cut]);
    const j = sim.joins.joins[0]!;
    const regrowth = sim.plants.get('rod.a')!.axisIds.filter((id) => sim.axes.get(id)!.parent?.axisId === leaderA && sim.axes.get(id)!.role === 'leader');
    expect(regrowth.length).toBeGreaterThan(0);
    for (const id of regrowth) expect(j.ends.some((e) => e.axisId === id)).toBe(false);
    const d = toRenderData(sim);
    const rj = d.joins![0]!;
    expect(rj.ends[0].stemId).toBe(leaderA);
    expect(rj.partedBy).toBe('cut');
    expect(rj.states.at(-1)!.state).toBe('parted');
    // and the stem it stands on went that day
    const piece = d.stems.find((s) => s.id === rj.ends[0].stemId)!;
    expect(piece.removedDay[rj.ends[0].stemPoint]).toBe(sim.calendar.dayOf('2030-02-15'));
  });
});

describe('a tie left on a stem that thickens is warned of (docs/LIVING_STRUCTURE_JOINS.md, "loosen or remove a binding")', () => {
  it('warns, with the year, when a tie never loosened becomes tighter than the stem it holds', () => {
    const snug = withBinds([{ ...crossing, tie: {} }]);
    const r = designReport(run(snug));
    const bites = r.alerts.filter((a) => a.kind === 'tie_girdles');
    expect(bites).toHaveLength(1);
    expect(bites[0]!.text).toContain('by the end of 2028');
    expect(bites[0]!.text).toContain('not loosened or taken off in the run');
  });

  it('does not warn where the tie is taken off before the stems outgrow it', () => {
    const r = designReport(run(examplePlan));
    expect(r.alerts.some((a) => a.kind === 'tie_girdles')).toBe(false);
  });

  it('a tie loosened in time is put back wider, and warns again only if the stems outgrow it again', () => {
    const sim = run(withBinds([{ ...crossing, tie: { holdsMm: 16, loosen: { afterSeasons: 1, release: 'loosen', holdsMm: 60 } } }]));
    const tie = sim.joins.joins[0]!.tie!;
    expect(tie.holds.map((w) => w.holdsMm)).toEqual([16, 60]);
    expect(sim.calendar.dateOf(tie.holds[1]!.day).iso).toBe('2029-02-01');
    expect(designReport(sim).alerts.some((a) => a.kind === 'tie_girdles')).toBe(false);
  });
});

describe('what a bind may join is limited (docs/LIVING_STRUCTURE_JOINS.md, "Whether a join takes, and how soon")', () => {
  it('refuses a bind between two taxa, with a clear message', () => {
    const across: PlantingPlan = { ...examplePlan, plants: [examplePlan.plants[0]!, { ...examplePlan.plants[1]!, taxonId: 'salix-nigra' }] };
    expect(() => scenarioOf(across)).toThrow(/different taxa, and a join between two taxa is refused/);
  });

  it('refuses a bind in the growing season: the gardener binds in the dormant season', () => {
    expect(() => scenarioOf(withBinds([{ ...crossing, date: '06-01' }]))).toThrow(/not in the dormant season/);
  });

  it('refuses a tie on a screwed join', () => {
    expect(() => scenarioOf(withBinds([{ ...crossing, heldBy: 'screwed' }]))).toThrow(/screwed join has no tie/);
  });
});
