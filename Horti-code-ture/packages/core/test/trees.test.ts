import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { onStructure, routeHold } from '../src/attachment.ts';
import { readBower } from '../src/bower/description.ts';
import { howThick } from '../src/living/questions.ts';
import type { GrownAsked, Observation } from '../src/living/types.ts';
import { loadGrowable, loadObservations, loadTaxa } from '../src/node/load-taxa.ts';
import { Simulation } from '../src/sim/engine.ts';
import { withParam } from '../src/sim/model.ts';
import { plantingOn } from '../src/sim/planting.ts';
import { toRenderData } from '../src/sim/render-data.ts';
import { type Growable, REFERENCE_PALETTE } from '../src/sim/scenarios.ts';
import type { Axis } from '../src/sim/types.ts';
import { ON_STRUCTURE_STEM_SUPPORT } from '../src/vocab.ts';

// docs/LIVING_STRUCTURE_JOINS.md, build order step 1, "A trained rod", and its section "What has to come first: a tree
// that can be grown at all": a tree in living structure is led and tied along its support by the gardener, as a
// pleached lime is; the first version grows only that, a leader tied in, with what it makes along its length cut back.
// Added 7 December 2026 with the growth models of white willow, black willow and American sycamore.

const speciesDir = fileURLToPath(new URL('../../../species', import.meta.url));
const frameFile = fileURLToPath(new URL('../../../examples/specimen-frame.bower.json', import.meta.url));
const examplesDir = fileURLToPath(new URL('../../../examples', import.meta.url));
const library = loadGrowable(speciesDir);
const profiles = loadTaxa(speciesDir);
const observations = loadObservations(speciesDir);
const frame = readBower(JSON.parse(readFileSync(frameFile, 'utf8')), 'examples/specimen-frame.bower.json');

const GROWN = ['salix-alba', 'salix-nigra', 'platanus-occidentalis'] as const;
const PLANTED = 2027;
const YEARS = 17;

/** One rod of the tree at the foot of the specimen frame, as `npm run portrait` grows it. */
function grow(taxonId: string, care: 'trained' | 'untended', years: number, taxa: Growable = library): Simulation {
  const plan = { schemaVersion: 1 as const, name: `a rod of ${taxonId}`, plants: [{ plantId: 'rod', taxonId, stationId: 'foot' }] };
  const scenario = plantingOn(frame.bower, plan, { taxa: new Map([[taxonId, taxa.get(taxonId)!]]), care, years, seed: 7, plantingYear: PLANTED });
  return new Simulation(scenario);
}

const axesOf = (sim: Simulation) => sim.plants.get('rod')!.axisIds.map((id) => sim.axes.get(id)!);
const lengthOf = (a: Axis) => (a.alive ? a.lengthAt[a.alive - 1]! : 0);
/** Diameter of the leader at the foot, 0.1 m along it, where the test field measured (Mylo and others 2023). */
function footMm(sim: Simulation): number {
  const leader = axesOf(sim).find((a) => a.role === 'leader' && a.removedDay === null)!;
  let r = 0;
  for (let i = 0; i < leader.alive; i++) if (leader.lengthAt[i]! <= 0.1 + 1e-9) r = leader.radiusMm[i]!;
  return 2 * r;
}

/** Foot diameter and leader length at the end of each season, for one tree trained on the frame. */
const record = new Map<string, { footMm: number; leaderM: number }[]>();
const runs = new Map<string, Simulation>();
for (const id of GROWN) {
  const sim = grow(id, 'trained', YEARS);
  const rows: { footMm: number; leaderM: number }[] = [];
  for (let y = 0; y < YEARS; y++) {
    sim.runUntil(`${PLANTED + y}-12-31`);
    rows.push({ footMm: footMm(sim), leaderM: lengthOf(axesOf(sim).find((a) => a.role === 'leader')!) });
  }
  record.set(id, rows);
  runs.set(id, sim);
}
/** After `seasons` growing seasons since planting. */
const at = (id: string, seasons: number) => record.get(id)![seasons - 1]!;
const observed = (id: string, obsId: string): Observation => observations.get(id)!.find((o) => o.id === obsId)!;

