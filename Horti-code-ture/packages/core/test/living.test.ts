import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { parseObservations } from '../src/living/schema.ts';
import { FOOT_M, haveJoined, howFarLed, howThick, howTightBend, whatGreenWood } from '../src/living/questions.ts';
import type { GrownAsked, LivingAnswer, Observation } from '../src/living/types.ts';
import { loadObservations, loadTaxa } from '../src/node/load-taxa.ts';

const speciesDir = fileURLToPath(new URL('../../../species', import.meta.url));
const livingDir = fileURLToPath(new URL('../src/living', import.meta.url));
const folders = readdirSync(speciesDir).filter((name) => statSync(join(speciesDir, name)).isDirectory());
const library = loadObservations(speciesDir);
const taxa = loadTaxa(speciesDir);
const of = (id: string): Observation[] => library.get(id) ?? [];

const LED: GrownAsked = { rootedIn: 'ground', support: 'led_and_tied', cut: 'not_cut', joined: 'joined' };

/** One observation for a test, every field said; `over` changes what the test is about. */
function made(over: Partial<Observation> & { id: string }): Observation {
  return {
    quantity: 'stem_diameter',
    value: [45, 55],
    unit: 'mm',
    statistic: 'range',
    n: 10,
    says: 'made for this test',
    subject: { name: 'Test plant', relation: 'this_taxon', part: 'stem' },
    age: { years: [5, 8], about: false, clock: 'plant' },
    at: { from: 'ground', m: 0.1 },
    grown: { rootedIn: 'ground', support: 'led_and_tied', cut: 'not_cut', joined: 'joined' },
    status: 'peer_reviewed',
    source: 'https://example.org/made-for-this-test',
    read: true,
    ...over,
  } as Observation;
}

/** What every answer must be, whatever it says (LIVING_STRUCTURE_OBSERVATIONS.md, "Every answer"). */
function wellFormed<V>(a: LivingAnswer<V>): void {
  expect(a.why.length).toBeGreaterThan(20);
  if (!a.known) {
    expect(a.value).toBeNull();
    expect(a.grownDifferently).toBe(false);
  }
  expect(a.grownDifferently).toBe(a.known && a.differences.length > 0);
  const ids = new Set(a.restsOn.map((u) => u.id));
  const ends = JSON.stringify(a.value ?? {}).match(/"from":"[^"]+"/g) ?? [];
  for (const end of ends) expect(ids.has(end.slice(8, -1)), end).toBe(true);
  for (const u of a.restsOn) {
    expect(u.how.length).toBeGreaterThan(5);
    expect(u.at).toBeDefined();
  }
  for (const s of a.alsoSeen) expect(s.whyNot.length).toBeGreaterThan(5);
}

