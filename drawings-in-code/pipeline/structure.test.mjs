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
import { leadFreeM, leadsOf, pointAlong, simulatorInputs } from './structure.mjs';
import { speak } from '../table/plants.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const willows = resolve(here, '../../releases/crossed-willows-v1');
const grove = resolve(here, '../../bower-blender/work/grown-1/grove-trees-1');
const S = await openSimulator();
const library = S.load.loadGrowable(resolve(S.dir, 'species'), { band: null });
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

test('the crossed willows convert exactly as before leads were made: the plan, the building and the notes', async () => {
  const before = json(join(here, 'fixtures', 'crossed-willows-v1.converted.json'));
  const now = await simulatorInputs(willows, { horti: S.planting, description: S.description });
  assert.deepEqual(now.plan, before.plan);
  assert.deepEqual(now.bower, before.bower);
  assert.deepEqual(now.notes, before.notes);
  assert.ok(now.plan.plants.every((p) => p.train.along && !p.train.leads), 'each willow is on its own bed\'s line: along, as before');
});

test('one stool, three stems on three ribs: three leads, each from where its stem is first tied, read by the simulator without refusal', async () => {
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

test('a stem that grows on from another is the next member of its lead\'s chain, in the stem\'s order, not a lead of its own', async () => {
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

test('the plants\' voice says the same lead the conversion writes', async () => {
  const folder = stool();
  const s = json(join(folder, 'structure.json'));
  const t = json(join(folder, 'centrelines.json'));
  const out = await speak(folder);
  for (const l of leadsOf(s, t, 'PL.A')) {
    const reach = out.notes.find((n) => n.check === 'living.reach' && n.about.includes(l.members[0]));
    assert.ok(Math.abs(reach.figures.lead_m - l.freeM) < 1e-3, `${l.members[0]}: ${reach.figures.lead_m} against ${l.freeM}`);
  }
});

test('the 24-stem grove converts with no refusal from the simulator\'s reading of the plan', { skip: existsSync(join(grove, 'structure.json')) ? false : 'skipped: bower-blender/work/grown-1/grove-trees-1 is not in this checkout' }, async () => {
  const inputs = await simulatorInputs(grove, { horti: S.planting, description: S.description });
  assert.ok(inputs.plan.plants.every((p) => p.train.leads?.length === 3));
  const sc = readAsTheSimulatorDoes(inputs);
  assert.equal(sc.plantings.length, 8);
});

test('a planting with no stem-to-stem bond is said to have grown nothing, not to have stems that are not standing', async () => {
  const { whyNothingGrown } = await import('./bonds.mjs');
  assert.equal(whyNothingGrown(9, []), null);
  assert.match(whyNothingGrown(0, []), /^Nothing was grown: .*it has no bonds\. .*not grown, not dead\.$/);
  assert.match(whyNothingGrown(0, [{ grown: false }]), /none of its 1 bond is stem to stem/);
});
