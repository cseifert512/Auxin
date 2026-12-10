// node --test table/grow.test.mjs: the dry run before every grow. Nothing here grows anything: npm run bonds is
// replaced by a stand-in that counts how often it is started.

import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import { grow, refusalWords } from './grow.mjs';
import { LIBRARY } from './taxa.mjs';

const installed = await import(pathToFileURL(join(LIBRARY, 'packages', 'core', 'src', 'light/site.ts')).href).then(() => true, () => false);
const needs = installed ? {} : { skip: 'skipped: the plant library is not installed (run npm install in Horti-code-ture)' };

/** A folder the conversion reads: one post, a bed, two cables up from it, and a honeysuckle climbing them. */
function climbing() {
  const f = mkdtempSync(join(tmpdir(), 'table-grow-'));
  const axes = { units: 'm', axes: { up: '+Z', north: '+Y' } };
  writeFileSync(join(f, 'structure.json'), JSON.stringify({
    schema: 'bower.structure/1',
    ...axes,
    name: f.split(/[\\/]/).at(-1),
    phases: [{ id: 'y0', year: 0 }, { id: 'y2', year: 2 }, { id: 'y5', year: 5 }],
    beds: [{ id: 'E', at_m: [0, 0, 0] }],
    cables: [
      { id: 'c1', diameter_mm: 4, surface: 'smooth', points_m: [[0, 0, 0.5], [0, 0, 1.75], [0, 0, 3]] },
      { id: 'c2', diameter_mm: 4, surface: 'smooth', points_m: [[0, 0.5, 3], [0, 0.5, 4], [0, 0.5, 6]] },
    ],
    plants: [{ id: 'P', taxon: 'lonicera-periclymenum-graham-thomas', bed: 'E', climbs: ['c1', 'c2'] }],
  }));
  writeFileSync(join(f, 'centrelines.json'), JSON.stringify({ ...axes, sample_spacing_m: 0.1, members: [{ id: 'T', width_m: 0.1, depth_m: 0.1, points_m: [[0.4, 0, 0], [0.4, 0, 1.5], [0.4, 0, 3]] }] }));
  return f;
}

/** A stand-in for npm run bonds that grows nothing and counts its starts; it stops, as a real run can. */
function counted() {
  const starts = [];
  return { starts, run: async (folder, options) => (starts.push({ folder, options }), { status: 1, signal: null, stderr: 'Error: stopped by the test, which grows nothing' }) };
}

/** A lead tied past its line's end, written straight into the converted plan, not made by the conversion. */
const pastTheEnd = (plan) => {
  const [lead] = plan.plants[0].train.leads;
  assert.equal(lead.along[0], 'cable.c1', 'the lead this test moves is the one up c1');
  lead.fromM = 4; // c1 is 2.5 m long
};