// docs/LIVING_STRUCTURE_OBSERVATIONS.md, "An observation".
describe('the observation files', () => {
  it('validate, every one present, name the taxon of their folder, and use ids unique in the whole library', () => {
    const present = folders.filter((name) => existsSync(join(speciesDir, name, 'observations.json')));
    expect(present.sort()).toEqual(
      ['acer-platanoides', 'alnus-glutinosa', 'betula-pendula', 'carpinus-betulus', 'ficus-elastica', 'platanus-occidentalis', 'platanus-x-hispanica', 'salix-alba', 'salix-nigra', 'tilia-cordata'].sort(),
    );
    const ids = new Set<string>();
    for (const name of present) {
      const file = join(speciesDir, name, 'observations.json');
      const parsed = parseObservations(JSON.parse(readFileSync(file, 'utf8')), file);
      expect(parsed.taxonId, file).toBe(name);
      expect(taxa.has(name), file).toBe(true);
      for (const o of parsed.observations) {
        expect(ids.has(o.id), o.id).toBe(false);
        ids.add(o.id);
      }
    }
    expect([...library.keys()].sort()).toEqual(present.sort());
  });

  it('hold nothing measured by Bower yet, and no figure without who says so and whether it was read', () => {
    for (const [id, observations] of library) {
      for (const o of observations) {
        expect(o.status, `${id} ${o.id}`).not.toBe('measured');
        if (o.read) expect(o.source, o.id).toMatch(/^https:\/\//);
        else expect(o.via, o.id).toMatch(/^https:\/\//);
      }
    }
  });

  it('keep a relative as a relative: every figure from the Wood handbook is a relative of the taxon, except where it has a row of its own', () => {
    const fpl = [...library.values()].flat().filter((o) => o.id.includes('.fpl2021.'));
    expect(fpl.length).toBe(28);
    // black willow and American sycamore are rows of Table 5-3a themselves (entered 7 December 2026): clear sawn wood of
    // the taxon, still not a living stem
    const own = ['salix-nigra', 'platanus-occidentalis'];
    for (const o of fpl) expect(o.subject.relation, o.id).toBe(own.some((id) => o.id.startsWith(`${id}.`)) ? 'this_taxon' : 'relative');
    expect(fpl.filter((o) => o.subject.relation === 'this_taxon')).toHaveLength(8);
  });
});

describe('the reader refuses', () => {
  const file = (observations: unknown[]) => ({ schemaVersion: 1, taxonId: 'test-plant', observations });
  const good = { ...made({ id: 'test-plant.a' }) };
  const refuses = (o: object, words: RegExp) => expect(() => parseObservations(file([o]))).toThrow(words);

  it('a figure chosen to make something run, or an unknown: an observation is evidence', () => {
    refuses({ ...good, status: 'provisional_design_assumption' }, /an observation is evidence/);
    refuses({ ...good, status: 'unknown' }, /an observation is evidence/);
  });
  it("Bower's own measurement without its record, and a record on anyone else's", () => {
    refuses({ ...good, status: 'measured' }, /record/);
    refuses({ ...good, record: { site: 's', planted: '2027-03-01', measured: '2028-10-01', structure: 'grove', line: 4 } }, /only Bower's own/);
    // and takes one with its record, its source the record line
    const own = parseObservations(file([{ ...good, status: 'measured', source: 'grove/record.jsonl#4', read: true, record: { site: 's', planted: '2027-03-01', measured: '2028-10-01', structure: 'grove', line: 4 } }]));
    expect(own.observations[0]?.record?.line).toBe(4);
  });
  it('a source not read with no account that was', () => refuses({ ...good, read: false, source: 'A book' }, /via/));
  it('a unit that is not its quantity\'s', () => refuses({ ...good, unit: 'cm' }, /written in mm/));
  it('a join without what was joined, and join details on a diameter', () => {
    refuses({ ...good, quantity: 'join_seen', unit: 'pairs', statistic: 'count', value: 3 }, /says what was joined/);
    refuses({ ...good, join: { other: 'test-plant', method: 'crossed', heldBy: 'tied', bark: 'left' } }, /only an observation of a join/);
  });
  it('a season to a join with no state, or with no clock', () => {
    const j = { ...good, quantity: 'join_seasons_to_state', unit: 'season', statistic: 'single', n: 1, value: 3, join: { other: 'test-plant', method: 'crossed', heldBy: 'tied', bark: 'left' } };
    refuses({ ...j, counted: 'joining' }, /names the state/);
    refuses({ ...j, join: { ...j.join, state: 'shared_ring' } }, /counted from/);
  });
  it('an empty value except a count of joins, a median given as a range, a range given as one figure', () => {
    refuses({ ...good, value: null, statistic: 'not_said' }, /only join_seen may leave its value empty/);
    refuses({ ...good, statistic: 'median', value: [40, 60] }, /a median is one figure/);
    refuses({ ...good, statistic: 'range', value: 40 }, /a range is \[low, high\]/);
    refuses({ ...good, value: [60, 40] }, /a range is \[low, high\]/);
  });
  it('a distance with nothing to measure it from', () => refuses({ ...good, at: { from: 'ground' } }, /a distance/));
  it('an id that is not its file\'s, and an id used twice', () => {
    expect(() => parseObservations(file([{ ...good, id: 'other-plant.a' }]))).toThrow(/begins with its file's taxon id/);
    expect(() => parseObservations(file([good, good]))).toThrow(/used twice/);
  });
  it('a word that is not in the vocabulary', () => refuses({ ...good, grown: { ...good.grown, cut: 'topiaried' } }, /grown\.cut/));
});

// LIVING_STRUCTURE_OBSERVATIONS.md, "The five questions": the questions load where zod is not installed.
describe('the questions', () => {
  it('import nothing at run time but each other and the vocabulary, so they load without node_modules', () => {
    for (const file of ['questions.ts', 'answer.ts', 'thickness.ts', 'leader.ts', 'join.ts', 'wood.ts', 'types.ts']) {
      const source = readFileSync(join(livingDir, file), 'utf8');
      // every import or export that brings something at run time, however many lines it spans
      const runtime = [...source.matchAll(/^(?:import|export)(?!\s+type\b)[^;]*?\sfrom\s+'([^']+)'/gm)].map((m) => m[1]);
      for (const from of runtime) expect(from, file).toMatch(/^(\.\/(answer|thickness|leader|join|wood)\.ts|\.\.\/vocab\.ts)$/);
      if (file === 'questions.ts') expect(runtime.length).toBeGreaterThan(3);
    }
  });
});

// Question 1, how thick, and its rules.
describe('how thick', () => {
  const willow = (seasons: number, over: Partial<Parameters<typeof howThick>[0]> = {}) =>
    howThick({ taxonId: 'salix-alba', name: 'white willow', seasonsSincePlanting: seasons, stock: { diameterMm: 15, ageYears: 2 }, grown: LED, alongM: 0.1, ...over }, of('salix-alba'));

  it("answers at the foot, at an age observed, from the taxon's own figures, each end named", () => {
    const a = willow(10);
    wellFormed(a);
    expect(a.known).toBe(true);
    expect(a.value).toEqual({ low: { value: 92, from: 'salix-alba.mylo2023.diameter-foot-b' }, high: { value: 98, from: 'salix-alba.mylo2023.diameter-foot-a' }, unit: 'mm' });
    for (const u of a.restsOn) {
      expect(u.statistic).toBe('median');
      expect(u.n).toBe(17);
      expect(u.at).toEqual({ from: 'ground', m: 0.1 });
    }
  });

  it('says the observed stems were grown differently, each difference in words', () => {
    const a = willow(10);
    expect(a.grownDifferently).toBe(true);
    expect(a.differences).toEqual(expect.arrayContaining(['observed in containers, asked in the ground', 'observed pollarded, asked not cut', 'whether it was led and tied is not said']));
    expect(a.why).toContain('not grown as asked');
  });

  it("lists a variety's figure apart and never answers with it", () => {
    const a = willow(10);
    const caerulea = a.alsoSeen.find((s) => s.id === 'salix-alba.bean.girth-caerulea');
    expect(caerulea?.whyNot).toMatch(/one variety/);
    expect(a.restsOn.some((u) => u.id === caerulea?.id)).toBe(false);
  });

  it('carries nothing past the ages observed, and says at what age the nearest would answer', () => {
    const a = willow(25);
    wellFormed(a);
    expect(a.known).toBe(false);
    expect(a.pastObservedAges).toBe(true);
    const nearest = a.alsoSeen.find((s) => s.id === 'salix-alba.mylo2023.diameter-foot-a')!;
    expect(nearest.wouldAnswerAt).toEqual([7, 12]); // plants 9 to 14 years old, a stock of 2
  });

  it('carries nothing before the ages observed either, and that is not "past"', () => {
    const a = willow(3);
    expect(a.known).toBe(false);
    expect(a.pastObservedAges).toBe(false);
  });

  it("cannot place a plant's age without the stock's", () => {
    const a = willow(10, { stock: { diameterMm: 15, ageYears: null } });
    expect(a.known).toBe(false);
    expect(a.alsoSeen.find((s) => s.id === 'salix-alba.mylo2023.diameter-foot-a')?.whyNot).toMatch(/age of the stock planted was not given/);
  });

  it('answers only where it was measured: up the stem, and above a join, it is unknown', () => {
    const a = willow(10, { alongM: 1.2 });
    expect(a.known).toBe(false);
    expect(a.alsoSeen.find((s) => s.id === 'salix-alba.mylo2023.diameter-foot-a')?.whyNot).toMatch(/at the foot/);
    expect(a.alsoSeen.find((s) => s.id === 'salix-alba.mylo2023.diameter-above-join-a')?.whyNot).toMatch(/above a join/);
    expect(FOOT_M).toBe(0.3);
  });

  it('lists a gain with no size to start from, and does not answer with it', () => {
    const a = howThick({ taxonId: 'tilia-cordata', seasonsSincePlanting: 11, stock: { diameterMm: null, ageYears: 5 }, grown: LED, alongM: 0.1 }, of('tilia-cordata'));
    wellFormed(a);
    expect(a.known).toBe(false);
    expect(a.alsoSeen.map((s) => s.whyNot).join(' ')).toMatch(/needs the size it started from/);
  });

  it('is unknown, with nothing to rest on, for a taxon nothing has been entered for', () => {
    for (const id of ['corylus-colurna', 'wisteria-sinensis']) {
      const a = howThick({ taxonId: id, seasonsSincePlanting: 5, stock: { diameterMm: 10, ageYears: 2 }, grown: LED, alongM: 0 }, of(id));
      wellFormed(a);
      expect(a.known).toBe(false);
      expect(a.restsOn).toEqual([]);
      expect(a.why).toMatch(/has been measured, in what this library holds/);
    }
  });

  it('adds a ring width to the stock across the ages it covers, and not outside them', () => {
    const ring = [made({ id: 't.ring', quantity: 'ring_width', value: [3, 5], age: { years: [1, 20], about: false, clock: 'plant' } })];
    const ask = { taxonId: 't', seasonsSincePlanting: 6, stock: { diameterMm: 20, ageYears: 2 }, grown: LED, alongM: 0.1 };
    const a = howThick(ask, ring);
    wellFormed(a);
    expect(a.value).toEqual({ low: { value: 56, from: 't.ring' }, high: { value: 80, from: 't.ring' }, unit: 'mm' });
    expect(a.grownDifferently).toBe(false);
    expect(howThick({ ...ask, seasonsSincePlanting: 30 }, ring).known).toBe(false);
    expect(howThick({ ...ask, stock: { diameterMm: null, ageYears: 2 } }, ring).known).toBe(false);
  });

  it('takes the lowest low and the highest high of what answers, and reads the planting clock as it is', () => {
    const obs = [
      made({ id: 't.a', value: [40, 55], age: { years: [4, 6], about: false, clock: 'planting' } }),
      made({ id: 't.b', value: [45, 70], age: { years: [5, 9], about: false, clock: 'planting' } }),
    ];
    const a = howThick({ taxonId: 't', seasonsSincePlanting: 5, stock: { diameterMm: null, ageYears: null }, grown: LED, alongM: 0.2 }, obs);
    expect(a.value).toEqual({ low: { value: 40, from: 't.a' }, high: { value: 70, from: 't.b' }, unit: 'mm' });
  });
});

// Questions 2 and 3: nothing is known today, for any taxon.
describe('how far a leader is led, and how tightly a stem bends', () => {
  it('are unknown for every taxon in the library, and say so in words', () => {
    for (const id of taxa.keys()) {
      const led = howFarLed({ taxonId: id }, of(id));
      const bend = howTightBend({ taxonId: id, stemDiameterMm: 12 }, of(id));
      wellFormed(led);
      wellFormed(bend);
      expect(led.known, id).toBe(false);
      expect(bend.known, id).toBe(false);
    }
  });

  it('answer from an observation when there is one, and a bend only at the diameters observed', () => {
    const obs = [
      made({ id: 't.led', quantity: 'leader_extension', unit: 'm', value: [0.6, 1.4] }),
      made({ id: 't.bend', quantity: 'bend_radius', unit: 'm', value: [0.8, 1.2], atDiameterMm: [10, 20] }),
    ];
    expect(howFarLed({ taxonId: 't' }, obs).value).toEqual({ low: { value: 0.6, from: 't.led' }, high: { value: 1.4, from: 't.led' }, unit: 'm' });
    expect(howTightBend({ taxonId: 't', stemDiameterMm: 15 }, obs).known).toBe(true);
    expect(howTightBend({ taxonId: 't', stemDiameterMm: 25 }, obs).known).toBe(false);
  });
});

// Question 4: joins.
describe('have they joined', () => {
  it('white willow with itself: seen, 17 pairs, and how soon after the join is not known', () => {
    const a = haveJoined({ taxonA: 'salix-alba', taxonB: 'salix-alba', nameA: 'white willow', method: 'crossed' }, of('salix-alba'));
    wellFormed(a);
    expect(a.value?.seen).toBe('yes');
    expect(a.value?.pairsSeenJoined).toEqual({ value: 17, from: 'salix-alba.mylo2023.joins-seen' });
    expect(a.value?.seasonsToSharedRing).toBeNull();
    expect(a.value?.shareTaken).toBeNull();
    expect(a.value?.strength).toBeNull();
    // the traced ring counts from the pith, not from the join
    expect(a.alsoSeen.find((s) => s.id === 'salix-alba.mylo2023.shared-ring-sample-18')?.whyNot).toMatch(/not from the join/);
    expect(a.differences).toContain('how the stems were brought together is not said');
  });

  it('two different taxa: unknown, because no join between them has been entered', () => {
    const a = haveJoined({ taxonA: 'salix-alba', taxonB: 'platanus-x-hispanica', method: 'crossed' }, of('salix-alba'), of('platanus-x-hispanica'));
    wellFormed(a);
    expect(a.known).toBe(false);
    expect(a.why).not.toMatch(/listed/);
  });

  it("rubber fig: a join of roots and a relative's join strength are listed, and answer nothing about stems", () => {
    const a = haveJoined({ taxonA: 'ficus-elastica', taxonB: 'ficus-elastica', method: 'crossed' }, of('ficus-elastica'));
    wellFormed(a);
    expect(a.known).toBe(false);
    expect(a.alsoSeen.map((s) => s.whyNot)).toEqual(expect.arrayContaining([expect.stringMatching(/aerial roots/), expect.stringMatching(/a relative's figure/)]));
  });

  it('counts seasons from the join, says how many pairs, works out a share, and can say no', () => {
    const j = (over: Partial<Observation> & { id: string }) => made({ quantity: 'join_seasons_to_state', unit: 'season', statistic: 'single', n: 1, value: 3, counted: 'joining', join: { other: 't', method: 'crossed', heldBy: 'tied', bark: 'left', state: 'shared_ring' }, ...over });
    const obs = [
      j({ id: 't.ring1', value: 3 }),
      j({ id: 't.ring2', value: 5, join: { other: 't', method: 'side_by_side', heldBy: 'tied', bark: 'left', state: 'shared_ring' } }),
      made({ id: 't.seen', quantity: 'join_seen', unit: 'pairs', statistic: 'count', value: 6, n: 8, join: { other: 't', method: 'crossed', heldBy: 'tied', bark: 'left' } }),
    ];
    const a = haveJoined({ taxonA: 't', taxonB: 't', method: 'crossed' }, obs);
    wellFormed(a);
    expect(a.value?.seasonsToSharedRing).toEqual({ low: { value: 3, from: 't.ring1' }, high: { value: 5, from: 't.ring2' }, unit: 'season' });
    expect(a.value?.shareTaken).toEqual({ low: { value: 0.75, from: 't.seen' }, high: { value: 0.75, from: 't.seen' }, unit: 'share' });
    expect(a.restsOn.find((u) => u.id === 't.ring1')?.n).toBe(1);
    expect(a.differences).toContain('observed side by side, asked crossed');
    const none = [made({ id: 't.none', quantity: 'join_seen', unit: 'pairs', statistic: 'count', value: 0, n: 5, join: { other: 't', method: 'crossed', heldBy: 'tied', bark: 'left' } })];
    expect(haveJoined({ taxonA: 't', taxonB: 't', method: 'crossed' }, none).value?.seen).toBe('no');
  });

  it('a join of two taxa is found in either one\'s file', () => {
    const inB = [made({ id: 'b.seen', quantity: 'join_seen', unit: 'pairs', statistic: 'count', value: 2, n: null, join: { other: 'a', method: 'crossed', heldBy: 'tied', bark: 'left' } })];
    expect(haveJoined({ taxonA: 'a', taxonB: 'b', method: 'crossed' }, [], inB).value?.seen).toBe('yes');
  });
});

// Question 5: green wood.
describe('green wood', () => {
  it("white willow: its own stiffness, read only in another's account, and the black willow's figures apart", () => {
    const a = whatGreenWood({ taxonId: 'salix-alba', name: 'white willow' }, of('salix-alba'));
    wellFormed(a);
    expect(a.value?.stiffness).toEqual({ low: { value: 5000, from: 'salix-alba.vancasteren2012.green-stiffness' }, high: { value: 5000, from: 'salix-alba.vancasteren2012.green-stiffness' }, unit: 'MPa' });
    expect(a.restsOn[0]?.read).toBe(false);
    expect(a.value?.strength.bending).toBeNull();
    expect(a.value?.weightPerVolume).toBeNull();
    expect(a.differences).toContain('measured on branches, not a stem');
    const relatives = a.alsoSeen.filter((s) => s.subject.relation === 'relative');
    expect(relatives.length).toBe(4);
  });

  it('a tree with only a relative\'s figures is unknown, and lists them', () => {
    for (const id of ['platanus-x-hispanica', 'tilia-cordata', 'betula-pendula', 'alnus-glutinosa']) {
      const a = whatGreenWood({ taxonId: id }, of(id));
      wellFormed(a);
      expect(a.known, id).toBe(false);
      expect(a.alsoSeen.length, id).toBe(4);
      expect(a.why, id).toMatch(/relative's figures are listed apart/);
    }
  });

  it('never gives a specific gravity as the weight of living wood', () => {
    const a = whatGreenWood({ taxonId: 't' }, [made({ id: 't.sg', quantity: 'basic_specific_gravity', unit: 'ratio', value: 0.4, statistic: 'mean' })]);
    expect(a.known).toBe(false);
    expect(a.alsoSeen[0]?.whyNot).toMatch(/mostly water/);
  });
});
