// node --test pipeline/structure.test.mjs
//
// The conversion of a structure folder into what the plant simulator reads, and nothing grown: a stool's stems led to
// several lines (`train.leads`, Horti-code-ture packages/core/src/sim/planting.ts) and a plant on its bed's own line
// converted as it always was. Each plan is read by the simulator's own functions (readBower, parsePlantingPlan,
// plantingOn), which refuse a plan they cannot grow, and no growth is run.

import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { openSimulator } from './bonds.mjs';
import { leadFreeM, leadsOf, plantingOf, pointAlong, simulatorInputs } from './structure.mjs';
import { speak } from '../table/plants.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const willows = resolve(here, '../../releases/crossed-willows-v1');
const grove = resolve(here, '../../bower-blender/work/grown-1/grove-trees-1');
// The plant library's simulator needs its packages (zod): in a checkout where npm install has not been run in
// Horti-code-ture, the tests that read a plan as the simulator does skip, saying so; the rest still run.
const S = await openSimulator().catch(() => null);
const NOT_INSTALLED = 'skipped: the plant library is not installed (run npm install in Horti-code-ture)';
const needs = S ? {} : { skip: NOT_INSTALLED };
const library = S ? S.load.loadGrowable(resolve(S.dir, 'species'), { band: null }) : null;
const json = (file) => JSON.parse(readFileSync(file, 'utf8'));
const made = [];
after(() => {
  for (const f of made) rmSync(f, { recursive: true, force: true });
});

/** The simulator's own reading of a converted plan: throws, in its words, where it would refuse to grow it. */
function readAsTheSimulatorDoes(inputs) {
  const design = S.description.readBower(inputs.bower, 'test (converted)');
  const plan = S.planting.parsePlantingPlan(inputs.plan, 'test planting (converted)');
  return S.planting.plantingOn(design.bower, plan, { taxa: library, plantingYear: 2027, years: 10, seed: 7 });
}

/**
 * The crossed willows with PL.B and its stem taken away, and two short ribs drawn from beside bed.A, R.C and R.D, each
 * shaped as R.A is: PL.A's stool led to three ribs. `more(s, t)` changes it further.
 */
function stool(more = () => {}) {
  const folder = mkdtempSync(join(tmpdir(), 'stool-'));
  made.push(folder);
  const s = json(join(willows, 'structure.json'));
  const t = json(join(willows, 'centrelines.json'));
  const ra = t.members.find((m) => m.id === 'R.A');
  const rib = (id, dx) => ({ ...ra, id, points_m: ra.points_m.map(([x, y, z]) => [x * 0.6 + dx, y - 0.2 - 0.25 * z, z * 0.7]), length_m: undefined });
  t.members.push(rib('R.C', -0.15), rib('R.D', 0.3));
  s.bonds = [];
  s.plants = s.plants.filter((p) => p.id === 'PL.A');
  const la = s.living_members.find((m) => m.id === 'LM.A');
  s.living_members = [la, { ...la, id: 'LM.C', along: 'R.C', from_m: 0.25 }, { ...la, id: 'LM.D', along: 'R.D' }];
  s.name = folder.split(/[\\/]/).at(-1);
  more(s, t);
  writeFileSync(join(folder, 'structure.json'), `${JSON.stringify(s, null, 1)}\n`);
  writeFileSync(join(folder, 'centrelines.json'), `${JSON.stringify(t, null, 1)}\n`);
  return folder;
}

test('the crossed willows convert exactly as before leads were made: the plan, the building and the notes', needs, async () => {
  const before = json(join(here, 'fixtures', 'crossed-willows-v1.converted.json'));
  const now = await simulatorInputs(willows, { horti: S.planting, description: S.description });
  assert.deepEqual(now.plan, before.plan);
  assert.deepEqual(now.bower, before.bower);
  assert.deepEqual(now.notes, before.notes);
  assert.ok(now.plan.plants.every((p) => p.train.along && !p.train.leads), 'each willow is on its own bed\'s line: along, as before');
});