describe('a tree with a growth model is grown as a leader led and tied by the gardener', () => {
  it('keeps the tree honest in its profile: a tree, with no way of climbing, that cannot attach itself', () => {
    for (const id of GROWN) {
      expect(library.has(id), id).toBe(true);
      const p = profiles.get(id)!;
      expect(p.lifeForm, id).toBe('tree');
      expect(p.attachment.mechanism, id).toBe('none');
      expect(p.attachment.selfAttaching, id).toBe(false);
      expect(onStructure(p.lifeForm, p.attachment.mechanism, true), id).toBe('led_and_tied');
      expect(routeHold(p.lifeForm, p.attachment.mechanism, true), id).toBe('led_and_tied');
    }
    // vocab.ts, ON_STRUCTURE: a shrub stays in its bed, a tree with no growth model too, and a climber climbs
    expect(onStructure('shrub', 'none', true)).toBe('in_bed');
    expect(onStructure('tree', 'none', false)).toBe('in_bed');
    expect(onStructure('woody_climber', 'scramble_and_tie', true)).toBe('climbs');
    expect(routeHold('woody_climber', 'scramble_and_tie', true)).toBe('scramble_and_tie');
    expect(routeHold('shrub', 'none', true)).toBeNull();
    // the same words as the observations of stems, so that a rod in a run is asked about as it was grown
    expect(ON_STRUCTURE_STEM_SUPPORT.led_and_tied).toBe('led_and_tied');
  });

  it('is tied in on every stretch it takes, and takes hold of nothing by itself', () => {
    for (const id of GROWN) {
      const sim = runs.get(id)!;
      const all = axesOf(sim).flatMap((a) => a.runs);
      expect(all.length, id).toBeGreaterThan(5);
      for (const run of all) {
        expect(run.by, id).not.toBe('plant');
        expect(run.status === 'trained_by_human' || run.status === 'detached', id).toBe(true);
      }
      expect(sim.decisions.filter((d) => d.kind === 'tied').length, id).toBe(all.length);
      expect(sim.decisions.some((d) => d.kind === 'route_chosen' || d.kind === 'attached'), id).toBe(false);
      for (const y of sim.summaries) expect([y.runsSelf, y.runsFromAir], `${id} ${y.year}`).toEqual([0, 0]);
    }
  });

  it('grows one leader and no branch stems, led up to the top of the frame', () => {
    for (const id of GROWN) {
      const sim = runs.get(id)!;
      const roles = new Set(axesOf(sim).map((a) => a.role));
      expect([...roles].sort(), id).toEqual(['leader', 'side_shoot']);
      expect(axesOf(sim).filter((a) => a.role === 'leader'), id).toHaveLength(1);
      // the frame's post is 3 m: a rod reaches its top in its first few seasons
      expect(Math.max(...axesOf(sim)[0]!.contact.map((p) => p.z)), id).toBeGreaterThan(2.8);
    }
  });

  it('has its shoots of the year off the rod by each spring, as the gardener cuts them in winter', () => {
    for (const id of GROWN) {
      const sim = runs.get(id)!;
      const lastYear = sim.calendar.dayOf(`${PLANTED + YEARS - 1}-01-01`);
      const sides = axesOf(sim).filter((a) => a.role === 'side_shoot');
      expect(sides.length, id).toBeGreaterThan(50);
      for (const s of sides) if (s.bornDay < lastYear) expect(s.removedDay, `${id} ${s.id}`).not.toBeNull();
    }
  });

  it('is never put on the structure by itself where nobody ties it in', () => {
    for (const id of GROWN) {
      const sim = grow(id, 'untended', 3).runUntil(`${PLANTED + 2}-12-31`);
      for (const run of axesOf(sim).flatMap((a) => a.runs)) expect(run.by, id).not.toBe('plant');
      for (const y of sim.summaries) expect([y.runsSelf, y.runsFromAir], `${id} ${y.year}`).toEqual([0, 0]);
    }
  });

  // taxa.test.ts: a candidate for living structure stays `conditional` in the palette and in no planting. A growth
  // model lets a tree be grown on its own (a portrait, a test); it puts it in no planting of climbers. Since step 2 of
  // docs/LIVING_STRUCTURE_JOINS.md (8 December 2026) a tree may stand in an example plan that binds its stems
  // together, which is living structure and what the tree is there for (examples/crossed-rods.planting.json)
  it('is in no planting of climbers: not the reference palette, not an example plan that binds no stems', () => {
    const trees = new Set([...profiles.values()].filter((t) => t.lifeForm === 'tree').map((t) => t.id));
    for (const p of REFERENCE_PALETTE) expect(trees.has(p.taxonId), p.plantId).toBe(false);
    for (const name of readdirSync(examplesDir).filter((n) => n.endsWith('.planting.json'))) {
      const plan = JSON.parse(readFileSync(`${examplesDir}/${name}`, 'utf8')) as { plants: { taxonId: string }[]; binds?: unknown[] };
      if (plan.binds?.length) {
        // living structure: trees only
        for (const p of plan.plants) expect(trees.has(p.taxonId), `${name}: ${p.taxonId}`).toBe(true);
        continue;
      }
      for (const p of plan.plants) expect(trees.has(p.taxonId), `${name}: ${p.taxonId}`).toBe(false);
    }
    for (const id of GROWN) expect(profiles.get(id)!.palette.standing, id).toBe('conditional');
  });

  it('forms no flowers, and says why: which of its wood carries them is not established', () => {
    for (const id of GROWN) {
      const sim = runs.get(id)!;
      expect(profiles.get(id)!.flowering.wood.value, id).toBeNull();
      expect(sim.buds.length, id).toBe(0);
      expect(sim.decisions.some((d) => d.kind === 'not_modelled' && d.text.includes('which of its wood flowers is not established')), id).toBe(true);
    }
  });
});