test('a plan the simulator refuses is said in plain words, and the growth is never started', needs, async () => {
  for (const options of [[], ['--check']]) {
    const bonds = counted();
    const r = await grow(climbing(), options, { run: bonds.run, alter: pastTheEnd, progress: () => {} });
    assert.equal(r.status, 1);
    assert.equal(bonds.starts.length, 0, 'npm run bonds is never started for a refused plan');
    assert.match(r.said, /^The simulator refuses the plan of table-grow-\S+, so nothing is grown: P's stem \(its lead 1\) is tied 4 m along c1, which is only 2\.500 m long, so the tie is past the end of c1\. /);
    assert.ok(!/cable\.|planting plan "/.test(r.said), `in the designer's terms, not the plan's: ${r.said}`);
    assert.match(r.check.reason, /off the member/, 'the simulator\'s own reason is kept beside the words');
  }
});

test('a good plan is accepted: --check grows nothing, and a grow starts the run once, after the check', needs, async () => {
  const folder = climbing();
  const checked = counted();
  const c = await grow(folder, ['--check'], { run: checked.run, progress: () => {} });
  assert.equal(c.status, 0);
  assert.equal(checked.starts.length, 0, '--check never starts a run');
  assert.match(c.said, /^The simulator accepts the plan of table-grow-\S+: its one plant can be grown as planted, from 2027 for 5 years\. Nothing was grown \(a dry run\)\.$/);
  const grown = counted();
  const said = [];
  const g = await grow(folder, ['--seed=7'], { run: grown.run, progress: (s) => said.push(s) });
  assert.equal(grown.starts.length, 1, 'an accepted plan goes on to the run, once');
  assert.deepEqual(grown.starts[0].options, ['--seed=7']);
  assert.ok(said.length > 0 && said[0].startsWith('grow: The simulator accepts the plan'), 'the check is said before the run starts');
  assert.equal(g.status, 1);
  assert.equal(g.said, 'Not grown: nothing new for the table. It stopped because stopped by the test, which grows nothing.');
});

test('with no plant library installed the plan is said to be not checked, and nothing is started', async () => {
  const bonds = counted();
  const r = await grow(climbing(), [], { run: bonds.run, horti: join(tmpdir(), 'no-plant-library-here'), progress: () => {} });
  assert.equal(r.status, 3);
  assert.equal(r.said, 'The plan was not checked: the plant library is not installed (run npm install in Horti-code-ture).');
  assert.equal(bonds.starts.length, 0);
});

test('the refusal that stopped the first real grow is said in the designer\'s terms', () => {
  const said = refusalWords('planting plan "the plants of hedgescreen, planted in 2027 (assumed)", plant "n2": its lead 1 is tied 0.6871 m along cable.S3, which is 0.687 m long: the place is off the member');
  assert.equal(said, "n2's stem (its lead 1) is tied 0.6871 m along S3, which is only 0.687 m long, so the tie is past the end of S3. Bring where n2 is tied on S3 back to within its 0.687 m; if the table put it there by itself, that is the tool's fault, not the design's: report it.");
  assert.equal(refusalWords('planting plan "p": the plant id "q" is used twice'), 'two plants are both called q. Rename one.');
  assert.equal(refusalWords('something the words do not know'), "in the simulator's own words, something the words do not know.");
});

test("the simulator's refusal of a gap in a chain is said in the very sentence plants.reach says ahead of it; one that does not match passes through", async () => {
  const { refusalWords } = await import('./grow.mjs');
  const { gapWords, gapSentence } = await import('./plants.mjs');
  const { LIBRARY } = await import('./taxa.mjs');
  const { readFileSync } = await import('node:fs');
  const { join } = await import('node:path');
  const r = JSON.parse(readFileSync(join(LIBRARY, 'species', 'akebia-quinata', 'model.json'), 'utf8')).params['mechanics.searcherReachM'];
  assert.equal(typeof r.value, 'number', 'akebia holds the figure today');
  const said = refusalWords(`planting plan "x", plant "P10" (akebia-quinata): cable.C2.c1 and cable.S3 of its train.along are 0.92 m apart at their nearest, beyond its mechanics.searcherReachM of ${r.value} m`);
  assert.equal(said, gapSentence(gapWords({ plant: 'P10', after: 'C2.c1', onto: 'S3', gap_m: 0.92, label: 'Akebia quinata', reach: { value: r.value, status: r.status } }).words));
  assert.match(said, /^P10 cannot be led from C2\.c1 onto S3: they pass 0\.92 m apart and a shoot of Akebia quinata reaches/);
  const lead = refusalWords('plant "q1" (clematis-viticella-etoile-violette): cable.a and cable.b of its lead 1 are 0.09 m apart at their nearest, and clematis-viticella-etoile-violette has no mechanics.searcherReachM');
  assert.match(lead, /^Whether q1 can be led from a onto b is not known: they pass 0\.09 m apart and the library gives no free reach for Clematis viticella/);
  assert.equal(refusalWords('something else entirely'), "in the simulator's own words, something else entirely.", 'passed through as today');
});