test('one stool, three stems on three ribs: three leads, each from where its stem is first tied, read by the simulator without refusal', needs, async () => {
  const folder = stool();
  const inputs = await simulatorInputs(folder, { horti: S.planting, description: S.description });
  const [p] = inputs.plan.plants;
  assert.equal(p.train.along, undefined, 'leads, never with along');
  assert.deepEqual(p.train.leads, [{ along: ['R.A'], fromM: 0 }, { along: ['R.C'], fromM: 0.25 }, { along: ['R.D'], fromM: 0 }]);
  assert.ok(p.train.faceToward, 'one way for all the stems\' face');
  assert.equal(inputs.bower.cables, undefined, 'nothing added to the building for a lead');
  assert.deepEqual(inputs.bower.members.map((m) => m.id), ['R.A', 'R.B', 'R.C', 'R.D']);
  const sc = readAsTheSimulatorDoes(inputs);
  assert.equal(sc.plantings[0].train.leads.length, 3);
  // the free stretch the conversion says is the simulator's own measure of it
  const design = S.description.readBower(inputs.bower, 'x');
  const s = json(join(folder, 'structure.json'));
  const t = json(join(folder, 'centrelines.json'));
  for (const l of leadsOf(s, t, 'PL.A')) {
    assert.ok(Math.abs(l.freeM - S.planting.leadFreeM(design.bower, 'bed.A', l)) < 1e-3, `${l.along[0]}: ${l.freeM} against the simulator's ${S.planting.leadFreeM(design.bower, 'bed.A', l)}`);
    assert.ok(inputs.notes.some((n) => n.startsWith(`${l.members.join(', ')}: a stem is led ${Math.round(l.freeM * 100) / 100} m from bed.A to ${l.fromM} m along ${l.along[0]}`)));
  }
});

test('a stem that grows on from another is the next member of its lead\'s chain, in the stem\'s order, not a lead of its own', needs, async () => {
  const folder = stool((s, t) => {
    const rb = t.members.find((m) => m.id === 'R.B');
    t.members.push({ ...rb, id: 'R.E', points_m: [t.members.find((m) => m.id === 'R.C').points_m.at(-1), [-1, -1.2, 3.2]] });
    s.living_members.push({ ...s.living_members[1], id: 'LM.E', along: 'R.E', from_m: 0, after: 'LM.C' });
  });
  const inputs = await simulatorInputs(folder, { horti: S.planting, description: S.description });
  assert.deepEqual(inputs.plan.plants[0].train.leads, [{ along: ['R.A'], fromM: 0 }, { along: ['R.C', 'R.E'], fromM: 0.25 }, { along: ['R.D'], fromM: 0 }]);
});

test('a lead counts from its line\'s first point, as the simulator\'s does', () => {
  const pts = [[0, 0, 0], [0, 0, 2], [0, 3, 2]];
  assert.deepEqual(pointAlong(pts, 3), [0, 1, 2]);
  assert.ok(Math.abs(leadFreeM([0, 0, 0], pts, 1) - 1) < 1e-12);
});

test('the plants\' voice says the same lead the conversion writes', needs, async () => {
  const folder = stool();
  const s = json(join(folder, 'structure.json'));
  const t = json(join(folder, 'centrelines.json'));
  const out = await speak(folder);
  for (const l of leadsOf(s, t, 'PL.A')) {
    const reach = out.notes.find((n) => n.check === 'living.reach' && n.about.includes(l.members[0]));
    assert.ok(Math.abs(reach.figures.lead_m - l.freeM) < 1e-3, `${l.members[0]}: ${reach.figures.lead_m} against ${l.freeM}`);
  }
});

test('the 24-stem grove converts with no refusal from the simulator\'s reading of the plan', { skip: !S ? NOT_INSTALLED : existsSync(join(grove, 'structure.json')) ? false : 'skipped: bower-blender/work/grown-1/grove-trees-1 is not in this checkout' }, async () => {
  const inputs = await simulatorInputs(grove, { horti: S.planting, description: S.description });
  assert.ok(inputs.plan.plants.every((p) => p.train.leads?.length === 3));
  const sc = readAsTheSimulatorDoes(inputs);
  assert.equal(sc.plantings.length, 8);
});

test('npm run bonds says it grew nothing only for a planting with no trained stem, and blames itself, not the simulator', async () => {
  const { whyNothingGrown } = await import('./bonds.mjs');
  assert.equal(whyNothingGrown(9, []), null);
  assert.equal(whyNothingGrown(1, [], true), null, 'trained stems and no bind: grown plainly, so something was grown');
  assert.match(whyNothingGrown(0, [], false), /^Nothing was grown: npm run bonds grows trained stems, and this planting has no stem trained along the structure\. .*not grown, not dead\.$/);
  assert.doesNotMatch(whyNothingGrown(0, [], false), /simulator/);
});