// docs/LIVING_STRUCTURE_JOINS.md, "Thickening across a join": trees need thickening numbers of their own, set against
// what the "how thick" question answers from each tree's observations. docs/LIVING_STRUCTURE_OBSERVATIONS.md, question 1.
describe('how thick a trained rod grows, set against what has been observed of each tree', () => {
  it('goes on thickening every year after the rod has stopped lengthening: a tree keeps the wood it lays down (thickening.pipesKeptShare)', () => {
    for (const id of GROWN) {
      const rows = record.get(id)!;
      const stopped = rows.findIndex((r, i) => i > 0 && Math.abs(r.leaderM - rows[i - 1]!.leaderM) < 1e-9);
      expect(stopped, id).toBeGreaterThan(0);
      for (let i = stopped + 1; i < rows.length; i++) expect(rows[i]!.footMm, `${id} season ${i + 1}`).toBeGreaterThan(rows[i - 1]!.footMm + 1);
    }
  });

  /**
   * White willow: the library's own question answers 92 to 98 mm at the foot for plants 9 to 14 years old, from the
   * medians of 17 pairs on the Munich test field (Mylo and others 2023), grown in pots and pollarded. How loosely: the
   * run is held within a fifth of that band either way, at every age the question answers. A fifth, because each end
   * is a median whose stems spread by up to 18 mm between the quartiles (about a fifth of the median), because which
   * of the ages from 9 to 14 each sample was is not given, and because those plants were held back and a rod in the
   * ground is not. It checks that the model lands near the only measurement there is, not that it predicts a stem.
   */
  it('white willow: within a fifth of what the test field measured at the foot, at every age it answers for', () => {
    const grown: GrownAsked = { rootedIn: 'ground', support: ON_STRUCTURE_STEM_SUPPORT.led_and_tied!, cut: 'not_cut', joined: 'not_joined' };
    const answered: number[] = [];
    for (let seasons = 1; seasons <= YEARS; seasons++) {
      // a rod is a cutting: its age as a plant is counted from the day it was planted
      const a = howThick({ taxonId: 'salix-alba', seasonsSincePlanting: seasons, stock: { diameterMm: null, ageYears: 0 }, grown, alongM: 0.1 }, observations.get('salix-alba')!);
      if (!a.known) continue;
      answered.push(seasons);
      expect(a.value!.low.value).toBe(92);
      expect(a.value!.high.value).toBe(98);
      expect(a.grownDifferently).toBe(true);
      const d = at('salix-alba', seasons).footMm;
      expect(d, `season ${seasons}`).toBeGreaterThanOrEqual(a.value!.low.value * 0.8);
      expect(d, `season ${seasons}`).toBeLessThanOrEqual(a.value!.high.value * 1.2);
    }
    expect(answered).toEqual([9, 10, 11, 12, 13, 14]);
    // and inside the band itself at eleven seasons, the paper's own "11 years of growth"
    expect(at('salix-alba', 11).footMm).toBeGreaterThanOrEqual(92);
    expect(at('salix-alba', 11).footMm).toBeLessThanOrEqual(98);
  });

  /**
   * Black willow and American sycamore: the question cannot answer at the foot, because every stem of them measured
   * was measured at breast height, on free-standing trees of a stand. So the rod is set against those figures as
   * they are: below the stand's average tree at the same age, and above half of it. Below, because a stand's tree
   * has a whole crown and a rod only its shoots of the year, cut each winter; above half, so that the rod is not
   * absurdly thin beside the only figures there are. The band is a choice (the models' perM basis says so), and it is
   * the whole of what this test holds.
   */
  it('black willow: below the average free tree of a Mississippi stand at five and ten years, and above half of it', () => {
    const grown: GrownAsked = { rootedIn: 'ground', support: 'led_and_tied', cut: 'not_cut', joined: 'not_joined' };
    for (const seasons of [5, 10]) expect(howThick({ taxonId: 'salix-nigra', seasonsSincePlanting: seasons, stock: { diameterMm: null, ageYears: 0 }, grown, alongM: 0.1 }, observations.get('salix-nigra')!).known).toBe(false);
    for (const [seasons, obsId] of [
      [5, 'salix-nigra.silvics1990.diameter-breast-5yr'],
      [10, 'salix-nigra.silvics1990.diameter-breast-10yr'],
    ] as const) {
      const o = observed('salix-nigra', obsId);
      expect(o.age!.years).toBe(seasons);
      const mean = o.value as number;
      const d = at('salix-nigra', seasons).footMm;
      expect(d, `season ${seasons}`).toBeGreaterThan(0.5 * mean);
      expect(d, `season ${seasons}`).toBeLessThan(mean);
    }
  });

  it('American sycamore: below the average tree of an eleven-year Georgia plantation, and above half of it; and below the seventeen-year stand', () => {
    const grown: GrownAsked = { rootedIn: 'ground', support: 'led_and_tied', cut: 'not_cut', joined: 'not_joined' };
    expect(howThick({ taxonId: 'platanus-occidentalis', seasonsSincePlanting: 11, stock: { diameterMm: null, ageYears: 0 }, grown, alongM: 0.1 }, observations.get('platanus-occidentalis')!).known).toBe(false);
    const plantation = observed('platanus-occidentalis', 'platanus-occidentalis.silvics1990.diameter-plantation-11y');
    expect(plantation.age).toMatchObject({ years: 11, clock: 'planting' });
    const d = at('platanus-occidentalis', 11).footMm;
    expect(d).toBeGreaterThan(0.5 * (plantation.value as number));
    expect(d).toBeLessThan(plantation.value as number);
    // "more than 23 cm" at seventeen years: a floor of a stand's average, which a rod stays under
    const stand = observed('platanus-occidentalis', 'platanus-occidentalis.silvics1990.diameter-stand-17y');
    expect(at('platanus-occidentalis', 17).footMm).toBeLessThan(stand.value as number);
  });
});