/** A made-up join answer: every run gives the same foot for PL.A each year, `stems` as given (or none). */
function madeUpJoins(stems) {
  return (make, taxa, until, settings = S.joinSens.JOIN_SETTINGS) => {
    const years = [];
    for (let y = 2027; y <= Number(until.slice(0, 4)); y++) years.push({ year: y, foot: [{ plantId: 'PL.A', mm: 70, ...(stems ? { stems } : {}) }] });
    return { runs: settings.map((s) => ({ id: s.id, label: s.id, joins: [{ joinId: 'made-up', footByYear: years, girth: [] }] })) };
  };
}

test('after join runs, each stem of a stool is held to its own foot from the library\'s stems, by the conversion\'s numbering; a null is cut away or dead', needs, async () => {
  const { bondsReport, formatBonds } = await import('./bonds.mjs');
  const folder = stool();
  const stems = [{ lead: 0, stem: 0, mm: 50 }, { lead: 1, stem: 0, mm: null }, { lead: 2, stem: 0, mm: 60 }];
  const { report } = await bondsReport(folder, { sim: { ...S, joinSens: { ...S.joinSens, joinSensitivity: madeUpJoins(stems) } } });
  const row = (id) => report.members.find((m) => m.id === id);
  const y10 = (id) => row(id).phases.find((p) => p.phase === 'y10');
  assert.equal(y10('LM.A').foot.as_modelled, 50);
  assert.equal(y10('LM.D').foot.as_modelled, 60);
  assert.equal(y10('LM.C').footGone, true);
  assert.ok(['LM.A', 'LM.C', 'LM.D'].every((id) => row(id).footIs === 'stem'));
  assert.match(formatBonds(report), /year 10: cut away or dead at the foot/);
  // the plants' voice reads the same
  const file = join(folder, 'made-up-bonds.json');
  writeFileSync(file, JSON.stringify(report));
  const out = await speak(folder, null, { grown: file });
  const thick = (id) => out.notes.find((n) => n.check === 'living.thick' && n.about.includes(id));
  assert.match(thick('LM.C').text, /cut away or dead at the foot/);
  assert.match(thick('LM.D').text, /at the foot 60 mm/);
  assert.doesNotMatch(thick('LM.D').text, /one figure for the plant/);
});