// docs/LIVING_STRUCTURE_JOINS.md: "a run with no joins is exactly today's run: every existing climber test must pass
// unchanged". Step 1 adds no joins; what it adds to the engine for trees must leave every climber as it was.
// The render data and the design report read a run; they do not grow it. Until 8 December 2026 each call to
// toRenderData added another year's kept pipes to a tree's stems (engine.ts `thicken`, `yearEnd`).
describe('reading a run does not grow it', () => {
  it('leaves a tree exactly as thick however many times its render data is made', () => {
    const sim = grow('salix-alba', 'trained', 6).runUntil('2032-07-15');
    const once = toRenderData(sim).stems.map((s) => [...s.radiusMm]);
    const twice = toRenderData(sim).stems.map((s) => [...s.radiusMm]);
    expect(twice).toEqual(once);
  });
});

describe('what trees add leaves every climber as it was', () => {
  it('grows a climber whose model says nothing of kept pipes exactly as one whose model says none are kept', () => {
    const rose = 'rosa-the-generous-gardener';
    const none = new Map(library);
    none.set(rose, { ...library.get(rose)!, model: withParam(library.get(rose)!.model, 'thickening.pipesKeptShare', 0, 'test: no pipes kept, which must be what unknown means') });
    expect(library.get(rose)!.model.params['thickening.pipesKeptShare'].value).toBeNull();
    const a = toRenderData(grow(rose, 'trained', 4).runUntil(`${PLANTED + 3}-12-31`));
    const b = toRenderData(grow(rose, 'trained', 4, none).runUntil(`${PLANTED + 3}-12-31`));
    expect(JSON.stringify(b.stems)).toBe(JSON.stringify(a.stems));
  });

  it('gives no climbing model a share of kept pipes', () => {
    for (const [id, { profile, model }] of library) if (profile.lifeForm !== 'tree') expect(model.params['thickening.pipesKeptShare'].value, id).toBeNull();
  });
});