test('after join runs that give no stems, a stool\'s stems share the plant\'s thickest, said so, and no stem\'s own count is judged by it', needs, async () => {
  const { bondsReport } = await import('./bonds.mjs');
  const folder = stool();
  const { report } = await bondsReport(folder, { sim: { ...S, joinSens: { ...S.joinSens, joinSensitivity: madeUpJoins(null) } } });
  assert.ok(report.members.every((m) => m.footIs === 'plant' && m.footOf === 3));
  const file = join(folder, 'made-up-bonds.json');
  writeFileSync(file, JSON.stringify(report));
  const out = await speak(folder, null, { grown: file });
  const n = out.notes.find((x) => x.check === 'living.thick' && x.about.includes('LM.D'));
  assert.match(n.text, /one figure for the plant's 3 stems: the thickest/);
  assert.equal(n.figures.grown.says, 'unknown');
});

// --- climbers and timber that leaves: no simulator needed ---------------------------------------

const screenRead = () => ({
  structure: {
    name: 'screen',
    beds: [{ id: 'E', at_m: [0, 0, 0] }],
    cables: [
      { id: 'c1', diameter_mm: 8, points_m: [[0, 0.5, 0.5], [0, 0.5, 1.5], [0, 0.5, 2.5]] },
      { id: 'c2', diameter_mm: 8, points_m: [[0, 0.6, 2.5], [0, 0.6, 3.5]] },
    ],
    plants: [
      { id: 'P', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['c1', 'c2'] },
      { id: 'Q', taxon: 'clematis-viticella-etoile-violette', bed: 'E', climbs: ['L1'] },
      { id: 'R', taxon: 'hedera-helix', bed: 'E', climbs: ['nowhere'] },
    ],
    lines: { L1: { phases: { from: null, until: 'y10' } } },
  },
  centrelines: { members: [{ id: 'L1', points_m: [[0, 0, 0], [0, 0, 3]] }] },
});

test('a climber is handed its route: along it where its bed leads on to the first, else led free from the bed to its start', async () => {
  const leadsOn = await plantingOf(screenRead(), { entryLines: new Map([['E', new Set(['c1', 'L1'])]]) });
  const by = (r, id) => r.plan.plants.find((p) => p.plantId === id);
  assert.deepEqual(by(leadsOn, 'P').train, { along: ['cable.c1', 'cable.c2'] });
  assert.deepEqual(by(leadsOn, 'Q').train, { along: ['L1'] });
  const not = await plantingOf(screenRead(), { entryLines: new Map([['E', new Set(['L1'])]]) });
  assert.deepEqual(by(not, 'P').train, { leads: [{ along: ['cable.c1', 'cable.c2'], fromM: 0 }] });
  assert.ok(not.notes.includes("P's bed E does not lead on to c1: its stem is grown free from the bed to the start of c1, then led along c1, c2"));
  assert.equal(by(not, 'R').train, undefined);
  assert.ok(not.notes.some((n) => n.startsWith('R is given nowhere to climb, which the structure has no cable or line called')));
});

test('a climber led to the far end of its first line is tied at the end and never past it, whatever the line\'s length rounds to', async () => {
  // a line 0.68706 m long: rounded to the nearest tenth of a millimetre its end is 0.6871 m, which is off the line, and
  // the simulator refused the whole plan for it after a day's wait for the laptop (10 December 2026)
  const read = screenRead();
  read.structure.beds = [{ id: 'E', at_m: [0, 0.5, 0.7] }]; // nearer the line's last point than its first
  read.structure.cables = [{ id: 'c1', diameter_mm: 8, points_m: [[0, 0.5, 0], [0, 0.5, 0.68706]] }];
  read.structure.plants = [{ id: 'P', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['c1'] }];
  const made = await plantingOf(read, { entryLines: new Map([['E', new Set(['L1'])]]) });
  const lead = made.plan.plants.find((p) => p.plantId === 'P').train.leads[0];
  assert.deepEqual(lead.along, ['cable.c1']);
  assert.ok(lead.fromM <= 0.68706, `tied ${lead.fromM} m along a line 0.68706 m long`);
  assert.ok(lead.fromM > 0.68706 - 0.0011, 'and within a millimetre of its end');
});

test('timber that is taken out is said: the simulator grows with it there to the end', async () => {
  const { notes } = await plantingOf(screenRead(), { entryLines: null });
  assert.ok(notes.includes("L1 is taken out after y10: the simulator's structure stands whole for the whole run, so L1 is there from planting to the end, and nothing is grown as if it had gone"));
});

test('a chain of two cables 0.09 m apart: the simulator would not lead a plant from one to the other, said with its own joining distance, and carried into the cover key', async () => {
  const { chainGaps, joinSlackOf } = await import('./structure.mjs');
  const { coverKey } = await import('./cover.mjs');
  const slack = joinSlackOf(null);
  assert.equal(typeof slack.value, 'number', "the simulator's slack is read from its own description.ts");
  const structure = { cables: [{ id: 'a', diameter_mm: 6, points_m: [[0, 0, 0], [0, 0, 2]] }, { id: 'b', diameter_mm: 6, points_m: [[0, 0.09, 2], [0, 0.09, 4]] }] };
  const gaps = chainGaps(structure, { members: [] }, { id: 'p', climbs: ['a', 'b'] }, slack);
  assert.ok(gaps.length);
  assert.deepEqual(gaps, [{ after: 'a', onto: 'b', gap_m: 0.09, joins_within_m: Number((0.006 + slack.value).toFixed(3)), not_led: true }]);
  structure.cables[1].points_m = [[0, 0.01, 2], [0, 0.01, 4]];
  assert.equal(chainGaps(structure, { members: [] }, { id: 'p', climbs: ['a', 'b'] }, slack)[0].not_led, false, 'touching: joined');
  const key = coverKey({ supports: new Map([['b', { id: 'b', kind: 'cable', length_m: 2, plants: ['p'] }]]), phases: [], measured: {}, from: 'x', notGiven: [], falls: [], unled: { p: [{ after: 'a', onto: 'b', gap_m: 0.09, joins_within_m: 0.026 }] } });
  assert.deepEqual(key.supports.b.not_led_onto, { p: { after: 'a', gap_m: 0.09, joins_within_m: 0.026 } });
});
